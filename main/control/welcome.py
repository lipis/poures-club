# coding: utf-8

import flask
from google.appengine.ext import ndb

import config
import model
import rating

from main import app


###############################################################################
# Welcome
###############################################################################
@app.route('/')
def welcome():
  match_dbs, match_cursor = model.Match.get_dbs(limit=-1)
  player_dbs = model.User.query(model.User.permissions == 'player').order(model.User.rank).fetch()
  ranked_player_dbs = []
  for player_db in player_dbs:
    if player_db.elo > 0:
      ranked_player_dbs.append(player_db)

  return flask.render_template(
    'welcome.html',
    title="Tennis",
    html_class='welcome',
    match_dbs=match_dbs,
    player_dbs=player_dbs,
    ranked_player_dbs=ranked_player_dbs,
  )


###############################################################################
# Rules
###############################################################################
@app.route('/rules/')
def rules():
  player_dbs = model.User.query(ndb.AND(model.User.permissions == 'player', model.User.rank < config.MAX_PLAYERS)).order(model.User.rank).fetch()
  player_dbs = None if len(player_dbs) < 3 else player_dbs
  k = config.CONFIG_DB.k
  # Points per set for the favourite (higher Elo) at a few rating gaps.
  elo_examples = []
  for gap in (0, 100, 200, 300, 400):
    win, _ = rating.set_diff(1500 + gap, 1500, 1, k)
    loss, _ = rating.set_diff(1500 + gap, 1500, 0, k)
    elo_examples.append({'gap': gap, 'win': win, 'loss': loss})
  return flask.render_template(
    'rules.html',
    title=u'Κανόνες',
    html_class='rules',
    player_dbs=player_dbs,
    elo_examples=elo_examples,
  )


###############################################################################
# Sitemap stuff
###############################################################################
@app.route('/sitemap.xml')
def sitemap():
  response = flask.make_response(flask.render_template(
    'sitemap.xml',
    lastmod=config.CURRENT_VERSION_DATE.strftime('%Y-%m-%d'),
  ))
  response.headers['Content-Type'] = 'application/xml'
  return response


###############################################################################
# Warmup request
###############################################################################
@app.route('/_ah/warmup')
def warmup():
  # TODO: put your warmup code here
  return 'success'
