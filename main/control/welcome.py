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
    description=u'Η βαθμολογία Elo και οι τελευταίοι αγώνες του %s.' % config.CONFIG_DB.brand_name,
    og_image=flask.url_for('og_home', v=len(match_dbs)),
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
    description=u'Πώς παίζεται το %s: αγώνες, σετ, Elo και κατάταξη.' % config.CONFIG_DB.brand_name,
    player_dbs=player_dbs,
    elo_examples=elo_examples,
  )


###############################################################################
# Robots and sitemap
###############################################################################
def site_root():
  if config.PRODUCTION:
    return config.CANONICAL_ROOT
  return flask.request.url_root.rstrip('/')


@app.route('/robots.txt')
def robots():
  response = flask.make_response(flask.render_template('robots.txt', root=site_root()))
  response.headers['Content-Type'] = 'text/plain; charset=utf-8'
  return response


###############################################################################
# Sitemap stuff
###############################################################################
@app.route('/sitemap.xml')
def sitemap():
  player_dbs = model.User.query(model.User.permissions == 'player').order(model.User.rank).fetch()
  response = flask.make_response(flask.render_template(
    'sitemap.xml',
    root=site_root(),
    lastmod=config.CURRENT_VERSION_DATE.strftime('%Y-%m-%d'),
    player_dbs=[p for p in player_dbs if p.elo > 0 and p.active],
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
