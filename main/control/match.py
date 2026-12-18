# coding: utf-8

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import importlib

import auth
import config
import i18n
import model
import task
import util

from main import app


###############################################################################
# List
###############################################################################
@app.route('/match/')
def match_list():
  match_dbs, match_cursor = model.Match.get_dbs()
  return flask.render_template(
    'match/match_list.html',
    html_class='match-list',
    title='Match List',
    match_dbs=match_dbs,
    next_url=util.generate_next_url(match_cursor),
    api_url=flask.url_for('api.match.list'),
  )


###############################################################################
# View
###############################################################################
@app.route('/match/<int:match_id>/')
def match_view(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
  name1 = player1_db.nickname if player1_db else '?'
  name2 = player2_db.nickname if player2_db else '?'
  sets1, sets2 = match_db.player1_sets, match_db.player2_sets
  title = u'%s %d-%d %s' % (name1, sets1, sets2, name2)
  description = i18n.gettext(
    u'{title}, σε {surface} στις {date}. Elo: {a} {d1}, {b} {d2}.', title=title,
    surface=i18n.surface_name(match_db.surface).lower(), date=i18n.format_date(match_db.date),
    a=name1, b=name2, d1='%+d' % round(match_db.elo1_diff), d2='%+d' % round(match_db.elo2_diff))

  return flask.render_template(
    'match/match_view.html',
    html_class='match-view',
    title=title,
    description=description,
    og_image=flask.url_for('og_match', match_id=match_id, v='%s-%s' % (
      match_db.modified.strftime('%Y%m%d%H%M%S') if match_db.modified else 0,
      importlib.import_module('control.player').share_version(player1_db, player2_db))),
    og_image_alt=title,
    match_db=match_db,
    api_url=flask.url_for('api.match', match_key=match_db.key.urlsafe().decode() if match_db.key else ''),
  )


###############################################################################
# Admin List
###############################################################################
@app.route('/admin/match/')
@auth.admin_required
def admin_match_list():
  match_dbs, match_cursor = model.Match.get_dbs(
    order=util.param('order') or '-modified',
  )
  user_keys = set()
  for match_db in match_dbs:
    user_keys.update(k for k in (match_db.player1_key, match_db.player2_key, match_db.user_key) if k)
  users = dict((db.key, db) for db in ndb.get_multi(list(user_keys)) if db)
  return flask.render_template(
    'match/admin_match_list.html',
    html_class='admin-match-list',
    title='Matches',
    match_dbs=match_dbs,
    users=users,
    next_url=util.generate_next_url(match_cursor),
    api_url=flask.url_for('api.admin.match.list'),
  )


###############################################################################
# Admin Update
###############################################################################

class MatchUpdateAdminForm(flask_wtf.FlaskForm):
  date = wtforms.DateField(
    model.Match.date._verbose_name,
    [wtforms.validators.DataRequired()],
  )
  player1_key = wtforms.SelectField(
    model.Match.player1_key._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[],
  )
  player2_key = wtforms.SelectField(
    model.Match.player2_key._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[],
  )
  surface = wtforms.SelectField(
    model.Match.surface._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[(c, c.title()) for c in model.Match.surface._choices],
  )
  player1_sets = wtforms.IntegerField(
    model.Match.player1_sets._verbose_name,
    [wtforms.validators.Optional()],
  )
  player2_sets = wtforms.IntegerField(
    model.Match.player2_sets._verbose_name,
    [wtforms.validators.Optional()],
  )
  comments = wtforms.TextAreaField(
    model.Match.comments._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/admin/match/create/', methods=['GET', 'POST'])
@app.route('/admin/match/<int:match_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def admin_match_update(match_id=0):
  if match_id:
    match_db = model.Match.get_by_id(match_id)
  else:
    match_db = model.Match(user_key=auth.current_user_key())

  if not match_db:
    flask.abort(404)

  form = MatchUpdateAdminForm(obj=match_db)

  user_dbs, user_cursor = model.User.get_dbs(limit=-1)
  form.player1_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  form.player2_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.player1_key.data = match_db.player1_key.urlsafe().decode() if match_db.player1_key else None
    form.player2_key.data = match_db.player2_key.urlsafe().decode() if match_db.player2_key else None

  if form.validate_on_submit():
    old_date = match_db.date if match_db.key else None
    form.player1_key.data = ndb.Key(urlsafe=form.player1_key.data) if form.player1_key.data else None
    form.player2_key.data = ndb.Key(urlsafe=form.player2_key.data) if form.player2_key.data else None
    form.populate_obj(match_db)
    match_db.put()
    task.task_calculate_day(match_db.date, old_date)
    return flask.redirect(flask.url_for('admin_match_list', order='-modified'))

  return flask.render_template(
    'match/admin_match_update.html',
    title=match_db.surface,
    html_class='admin-match-update',
    form=form,
    match_db=match_db,
    back_url_for='admin_match_list',
    api_url=flask.url_for('api.admin.match', match_key=match_db.key.urlsafe().decode() if match_db.key else ''),
  )


###############################################################################
# Admin Delete
###############################################################################
@app.route('/admin/match/<int:match_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_match_delete(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  match_db.key.delete()
  task.task_calculate_day(match_db.date)
  flask.flash('Match deleted.', category='success')
  return flask.redirect(flask.url_for('admin_match_list'))
