# coding: utf-8
"""Starting a new club (Lipis, 2026-12-19).

New clubs are talked over among the founders in private first. When the admin
starts one in Admin > Clubs, it shows up next to the built-in ones (History,
profile, tags, owners, announcements) and the founders get a welcome email
that tells them what it is and asks them to join. Whoever came up with the
club's name gets a special one of their own. Members join at /club/<key>/join/.
"""

import importlib
from datetime import datetime

from google.appengine.api import memcache
from google.appengine.ext import ndb
import flask
import flask_wtf
import markupsafe
import wtforms

import auth
import club_mail
import config
import clubs
import i18n
import model
import util

from main import app

CACHE_KEY = 'clubs:started:v1'


###############################################################################
# The clubs the admin started, next to the built-in ones
###############################################################################
def clear_cache():
  memcache.delete(CACHE_KEY)
  if flask.has_request_context():
    flask.g.pop('started_clubs', None)


def started_dbs():
  """Every model.Club, oldest first: memcache, then once per request."""
  if flask.has_request_context() and 'started_clubs' in flask.g:
    return flask.g.started_clubs
  club_dbs = memcache.get(CACHE_KEY)
  if club_dbs is None:
    club_dbs = model.Club.query().order(model.Club.created).fetch()
    memcache.set(CACHE_KEY, club_dbs, time=60 * 60)
  for club_db in club_dbs:
    if club_db.name_en:
      i18n.EXTRA[club_db.name_el] = club_db.name_en
    if club_db.about_en:
      i18n.EXTRA[club_db.about_el] = club_db.about_en
  if flask.has_request_context():
    flask.g.started_clubs = club_dbs
  return club_dbs


def load():
  return [(club_db.key.id(), club_db.icon, club_db.name_el) for club_db in started_dbs()]


clubs.loader = load


def club_icon(icon, cls='club-svg'):
  """A club's icon: its drawn SVG, or the Bootstrap Icon of a new club."""
  if clubs.is_bi(icon):
    return markupsafe.Markup('<span class="%s club-bi bi %s" aria-hidden="true"></span>') % (cls, icon)
  return markupsafe.Markup('<img class="%s" src="/p/img/clubs/%s.svg" alt="">') % (cls, icon)


def club_url(key):
  """Where a club tag links: a started club's own page, else History."""
  if key not in clubs.KEYS and clubs.find(key):
    return flask.url_for('club_join', key=key)
  return flask.url_for('history') + '#clubs'


app.jinja_env.globals['club_icon'] = club_icon
app.jinja_env.globals['club_url'] = club_url


def members_of(key):
  return [db for db in model.User.query(model.User.active == True) if key in db.club_tags_keys()]  # noqa: E712


###############################################################################
# Join (the button in the welcome email)
###############################################################################
class JoinForm(flask_wtf.FlaskForm):
  pass


@app.route('/club/<key>/join/', methods=['GET', 'POST'])
def club_join(key):
  """The club's own page: what it is and who's in. Anyone can look; members
  join with one tap (visitors sign in first)."""
  club = clubs.find(key)
  if not club:
    flask.abort(404)
  me = auth.current_user_db() if auth.is_logged_in() else None
  if not me and flask.request.method == 'POST':
    return flask.redirect(flask.url_for('signin', next=flask.url_for('club_join', key=key)))
  club_db = model.Club.get_by_id(key)
  form = JoinForm()
  if me and form.validate_on_submit():
    if key not in me.club_tags_keys():
      me.clubs = clubs.clean(list(me.clubs) + [key], player='player' in me.permissions, owns=me.owns)
      me.put()
      # The welcome card shows once, on the next page view.
      flask.session['club_welcome'] = key
    return flask.redirect(flask.url_for('club_join', key=key))

  welcome_now = flask.session.pop('club_welcome', None) == key if me else False
  member_dbs = sorted(members_of(key), key=lambda db: (db.nickname or db.name or '').lower())
  owner_db = clubs.owners([db for db in member_dbs if db.owns]).get(key)
  named_db = club_db.named_by.get() if club_db and club_db.named_by else None
  return flask.render_template(
    'club_join.html',
    html_class='club-join',
    title=i18n.gettext(club[2]),
    club=club,
    club_db=club_db,
    about=club_db.about(i18n.get_lang()) if club_db else '',
    member_dbs=member_dbs,
    owner_db=owner_db,
    named_db=named_db,
    me=me,
    welcome_now=welcome_now,
    phone_form=importlib.import_module('control.photo').PhoneForm(),
    is_in=bool(me) and key in me.club_tags_keys(),
    form=form,
  )


###############################################################################
# Admin > Clubs
###############################################################################
class ClubForm(flask_wtf.FlaskForm):
  name_el = wtforms.StringField(
    'Greek name', [wtforms.validators.DataRequired(), wtforms.validators.Length(max=40)],
    filters=[util.strip_filter],
  )
  name_en = wtforms.StringField(
    'English name', [wtforms.validators.DataRequired(), wtforms.validators.Length(max=40)],
    filters=[util.strip_filter],
    description='Its web address comes from this one and never changes.',
  )
  about_el = wtforms.TextAreaField(
    'What it is (Greek)', [wtforms.validators.DataRequired(), wtforms.validators.Length(max=400)],
    filters=[util.strip_filter],
    description='One or two lines. It goes in the email and on the History page.',
  )
  about_en = wtforms.TextAreaField(
    'What it is (English)', [wtforms.validators.Optional(), wtforms.validators.Length(max=400)],
    filters=[util.strip_filter],
  )
  icon = wtforms.RadioField('Icon', choices=[(i, i) for i in clubs.ICONS], default=clubs.ICONS[0])
  owner_id = wtforms.SelectField('Owner', choices=[], default='', validate_choice=False)
  named_by_id = wtforms.SelectField('Came up with the name', choices=[], default='', validate_choice=False)
  new_founders = wtforms.TextAreaField(
    'Founders who aren\'t on the site yet', [wtforms.validators.Optional()],
    description='One email per line. Each gets a founder account, ready for them, and the invite. '
                'They sign in with Google, Facebook or GitHub using that email. Private: never shown.',
  )
  email_founders = wtforms.BooleanField('Email the founders now', default=True)


def member_choices(founders=False):
  """Active members, founders first, for the owner and name pickers."""
  user_dbs = [db for db in model.User.query(model.User.active == True) if db.founder or not founders]  # noqa: E712
  user_dbs.sort(key=lambda db: (not db.founder, (db.nickname or db.name or '').lower()))
  return [('', 'Nobody')] + [
    (str(db.key.id()), '%s%s' % (db.nickname or db.name, ' (founder)' if db.founder else ''))
    for db in user_dbs
  ]


def onboard(emails):
  """Founders the admin pastes in, one email per line: a member with that
  email becomes a founder; anyone else gets a founder account ready for them
  (no sign-in yet). Their first sign-in with a provider that confirms the same
  email lands in it, and the email joins Config.founder_emails as a backup.
  Returns the members who are founders because of it."""
  import re
  import unidecode
  emails = clubs.founder_emails(emails)
  if not emails:
    return []
  added = []
  for email in emails:
    user_db = model.User.query(model.User.email == email).get()
    if user_db:
      if not user_db.founder:
        user_db.founder = True
        user_db.prospect = False
        user_db.put()
        added.append(user_db)
      continue
    local = email.split('@')[0]
    base = re.sub(r'[\W_]+', '.', unidecode.unidecode(local.lower())).strip('.') or 'founder'
    if base.isdigit():
      base = 'player.' + base
    username, n = base, 1
    while not model.User.is_username_available(username):
      username = '%s%d' % (base, n)
      n += 1
    name = re.sub(r'[._-]+', ' ', local).strip().title() or username
    user_db = model.User(
      name=name, nickname=name, email=email, username=username, auth_ids=[],
      verified=True, active=True, founder=True, prospect=False, token=util.uuid(),
      elo=float(config.CONFIG_DB.elo),
    )
    user_db.put()
    added.append(user_db)
  config_db = model.Config.get_master_db()
  listed = clubs.founder_emails('\n'.join(list(config_db.founder_emails or []) + emails))
  if listed != list(config_db.founder_emails or []):
    config_db.founder_emails = listed
    config_db.put()
    config.CONFIG_DB.founder_emails = listed
  return added


def user_from(value):
  try:
    return model.User.get_by_id(int(value)) if value else None
  except ValueError:
    return None


def set_owner(key, owner_db):
  """One owner per club: owner_db gets it, anyone else loses it."""
  for db in model.User.query(model.User.owns == key):
    if not owner_db or db.key != owner_db.key:
      db.owns = [k for k in db.owns if k != key]
      db.put()
  if owner_db and key not in owner_db.owns:
    owner_db.owns = list(owner_db.owns) + [key]
    owner_db.clubs = clubs.clean(owner_db.clubs, player='player' in owner_db.permissions, owns=owner_db.owns)
    owner_db.put()


def welcome(club_db):
  """Queue the founders' welcome email and note when and to how many."""
  count = club_mail.queue_new_club(club_db)
  club_db.welcomed = datetime.utcnow()
  club_db.welcomed_count = count
  club_db.put()
  clear_cache()
  return count


@app.route('/admin/club/')
@auth.admin_required
def admin_club_list():
  user_dbs = [db for db in model.User.query(model.User.active == True)]  # noqa: E712
  counts = {}
  for db in user_dbs:
    for key in db.club_tags_keys():
      counts[key] = counts.get(key, 0) + 1
  owners = clubs.owners([db for db in user_dbs if db.owns])
  club_dbs = {db.key.id(): db for db in started_dbs()}
  return flask.render_template(
    'admin/admin_club_list.html',
    html_class='admin-club-list',
    title='Clubs',
    clubs=clubs.every(),
    club_dbs=club_dbs,
    counts=counts,
    owners=owners,
  )


@app.route('/admin/club/start/', methods=['GET', 'POST'])
@app.route('/admin/club/<key>/update/', methods=['GET', 'POST'])
@auth.admin_required
def admin_club_update(key=None):
  if key:
    club_db = model.Club.get_by_id(key)
    if not club_db:
      flask.abort(404)
  else:
    club_db = model.Club(name_el='')
  owner_db = clubs.owners(model.User.query(model.User.owns == key)).get(key) if key else None

  form = ClubForm(obj=club_db)
  choices = member_choices()
  form.owner_id.choices = choices
  form.named_by_id.choices = member_choices(founders=True)
  if flask.request.method == 'GET':
    form.owner_id.data = str(owner_db.key.id()) if owner_db else ''
    form.named_by_id.data = str(club_db.named_by.id()) if club_db.named_by else ''
    form.email_founders.data = not club_db.welcomed
  previewing = 'preview' in flask.request.form

  if form.validate_on_submit() and form.icon.data in clubs.ICONS:
    form.populate_obj(club_db)
    named_db = user_from(form.named_by_id.data)
    club_db.named_by = named_db.key if named_db else None
    if not previewing:
      new = not club_db.key
      if new:
        taken = [k.id() for k in model.Club.query().fetch(keys_only=True)]
        club_db.key = ndb.Key(model.Club, clubs.slug(club_db.name_en, taken))
        club_db.started_by = auth.current_user_key()
      club_db.put()
      clear_cache()
      added = onboard(form.new_founders.data)
      if added and club_db.welcomed:
        # Already sent to the others: just the new founders get it now.
        count = club_mail.queue_new_club(club_db, only=[db.key for db in added])
        club_db.welcomed_count += count
        club_db.put()
        clear_cache()
        flask.flash('Welcome email on its way to %d new %s.' % (count, 'founder' if count == 1 else 'founders'), category='success')
      set_owner(club_db.key.id(), user_from(form.owner_id.data))
      if form.email_founders.data and not club_db.welcomed:
        count = welcome(club_db)
        flask.flash('%s is on. Welcome email on its way to %d %s.' % (
          club_db.name_en or club_db.name_el, count, 'person' if count == 1 else 'people'), category='success')
      else:
        flask.flash('%s saved.' % (club_db.name_en or club_db.name_el), category='success')
      return flask.redirect(flask.url_for('admin_club_list'))
  elif flask.request.method == 'POST':
    club_db.name_el = form.name_el.data or ''
    club_db.name_en = form.name_en.data or ''
    club_db.about_el = form.about_el.data or ''
    club_db.about_en = form.about_en.data or ''
    if form.icon.data in clubs.ICONS:
      club_db.icon = form.icon.data
    named_db = user_from(form.named_by_id.data)
    club_db.named_by = named_db.key if named_db else None

  # The emails, as the founders will get them (nothing is saved or sent).
  previews = []
  if club_db.name_el and club_db.about_el:
    previews = preview_emails(club_db, user_from(form.owner_id.data))

  return flask.render_template(
    'admin/admin_club_update.html',
    html_class='admin-club-update',
    title='Edit club' if key else 'Start a new club',
    form=form,
    club_db=club_db,
    key=key,
    icons=clubs.ICONS,
    previews=previews,
    pending=[e for e in clubs.founder_emails(form.new_founders.data)
             if not model.User.query(model.User.email == e).get(keys_only=True)],
    invitees=club_mail.new_club_invitees(club_db, starter_key=club_db.started_by or auth.current_user_key()),
    back_url_for='admin_club_list',
    welcome_form=JoinForm(),
  )


def preview_emails(club_db, owner_db):
  """[(label, subject, html)]: a founder's email and the name picker's."""
  out = []
  invitees = club_mail.new_club_invitees(club_db, starter_key=auth.current_user_key())
  founder = next((db for db, namer in invitees if not namer), None) or auth.current_user_db()
  club_mail._preview_lang = 'el'
  try:
    subject, html, _ = club_mail.new_club_email(club_db, founder, owner_db=owner_db)
    out.append(('To the founders', subject, html))
    named_db = club_db.named_by.get() if club_db.named_by else None
    if named_db:
      subject, html, _ = club_mail.new_club_email(club_db, named_db, owner_db=owner_db)
      out.append(('To %s, who came up with the name' % (named_db.nickname or named_db.name), subject, html))
  finally:
    club_mail._preview_lang = None
  return out


@app.route('/admin/club/<key>/welcome/', methods=['POST'])
@auth.admin_required
def admin_club_welcome(key):
  club_db = model.Club.get_by_id(key)
  if not club_db:
    flask.abort(404)
  if not JoinForm().validate_on_submit():
    flask.abort(400)
  count = welcome(club_db)
  flask.flash('Welcome email on its way to %d %s.' % (count, 'person' if count == 1 else 'people'), category='success')
  return flask.redirect(flask.url_for('admin_club_update', key=key))
