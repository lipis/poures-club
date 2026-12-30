"""The chess profile of a player (Lipis, 2026-12-30: "we are the chess gods"): what there is
about their chess, and nothing else.

1. Their flag there: any in the world, with one tap that is saved at once
   (control/chess_profile.py). It starts as the one of their chess.com account
   (chess_club.lookup), and until that is known they play for the club, which has a flag of
   its own (flags.OURS). Where they live is nobody's business, and it doesn't say.
2. Which god of chess they are, and why (chess_gods.py). Nobody picks one.
3. Their page has the numbers, how they play next to the rest of us, their Immortal: the
   nicest game that they've won (immortal()), to play again move by move with the clocks of
   that day, the openings, whoever they meet, and how to beat them (tips()), which is for the
   club only.
4. All of it is counted from the games between us that are over (chess_style.py). So it
   changes once a week, when they come in from chess.com.

All of it is pure."""

import collections
import datetime
import statistics

import chess

import chess_club
import chess_openings
import chess_reading
import chess_style
import flags
from chess_style import is_lost
from chess_style import is_won

# On top of the list, for whoever doesn't look for one: the club, and where the champions and
# whoever we watch come from.
FIRST = 'poures gr no us ru in uz am ua nl fr cn hu pl az es de gb-eng rs ge cu ar'.split()

# How they play, next to the rest of us: a Trait of chess_style.py and its name.
STYLE = (
  ('attack', 'Επίθεση'),
  ('precise', 'Ακρίβεια'),
  ('closes', 'Τελείωμα'),
  ('returns', 'Άμυνα'),
  ('endings', 'Φινάλε'),
  ('fast', 'Ταχύτητα'),
)
DAY = 24 * 3600


def flag_of(user_db):
  """The flag next to their name on the pages of chess."""
  return user_db.chess_flag or flags.OURS


def clean_flag(value):
  """What they tapped, or '' for what isn't there."""
  return value if value == flags.OURS else flags.clean(value)


###############################################################################
# The numbers
###############################################################################
class Tally(collections.namedtuple('Tally', 'won drawn lost')):
  @property
  def played(self):
    return sum(self)

  @property
  def share(self):
    """The points of 100, a draw being half."""
    return 100 * (self.won + self.drawn / 2) / self.played if self.played else 0


def tally(seats):
  return Tally(
    sum(map(is_won, seats)), sum(map(chess_style.is_drawn, seats)), sum(map(is_lost, seats))
  )


# usual: how many seconds one of their moves takes, the one in the middle. days: how long they
# have thought in all. Both None without daily games that have clocks.
Pace = collections.namedtuple('Pace', 'usual days')


def pace(seats):
  spent = [seconds for seat in seats for seconds in seat.spent]
  return Pace(statistics.median(spent), sum(spent) / DAY) if spent else Pace(None, None)


# How they do in something, next to the rest of us. value, everybody: as chess_style.ratio().
# at: where that is on a bar of 100, with the average of us in the middle. place: of how many.
Bar = collections.namedtuple('Bar', 'trait name value everybody at place of')


def bars(name, book):
  """[Bar] of STYLE, those with something to count."""
  traits = [chess_style.TRAITS[key] for key, _ in STYLE]
  found = chess_style.scores(book, traits)
  everybody = [seat for some in book.values() for seat in some]
  rows = []
  for (key, label), trait in zip(STYLE, traits):
    value = chess_style.ratio(trait, book[name])
    if value is None or key not in found.get(name, {}):
      continue
    all_of_them = sorted((one[key] for one in found.values()), reverse=True)
    mine = found[name][key]
    rows.append(
      Bar(
        trait=trait,
        name=label,
        value=value,
        everybody=chess_style.ratio(trait, everybody),
        at=round(max(4, min(100, 50 + 20 * mine))),
        place=all_of_them.index(mine) + 1,
        of=len(all_of_them),
      )
    )
  return rows


# An opening, and whoever somebody plays against. name: chess_openings.find(). last: the day.
Opening = collections.namedtuple('Opening', 'name white tally')
Rival = collections.namedtuple('Rival', 'username tally last')


def openings(seats, white, count=4):
  """[Opening] with the pieces of one colour, the most played first."""
  found = collections.defaultdict(list)
  for seat in seats:
    name = chess_openings.find(seat.opening)
    if seat.white == white and name[0]:
      found[name].append(seat)
  rows = [Opening(name, white, tally(some)) for name, some in found.items()]
  return sorted(rows, key=lambda one: (-one.tally.played, -one.tally.share))[:count]


def rivals(seats):
  """[Rival], whoever they've played the most first."""
  found = collections.defaultdict(list)
  for seat in seats:
    found[seat.other].append(seat)
  rows = [Rival(name, tally(some), some[-1].day) for name, some in found.items()]
  return sorted(rows, key=lambda one: (-one.tally.played, one.username))


###############################################################################
# Their Immortal, to play again
###############################################################################
SHORT = 8  # moves: a win in less is over before it starts


def beauty(seat, gap):
  """How nice a win is to see again. gap: how much higher the Elo of the other one is."""
  return (
    3 * min(2, len(seat.gems))
    + (statistics.mean(seat.accuracy) - 80) / 5
    + 1.5 * seat.mate
    + 1.5 * (min(seat.chances) <= chess_style.LOST)
    + (15 <= seat.moves <= 45)
    + 0.5 * bool(seat.spent)
    - 2 * seat.timeout
    + gap / 200
  )


def immortal(seats, elos):
  """Their nicest win, or None without one that is worth it. elos: {username: Elo}."""
  won = [seat for seat in seats if is_won(seat) and seat.moves >= SHORT]
  start = chess_club.ELO_START
  gap = lambda seat: elos.get(seat.other, start) - elos.get(seat.me, start)
  return max(won, key=lambda seat: beauty(seat, gap(seat)), default=None)


# What there is to say about a move of a game: a line of LINES, or a number of seconds that it
# took, or an opening as chess_openings.find() gives it.
LINES = {
  'gem-Q': 'Θυσία βασίλισσας!',
  'gem-R': 'Θυσία πύργου!',
  'gem-B': 'Θυσία αξιωματικού!',
  'gem-N': 'Θυσία ίππου!',
  'gem-P': 'Θυσία πιονιού!',
  'blunder': 'Μεγάλο λάθος.',
  'turn': 'Εδώ κρίθηκε. Από δω και πέρα δεν γυρίζει.',
  'queens': 'Φεύγουν και οι βασίλισσες.',
  'mate': 'Ματ!',
  'time': 'Έπεσε η σημαία.',
  'resigned': 'Εγκαταλείπει.',
}
LONG = 2 * DAY  # a move that took so long deserves a word, the three longest of a game


def decided(seat):
  """The place in a game that they won from where on they never let go."""
  return max((at for at, one in enumerate(seat.chances) if one < 60), default=-1) + 1


def said(seat):
  """{place in the game: what there is to say there} of a win, one thing for each."""
  found = {}
  clocks = chess_style.words(seat.game.get('_moves'))[1] if seat.daily else []
  spent = sorted(((clock * chess_style.TENTHS, at) for at, clock in enumerate(clocks, 1)))
  for seconds, at in spent[-3:]:
    if seconds >= LONG:
      found[at] = seconds
  if seat.queens:
    found[seat.queens] = 'queens'
  mine = 1 if seat.white else 0  # their moves, as places
  for at in range(1, len(seat.chances)):
    gone = seat.chances[at - 1] - seat.chances[at]
    if (gone if at % 2 == mine else -gone) >= chess_style.BLUNDER:
      found[at] = 'blunder'
  turn = decided(seat)
  if chess_style.EARLY <= turn < len(seat.sans):
    found.setdefault(turn, 'turn')
  for at in seat.gems:
    san = seat.sans[at - 1]
    found[at] = 'gem-' + (san[0] if san[0] in 'QRBN' else 'P')
  end = 'mate' if seat.mate else 'time' if seat.timeout else 'resigned'
  found[len(seat.sans)] = end
  name = chess_openings.find(seat.opening)
  if name[0]:
    found[0] = name
  return found


def replay(seat):
  """Every position of a game that they won, the start first, as site/replay.ts wants them
  (legends.replay): board, moved, move, good, check, fell, white and score, with say: what
  said() has for it, or None, by: 'w' or 'b' for whoever made the move, and clocks: [White's,
  Black's] in seconds, what the last move of each took in a daily game and what they had left in
  a live one, None without."""
  start, moves = chess_club.moves_of(seat.game)
  reading = chess_club.readings()[seat.game['Link']]
  _sans, clocks = chess_style.words(seat.game.get('_moves'))
  times = chess_style.TENTHS if seat.daily else 1
  words = said(seat)
  flip = 56 if seat.white else 7  # python-chess starts from a1
  board, shown, positions = start.copy(), [None, None], []
  for at in range(len(moves) + 1):
    moved, label, by = [], '', None
    if at:
      move, white, number = moves[at - 1], board.turn, board.fullmove_number
      by = 'w' if white else 'b'
      label = '%d%s %s' % (number, '.' if white else '...', board.san(move))
      moved = [move.from_square ^ flip, move.to_square ^ flip]
      board.push(move)
      if at <= len(clocks):
        shown = list(shown)
        shown[0 if white else 1] = clocks[at - 1] * times
    pieces = ['.'] * 64
    for square, piece in board.piece_map().items():
      pieces[square ^ flip] = piece.symbol()
    bar = chess_club.eval_bar(chess_reading.entry(reading['evals'][at]), seat.game['Result'])
    loser = chess.BLACK if seat.white else chess.WHITE
    positions.append(
      {
        'board': ''.join(pieces),
        'moved': moved,
        'move': label,
        'good': at in seat.gems,
        'check': board.king(board.turn) ^ flip if board.is_check() else None,
        'fell': board.king(loser) ^ flip if at == len(moves) else None,
        'white': bar['white'],
        'score': bar['text'],
        'say': words.get(at),
        'by': by,
        'clocks': shown,
      }
    )
  return positions


def opens_at(seat):
  """The position that the board shows first: right before the last sacrifice, or the last
  moves of the two."""
  return seat.gems[-1] - 1 if seat.gems else max(0, len(seat.sans) - 6)


###############################################################################
# How to beat them
###############################################################################
# key: which one. n, out_of: its numbers. opening, white: for the one with an opening, the
# colour that they have in it.
Tip = collections.namedtuple('Tip', 'key n out_of opening white')
# The same start of a game, lost more than once. sans: its moves. fen, last: the position after
# them and the last move, for the board. times: how often.
Trap = collections.namedtuple('Trap', 'sans fen last white times')
MANY = 5  # games, before an opening or a clock says something


def tips(seats, count=3):
  """[Tip], the most telling first."""
  lost, found = [seat for seat in seats if is_lost(seat)], []
  late = sum(seat.timeout for seat in lost)
  if late >= MANY and late / len(lost) >= 0.15:
    found.append((late / len(lost), Tip('clock', late, len(lost), None, None)))
  average = tally(seats).share
  for white in (True, False):
    for one in openings(seats, white, count=99):
      if one.tally.played >= MANY and average - one.tally.share >= 12:
        points = one.tally.won + one.tally.drawn / 2
        weight = (average - one.tally.share) / max(average, 1)
        found.append((weight, Tip('opening', points, one.tally.played, one.name, white)))
  for key, least in (('closes', 0.25), ('endings', 0.1)):
    trait = chess_style.TRAITS[key]
    much, out_of = chess_style.total(trait, seats)
    if out_of < 2 * MANY:
      continue
    if key == 'closes' and 1 - much / out_of >= least:
      found.append((1 - much / out_of, Tip(key, out_of - much, out_of, None, None)))
    if key == 'endings' and average / 100 - much / out_of >= least * average / 100:
      found.append((1 - much / out_of / (average / 100), Tip(key, much, out_of, None, None)))
  found.sort(key=lambda one: -one[0])
  # One opening is enough of a plan.
  best, books = [], 0
  for _, tip in found:
    books += tip.key == 'opening'
    if tip.key != 'opening' or books == 1:
      best.append(tip)
  return best[:count]


def trap(seats):
  """The start of a game that beat them more than once, or None: at least four moves of each,
  and they stand worse by then. When the last move is their own, with the answer to it that beat
  them the most."""
  groups = collections.defaultdict(int)
  for seat in seats:
    if is_lost(seat) and not seat.game.get('FEN'):
      for length in range(8, min(20, len(seat.sans) - 1) + 1):
        if seat.chances[length] <= 40:
          groups[seat.white, tuple(seat.sans[:length])] += 1
  times, length = max(((n, len(key[1])) for key, n in groups.items() if n > 1), default=(0, 0))
  if not times:
    return None
  white, sans = next(k for k, n in groups.items() if n == times and len(k[1]) == length)
  if (length % 2 == 1) == white:
    answers = collections.Counter(
      seat.sans[length]
      for seat in seats
      if is_lost(seat) and seat.white == white and tuple(seat.sans[:length]) == sans
    )
    sans += (answers.most_common(1)[0][0],)
  board, move = chess.Board(), None
  for san in sans:
    move = board.push_san(san)
  square = lambda one: (7 - chess.square_rank(one), chess.square_file(one))
  last = square(move.from_square), square(move.to_square)
  return Trap(sans, board.fen(), last, white, times)


def numbered(sans):
  """1. e4 e5 2. Nf3 …"""
  pairs = [' '.join(sans[at : at + 2]) for at in range(0, len(sans), 2)]
  return ' '.join('%d. %s' % (number, pair) for number, pair in enumerate(pairs, 1))


def span(seconds):
  """(how many, 'minutes', 'hours' or 'days') for a time in words."""
  minutes = seconds / 60
  if minutes < 60:
    return max(1, round(minutes)), 'minutes'
  if minutes < 36 * 60:
    return round(minutes / 60), 'hours'
  return round(minutes / 60 / 24), 'days'


def as_clock(seconds):
  """(whole days, 'hh:mm:ss' of the rest)."""
  days, rest = divmod(int(seconds), DAY)
  return days, str(datetime.timedelta(seconds=rest)).rjust(8, '0')
