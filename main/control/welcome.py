# coding: utf-8

import flask
from google.appengine.ext import ndb

import config
import model

from main import app


###############################################################################
# Welcome
###############################################################################
@app.route('/')
def welcome():
  match_dbs, match_cursor = model.Match.get_dbs(limit=-1)
  court_dbs, court_cursor = model.Court.get_dbs(limit=-1)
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
    court_dbs=court_dbs,
  )


###############################################################################
# Rules
###############################################################################
@app.route('/rules/')
def rules():
  player_dbs = model.User.query(ndb.AND(model.User.permissions == 'player', model.User.rank < config.CONFIG_DB.max_players)).order(model.User.rank).fetch()
  player_dbs = None if len(player_dbs) < 3 else player_dbs
  return flask.render_template(
    'rules.html',
    title='Rules',
    html_class='rules',
    player_dbs=player_dbs,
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
