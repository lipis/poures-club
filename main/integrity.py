"""Elo integrity check for Admin > Check.

Replays every match with the same Elo rules (rating.replay) and compares the
result with what is stored: the Elo snapshot and diff on every match, the
Elo of every player and one Day per match date. Read-only: if something is
off, the Elo recalibration on the admin page rebuilds everything.
"""

from collections import Counter

from google.appengine.ext import ndb

import model
import rating

TOLERANCE = 0.01
MAX_ROWS = 25


def check():
  config_db = model.Config.get_master_db()
  match_dbs = model.Match.query().order(model.Match.date).fetch()
  day_dbs = model.Day.query().fetch()
  player_dbs = model.User.players()

  user_keys = set()
  for match_db in match_dbs:
    user_keys.update(
      k for k in (match_db.player1_key, match_db.player2_key, match_db.user_key) if k
    )
  users = dict((db.key, db) for db in ndb.get_multi(list(user_keys)) if db)
  users.update((db.key, db) for db in player_dbs)

  def name(key):
    user_db = users.get(key)
    return user_db.name if user_db else '(deleted user)'

  rated, final_elos = rating.replay(
    [
      dict(
        date=m.date,
        player1=m.player1_key,
        player2=m.player2_key,
        sets1=m.player1_sets or 0,
        sets2=m.player2_sets or 0,
      )
      for m in match_dbs
    ],
    config_db.k,
    config_db.elo,
  )

  # Matches: stored snapshot vs replay
  match_rows = []
  for index, match_db in enumerate(match_dbs):
    expected = rated[index]
    stored = (
      match_db.elo1 or 0,
      match_db.elo2 or 0,
      match_db.elo1_diff or 0,
      match_db.elo2_diff or 0,
    )
    if any(abs(a - b) > TOLERANCE for a, b in zip(stored, expected)):
      match_rows.append(
        dict(
          match_db=match_db,
          player1=name(match_db.player1_key),
          player2=name(match_db.player2_key),
          stored=stored,
          expected=expected,
        )
      )

  # Players: stored Elo vs replay (no matches = 0)
  player_rows = []
  for player_db in sorted(player_dbs, key=lambda db: -(db.elo or 0)):
    expected = final_elos.get(player_db.key, 0)
    if abs((player_db.elo or 0) - expected) > TOLERANCE:
      player_rows.append(dict(player_db=player_db, stored=player_db.elo or 0, expected=expected))

  # Days: one per match date, none without matches
  match_dates = Counter(m.date for m in match_dbs)
  day_dates = Counter(d.date for d in day_dbs)
  missing_days = sorted(d for d in match_dates if d not in day_dates)
  empty_days = sorted(d for d in day_dates if d not in match_dates)
  duplicate_days = sorted(d for d, count in day_dates.items() if count > 1)

  # Odd matches
  odd_rows = []
  for match_db in match_dbs:
    problems = []
    if match_db.player1_key == match_db.player2_key:
      problems.append('same player twice')
    if not (match_db.player1_sets or match_db.player2_sets):
      problems.append('no sets')
    for key in (match_db.player1_key, match_db.player2_key):
      if key not in users:
        problems.append('deleted player')
      elif not users[key].is_player:
        problems.append('%s is not a player' % users[key].name)
    if problems:
      odd_rows.append(
        dict(
          match_db=match_db,
          player1=name(match_db.player1_key),
          player2=name(match_db.player2_key),
          problems=problems,
        )
      )

  logged_by_other = sum(1 for m in match_dbs if m.user_key not in (m.player1_key, m.player2_key))

  issues = (
    len(match_rows)
    + len(player_rows)
    + len(missing_days)
    + len(empty_days)
    + len(duplicate_days)
    + len(odd_rows)
  )
  return dict(
    ok=issues == 0,
    issues=issues,
    k=config_db.k,
    start_elo=config_db.elo,
    match_count=len(match_dbs),
    player_count=len(player_dbs),
    day_count=len(day_dbs),
    date_count=len(match_dates),
    first_date=match_dbs[0].date if match_dbs else None,
    last_date=match_dbs[-1].date if match_dbs else None,
    match_issue_count=len(match_rows),
    match_rows=match_rows[:MAX_ROWS],
    player_rows=player_rows,
    missing_days=missing_days,
    empty_days=empty_days,
    duplicate_days=duplicate_days,
    odd_rows=odd_rows[:MAX_ROWS],
    odd_count=len(odd_rows),
    logged_by_other=logged_by_other,
  )
