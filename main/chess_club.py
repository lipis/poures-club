# coding: utf-8
"""The Poures chess club: games played between us on chess.com.

Every game is in chess/games.pgn (refresh it with bin/chess_update.py). The
head-to-head table is counted from the PGN headers once per instance.
"""

import os
import re
from datetime import date

PGN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chess', 'games.pgn')

# (chess.com username as shown on chess.com, name), names are Greek source
# text with English in i18n.EN. Usernames are matched in lower case.
PLAYERS = [
  ('Lipis', u'Λύπης'),
  ('samanat', u'Σταύρος'),
  ('trooper8', u'Κώστας'),
  ('Chris-Top', u'Χρήστος'),
  ('itsouk', u'Γιάννης'),
  ('Dr_S_prime', u'Στέφανος'),
]

HEADER = re.compile(r'^\[(\w+) "(.*)"\]\s*$')


def parse(text):
  """The headers of every game in a PGN text, as dicts."""
  games, current = [], {}
  for line in text.splitlines():
    match = HEADER.match(line)
    if match:
      current[match.group(1)] = match.group(2)
    elif current and line.strip():
      games.append(current)
      current = {}
  if current:
    games.append(current)
  return games


def game_date(game):
  value = game.get('EndDate') or game.get('UTCDate') or game.get('Date') or ''
  try:
    return date(*[int(part) for part in value.split('.')])
  except (TypeError, ValueError):
    return None


def summary(games):
  """Totals and the head-to-head counts: h2h[a][b] = [wins, draws, losses]."""
  names = [username.lower() for username, _ in PLAYERS]
  h2h = {a: {b: [0, 0, 0] for b in names if b != a} for a in names}
  dates = []
  count = 0
  for game in games:
    white, black = game.get('White', '').lower(), game.get('Black', '').lower()
    if white not in h2h or black not in h2h or white == black:
      continue
    result = game.get('Result')
    if result == '1-0':
      h2h[white][black][0] += 1
      h2h[black][white][2] += 1
    elif result == '0-1':
      h2h[black][white][0] += 1
      h2h[white][black][2] += 1
    elif result == '1/2-1/2':
      h2h[white][black][1] += 1
      h2h[black][white][1] += 1
    else:
      continue  # still being played
    count += 1
    day = game_date(game)
    if day:
      dates.append(day)
  return {
    'games': count,
    'first': min(dates) if dates else None,
    'last': max(dates) if dates else None,
    'h2h': h2h,
  }


_summary = None


def load():
  global _summary
  if _summary is None:
    with open(PGN_PATH, encoding='utf-8') as pgn:
      _summary = summary(parse(pgn.read()))
  return _summary


def table(stats=None):
  """Rows for the head-to-head table, best score first.

  Each row: username, name, cells (one per column, None on the diagonal),
  total (wins, draws, losses) and the score in percent (a draw is half).
  """
  h2h = (stats or load())['h2h']
  rows = []
  for handle, name in PLAYERS:
    username = handle.lower()
    results = h2h[username].values()
    total = tuple(sum(r[i] for r in results) for i in range(3))
    games = sum(total)
    score = 100.0 * (total[0] + total[1] / 2.0) / games if games else 0
    rows.append({'username': username, 'handle': handle, 'name': name, 'total': total, 'score': score})
  rows.sort(key=lambda r: -r['score'])
  order = [r['username'] for r in rows]
  for row in rows:
    row['cells'] = [None if u == row['username'] else tuple(h2h[row['username']][u]) for u in order]
  return rows
