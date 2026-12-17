# coding: utf-8

import copy
from datetime import date
from datetime import datetime
import importlib

from google.appengine.ext import ndb
import flask
import flask_login
import flask_wtf
import wtforms

import achievements
import auth
import cache
import config
import i18n
import model
import task
import util
from i18n import gettext as _

from main import app


def player_description(user_db):
  brand = config.CONFIG_DB.brand_name
  if user_db.elo <= 0:
    return u'%s στο %s.' % (user_db.name, brand)
  return u'%s στο %s: θέση #%d, Elo %d, σετ %d-%d.' % (
    user_db.name, brand, user_db.rank, round(user_db.elo), user_db.sets_won, user_db.sets_lost)


###############################################################################
# Achievements
###############################################################################
ACHIEVEMENT_TEXT = {
  # kind: (title, detail); {n} is the value, {year}/{place} for year ends.
  'year': (u'No. {place} του {year}', u'Τέλος χρονιάς'),
  'no1_now': (u'No. 1 τώρα', u'{n} μέρες στην κορυφή'),
  'former_no1': (u'Πρώην No. 1', u'{n} μέρες στην κορυφή'),
  'win_streak': (u'Ρεκόρ σερί νικών', u'{n} νίκες στη σειρά'),
  'peak_elo': (u'Ψηλότερο Elo όλων', u'{n} Elo'),
  'most_wins': (u'Οι περισσότερες νίκες', u'{n} νίκες'),
  'most_matches': (u'Οι περισσότεροι αγώνες', u'{n} αγώνες'),
  'best_day': (u'Η καλύτερη μέρα', u'+{n} Elo σε μία μέρα'),
  'upset': (u'Η μεγαλύτερη έκπληξη', u'Νίκη απέναντι σε {n} Elo πάνω'),
  'most_losses': (u'Οι περισσότερες ήττες', u'{n} ήττες'),
  'loss_streak': (u'Το μεγαλύτερο σερί ηττών', u'{n} ήττες στη σειρά'),
  'matches': (u'{n}+ αγώνες', u'Ορόσημο'),
  'wins': (u'{n}+ νίκες', u'Ορόσημο'),
}
KIND_ORDER = {'no1_now': 0, 'former_no1': 1}
TIER_ORDER = {'gold': 0, 'silver': 1, 'bronze': 2, 'record': 3, 'milestone': 4, 'fun': 5}


def player_achievements(user_db):
  rows = [
    (m.date, m.player1_key, m.player2_key, m.player1_sets, m.player2_sets,
     m.elo1, m.elo2, m.elo1_diff, m.elo2_diff)
    for m in sorted(model.Match.query(), key=match_order)]
  no1 = model.User.query(model.User.rank == 1).get()
  all_badges, all_stats = achievements.achievements(
    rows, date.today().year, today=date.today(),
    active_days=config.CONFIG_DB.days, current_no1=no1.key if no1 else None)
  badges = []
  for badge in all_badges.get(user_db.key, []):
    title, detail = ACHIEVEMENT_TEXT[badge['kind']]
    value = badge.get('value')
    n = i18n.format_number(value) if isinstance(value, (int, float)) else value
    badges.append(dict(
      badge,
      title=_(title, n=n, place=badge.get('place'), year=badge.get('year')),
      detail=_(detail, n=n),
    ))
  badges.sort(key=lambda b: (KIND_ORDER.get(b['kind'], 2), TIER_ORDER[b['tier']], -(b.get('year') or 0)))

  stats = all_stats.get(user_db.key)
  if stats and stats['opponents']:
    rival_key = max(stats['opponents'], key=stats['opponents'].get)
    rival_db = rival_key.get()
    stats = dict(stats, rival=rival_db, rival_matches=stats['opponents'][rival_key])
  return badges, stats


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

  # Newest first; matches of the same day in the order they were logged, the
  # same order the achievements use, so streak headers and badges agree.
  match_dbs = sorted(match_qry.fetch(), key=match_order, reverse=True)

  if user_db.sets_won + user_db.sets_lost == 0:
    task.calculate_sets(user_db)

  days_seen = 0
  if user_db.seen:
    days_seen = (date.today() - user_db.seen).days

  # Recent Elo of this player next to the players ranked closest to them.
  # (control.progress is shadowed by its view function in the package.)
  progress_module = importlib.import_module('control.progress')
  recent_players = progress_module.nearest_players(
    progress_module.chart_players(), user_db)

  badges, my_stats = player_achievements(user_db)
  ranked_count = model.User.query(ndb.AND(
    model.User.permissions == 'player',
    model.User.rank < config.MAX_PLAYERS,
    model.User.rank > 0,
  )).count()
  streaks = streak_headers(user_db, match_dbs)

  return flask.render_template(
    'player/player.html',
    title=user_db.name,
    html_class='player-view',
    description=player_description(user_db),
    og_image=flask.url_for('og_player', username=username, v=int(user_db.elo) + user_db.sets_won + user_db.sets_lost),
    user_db=user_db,
    match_dbs=match_dbs,
    days_seen=days_seen,
    ranked_count=ranked_count,
    recent_players=recent_players,
    badges=badges,
    my_stats=my_stats,
    streaks=streaks,
    today=date.today().isoformat(),
  )


def match_order(match_db):
  return (match_db.date, match_db.created or datetime.min)


STREAK_HEADER_MIN = 7  # "more than 6" wins or losses in a row get a header


def streak_headers(user_db, match_dbs):
  """{index of the first (latest) match of a run: run} for every run of
  STREAK_HEADER_MIN or more wins or losses in a row. match_dbs is newest first."""
  runs = {}
  start = 0
  while start < len(match_dbs):
    result = player_result(user_db, match_dbs[start])
    end = start
    while end + 1 < len(match_dbs) and player_result(user_db, match_dbs[end + 1]) == result:
      end += 1
    count = end - start + 1
    if result in ('win', 'loss') and count >= STREAK_HEADER_MIN:
      runs[start] = dict(
        result=result,
        count=count,
        elo=sum(player_elo_diff(user_db, m) for m in match_dbs[start:end + 1]),
        first=match_dbs[end].date,
        last=match_dbs[start].date,
      )
    start = end + 1
  return runs


def player_result(user_db, match_db):
  if user_db.key == match_db.player2_key:
    return match_db.player2_result
  return match_db.player1_result


def player_elo_diff(user_db, match_db):
  if user_db.key == match_db.player2_key:
    return match_db.elo2_diff or 0
  return match_db.elo1_diff or 0
