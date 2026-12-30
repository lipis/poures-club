"""The games of a match of the World Championship, straight from chess.com.

The rest of the chess pages wait for the update of the week (chess_club.py). Two players who
play for the title have people watching, so chess.com is asked about these two all the time,
from its public API: https://www.chess.com/news/view/published-data-api

It gives the daily games while they are played, with the clock of whoever is to move. Rapid
games are only there once they are over, in the archive of the month."""

from datetime import UTC
from datetime import datetime
import re

import requests

import chess_club

HEADERS = {'User-Agent': 'poures.club'}
ARCHIVE = chess_club.GAMES_API + '/%04d/%02d'
KINDS = ('daily', 'rapid')  # what a match can be played at
CLOCK = re.compile(r'\[%clk ([\d:]+)')


def ask(url, timeout):
  """The games in an answer of chess.com, or None when there is none. A month without games
  has no archive."""
  try:
    response = requests.get(url, timeout=timeout, headers=HEADERS)
    if response.status_code == 404:
      return []
    return response.json().get('games', []) if response.status_code == 200 else None
  except requests.RequestException, ValueError:
    return None


def months(start, end):
  """(year, month) of every month from one day to the other, both in it."""
  found, year, month = [], start.year, start.month
  while (year, month) <= (end.year, end.month):
    found.append((year, month))
    year, month = (year, month + 1) if month < 12 else (year + 1, 1)
  return found


def name_of(side):
  """The username of a player, who is an address in a running game and a dict in another."""
  if isinstance(side, dict):
    return (side.get('username') or '').lower()
  return (side or '').rstrip('/').split('/')[-1].lower()


def began(game, headers):
  """When it began, in seconds. Only a daily game says so by itself."""
  if game.get('start_time'):
    return game['start_time']
  try:
    text = '%s %s' % (headers['UTCDate'], headers['UTCTime'])
    return int(datetime.strptime(text, '%Y.%m.%d %H:%M:%S').replace(tzinfo=UTC).timestamp())
  except KeyError, ValueError:
    return 0


def read(game):
  """A game as chess.com gives it -> what we keep of it, or None for one that can't count.

  white and black (usernames in lower case), kind, url, began and ended (seconds), result
  (None while it is played), fen and last (the squares of the last move). While it is played
  also what chess_club.running() has for the clocks. When it is over also number, how many
  moves it took, and clocks, what each of the two had left."""
  headers = (chess_club.parse(game.get('pgn') or '') or [{}])[0]
  kind, result = game.get('time_class'), headers.get('Result')
  if kind not in KINDS or game.get('rules') != 'chess' or not game.get('url'):
    return None
  moves = headers.get('_moves') or ''
  found = dict(
    white=name_of(game.get('white')),
    black=name_of(game.get('black')),
    kind=kind,
    url=game['url'],
    began=began(game, headers),
    ended=game.get('end_time'),
    result=result if result in chess_club.SCORES else None,
    fen=game.get('fen'),
    last=chess_club.last_move(moves),
  )
  parts = (found['fen'] or '').split(' ')
  number = int(parts[5]) if len(parts) == 6 and parts[5].isdigit() else None
  if found['result']:
    # Black to move means that White has made one more than the number of the position says.
    found['number'] = number and number - (parts[1] == 'w')
    clocks = CLOCK.findall(moves)
    found['clocks'] = [clocks[-2], clocks[-1]] if len(clocks) > 1 else None
    if len(clocks) % 2 and found['clocks']:
      found['clocks'].reverse()  # White made the last move
  else:
    control = game.get('time_control') or ''
    days = control[2:] if control.startswith('1/') else ''
    found.update(
      number=number,
      turn=game.get('turn'),
      until=game.get('move_by') or None,
      moved=game.get('last_activity') or 0,
      days=int(days) // 86400 if days.isdigit() else None,
    )
  return found


def between(one, other, since, now, timeout=8):
  """Every game of these two that began at `since` or after it (seconds), the oldest first, as
  in read(). None when chess.com doesn't answer: then nothing is known, and nothing changes."""
  asked = [ask(chess_club.GAMES_API % one, timeout)]
  # The running ones come first: a game that ends in between is in both, and never in none.
  day = lambda seconds: datetime.fromtimestamp(seconds, UTC)
  for year, month in months(day(since), day(now)):
    asked.append(ask(ARCHIVE % (one, year, month), timeout))
  if None in asked:
    return None
  found = {}
  for game in [game for games in asked for game in games]:
    if {name_of(game.get('white')), name_of(game.get('black'))} != {one, other}:
      continue
    known = read(game)
    if known and known['began'] >= since:
      found[known['url']] = known
  return sorted(found.values(), key=lambda game: game['began'])
