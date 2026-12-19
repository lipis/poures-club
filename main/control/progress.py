# coding: utf-8
"""Elo history for the homepage and the weekly email. /progress/ is gone."""

import flask

import match_cache

from main import app


def elo_history():
  """End-of-day Elo of every player on every day they played, from the
  ratings stored on the matches (the same numbers the match list shows)."""
  return match_cache.cached('elo_history', _elo_history)


def _elo_history():
  days = {}
  for match_db in match_cache.matches():
    day = days.setdefault(match_db.date, {})
    for key, elo, diff in (
        (match_db.player1_key, match_db.elo1, match_db.elo1_diff),
        (match_db.player2_key, match_db.elo2, match_db.elo2_diff)):
      start, total = day.get(key, (elo, 0.0))
      day[key] = (start, total + (diff or 0))

  history = {}
  for day in sorted(days):
    for key, (start, total) in days[day].items():
      history.setdefault(key, []).append((day.isoformat(), round(start + total, 1)))
  return history


@app.route('/progress/')
def progress():
  # The page is gone; old links and app shortcuts land on the ranking.
  return flask.redirect(flask.url_for('welcome'), 301)
