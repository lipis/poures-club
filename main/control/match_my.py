# coding: utf-8

from google.appengine.ext import ndb
from datetime import datetime
from datetime import date
from datetime import timedelta
import flask
import flask_wtf
import wtforms

import auth
import config
from i18n import gettext as _
import model
import task
import util

from main import app


###############################################################################
# Helpers
###############################################################################
def edit_since():
  """First day players can still fix their own matches: the last
  CONFIG_DB.edit_days days, today included (1 = same day only)."""
  return date.today() - timedelta(max(config.CONFIG_DB.edit_days or 0, 0) - 1)


def is_recent(match_db, since=None):
  """Played or logged within the edit window."""
  since = since or edit_since()
  if match_db.date and match_db.date >= since:
    return True
  return bool(match_db.created and match_db.created.date() >= since)


def is_mine(match_db, user_key):
  return user_key in (match_db.player1_key, match_db.player2_key, match_db.user_key)


def can_change_match(match_db, user_db=None):
  """Admins can change any match. Players can change a match they played in
  or logged, if it was played or logged in the last CONFIG_DB.edit_days days."""
  user_db = user_db or auth.current_user_db()
  if not user_db or not user_db.key:
    return False, _(u'Μόνο οι παίχτες του αγώνα μπορούν να τον αλλάξουν.')
  if user_db.admin:
    return True, None
  if not user_db.has_permission('player') or not is_mine(match_db, user_db.key):
    return False, _(u'Μόνο οι παίχτες του αγώνα μπορούν να τον αλλάξουν.')
  if config.CONFIG_DB.edit_days <= 0 or not is_recent(match_db):
    return False, _(u'Ο αγώνας είναι παλιός. Μίλα με κάποιον admin για να τον αλλάξεις.')
  return True, None


def can_edit_match(match_db):
  """For templates: show the edit button only where it will work."""
  return can_change_match(match_db)[0]


def my_recent_matches(user_db):
  """Matches the player can still fix: played in or logged by them, and
  played or logged in the edit window. Newest first."""
  if not user_db or not user_db.key or config.CONFIG_DB.edit_days <= 0:
    return []
  since = edit_since()
  me = user_db.key
  by_date = model.Match.query(model.Match.date >= since).fetch()
  by_created = model.Match.query(
    model.Match.created >= datetime.combine(since, datetime.min.time())).fetch()
  seen, match_dbs = set(), []
  for match_db in by_date + by_created:
    if match_db.key in seen or not is_mine(match_db, me):
      continue
    seen.add(match_db.key)
    match_dbs.append(match_db)
  match_dbs.sort(key=lambda m: (m.date, m.created or datetime.min), reverse=True)
  return match_dbs


app.jinja_env.globals.update(can_edit_match=can_edit_match)


###############################################################################
# Update
###############################################################################
class MatchUpdateForm(flask_wtf.FlaskForm):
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
  court_key = wtforms.SelectField(
    model.Match.court_key._verbose_name,
    [wtforms.validators.Optional()],
    choices=[],
  )
  player1_sets = wtforms.IntegerField(
    model.Match.player1_sets._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.NumberRange(min=0, max=9)],
  )
  player2_sets = wtforms.IntegerField(
    model.Match.player2_sets._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.NumberRange(min=0, max=9)],
  )
  comments = wtforms.TextAreaField(
    model.Match.comments._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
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
    allowed, message = can_change_match(match_db)
    if not allowed:
      flask.flash(message, category='danger')
      return flask.redirect(flask.url_for('welcome'))
  else:
    match_db = model.Match(
      user_key=auth.current_user_key(),
      date=datetime.today(),
      player1_key=auth.current_user_key(),
      player1_sets=0,
      player2_sets=0,
    )
    # Start from the last match the current player logged or played: same
    # opponent and same surface is the usual case.
    me = auth.current_user_key()
    last_dbs = model.Match.query(
      ndb.OR(model.Match.player1_key == me, model.Match.player2_key == me),
    ).order(-model.Match.date).fetch(1)
    if last_dbs:
      last_db = last_dbs[0]
      match_db.surface = last_db.surface
      match_db.court_key = last_db.court_key
      match_db.player2_key = last_db.player2_key if last_db.player1_key == me else last_db.player1_key

  form = MatchUpdateForm(obj=match_db)

  user_dbs, user_cursor = model.User.get_dbs(limit=-1, permissions='player')
  # Active players by rank first, then everyone else by name.
  max_players = config.MAX_PLAYERS
  user_dbs = sorted(user_dbs, key=lambda u: (
    0 if u.rank and u.rank < max_players else 1,
    u.rank or max_players,
    (u.nickname or u.name or '').lower()))
  player_choices = [{
    'key': u.key.urlsafe().decode(),
    'nickname': u.nickname or u.name,
    'name': u.name,
    'avatar': u.avatar_url_size(96),
    'rank': u.rank if u.rank and u.rank < max_players else None,
    'active': bool(u.rank and u.rank < max_players),
  } for u in user_dbs]
  form.player1_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  form.player2_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  court_dbs, _cursor = model.Court.get_dbs(limit=-1, order='name')
  form.court_key.choices = [('', '')] + [(c.key.urlsafe().decode(), c.name) for c in court_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.player1_key.data = match_db.player1_key.urlsafe().decode() if match_db.player1_key else None
    form.player2_key.data = match_db.player2_key.urlsafe().decode() if match_db.player2_key else None
    form.court_key.data = match_db.court_key.urlsafe().decode() if match_db.court_key else ''

  if form.validate_on_submit():
    form.player1_sets.data = form.player1_sets.data or 0
    form.player2_sets.data = form.player2_sets.data or 0
    if form.date.data > date.today():
      form.date.errors.append(_('Δεν γίνεται μελλοντική ημερομηνία'))
    if form.player1_key.data == form.player2_key.data:
      form.player2_key.errors.append(_('Διάλεξε διαφορετικό παίχτη'))
    if form.player1_sets.data == form.player2_sets.data == 0:
      form.player2_sets.errors.append(_('Δεν γίνεται 0 - 0'))
    if not form.errors:
      form.player1_key.data = ndb.Key(urlsafe=form.player1_key.data) if form.player1_key.data else None
      form.player2_key.data = ndb.Key(urlsafe=form.player2_key.data) if form.player2_key.data else None
      form.court_key.data = ndb.Key(urlsafe=form.court_key.data) if form.court_key.data else None
      form.populate_obj(match_db)
      match_db.put()
      task.task_calculate_day(match_db.date, old_date)
      flask.flash(_(u'Ο αγώνας καταγράφηκε. Η βαθμολογία ενημερώνεται σε λίγα δευτερόλεπτα.'), category='success')
      return flask.redirect(flask.url_for('welcome', match_id=match_db.key.id()))

  title = u'Νέος αγώνας'
  if match_id:
    title = '%s vs %s' % (match_db.player1_key.get().nickname, match_db.player2_key.get().nickname,)
  return flask.render_template(
    'match/match_submit.html',
    title=title,
    html_class='match-register',
    form=form,
    match_db=match_db,
    player_choices=player_choices,
    court_dbs=court_dbs,
    today=date.today(),
  )


###############################################################################
# Delete
###############################################################################
@app.route('/<int:match_id>/delete/', methods=['POST'])
@auth.permission_required('player')
def match_delete(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    return flask.abort(404)
  allowed, message = can_change_match(match_db)
  if not allowed:
    flask.flash(message, category='danger')
    return flask.redirect(flask.url_for('welcome'))
  match_db.key.delete()
  task.task_calculate_day(match_db.date)
  flask.flash(_(u'Το ματς διαγράφτηκε.'), category='success')
  return flask.redirect(flask.url_for('welcome'))
