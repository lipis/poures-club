# coding: utf-8

from google.appengine.ext import ndb
from datetime import datetime
from datetime import date
import flask
import flask_wtf
import wtforms

import auth
import model
import task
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
    choices=[(c, c.title()) for c in model.Match.surface._choices],
  )
  player1_sets = wtforms.IntegerField(
    model.Match.player1_sets._verbose_name,
    [wtforms.validators.optional()],
  )
  player2_sets = wtforms.IntegerField(
    model.Match.player2_sets._verbose_name,
    [wtforms.validators.optional()],
  )
  comments = wtforms.TextAreaField(
    model.Match.comments._verbose_name,
    [wtforms.validators.optional(), wtforms.validators.length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/submit/', methods=['GET', 'POST'])
@app.route('/<int:match_id>/update/', methods=['GET', 'POST'])
@auth.permission_required('player')
def match_submit(match_id=0):
  old_date = None
  if match_id:
    match_db = model.Match.get_by_id(match_id)
    if not match_db:
      return flask.abort(404)
    old_date = match_db.date
    if not auth.current_user_db().admin and match_db.date < date.today():
      flask.flash('This game seems old. Talk to an admin if you need to update it.')
      return flask.redirect(flask.url_for('welcome'))
  else:
    match_db = model.Match(
      user_key=auth.current_user_key(),
      date=datetime.today(),
      player1_key=auth.current_user_key(),
    )

  form = MatchUpdateForm(obj=match_db)

  user_dbs, user_cursor = model.User.get_dbs(limit=-1, permissions='player')
  court_dbs, court_cursor = model.Court.get_dbs(limit=-1)
  form.court_key.choices = [(c.key.urlsafe(), c.name) for c in court_dbs]
  form.player1_key.choices = [(c.key.urlsafe(), c.name) for c in user_dbs]
  form.player2_key.choices = [(c.key.urlsafe(), c.name) for c in user_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.court_key.data = match_db.court_key.urlsafe() if match_db.court_key else None
    form.player1_key.data = match_db.player1_key.urlsafe() if match_db.player1_key else None
    form.player2_key.data = match_db.player2_key.urlsafe() if match_db.player2_key else None

  if form.validate_on_submit():
    if form.date.data > date.today():
      form.date.errors.append("Can't add future dates")
    if form.player1_key.data == form.player2_key.data:
      form.player2_key.errors.append('Choose a different player')
    if form.player1_sets.data == form.player2_sets.data == 0:
      form.player2_sets.errors.append("Can't be 0 - 0")
    if not form.errors:
      form.court_key.data = ndb.Key(urlsafe=form.court_key.data) if form.court_key.data else None
      form.player1_key.data = ndb.Key(urlsafe=form.player1_key.data) if form.player1_key.data else None
      form.player2_key.data = ndb.Key(urlsafe=form.player2_key.data) if form.player2_key.data else None
      form.populate_obj(match_db)
      match_db.put()
      task.task_calculate_day(match_db.date, old_date)
      return flask.redirect(flask.url_for('welcome', match_id=match_db.key.id()))

  title = 'Register match'
  if match_id:
    title = '%s vs %s' % (match_db.player1_key.get().nickname, match_db.player2_key.get().nickname,)
  return flask.render_template(
    'match/match_submit.html',
    title=title,
    html_class='match-register',
    form=form,
    match_db=match_db,
  )


###############################################################################
# Delete
###############################################################################
@app.route('/<int:match_id>/delete/', methods=['POST'])
@auth.permission_required('player')
def match_delete(match_id):
  match_db = model.Match.get_by_id(match_id)
  match_db.key.delete()
  task.task_calculate_day(match_db.date, match_db.date)
  flask.flash('Match deleted.', category='success')
  return flask.redirect(flask.url_for('welcome'))
