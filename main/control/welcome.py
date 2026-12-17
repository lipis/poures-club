# coding: utf-8

from datetime import date

import flask
from google.appengine.ext import ndb

import auth
import config
import model
import rating

from main import app

RECENT_MATCHES = 30


###############################################################################
# Welcome
###############################################################################
@app.route('/')
def welcome():
  show_all = bool(flask.request.args.get('all'))
  match_qry = model.Match.query().order(-model.Match.date, -model.Match.created)
  match_dbs = match_qry.fetch(None if show_all else RECENT_MATCHES + 1)
  has_more = not show_all and len(match_dbs) > RECENT_MATCHES
  match_dbs = match_dbs[:RECENT_MATCHES] if has_more else match_dbs
  # Warm the context cache so the template's key.get() calls are cheap.
  ndb.get_multi({k for m in match_dbs for k in (m.player1_key, m.player2_key) if k})

  player_dbs = model.User.query(model.User.permissions == 'player').order(model.User.rank).fetch()
  ranked_player_dbs = []
  for player_db in player_dbs:
    if player_db.elo > 0:
      ranked_player_dbs.append(player_db)

  me_db = None
  user_db = auth.current_user_db()
  if user_db and user_db.has_permission('player'):
    me_db = user_db
  days_seen = (date.today() - me_db.seen).days if me_db and me_db.seen else None

  return flask.render_template(
    'welcome.html',
    title="Tennis",
    html_class='welcome',
    match_dbs=match_dbs,
    has_more=has_more,
    player_dbs=player_dbs,
    ranked_player_dbs=ranked_player_dbs,
    me_db=me_db,
    days_seen=days_seen,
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
