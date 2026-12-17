# coding: utf-8

import copy

from google.appengine.ext import ndb
import flask
import flask_login
import flask_wtf
import wtforms

import auth
import cache
import config
import h2h_stats
import model
import task
import util

from main import app


def h2h_record(player1_db, player2_db):
  """Matches between two players (newest first) and the sets each one won."""
  match_qry = model.Match.query(
    ndb.OR(
      ndb.AND(model.Match.player1_key == player1_db.key, model.Match.player2_key == player2_db.key),
      ndb.AND(model.Match.player1_key == player2_db.key, model.Match.player2_key == player1_db.key),
    ),
  )
  match_dbs = match_qry.order(-model.Match.date).fetch()
  player1_wins = 0
  player2_wins = 0
  for match_db in match_dbs:
    if match_db.player1_key == player1_db.key:
      player1_wins += match_db.player1_sets
      player2_wins += match_db.player2_sets
    else:
      player1_wins += match_db.player2_sets
      player2_wins += match_db.player1_sets
  return match_dbs, player1_wins, player2_wins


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

  match_dbs, player1_wins, player2_wins = h2h_record(player1_db, player2_db)

  rows = []
  for match_db in sorted(match_dbs, key=lambda m: (m.date, m.created)):
    if match_db.player1_key == player1_db.key:
      rows.append((match_db.date, match_db.player1_sets, match_db.player2_sets,
                   match_db.elo1, match_db.elo2, match_db.elo1_diff, match_db.surface))
    else:
      rows.append((match_db.date, match_db.player2_sets, match_db.player1_sets,
                   match_db.elo2, match_db.elo1, match_db.elo2_diff, match_db.surface))
  stats = h2h_stats.h2h_stats(rows)

  player2_probability = util.elo_probability(player1_db.elo, player2_db.elo) * 100

  player1_elo_wins, _ = util.elo_diff(player1_db.elo, player2_db.elo, 1)
  _, player2_elo_wins = util.elo_diff(player1_db.elo, player2_db.elo, 0)

  return flask.render_template(
    'h2h/h2h.html',
    title='%s vs %s' % (player1_db.nickname, player2_db.nickname),
    html_class='h2h',
    description=u'%s εναντίον %s: %d-%d σετ σε %s.' % (
      player1_db.name, player2_db.name, player1_wins, player2_wins,
      u'1 αγώνα' if len(match_dbs) == 1 else u'%d αγώνες' % len(match_dbs)),
    og_image=flask.url_for('og_h2h', username1=username1, username2=username2, v=len(match_dbs)),
    player1_db=player1_db,
    player2_db=player2_db,
    never_met=(player1_wins + player2_wins == 0),
    match_dbs=match_dbs,
    stats=stats,
    cmp=lambda a, b: 1 if a > b else (2 if b > a else 0),
    player1_wins=player1_wins,
    player2_wins=player2_wins,
    player2_probability=player2_probability,
    player1_probability=(100 - player2_probability),
    player1_elo_wins=player1_elo_wins,
    player2_elo_wins=player2_elo_wins,
    elo_diff=player2_db.elo - player1_db.elo,
  )
