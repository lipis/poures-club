# coding: utf-8
"""Announcements: the banners on top of the site and Admin > Announcements."""

from datetime import date

from google.appengine.api import memcache
from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import announce
import auth
import config
import model
import util

from main import app

CACHE_KEY = 'announcements:v1'
# The old raw-HTML announcement from Config moves to this id once.
LEGACY_ID = 1


def clear_cache():
  memcache.delete(CACHE_KEY)


def move_legacy():
  """Config.announcement_html (raw HTML) -> an Announcement, once."""
  config_db = config.CONFIG_DB
  if not (config_db and config_db.announcement_html):
    return
  # Another instance may have moved it already: trust the datastore copy.
  master_db = model.Config.get_master_db()
  if master_db.announcement_html and not model.Announcement.get_by_id(LEGACY_ID):
    model.Announcement(
      id=LEGACY_ID,
      text_el=announce.from_html(master_db.announcement_html),
      style=announce.style_from_type(master_db.announcement_type),
    ).put()
  if master_db.announcement_html:
    master_db.announcement_html = ''
    master_db.put()
  config_db.announcement_html = ''


def running():
  """Every announcement that is on and hasn't ended, from memcache."""
  announcement_dbs = memcache.get(CACHE_KEY)
  if announcement_dbs is None:
    move_legacy()
    today = date.today()
    announcement_dbs = [
      a for a in model.Announcement.query(model.Announcement.active == True)
      if a.status(today) != 'ended'
    ]
    announcement_dbs.sort(key=lambda a: a.created, reverse=True)
    memcache.set(CACHE_KEY, announcement_dbs, time=10 * 60)
  return announcement_dbs


def announcements(today=None):
  """The banners for this person on this page, newest first."""
  try:
    if (flask.request.path or '').startswith('/admin/'):
      return []
    today = today or date.today()
    user_db = auth.current_user_db() if auth.is_logged_in() else None
    is_home = flask.request.endpoint == 'welcome'
    shown = [
      a for a in running()
      if a.status(today) == 'live'
      and announce.for_user(a.audience, user_db)
      and announce.for_place(a.place, is_home)
    ]
  except Exception:  # A banner must never break a page.
    app.logger.exception('Announcements failed')
    return []
  return shown[:announce.MAX_SHOWN]


app.jinja_env.globals['announcements'] = announcements


###############################################################################
# Admin
###############################################################################
class AnnouncementForm(flask_wtf.FlaskForm):
  text_el = wtforms.TextAreaField(
    model.Announcement.text_el._verbose_name,
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
  )
  text_en = wtforms.TextAreaField(
    model.Announcement.text_en._verbose_name,
    [wtforms.validators.Optional()],
    filters=[util.strip_filter],
    description='Leave it empty to show the Greek to everyone.',
  )
  style = wtforms.RadioField(
    model.Announcement.style._verbose_name,
    choices=[(key, label) for key, _, label in announce.STYLES],
    default='news',
  )
  audience = wtforms.SelectField(
    model.Announcement.audience._verbose_name,
    [wtforms.validators.InputRequired()],
    choices=announce.AUDIENCES,
    default='all',
  )
  place = wtforms.SelectField(
    model.Announcement.place._verbose_name,
    [wtforms.validators.InputRequired()],
    choices=announce.PLACES,
    default='all',
  )
  starts = wtforms.DateField(
    model.Announcement.starts._verbose_name,
    [wtforms.validators.Optional()],
    description='Empty: from now.',
  )
  ends = wtforms.DateField(
    model.Announcement.ends._verbose_name,
    [wtforms.validators.Optional()],
    description='Empty: until you switch it off. The last day is included.',
  )
  dismissible = wtforms.BooleanField(model.Announcement.dismissible._verbose_name, default=True)
  active = wtforms.BooleanField(model.Announcement.active._verbose_name, default=True)

  def validate_ends(self, field):
    if field.data and self.starts.data and field.data < self.starts.data:
      raise wtforms.ValidationError('Until must be on or after From.')


@app.route('/admin/announcement/')
@auth.admin_required
def admin_announcement_list():
  running()  # Moves the old announcement over the first time.
  today = date.today()
  announcement_dbs = list(model.Announcement.query().order(-model.Announcement.created).fetch(100))
  order = {'live': 0, 'scheduled': 1, 'off': 2, 'ended': 3}
  announcement_dbs.sort(key=lambda a: order[a.status(today)])
  return flask.render_template(
    'admin/admin_announcement_list.html',
    html_class='admin-announcement-list',
    title='Announcements',
    announcement_dbs=announcement_dbs,
    today=today,
    plain=announce.plain,
  )


@app.route('/admin/announcement/create/', methods=['GET', 'POST'])
@app.route('/admin/announcement/<int:announcement_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def admin_announcement_update(announcement_id=0):
  if announcement_id:
    announcement_db = model.Announcement.get_by_id(announcement_id)
    if not announcement_db:
      flask.abort(404)
  else:
    announcement_db = model.Announcement(starts=date.today())

  form = AnnouncementForm(obj=announcement_db)
  previewing = 'preview' in flask.request.form
  if form.validate_on_submit():
    form.populate_obj(announcement_db)
    if not previewing:
      announcement_db.put()
      clear_cache()
      flask.flash('Announcement saved.', category='success')
      return flask.redirect(flask.url_for('admin_announcement_list'))
  elif flask.request.method == 'POST':
    # Show what's typed, even with a mistake somewhere.
    announcement_db.text_el = form.text_el.data or ''
    announcement_db.text_en = form.text_en.data or ''
    if form.style.data in announce.STYLE_KEYS:
      announcement_db.style = form.style.data

  return flask.render_template(
    'admin/admin_announcement_update.html',
    html_class='admin-announcement-update',
    title='Edit announcement' if announcement_id else 'New announcement',
    form=form,
    announcement_db=announcement_db,
    announcement_id=announcement_id,
    today=date.today(),
    back_url_for='admin_announcement_list',
    styles=announce.STYLES,
  )


@app.route('/admin/announcement/<int:announcement_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_announcement_delete(announcement_id):
  key = ndb.Key(model.Announcement, announcement_id)
  key.delete()
  clear_cache()
  flask.flash('Announcement deleted.', category='success')
  return flask.redirect(flask.url_for('admin_announcement_list'))
