# coding: utf-8

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import config
import model
import util

from main import app


###############################################################################
# Update
###############################################################################
class MatchUpdateForm(flask_wtf.FlaskForm):

  date = wtforms.DateField(
    model.Match.date._verbose_name,
    [wtforms.validators.required()],
  )
  court_key = wtforms.SelectField(
    model.Match.court_key._verbose_name,
    [wtforms.validators.required()],
    choices=[],
  )
  player1_key = wtforms.SelectField(
    model.Match.player1_key._verbose_name,
    [wtforms.validators.required()],
    choices=[],
  )
  player2_key = wtforms.SelectField(
    model.Match.player2_key._verbose_name,
    [wtforms.validators.required()],
    choices=[],
  )
  surface = wtforms.SelectField(
    model.Match.surface._verbose_name,
    [wtforms.validators.required()],
    choices=[(c, c) for c in model.Match.surface._choices],
  )
  player1_sets = wtforms.IntegerField(
    model.Match.player1_sets._verbose_name,
    [wtforms.validators.optional()],
  )
  player2_sets = wtforms.IntegerField(
    model.Match.player2_sets._verbose_name,
    [wtforms.validators.optional()],
  )
  practice = wtforms.BooleanField(
    model.Match.practice._verbose_name,
    [wtforms.validators.optional()],
  )
  comments = wtforms.TextAreaField(
    model.Match.comments._verbose_name,
    [wtforms.validators.optional(), wtforms.validators.length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/match/create/', methods=['GET', 'POST'])
@app.route('/match/<int:match_id>/update/', methods=['GET', 'POST'])
@auth.login_required
@auth.permission_required('player')
def match_update(match_id=0):
  if match_id:
    match_db = model.Match.get_by_id(match_id)
  else:
    match_db = model.Match(user_key=auth.current_user_key())

  if not match_db or match_db.user_key != auth.current_user_key():
    flask.abort(404)

  form = MatchUpdateForm(obj=match_db)

  user_dbs, user_cursor = model.User.get_dbs(limit=-1)
  court_dbs, court_cursor = model.Court.get_dbs(limit=-1)
  form.court_key.choices = [(c.key.urlsafe(), c.name) for c in court_dbs]
  form.player1_key.choices = [(c.key.urlsafe(), c.name) for c in user_dbs]
  form.player2_key.choices = [(c.key.urlsafe(), c.name) for c in user_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.court_key.data = match_db.court_key.urlsafe() if match_db.court_key else None

  if form.validate_on_submit():
    form.court_key.data = ndb.Key(urlsafe=form.court_key.data) if form.court_key.data else None
    form.player1_key.data = ndb.Key(urlsafe=form.player1_key.data) if form.player1_key.data else None
    form.player2_key.data = ndb.Key(urlsafe=form.player2_key.data) if form.player2_key.data else None
    form.populate_obj(match_db)
    match_db.put()
    return flask.redirect(flask.url_for('match_view', match_id=match_db.key.id()))

  return flask.render_template(
    'match/match_update.html',
    title=match_db.surface if match_id else 'New Match',
    html_class='match-update',
    form=form,
    match_db=match_db,
  )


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

  return flask.render_template(
    'match/match_view.html',
    html_class='match-view',
    title=match_db.surface,
    match_db=match_db,
    api_url=flask.url_for('api.match', match_key=match_db.key.urlsafe() if match_db.key else ''),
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
  return flask.render_template(
    'match/admin_match_list.html',
    html_class='admin-match-list',
    title='Match List',
    match_dbs=match_dbs,
    next_url=util.generate_next_url(match_cursor),
    api_url=flask.url_for('api.admin.match.list'),
  )


###############################################################################
# Admin Update
###############################################################################

class MatchUpdateAdminForm(MatchUpdateForm):
  pass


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
  court_dbs, court_cursor = model.Court.get_dbs(limit=-1)
  form.court_key.choices = [(c.key.urlsafe(), c.name) for c in court_dbs]
  form.player1_key.choices = [(c.key.urlsafe(), c.name) for c in user_dbs]
  form.player2_key.choices = [(c.key.urlsafe(), c.name) for c in user_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.court_key.data = match_db.court_key.urlsafe() if match_db.court_key else None
    form.player1_key.data = match_db.player1_key.urlsafe() if match_db.player1_key else None
    form.player2_key.data = match_db.player2_key.urlsafe() if match_db.player2_key else None

  if form.validate_on_submit():
    form.court_key.data = ndb.Key(urlsafe=form.court_key.data) if form.court_key.data else None
    form.player1_key.data = ndb.Key(urlsafe=form.player1_key.data) if form.player1_key.data else None
    form.player2_key.data = ndb.Key(urlsafe=form.player2_key.data) if form.player2_key.data else None
    form.populate_obj(match_db)
    match_db.put()
    return flask.redirect(flask.url_for('admin_match_list', order='-modified'))

  return flask.render_template(
    'match/admin_match_update.html',
    title=match_db.surface,
    html_class='admin-match-update',
    form=form,
    match_db=match_db,
    back_url_for='admin_match_list',
    api_url=flask.url_for('api.admin.match', match_key=match_db.key.urlsafe() if match_db.key else ''),
  )


###############################################################################
# Admin Delete
###############################################################################
@app.route('/admin/match/<int:match_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_match_delete(match_id):
  match_db = model.Match.get_by_id(match_id)
  match_db.key.delete()
  flask.flash('Match deleted.', category='success')
  return flask.redirect(flask.url_for('admin_match_list'))
