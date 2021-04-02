# coding: utf-8

import flask

import config
import model

from main import app


###############################################################################
# Welcome
###############################################################################
@app.route('/')
def welcome():
  match_dbs, match_cursor = model.Match.get_dbs(limit=-1)
  player_dbs, player_cursor = model.User.get_dbs(permissions='player', limit=-1)

  return flask.render_template(
    'welcome.html',
    html_class='welcome',
    match_dbs=match_dbs,
    player_dbs=player_dbs,
  )


###############################################################################
# Rules
###############################################################################
@app.route('/rules/')
def rules():
  return flask.render_template(
    'rules.html',
    html_class='rules',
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
