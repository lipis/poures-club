# coding: utf-8
"""The Poures chess club: games played between us on chess.com.

Every game is in chess/games.pgn (refresh it with bin/chess_update.py). The
head-to-head table is counted from the PGN headers once per instance.
"""

import os
import re
from datetime import date

import requests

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

UPDATED_PATH = os.path.join(os.path.dirname(PGN_PATH), 'updated.txt')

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


PROFILE_API = 'https://api.chess.com/pub/player/%s'
MEMBER_URL = re.compile(r'/member/([^/?#]+)$')


def lookup(username, timeout=5):
  """The username spelled as on chess.com, or None if there is no such player.

  When chess.com can't be reached, the name comes back as typed.
  """
  try:
    response = requests.get(PROFILE_API % username.lower(), timeout=timeout,
                            headers={'User-Agent': 'poures.club'})
  except requests.RequestException:
    return username
  if response.status_code in (404, 410):
    return None
  if response.status_code != 200:
    return username
  try:
    match = MEMBER_URL.search(response.json().get('url') or '')
  except ValueError:
    return username
  if match and match.group(1).lower() == username.lower():
    return match.group(1)
  return username


def updated():
  """The day bin/chess_update.py last refreshed the games, or None."""
  try:
    with open(UPDATED_PATH, encoding='utf-8') as text:
      return date(*[int(part) for part in text.read().strip().split('-')])
  except (OSError, TypeError, ValueError):
    return None


def game_date(game):
  value = game.get('EndDate') or game.get('UTCDate') or game.get('Date') or ''
  try:
    return date(*[int(part) for part in value.split('.')])
  except (TypeError, ValueError):
    return None


def handles(members=()):
  """[(handle, name, member)] of everyone in the chess club: the PLAYERS list
  plus members who put their chess.com username on their profile. A member
  whose username is on PLAYERS is matched to it (name stays the PLAYERS one);
  members are anything with .chess and .nickname (model.User)."""
  by_name = {}
  for member in members:
    username = (getattr(member, 'chess', '') or '').strip()
    if username and username.lower() not in by_name:
      by_name[username.lower()] = member
  result = []
  for handle, name in PLAYERS:
    result.append((handle, name, by_name.pop(handle.lower(), None)))
  for username, member in sorted(by_name.items()):
    result.append((member.chess.strip(), None, member))
  return result


def invitees(members=()):
  """[(handle, name)] of PLAYERS who aren't in the chess club on the site yet:
  no chess club member has put their username on a profile."""
  return [(handle, name) for handle, name, member in handles(members) if name and not member]


def player_stats(games, handle, names=None):
  """{'games', 'first'} of one player's finished games against the others in
  names (PLAYERS by default): how many and the day of the first one."""
  me = handle.lower()
  names = set(names or [username.lower() for username, _ in PLAYERS])
  count, first = 0, None
  for game in games:
    white, black = game.get('White', '').lower(), game.get('Black', '').lower()
    if me not in (white, black) or white == black or not ({white, black} - {me}) <= names:
      continue
    if game.get('Result') not in ('1-0', '0-1', '1/2-1/2'):
      continue
    count += 1
    day = game_date(game)
    if day and (not first or day < first):
      first = day
  return {'games': count, 'first': first}


def stats_for(handle):
  """player_stats() of the repo PGN."""
  load()
  return player_stats(_games, handle)


def usernames(members=()):
  """Lower-case chess.com usernames to download games for."""
  return sorted(set(handle.lower() for handle, _, _ in handles(members)))


def summary(games, names=None):
  """Totals and the head-to-head counts: h2h[a][b] = [wins, draws, losses].

  names are the lower-case usernames to count (PLAYERS by default).
  """
  names = names or [username.lower() for username, _ in PLAYERS]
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


ELO_START = 1500
ELO_K = 32
CHALLENGE_URL = 'https://www.chess.com/play/online/new?opponent=%s'


def is_daily(game):
  """Daily (correspondence) games have a TimeControl like 1/259200."""
  return game.get('TimeControl', '').startswith('1/')


def elo(games, names=None, k=ELO_K, start=ELO_START):
  """Club Elo from the daily games between us, oldest first, one game at a
  time (a draw is half a win). {username: {'elo', 'peak', 'games', 'last'}}."""
  names = set(names or [username.lower() for username, _ in PLAYERS])
  scores = {'1-0': 1.0, '0-1': 0.0, '1/2-1/2': 0.5}
  rated = [
    g for g in games
    if is_daily(g) and g.get('Result') in scores
    and g.get('White', '').lower() in names and g.get('Black', '').lower() in names
    and g.get('White', '').lower() != g.get('Black', '').lower()
  ]
  rated.sort(key=lambda g: (game_date(g) or date.min, g.get('EndTime', '')))
  players = {}
  for game in rated:
    white, black = game['White'].lower(), game['Black'].lower()
    for name in (white, black):
      players.setdefault(name, {'elo': float(start), 'peak': float(start), 'games': 0, 'last': None})
    a, b = players[white], players[black]
    expected = 1.0 / (1 + 10 ** ((b['elo'] - a['elo']) / 400.0))
    diff = k * (scores[game['Result']] - expected)
    a['elo'] += diff
    b['elo'] -= diff
    for player in (a, b):
      player['games'] += 1
      player['peak'] = max(player['peak'], player['elo'])
      player['last'] = game_date(game) or player['last']
  return players


def elo_table(players=None):
  """Rows for the club Elo table, best first: username, handle, name,
  member, elo, peak, games and last (date of their last rated game)."""
  players = players or handles()
  load()
  ratings = elo(_games, [handle.lower() for handle, _, _ in players])
  rows = []
  for handle, name, member in players:
    rating = ratings.get(handle.lower())
    if rating:
      rows.append(dict(rating, username=handle.lower(), handle=handle, name=name, member=member))
  rows.sort(key=lambda r: -r['elo'])
  return rows


GAMES_API = 'https://api.chess.com/pub/player/%s/games'
# Unicode pieces, with U+FE0E so phones don't draw the pawn as an emoji.
PIECES = {p: c + u'\ufe0e' for p, c in zip('KQRBNPkqrbnp', u'♚♛♜♝♞♟♚♛♜♝♞♟')}


def board(fen):
  """The 8 rows (rank 8 first) of a FEN position: each square is None or
  (piece glyph, 'w' or 'b')."""
  rows = []
  for rank in (fen or '').split(' ')[0].split('/')[:8]:
    row = []
    for char in rank:
      if char.isdigit():
        row.extend([None] * int(char))
      elif char in PIECES:
        row.append((PIECES[char], 'w' if char.isupper() else 'b'))
    rows.append((row + [None] * 8)[:8])
  return rows if len(rows) == 8 else None


def running(names, timeout=5):
  """Games between us still being played, from the chess.com API, newest
  first: dicts with white, black (lower-case usernames), fen, turn, url and
  days (per move). Players chess.com can't answer for are skipped."""
  names = set(names)
  found = {}
  for name in sorted(names):
    try:
      response = requests.get(GAMES_API % name, timeout=timeout, headers={'User-Agent': 'poures.club'})
      games = response.json().get('games', []) if response.status_code == 200 else []
    except (requests.RequestException, ValueError):
      continue
    for game in games:
      white = (game.get('white') or '').rstrip('/').split('/')[-1].lower()
      black = (game.get('black') or '').rstrip('/').split('/')[-1].lower()
      if white in names and black in names and white != black and game.get('fen') and game.get('url'):
        control = game.get('time_control') or ''
        found[game['url']] = {
          'white': white, 'black': black, 'fen': game['fen'], 'turn': game.get('turn'),
          'url': game['url'], 'start': game.get('start_time') or 0,
          'days': int(control[2:]) // 86400 if control.startswith('1/') and control[2:].isdigit() else None,
        }
  return sorted(found.values(), key=lambda g: -g['start'])


def recent(names, count=3):
  """The last finished games between us, newest first: dicts with white,
  black, fen, result, date and url."""
  load()
  names = set(names)
  done = [
    g for g in _games
    if g.get('Result') in ('1-0', '0-1', '1/2-1/2') and g.get('CurrentPosition')
    and g.get('White', '').lower() in names and g.get('Black', '').lower() in names
  ]
  done.sort(key=lambda g: (game_date(g) or date.min, g.get('EndTime', '')), reverse=True)
  return [{
    'white': g['White'].lower(), 'black': g['Black'].lower(), 'fen': g['CurrentPosition'],
    'result': g['Result'], 'date': game_date(g), 'url': g.get('Link'),
  } for g in done[:count]]


_games = None
_summaries = {}


def load(names=None):
  """The summary of the repo PGN, parsed once per instance."""
  global _games
  if _games is None:
    with open(PGN_PATH, encoding='utf-8') as pgn:
      _games = parse(pgn.read())
  key = tuple(sorted(names or [username.lower() for username, _ in PLAYERS]))
  if key not in _summaries:
    _summaries[key] = summary(_games, list(key))
  return _summaries[key]


def table(stats=None, players=None):
  """Rows for the head-to-head table, best score first.

  players is handles() (PLAYERS by default); anyone without a game yet is
  left out. Each row: username, handle, name (None for a member who is not on
  PLAYERS: show their nickname), member, cells (one per column, None on the
  diagonal), total (wins, draws, losses) and the score in percent (a draw is
  half).
  """
  players = players or handles()
  h2h = (stats or load([handle.lower() for handle, _, _ in players]))['h2h']
  rows = []
  for handle, name, member in players:
    username = handle.lower()
    if username not in h2h:
      continue
    results = h2h[username].values()
    total = tuple(sum(r[i] for r in results) for i in range(3))
    games = sum(total)
    if not games:
      continue
    score = 100.0 * (total[0] + total[1] / 2.0) / games if games else 0
    rows.append({'username': username, 'handle': handle, 'name': name, 'member': member, 'total': total, 'score': score})
  rows.sort(key=lambda r: -r['score'])
  order = [r['username'] for r in rows]
  for row in rows:
    row['cells'] = [None if u == row['username'] else tuple(h2h[row['username']][u]) for u in order]
  return rows
