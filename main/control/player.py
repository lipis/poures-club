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
@auth.login_required
def player_profile(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)

  winner_dbs, winner_cursor = model.Match.get_dbs(
    player1_key=user_db.key,
    limit=-1,
  )
  loser_dbs, loser_cursor = model.Match.get_dbs(
    player2_key=user_db.key,
    limit=-1,
  )

  return flask.render_template(
    'player/player.html',
    title=user_db.name,
    html_class='player-view',
    user_db=user_db,
    winner_dbs=winner_dbs,
    loser_dbs=loser_dbs,
  )
