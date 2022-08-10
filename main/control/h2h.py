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
@app.route('/<username1>/<username2>/')
def h2h(username1, username2):
  player1_db = model.User.get_by('username', username1)
  if not player1_db or player1_db.elo == 0:
    flask.abort(404)
  player2_db = model.User.get_by('username', username2)
  if not player2_db or player2_db.elo == 0:
    flask.abort(404)

  match_qry = model.Match.query(
    ndb.OR(
      ndb.AND(model.Match.player1_key == player1_db.key, model.Match.player2_key == player2_db.key),
      ndb.AND(model.Match.player1_key == player2_db.key, model.Match.player2_key == player1_db.key),
    ),
  )
  match_qry = match_qry.order(-model.Match.date)
  match_dbs = match_qry.fetch()

  player1_wins = 0
  player2_wins = 0

  for match_db in match_dbs:
    if match_db.player1_key == player1_db.key:
      player1_wins += match_db.player1_sets
      player2_wins += match_db.player2_sets
    else:
      player1_wins += match_db.player2_sets
      player2_wins += match_db.player1_sets

  player2_probability = util.elo_probability(player1_db.elo, player2_db.elo) * 100

  player1_elo_wins, _ = util.elo_diff(player1_db.elo, player2_db.elo, 1)
  _, player2_elo_wins = util.elo_diff(player1_db.elo, player2_db.elo, 0)

  return flask.render_template(
    'h2h/h2h.html',
    title='%s vs %s' % (player1_db.nickname, player2_db.nickname),
    html_class='h2h',
    player1_db=player1_db,
    player2_db=player2_db,
    never_met=(player1_wins + player2_wins == 0),
    match_dbs=match_dbs,
    player1_wins=player1_wins,
    player2_wins=player2_wins,
    player2_probability=player2_probability,
    player1_probability=(100 - player2_probability),
    player1_elo_wins=player1_elo_wins,
    player2_elo_wins=player2_elo_wins,
    elo_diff=player2_db.elo - player1_db.elo,
  )
