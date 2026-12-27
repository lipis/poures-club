"""The score of a bet: two players, each with a number of sets to reach against the
other, and whoever gets there first wins it. The sets are the ones of their matches, so
a new match moves the score by itself, and a corrected one corrects it.

A piece of food on somebody's board is a set that they still need: the first empty
board wins, and whoever loses pays for the dinner. The two also climb a mountain with
their sets, and the first at the top has the house there.

The first of all the bets is here, in code. The ones that the players make are in
bets.py, and what is on the boards and on the table in bet_places.py.
"""

import collections
from datetime import date

# The first bet, the page /the-bet/. legend is whose fan they are: the flag on their
# photo opens his page (legends.py), an easter egg.
Side = collections.namedtuple('Side', 'username goal legend')
SIDES = (Side('mike', 350, 'nole'), Side('lipis', 100, 'rafa'))
PLACE = 'tsuru'
STARTED = date(2026, 12, 27)

FLAGS = {'nole': 'rs', 'rafa': 'es'}

BEST_OF = 3  # sets that win a match: as many as one match can bring
MOST_PIECES = 10  # on a board; with more to go, it is full


def legends(usernames):
  """Whose flag each of the two has: the one that they had in the first bet, or Rafa for
  the first and Nole for the second. Never the same for both."""
  fans = {side.username: side.legend for side in SIDES}
  first, second = (fans.get(username) for username in usernames)
  first = first or ('nole' if second == 'rafa' else 'rafa')
  return first, 'nole' if first == 'rafa' else 'rafa'


def settled(rows, goals):
  """Who won the bet, 0 or 1, and how many of the matches it took, or (None, None). rows
  are the matches between the two, oldest first: [(date, sets of 0, sets of 1)]."""
  before = [0, 0]
  for played, (_day, *sets) in enumerate(rows, 1):
    now = [before[n] + sets[n] for n in (0, 1)]
    there = [n for n in (0, 1) if now[n] >= goals[n]]
    if len(there) == 2:
      # Both in one match, and its last set went to whoever won it. If they needed
      # that one, the other was there already.
      winner = 0 if sets[0] > sets[1] else 1
      needed_all = goals[winner] - before[winner] == sets[winner]
      return (1 - winner if needed_all else winner), played
    if there:
      return there[0], played
    before = now
  return None, None


def days(started, until):
  """Which day of a bet it is, or how many days it took. The day it was set is the first,
  also when the match that settled it is from before that and was only logged late."""
  return max((until - started).days, 0) + 1


def climb(side, left, won):
  """Where on the drawing of the summit (600 x 250, macro/bet.html) a climber
  stands: (x, y). The last sets are the last steps to the house."""
  if won:
    return (300, 150)
  steps = min(left, MOST_PIECES) / MOST_PIECES
  x, y = round(168 - 132 * steps), round(158 + 84 * steps)
  return (x if side == 0 else 600 - x, y)


def standing(rows, goals, retired=None):
  """The score: {sets, left, pieces, spots, winner, day, last, one_match, retired}. last is
  the latest match, and one_match says that the next one can settle it. Once somebody has
  won, on that day, the score is final: their later matches don't count.

  retired: (which of the two, the day) when one of them stopped playing. With nobody there
  yet the other one has won, and the score says who that was."""
  quitter = None
  if retired:
    rows = [row for row in rows if row[0] <= retired[1]]
  winner, played = settled(rows, goals)
  rows = rows[:played]
  day = None if winner is None else rows[-1][0]
  if retired and winner is None:
    quitter, day = retired
    winner = 1 - quitter
  sets = [sum(row[n + 1] for row in rows) for n in (0, 1)]
  left = [max(0, goals[n] - sets[n]) for n in (0, 1)]
  return {
    'sets': sets,
    'left': left,
    'pieces': [min(n, MOST_PIECES) for n in left],
    'spots': [climb(n, left[n], winner == n) for n in (0, 1)],
    'winner': winner,
    'day': day,
    'last': rows[-1] if rows else None,
    'one_match': winner is None and min(left) <= BEST_OF,
    'retired': quitter,
  }


###############################################################################
# An even bet
###############################################################################
EVEN_SETS = 20  # that the two have left between them in the bet the site suggests
LAST_SETS = 30  # of theirs that say how even they are, or their Elo with fewer than
ENOUGH_SETS = 10


def even(rows, elo_chance):
  """How many more sets each has to win for a bet that is even: whoever wins more of
  their sets has more to win. elo_chance: how likely the first is to win one, by Elo."""
  won = [0, 0]
  for _day, *sets in reversed(rows):
    if sum(won) >= LAST_SETS:
      break
    won = [won[n] + sets[n] for n in (0, 1)]
  chance = won[0] / sum(won) if sum(won) >= ENOUGH_SETS else elo_chance
  first = min(max(round(EVEN_SETS * chance), 1), EVEN_SETS - 1)
  return first, EVEN_SETS - first
