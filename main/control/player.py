# coding: utf-8

import copy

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

  matches_won = 0
  matches_lost = 0

  sets_won = 0
  sets_lost = 0

  for match_db in match_dbs:
    if match_db.player1_key == user_db.key:
      matches_won += 1
      sets_won += match_db.player1_sets
    else:
      matches_lost += 1
      sets_lost += match_db.player1_sets


  return flask.render_template(
    'player/player.html',
    title=user_db.name,
    html_class='player-view',
    user_db=user_db,
    sets_won=sets_won,
    sets_lost=sets_lost,
    matches_won=matches_won,
    matches_lost=matches_lost,
    match_dbs=match_dbs,
  )
