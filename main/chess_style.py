"""How each of us plays chess, counted from every game between us that is over. The school
that somebody comes from (chess_gods.py) and most of what their page says (chess_profile.py)
come out of here.

1. A game is two Seats, one for each of the two: the moves of games.pgn, and what Stockfish
   and the board say about them in evals.json (chess_reading.py).
2. A Trait is something to count, as how much of it out of how much: checks out of moves,
   wins out of won positions. So every number on the pages is a plain one, and anybody can
   count it again on chess.com.
3. A few games say little. To put us next to each other (scores()), everybody plays K games of
   the average player of the club on top of their own. The numbers on the pages are without
   them.

All of it is pure, and worked out once per instance for the same players."""

import collections
import functools
import math
import re
import statistics

import chess_club
import chess_reading

K = 8  # games of the average player, on top of everybody's own
FEW = 5  # games that somebody needs before the numbers say anything
BLUNDER = 20  # of 100 of their chances, gone with one move
WON, LOST = 85, 15  # a position that is won, and one that is lost, of 100
EARLY = 24  # plies: the opening is over
HOUR = 3600.0
# The moves of games.pgn: what is in braces, or a word.
WORDS = re.compile(r'\{[^}]*\}|\S+')
CLOCK = re.compile(r'%clk (\d+):(\d+):(\d+(?:\.\d+)?)')
# In a daily game the clock of chess.com's PGN is how long the move took, in tenths of it.
TENTHS = 10

# One of the two of a game. result: 1, 0.5 or 0. moves: how many they made, of the plies of
# both. sans: every move of the game. opening: the end of chess.com's address for it, or ''.
# storm: how often a pawn of the g or the h file went to the middle or further. mate: whether
# it ended with one. chances: what they had, of 100, at every position. accuracy: of 100, for
# each of their moves. queens, ending, attack, gems: chess_reading.py. spent: how many seconds
# each of their moves took, in a daily game with clocks.
Seat = collections.namedtuple(
  'Seat',
  'game day me other white result moves plies sans opening daily castled checks storm mate'
  ' timeout chances accuracy blunders queens ending attack gems spent',
)


###############################################################################
# The games
###############################################################################
def words(text):
  """(the moves of a game's text, the clock after each of them in seconds)."""
  sans, clocks = [], []
  for word in WORDS.findall(text or ''):
    if word[0] == '{':
      found = CLOCK.search(word)
      if found:
        hours, minutes, seconds = found.groups()
        clocks.append(int(hours) * HOUR + int(minutes) * 60 + float(seconds))
    elif not word[0].isdigit() and word != '*':
      sans.append(word)
  return sans, clocks


def accuracy(before, after):
  """What a move is worth, of 100, from the chances before it and after it, as on lichess."""
  return max(0, min(100, 103.1668 * math.exp(-0.04354 * max(0, before - after)) - 3.1669))


def is_storm(san, white):
  return san[0] in 'gh' and san[1].isdigit() and (int(san[1]) >= 4 if white else int(san[1]) <= 5)


def seats(game, reading):
  """The two Seats of a game that is over: White's first."""
  sans, clocks = words(game.get('_moves'))
  daily = chess_club.is_daily(game)
  points = {'1-0': 1, '0-1': 0}.get(game['Result'], 0.5)
  names = game['White'].lower(), game['Black'].lower()
  chances = [chess_reading.chance(value, game['Result']) for value in reading['evals']]
  found = []
  for start, white in ((0, True), (1, False)):
    mine = sans[start::2]
    seen = chances if white else [100 - one for one in chances]
    steps = [seen[at : at + 2] for at in range(start, len(seen) - 1, 2)]
    found.append(
      Seat(
        game=game,
        day=chess_club.game_date(game),
        me=names[start],
        other=names[1 - start],
        white=white,
        result=points if white else 1 - points,
        moves=len(mine),
        plies=len(sans),
        sans=sans,
        opening=(game.get('ECOUrl') or '').rsplit('/', 1)[-1],
        daily=daily,
        castled=any(san.startswith('O-O') for san in mine),
        checks=sum(san[-1] in '+#' for san in mine),
        storm=sum(is_storm(san, white) for san in mine),
        mate=bool(sans) and sans[-1][-1] == '#',
        timeout='on time' in (game.get('Termination') or ''),
        chances=seen,
        accuracy=[accuracy(*step) for step in steps],
        blunders=sum(before - after >= BLUNDER for before, after in steps),
        queens=reading['queens'],
        ending=reading['ending'],
        attack=reading['attack'][start],
        gems=[at for at in reading['gems'] if at % 2 != start],
        spent=[clock * TENTHS for clock in clocks[start::2]] if daily else [],
      )
    )
  return found


@functools.cache
def everything():
  """[(White's Seat, Black's Seat)] of every game that is over, the first one first."""
  chess_club.load()
  readings = chess_club.readings()
  over = [
    game
    for game in chess_club.finished()
    if game.get('Link') in readings and game['White'].lower() != game['Black'].lower()
  ]
  return [seats(game, readings[game['Link']]) for game in over]


@functools.lru_cache(maxsize=4)
def book(names):
  """{username: [Seat]} of the games between these lower-case usernames (a frozenset), the
  first one first."""
  found = {name: [] for name in sorted(names)}
  for two in everything():
    if all(seat.me in found for seat in two):
      for seat in two:
        found[seat.me].append(seat)
  return found


###############################################################################
# What there is to count
###############################################################################
# pair: (how much, out of how much) in a Seat. sign: 1 when more of it is more of the trait, -1
# when it is less. unit: how the number is written (amount() of control/chess_profile.py). text:
# what it is, right after the number.
Trait = collections.namedtuple('Trait', 'key sign unit text pair')

one = lambda seat: 1
moves = lambda seat: seat.moves


def of_those(when, what):
  """How many of the games where when() are also what()."""
  return lambda seat: (int(bool(when(seat) and what(seat))), int(bool(when(seat))))


def games(what):
  return of_those(one, what)


is_won = lambda seat: seat.result == 1
is_lost = lambda seat: seat.result == 0
is_drawn = lambda seat: seat.result == 0.5

TRAITS = {
  trait.key: trait
  for trait in (
    Trait(
      'attack',
      1,
      'of100',
      'κινήσεις στις 100 δίπλα στον αντίπαλο βασιλιά',
      lambda seat: (seat.attack, seat.moves),
    ),
    Trait('checks', 1, 'of100', 'σαχ στις 100 κινήσεις', lambda seat: (seat.checks, seat.moves)),
    Trait(
      'storm',
      1,
      'of100',
      'επελάσεις στις 100 κινήσεις με τα πιόνια g και h',
      lambda seat: (seat.storm, seat.moves),
    ),
    Trait('gems', 1, 'times', 'θυσίες που βγήκαν', lambda seat: (len(seat.gems), 1)),
    Trait('draws', 1, 'share', 'των παρτίδων ισοπαλία', games(is_drawn)),
    Trait('fights', -1, 'times', 'ισοπαλίες σε {n} παρτίδες', games(is_drawn)),
    Trait('long', 1, 'mean', 'κινήσεις κρατάει η παρτίδα', lambda seat: (seat.plies / 2, 1)),
    Trait(
      'quick',
      -1,
      'mean',
      'κινήσεις φτάνουν για μια νίκη',
      lambda seat: (seat.plies / 2 * is_won(seat), int(is_won(seat))),
    ),
    Trait(
      'precise',
      1,
      'share',
      'ακρίβεια στην κάθε κίνηση',
      lambda seat: (sum(seat.accuracy) / 100, len(seat.accuracy)),
    ),
    Trait(
      'clean',
      1,
      'share',
      'των παρτίδων χωρίς ούτε ένα μεγάλο λάθος',
      games(lambda seat: not seat.blunders),
    ),
    Trait(
      'closes',
      1,
      'share',
      'των κερδισμένων θέσεων έγιναν νίκη',
      of_those(lambda seat: max(seat.chances) >= WON, is_won),
    ),
    Trait(
      'returns',
      1,
      'share',
      'των χαμένων θέσεων σώθηκαν',
      of_those(lambda seat: min(seat.chances) <= LOST, lambda seat: not is_lost(seat)),
    ),
    Trait(
      'endings',
      1,
      'share',
      'των πόντων στα φινάλε',
      lambda seat: (seat.result if seat.ending else 0, int(bool(seat.ending))),
    ),
    Trait(
      'black',
      1,
      'share',
      'των πόντων με τα μαύρα',
      lambda seat: (0 if seat.white else seat.result, int(not seat.white)),
    ),
    Trait(
      'opening',
      1,
      'share',
      'πιθανότητες για νίκη μετά το άνοιγμα',
      lambda seat: (seat.chances[min(EARLY, len(seat.chances) - 1)] / 100, 1),
    ),
    Trait(
      'queens',
      1,
      'share',
      'των παρτίδων χωρίς βασίλισσες ως την 20ή κίνηση',
      games(lambda seat: 0 < seat.queens <= 40),
    ),
    Trait('castles', 1, 'share', 'των παρτίδων με ροκέ', games(lambda seat: seat.castled)),
    Trait(
      'king',
      1,
      'share',
      'των παρτίδων με τον βασιλιά στη μέση',
      games(lambda seat: not seat.castled),
    ),
    Trait('mates', 1, 'share', 'των νικών με ματ', of_those(is_won, lambda seat: seat.mate)),
    Trait('mated', -1, 'share', 'των ηττών με ματ', of_those(is_lost, lambda seat: seat.mate)),
    Trait(
      'fast',
      1,
      'share',
      'των κινήσεων μέσα σε μία ώρα',
      lambda seat: (sum(one < HOUR for one in seat.spent), len(seat.spent)),
    ),
    Trait(
      'slow',
      1,
      'share',
      'των κινήσεων μετά από μια μέρα σκέψη',
      lambda seat: (sum(one > 24 * HOUR for one in seat.spent), len(seat.spent)),
    ),
  )
}


def total(trait, some):
  """(how much, out of how much) in all of these Seats."""
  pairs = [trait.pair(seat) for seat in some]
  return sum(a for a, _ in pairs), sum(b for _, b in pairs)


def ratio(trait, some):
  much, out_of = total(trait, some)
  return much / out_of if out_of else None


def scores(book, traits):
  """{username: {key: how far from the average of us, in standard deviations}} for these
  traits: more than 0 when they have more of it than the others. Whoever has played less than
  FEW games is out."""
  playing = {name: some for name, some in book.items() if len(some) >= FEW}
  everybody = [seat for some in playing.values() for seat in some]
  found = {name: {} for name in playing}
  for trait in traits:
    much, out_of = total(trait, everybody)
    if not out_of:
      continue
    extra = K * out_of / len(everybody)
    values = {}
    for name, some in playing.items():
      a, b = total(trait, some)
      values[name] = (a + extra * much / out_of) / (b + extra)
    middle, wide = statistics.mean(values.values()), statistics.pstdev(values.values())
    for name, value in values.items():
      found[name][trait.key] = trait.sign * (value - middle) / wide if wide else 0.0
  return found
