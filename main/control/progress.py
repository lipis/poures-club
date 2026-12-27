from datetime import timedelta

import flask

import config
import i18n
import match_cache
import model
import slam_store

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
      (match_db.player2_key, match_db.elo2, match_db.elo2_diff),
    ):
      start, total = day.get(key, (elo, 0.0))
      day[key] = (start, total + (diff or 0))

  history = {}
  for day in sorted(days):
    for key, (start, total) in days[day].items():
      history.setdefault(key, []).append((day.isoformat(), round(start + total, 1)))
  return history


def chart_players(player_dbs=None):
  """Every player with Elo history, with a fixed colour slot (1-8) for the
  active ones, in the order they joined, and 0 (gray) for inactive ones.
  player_dbs: User.players(), from a page that has them already."""
  history = elo_history()
  player_dbs = model.User.players() if player_dbs is None else player_dbs
  # Colours follow the player, not the rank: active players get the palette
  # slots in the order they joined the club.
  player_dbs = sorted(player_dbs, key=lambda player_db: player_db.created)
  active_day = slam_store.today() - timedelta(config.ACTIVE_DAYS)
  players = []
  slot = 0
  for player_db in player_dbs:
    points = history.get(player_db.key)
    if not points:
      continue
    active = bool(player_db.seen and player_db.seen >= active_day)
    players.append(
      {
        'name': player_db.nickname or player_db.name,
        'full_name': player_db.name,
        'username': player_db.username,
        'url': flask.url_for('player_profile', username=player_db.username),
        'active': active,
        'slot': slot + 1 if active and slot < 8 else 0,
        'elo': round(player_db.elo, 1),
        'points': points,
      }
    )
    if active:
      slot += 1
  return players


def nearest_players(players, user_db, count=2):
  """The player plus up to `count` active players ranked right above and
  right below them (by current Elo). Nothing for an inactive player: they have
  no recent form to show."""
  me = next((p for p in players if p['username'] == user_db.username), None)
  if not me or not me['active']:
    return []
  others = sorted([p for p in players if p['active'] and p is not me], key=lambda p: -p['elo'])
  above = [p for p in others if p['elo'] >= me['elo']][-count:]
  below = [p for p in others if p['elo'] < me['elo']][:count]
  return above + [me] + below


@app.route('/progress/')
def progress():
  players = chart_players()
  return flask.render_template(
    'progress.html',
    html_class='progress-page',
    title='Εξέλιξη',
    description=i18n.gettext(
      'Η εξέλιξη του Elo κάθε παίχτη του {brand} στον χρόνο.', brand=config.BRAND_NAME
    ),
    players=players,
    today=slam_store.today().isoformat(),
  )
