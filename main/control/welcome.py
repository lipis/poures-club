# coding: utf-8

from collections import defaultdict
from datetime import date
from datetime import timedelta
import importlib

import flask
from google.appengine.ext import ndb

import auth
import config
import model
import rating

from main import app

RECENT_MATCHES = 30


MOVES_DAYS = 30


def career_highs(history, active_days):
  """Best ranking position each player ever had, like the live tennis
  rankings' "CH": after every match day, rank the players who played in the
  last active_days days by Elo. {player_key: (best_rank, first_date)}"""
  days = defaultdict(dict)
  for key, points in history.items():
    for day, elo in points:
      days[day][key] = elo
  last_elo, last_played, best = {}, {}, {}
  for day in sorted(days):
    for key, elo in days[day].items():
      last_elo[key] = elo
      last_played[key] = day
    today = date.fromisoformat(day)
    active = [
      k for k in last_elo
      if (today - date.fromisoformat(last_played[k])).days < active_days]
    for rank, key in enumerate(sorted(active, key=lambda k: -last_elo[k]), 1):
      if key not in best or rank < best[key][0]:
        best[key] = (rank, day)
  return best


def rank_moves(player_dbs, history):
  """How many places each active player moved in the last MOVES_DAYS days:
  {username: +2 (up) / -1 (down) / 0}, or 'new' if they had no rating then.
  Old ranks are among the same active players, so the numbers only show
  what the recent matches changed."""
  active = [p for p in player_dbs if p.rank and p.rank < config.MAX_PLAYERS]
  last_day = (date.today() - timedelta(MOVES_DAYS - 1)).isoformat()
  before = {}
  for player_db in active:
    elos = [elo for day, elo in history.get(player_db.key, []) if day < last_day]
    if elos:
      before[player_db.key] = elos[-1]
  old_rank = {
    key: i + 1 for i, key in enumerate(sorted(before, key=lambda k: -before[k]))}
  return {
    p.username: (old_rank[p.key] - p.rank if p.key in old_rank else 'new')
    for p in active}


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

  # control.progress is shadowed by its view function in the package.
  history = importlib.import_module('control.progress').elo_history()
  moves = rank_moves(ranked_player_dbs, history)
  # Career high ranking (CH), keyed by username; today's rank counts too.
  highs = career_highs(history, config.CONFIG_DB.days)
  career_high = {}
  for p in ranked_player_dbs:
    best = highs.get(p.key)
    current = p.rank if p.rank and p.rank < config.MAX_PLAYERS else None
    if current and (not best or current <= best[0]):
      career_high[p.username] = {'rank': current, 'now': True, 'new': not best or current < best[0]}
    elif best:
      career_high[p.username] = {'rank': best[0], 'now': False, 'new': False, 'date': best[1]}

  me_db = None
  user_db = auth.current_user_db()
  if user_db and user_db.has_permission('player'):
    me_db = user_db
  days_seen = (date.today() - me_db.seen).days if me_db and me_db.seen else None
  my_recent_dbs = importlib.import_module('control.match_my').my_recent_matches(me_db) if me_db else []
  ndb.get_multi({k for m in my_recent_dbs for k in (m.player1_key, m.player2_key) if k})

  return flask.render_template(
    'welcome.html',
    title=u'Τένις',
    html_class='welcome',
    match_dbs=match_dbs,
    has_more=has_more,
    player_dbs=player_dbs,
    ranked_player_dbs=ranked_player_dbs,
    me_db=me_db,
    moves=moves,
    career_high=career_high,
    days_seen=days_seen,
    my_recent_dbs=my_recent_dbs,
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
