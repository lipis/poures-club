# coding: utf-8

import copy
from datetime import date

from google.appengine.ext import ndb
from webargs import fields as wf
from webargs.flaskparser import parser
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
  sets_won = 0
  sets_lost = 0

  for match_db in match_dbs:
    if user_db.key == match_db.player1_key:
      sets_won += match_db.player1_sets
      sets_lost += match_db.player2_sets
    else:
      sets_won += match_db.player2_sets
      sets_lost += match_db.player1_sets

  days_seen = 0
  if user_db.seen:
    days_seen = (date.today() - user_db.seen).days

  return flask.render_template(
    'player/player.html',
    title=user_db.name,
    html_class='player-view',
    user_db=user_db,
    match_dbs=match_dbs,
    sets_won=sets_won,
    sets_lost=sets_lost,
    days_seen=days_seen,
  )
