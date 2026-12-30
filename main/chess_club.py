"""The Poures chess club: games played between us on chess.com.

Every game is in chess/games.pgn (refresh it with bin/chess_update.py). The
head-to-head table is counted from the PGN headers once per instance.
What Stockfish says about every position of the games that are over is in chess/evals.json
(chess_reading.py says how, bin/chess_evals.py fills it in).
"""

import collections
import json
import logging
import math
import os
import re
from datetime import date

import requests

import clubs
import flags

PGN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chess', 'games.pgn')

UPDATED_PATH = os.path.join(os.path.dirname(PGN_PATH), 'updated.txt')

EVALS_PATH = os.path.join(os.path.dirname(PGN_PATH), 'evals.json')

HEADER = re.compile(r'^\[(\w+) "(.*)"\]\s*$')


def parse(text):
  """The headers of every game in a PGN text, as dicts. The moves are kept
  as text under '_moves'."""
  games, current = [], {}
  for line in text.splitlines():
    match = HEADER.match(line)
    if match:
      if '_moves' in current:
        games.append(current)
        current = {}
      current[match.group(1)] = match.group(2)
    elif current and line.strip():
      current['_moves'] = (current.get('_moves', '') + ' ' + line.strip()).strip()
  if current:
    games.append(current)
  return games


def moves_of(game):
  """The board that a game of games.pgn starts from and its moves, for python-chess, or None
  when they can't be read."""
  import io
  import chess.pgn

  start = ''.join(
    '[%s "%s"]\n' % (name, game[name]) for name in ('Variant', 'SetUp', 'FEN') if game.get(name)
  )
  try:
    read = chess.pgn.read_game(io.StringIO('%s\n%s' % (start, game.get('_moves') or '')))
  except Exception:
    return None
  if not read or read.errors:
    return None
  return read.board(), list(read.mainline_moves())


def last_move(moves):
  """(from square, to square, SAN) of the last move of a game's move text,
  squares as (row, column) with row 0 = rank 8 like board(); None if there
  are no moves or they can't be read."""
  import io
  import chess.pgn

  try:
    game = chess.pgn.read_game(io.StringIO(moves or ''))
  except Exception:  # a broken move text only costs the highlight
    return None
  if not game or game.errors:
    return None
  node = game.end()
  if not node.move:
    return None
  san = node.san()
  move = node.move
  square = lambda sq: (7 - chess.square_rank(sq), chess.square_file(sq))
  return square(move.from_square), square(move.to_square), san


def ending(moves, count=6):
  """How a game ended, from its move text, for a board that plays its last moves:
  {'pieces': [('wQ', row, column)], 'steps': [step]}, row 0 = rank 8. A step has the SAN,
  who moves where as [(number of the piece, row, column)], two of them when castling, the
  piece that is taken and the one that a pawn turns into, or None."""
  import io
  import chess.pgn

  try:
    game = chess.pgn.read_game(io.StringIO(moves or ''))
  except Exception:
    return None
  if not game or game.errors:
    return None
  nodes = list(game.mainline())
  if not nodes:
    return None
  place = lambda square: (7 - chess.square_rank(square), chess.square_file(square))
  name = lambda piece: ('w' if piece.color else 'b') + piece.symbol().upper()
  last = nodes[-count:]
  board = last[0].parent.board()
  numbers, pieces, steps = {}, [], []
  for square, piece in sorted(board.piece_map().items()):
    numbers[square] = len(pieces)
    pieces.append((name(piece), *place(square)))
  for node in last:
    move, walks = node.move, []
    taken = move.to_square
    if board.is_en_passant(move):
      taken = chess.square(chess.square_file(move.to_square), chess.square_rank(move.from_square))
    pairs = [(move.from_square, move.to_square)]
    if board.is_castling(move):
      taken = None
      rank = chess.square_rank(move.from_square)
      short = chess.square_file(move.to_square) > chess.square_file(move.from_square)
      pairs.append((chess.square(7 if short else 0, rank), chess.square(5 if short else 3, rank)))
    gone = numbers.pop(taken, None)
    for start, end in pairs:
      numbers[end] = numbers.pop(start)
      walks.append((numbers[end], *place(end)))
    new = name(chess.Piece(move.promotion, board.turn)) if move.promotion else None
    steps.append({'san': node.san(), 'walks': walks, 'gone': gone, 'new': new})
    board.push(move)
  return {'pieces': pieces, 'steps': steps}


PROFILE_API = 'https://api.chess.com/pub/player/%s'
MEMBER_URL = re.compile(r'/member/([^/?#]+)$')

# Somebody as chess.com has them: the name as they spell it, and their flag there (a key of
# flags.WORLD), '' for one that we don't have, None when chess.com can't say.
Account = collections.namedtuple('Account', 'name flag')
# The places that have a code of chess.com's own.
PLACES = {
  'xa': 'ic',
  'xb': 'es-pv',
  'xc': 'es-ct',
  'xe': 'gb-eng',
  'xg': 'es-ga',
  'xs': 'gb-sct',
  'xw': 'gb-wls',
}


def lookup(username, timeout=5):
  """The Account of a chess.com username, or None if there is no such player.

  When chess.com can't be reached, the name comes back as typed.
  """
  as_typed = Account(username, None)
  try:
    response = requests.get(
      PROFILE_API % username.lower(), timeout=timeout, headers={'User-Agent': 'poures.club'}
    )
  except requests.RequestException:
    return as_typed
  if response.status_code in (404, 410):
    return None
  if response.status_code != 200:
    return as_typed
  try:
    found = response.json()
  except ValueError:
    return as_typed
  place = (found.get('country') or '').rsplit('/', 1)[-1].lower()
  match = MEMBER_URL.search(found.get('url') or '')
  is_same = match and match.group(1).lower() == username.lower()
  return Account(match.group(1) if is_same else username, flags.clean(PLACES.get(place, place)))


def updated():
  """The day bin/chess_update.py last refreshed the games, or None."""
  try:
    with open(UPDATED_PATH, encoding='utf-8') as text:
      return date(*[int(part) for part in text.read().strip().split('-')])
  except OSError, TypeError, ValueError:
    return None


def _date_in(value):
  try:
    return date(*[int(part) for part in (value or '').split('.')])
  except TypeError, ValueError:
    return None


def game_date(game):
  return _date_in(game.get('EndDate') or game.get('UTCDate') or game.get('Date'))


def days_of(game):
  """How many days it took them to finish a game."""
  first, last = _date_in(game.get('UTCDate') or game.get('Date')), game_date(game)
  return (last - first).days if first and last else 0


def handles(members=()):
  """[(handle, name, member)] of everyone in the chess club: the members who
  put their chess.com username on their profile (anything with .chess and
  .nickname, i.e. model.User). name is always None (templates show the
  member's nickname); it stays in the tuple for the templates."""
  by_name = {}
  for member in members:
    username = (getattr(member, 'chess', '') or '').strip()
    if username and username.lower() not in by_name:
      by_name[username.lower()] = member
  return [(member.chess.strip(), None, member) for _, member in sorted(by_name.items())]


def usernames(members=()):
  """Lower-case chess.com usernames to download games for."""
  return sorted(set(handle.lower() for handle, _, _ in handles(members)))


def summary(games, names=None):
  """Totals and the head-to-head counts: h2h[a][b] = [wins, draws, losses].

  names are the lower-case usernames to count.
  """
  names = names or []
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


def results(names):
  """{username: [(day, whether they won it, None for a draw)]} of every game between these
  lower-case usernames that is over."""
  load()
  found = {name: [] for name in names}
  for game in _games:
    white, black = game.get('White', '').lower(), game.get('Black', '').lower()
    day, result = game_date(game), game.get('Result')
    if not day or white == black or white not in found or black not in found:
      continue
    if result in ('1-0', '0-1', '1/2-1/2'):
      draw = result == '1/2-1/2'
      found[white].append((day, None if draw else result == '1-0'))
      found[black].append((day, None if draw else result == '0-1'))
  return found


def defeats(name, names):
  """(on the board, on the clock): how many games somebody has lost to the rest of these
  lower-case usernames, and in how many of them it was their time that ran out."""
  load()
  names, found = set(names), [0, 0]
  for game in _games:
    white, black = game.get('White', '').lower(), game.get('Black', '').lower()
    if name in (white, black) and white != black and {white, black} <= names:
      if game.get('Result') == ('0-1' if name == white else '1-0'):
        found['on time' in game.get('Termination', '')] += 1
  return tuple(found)


ELO_START = 1500
TOP = 6  # players in the head-to-head table, by club Elo
ELO_K = 32
SCORES = {'1-0': 1.0, '0-1': 0.0, '1/2-1/2': 0.5}  # of whoever has White
CHALLENGE_URL = 'https://www.chess.com/play/online/new?opponent=%s'


def is_daily(game):
  """Daily (correspondence) games have a TimeControl like 1/259200."""
  return game.get('TimeControl', '').startswith('1/')


def rated(games, names):
  """The games that count, for the club Elo and for the tour (chess_tour.py): the daily ones
  between these lower-case usernames that are over, the oldest first."""
  names = set(names)
  found = [
    g
    for g in games
    if is_daily(g)
    and g.get('Result') in SCORES
    and g.get('White', '').lower() in names
    and g.get('Black', '').lower() in names
    and g.get('White', '').lower() != g.get('Black', '').lower()
  ]
  return sorted(found, key=lambda g: (game_date(g) or date.min, g.get('EndTime', '')))


def all_rated(names):
  """rated() of every game we have."""
  load()
  return rated(_games, names)


def elo_by_game(games, names=None, k=ELO_K, start=ELO_START):
  """elo() after every one of the games: (the day it ended, the players so far). The dicts are
  the same ones all the time."""
  players = {}
  for game in rated(games, names or []):
    white, black = game['White'].lower(), game['Black'].lower()
    for name in (white, black):
      players.setdefault(
        name, {'elo': float(start), 'peak': float(start), 'games': 0, 'last': None}
      )
    a, b = players[white], players[black]
    expected = 1.0 / (1 + 10 ** ((b['elo'] - a['elo']) / 400.0))
    diff = k * (SCORES[game['Result']] - expected)
    a['elo'] += diff
    b['elo'] -= diff
    for player in (a, b):
      player['games'] += 1
      player['peak'] = max(player['peak'], player['elo'])
      player['last'] = game_date(game) or player['last']
    yield game_date(game), players


def elo(games, names=None, k=ELO_K, start=ELO_START):
  """Club Elo from the daily games between us, oldest first, one game at a
  time (a draw is half a win). {username: {'elo', 'peak', 'games', 'last'}}."""
  players = {}
  for _, players in elo_by_game(games, names, k, start):
    pass
  return players


def leader(names, until=None):
  """(username, day) of whoever leads the club Elo, and since when without a break, or None
  before the first game. until: as it was at the end of that day."""
  load()
  first, since, today = None, None, None

  def close(day):
    """The end of a day: whoever leads only for some hours of it never did."""
    nonlocal first, since
    best = max(sorted(elos), key=elos.get)
    if best != first and elos[best] > elos.get(first, 0):
      first, since = best, day

  elos = {}
  for day, players in elo_by_game(_games, names):
    if until and day and day > until:
      break
    if today and day != today:
      close(today)
    today = day or today
    elos = {name: player['elo'] for name, player in players.items()}
  if today:
    close(today)
  return (first, since) if first else None


def elo_table(players=None, everyone=False):
  """Rows for the club Elo table, best first: username, handle, name,
  member, elo, peak, games and last (date of their last rated game).
  everyone adds the members with no rated game yet at the end, elo None."""
  players = players or []
  load()
  ratings = elo(_games, [handle.lower() for handle, _, _ in players])
  rows = []
  for handle, name, member in players:
    rating = ratings.get(handle.lower())
    if rating:
      rows.append(dict(rating, username=handle.lower(), handle=handle, name=name, member=member))
  rows.sort(key=lambda r: -r['elo'])
  if everyone:
    waiting = [
      dict(username=h.lower(), handle=h, name=n, member=m, elo=None, peak=None, games=0, last=None)
      for h, n, m in players
      if h.lower() not in ratings
    ]
    row_of = {id(row['member']): row for row in waiting}
    order = clubs.member_order([row['member'] for row in waiting], clubs.CHESS)
    rows += [row_of[id(member)] for member in order]
  return rows


GAMES_API = 'https://api.chess.com/pub/player/%s/games'
# FEN letter -> piece image name in static/img/chess/ (e.g. wN.svg).
PIECES = {p: ('w' if p.isupper() else 'b') + p.upper() for p in 'KQRBNPkqrbnp'}


def board(fen):
  """The 8 rows (rank 8 first) of a FEN position: each square is None or
  (piece image name like 'wN', 'w' or 'b')."""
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


def move_number(fen):
  """Which move a position is waiting for, the last word of its FEN, or None."""
  number = (fen or '').split(' ')[-1]
  return int(number) if number.isdigit() else None


def playing(names, timeout):
  """{name: what they have on now, as chess.com gives it, or None when it doesn't answer}.

  They are asked about one after the other, because it may refuse whoever wants more at the
  same time, and all of them on one connection: to open one takes a small server longer than
  the question. When it isn't there at all, nobody waits for the rest."""
  said, reason = dict.fromkeys(names), None
  with requests.Session() as line:
    line.headers['User-Agent'] = 'poures.club'
    for name in names:
      try:
        response = line.get(GAMES_API % name, timeout=timeout)
        if response.status_code == 200:
          said[name] = response.json().get('games', [])
        elif response.status_code in (404, 410):  # nobody has that name any more
          said[name] = []
        else:
          reason = response.status_code
      except requests.RequestException as error:
        reason = type(error).__name__
        break
  if reason:
    logging.warning('chess.no_answer reason=%s', reason)
  return said


def running(names, timeout=5, before=()):
  """Daily games between us still being played, from the chess.com API,
  newest first: dicts with white, black (lower-case usernames), fen, number (of the move),
  turn, url, moved (epoch of the last move), days (per move) and until (epoch, when whoever
  is to move runs out of time: None while they are on vacation, where the clock stops).
  The API never lists live games (rapid, blitz) while they are played.

  before: what this said the last time. A game is in the answer for each of its two players,
  so it is over once chess.com leaves it out for one of them. When it answers for neither,
  the game stays as it was."""
  names = sorted(set(names))
  said = playing(names, timeout)
  found = {
    game['url']: game
    for game in before
    if all(said.get(name, ()) is None for name in (game['white'], game['black']))
  }
  for games in said.values():
    for game in games or ():
      white = (game.get('white') or '').rstrip('/').split('/')[-1].lower()
      black = (game.get('black') or '').rstrip('/').split('/')[-1].lower()
      if (
        white in names and black in names and white != black and game.get('fen') and game.get('url')
      ):
        control = game.get('time_control') or ''
        moves = parse(game.get('pgn') or '')
        found[game['url']] = {
          'white': white,
          'black': black,
          'fen': game['fen'],
          'number': move_number(game['fen']),
          'turn': game.get('turn'),
          'last': last_move(moves[0].get('_moves') if moves else ''),
          'url': game['url'],
          'start': game.get('start_time') or 0,
          'moved': game.get('last_activity') or 0,
          'until': game.get('move_by') or None,
          'days': int(control[2:]) // 86400
          if control.startswith('1/') and control[2:].isdigit()
          else None,
        }
  return sorted(found.values(), key=lambda g: -g['start'])


# What a piece is worth.
WORTH = {'p': 1, 'n': 3, 'b': 3, 'r': 5, 'q': 9}


def material(fen):
  """How much more White has on the board, in pawns: less than nothing when it's Black."""
  pieces = (fen or '').split(' ')[0]
  return sum(WORTH.get(piece.lower(), 0) * (1 if piece.isupper() else -1) for piece in pieces)


def share(cp):
  """How much of the evaluation bar is White's, of 100, from hundredths of a pawn. It follows
  the winning chances like lichess does, so +3 already fills most of it."""
  return round(50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1), 1)


def eval_bar(entry, result=None):
  """The evaluation bar of a position from its evals.json entry: a dict
  with white (share of the bar for White, 0 to 100) and text (+1.4, -0.3,
  M3, -M2, # for checkmate), or None without an entry.

  entry is {'cp': centipawns} or {'mate': moves}, from White's side; mate 0
  is a checkmate on the board, won by whoever the result says.
  """
  if not entry:
    return None
  if 'mate' in entry:
    mate = entry['mate']
    if mate == 0:
      white = result == '1-0'
      return {'white': 100 if white else 0, 'text': '#'}
    return {'white': 100 if mate > 0 else 0, 'text': ('M%d' if mate > 0 else '-M%d') % abs(mate)}
  if 'cp' not in entry:
    return None
  cp = entry['cp']
  pawns = round(cp / 100.0, 1)
  return {'white': share(cp), 'text': '0.0' if not pawns else '%+.1f' % pawns}


def finished():
  """Every game of games.pgn that is over, the first one first."""
  load()
  over = [game for game in _games if game.get('Result') in ('1-0', '0-1', '1/2-1/2')]
  return sorted(over, key=lambda game: (game_date(game) or date.min, game.get('EndTime', '')))


def recent(names, count=4):
  """The last finished games between us, newest first: dicts with white,
  black, fen, result, date, url and the text of the moves."""
  names = set(names)
  done = [
    g
    for g in reversed(finished())
    if g.get('CurrentPosition')
    and g.get('White', '').lower() in names
    and g.get('Black', '').lower() in names
  ]
  return [
    {
      'white': g['White'].lower(),
      'black': g['Black'].lower(),
      'fen': g['CurrentPosition'],
      'result': g['Result'],
      'date': game_date(g),
      'url': g.get('Link'),
      'moves': g.get('_moves'),
      'last': last_move(g.get('_moves')),
      'eval': eval_bar(last_eval(g.get('Link')), g['Result']),
    }
    for g in done[:count]
  ]


_games = None
_summaries = {}
_evals = None


def readings():
  """Every line of evals.json by the link of its game (chess_reading.py), read once per
  instance."""
  global _evals
  if _evals is None:
    try:
      with open(EVALS_PATH, encoding='utf-8') as data:
        _evals = json.load(data)
    except OSError, ValueError:
      _evals = {}
  return _evals


def last_eval(link):
  """What the last position of a game is worth, for eval_bar(), or None."""
  import chess_reading

  reading = readings().get(link)
  return chess_reading.entry(reading['evals'][-1]) if reading else None


def load(names=None):
  """The summary of the repo PGN, parsed once per instance."""
  global _games
  if _games is None:
    with open(PGN_PATH, encoding='utf-8') as pgn:
      _games = parse(pgn.read())
  key = tuple(sorted(names or []))
  if key not in _summaries:
    _summaries[key] = summary(_games, list(key))
  return _summaries[key]


def table(stats=None, players=None):
  """Rows for the head-to-head table, best score first.

  players is handles(); anyone without a game yet is left out. Each row:
  username, handle, name (None: show the member's nickname), member, cells (one per column, None on the
  diagonal), total (wins, draws, losses) and the score in percent (a draw is
  half).
  """
  players = players or []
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
    rows.append(
      {
        'username': username,
        'handle': handle,
        'name': name,
        'member': member,
        'total': total,
        'score': score,
      }
    )
  rows.sort(key=lambda r: -r['score'])
  order = [r['username'] for r in rows]
  for row in rows:
    row['cells'] = [None if u == row['username'] else tuple(h2h[row['username']][u]) for u in order]
  return rows
