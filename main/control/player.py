# coding: utf-8

import copy
from datetime import date
import importlib

from google.appengine.ext import ndb
import flask
import flask_login
import flask_wtf
import wtforms

import auth
import cache
import config
import model
import task
import util

from main import app


def player_description(user_db):
  brand = config.CONFIG_DB.brand_name
  if user_db.elo <= 0:
    return u'%s στο %s.' % (user_db.name, brand)
  return u'%s στο %s: θέση #%d, Elo %d, σετ %d-%d.' % (
    user_db.name, brand, user_db.rank, round(user_db.elo), user_db.sets_won, user_db.sets_lost)


###############################################################################
# Profile View
###############################################################################
@app.route('/<username>/')
def player_profile(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)

  match_qry = model.Match.query(ndb.OR(model.Match.player1_key == user_db.key, model.Match.player2_key == user_db.key))
  match_qry = match_qry.order(-model.Match.date)

  match_dbs = match_qry.fetch()

  if user_db.sets_won + user_db.sets_lost == 0:
    task.calculate_sets(user_db)

  days_seen = 0
  if user_db.seen:
    days_seen = (date.today() - user_db.seen).days

  # Recent Elo of this player next to the players ranked closest to them.
  # (control.progress is shadowed by its view function in the package.)
  progress_module = importlib.import_module('control.progress')
  recent_players = progress_module.nearest_players(
    progress_module.chart_players(), user_db)

  return flask.render_template(
    'player/player.html',
    title=user_db.name,
    html_class='player-view',
    description=player_description(user_db),
    og_image=flask.url_for('og_player', username=username, v=int(user_db.elo) + user_db.sets_won + user_db.sets_lost),
    user_db=user_db,
    match_dbs=match_dbs,
    days_seen=days_seen,
    recent_players=recent_players,
    today=date.today().isoformat(),
  )
