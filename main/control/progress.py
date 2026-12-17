# coding: utf-8

from datetime import date
from datetime import timedelta

import flask

import config
import model

from main import app


def elo_history():
  """End-of-day Elo of every player on every day they played, from the
  ratings stored on the matches (the same numbers the match list shows)."""
  days = {}
  for match_db in model.Match.query():
    day = days.setdefault(match_db.date, {})
    for key, elo, diff in (
        (match_db.player1_key, match_db.elo1, match_db.elo1_diff),
        (match_db.player2_key, match_db.elo2, match_db.elo2_diff)):
      start, total = day.get(key, (elo, 0.0))
      day[key] = (start, total + diff)

  history = {}
  for day in sorted(days):
    for key, (start, total) in days[day].items():
      history.setdefault(key, []).append((day.isoformat(), round(start + total, 1)))
  return history


@app.route('/progress/')
def progress():
  history = elo_history()
  player_dbs = model.User.query(model.User.permissions == 'player').fetch()
  # Colours follow the player, not the rank: active players get the palette
  # slots in the order they joined the club.
  player_dbs.sort(key=lambda player_db: player_db.created)
  active_day = date.today() - timedelta(config.CONFIG_DB.days)
  players = []
  slot = 0
  for player_db in player_dbs:
    points = history.get(player_db.key)
    if not points:
      continue
    active = bool(player_db.seen and player_db.seen >= active_day)
    players.append({
      'name': player_db.nickname or player_db.name,
      'full_name': player_db.name,
      'username': player_db.username,
      'url': flask.url_for('player_profile', username=player_db.username),
      'active': active,
      'slot': slot + 1 if active and slot < 8 else 0,
      'elo': round(player_db.elo, 1),
      'points': points,
    })
    if active:
      slot += 1

  return flask.render_template(
    'progress.html',
    html_class='progress-page',
    title=u'Εξέλιξη',
    players=players,
    today=date.today().isoformat(),
  )
