"""The Bet, the hidden page /the-bet/: two members play each other for a sushi dinner.
Each has a number of sets to reach against the other, and whoever gets there first
wins it. The sets are the ones of their matches, so a new match moves the score by
itself, and a corrected one corrects it.

A shrimp or a nigiri on somebody's board is a set that they still need: the first empty
board wins. Whoever loses pays for the dinner. The two also climb a mountain with
their sets, and the first at the top has the old shelter there.

The restaurant, the order and the prices are at the end; the map is
templates/bit/bet_map.svg, drawn once from OpenStreetMap.
"""

import collections
from datetime import date

# legend is whose fan they are: the flag on their photo opens his page (legends.py),
# an easter egg.
Side = collections.namedtuple('Side', 'username goal legend')
SIDES = (Side('mike', 350, 'nole'), Side('lipis', 100, 'rafa'))
FLAGS = {'nole': 'rs', 'rafa': 'es'}

# Every bet there has been, the newest first, for /bets/ (Lipis, 2026-12-27): the
# endpoint of its page, its two sides and what it is about. A new one needs its line.
Bet = collections.namedtuple('Bet', 'endpoint sides prize')
BETS = (Bet('bet_page', SIDES, 'Δείπνο με σούσι'),)

HOMEPAGE_DAY = date(2026, 12, 27)  # when it is on top of the homepage

BEST_OF = 3  # sets that win a match: as many as one match can bring
MOST_PIECES = 10  # on a board; with more to go, it is full


def settled(rows, goals):
  """Who won the bet, 0 or 1, and on which day, or (None, None). rows are the
  matches between the two, oldest first: [(date, sets of 0, sets of 1)]."""
  before = [0, 0]
  for day, *sets in rows:
    now = [before[n] + sets[n] for n in (0, 1)]
    there = [n for n in (0, 1) if now[n] >= goals[n]]
    if len(there) == 2:
      # Both in one match, and its last set went to whoever won it. If they needed
      # that one, the other was there already.
      winner = 0 if sets[0] > sets[1] else 1
      needed_all = goals[winner] - before[winner] == sets[winner]
      return (1 - winner if needed_all else winner), day
    if there:
      return there[0], day
    before = now
  return None, None


def climb(side, left, won):
  """Where on the drawing of the summit (600 x 250, macro/bet.html) a climber
  stands: (x, y). The last sets are the last steps to the shelter."""
  if won:
    return (300, 150)
  steps = min(left, MOST_PIECES) / MOST_PIECES
  x, y = round(168 - 132 * steps), round(158 + 84 * steps)
  return (x if side == 0 else 600 - x, y)


def standing(rows, goals):
  """The score: {sets, left, pieces, spots, winner, day, last, one_match}. last is
  the latest match, and one_match says that the next one can settle it."""
  sets = [sum(row[n + 1] for row in rows) for n in (0, 1)]
  left = [max(0, goals[n] - sets[n]) for n in (0, 1)]
  winner, day = settled(rows, goals)
  return {
    'sets': sets,
    'left': left,
    'pieces': [min(n, MOST_PIECES) for n in left],
    'spots': [climb(n, left[n], winner == n) for n in (0, 1)],
    'winner': winner,
    'day': day,
    'last': rows[-1] if rows else None,
    'one_match': winner is None and min(left) <= BEST_OF,
  }


###############################################################################
# The dinner
###############################################################################
PLACE = 'Tsuru Japanese Pub & Grill'
ADDRESS = 'Χρυσοστόμου Σμύρνης 1-3'
PLACE_URL = 'https://maps.app.goo.gl/T2tewz9BKyi8PVfN7'

# What two people could have: (how many, what, the price of one in euros), from the
# menu that the place has online for deliveries, in December 2026.
ORDER = (
  (1, 'Edamame', 7),
  (1, 'King Shrimp', 11),
  (1, 'King Shrimp Tempura Roll', 13),
  (1, 'Tsuru Roll', 14),
  (1, 'Fresh Salmon Roll', 12),
  (2, 'Nigiri Shrimp', 3),
  (1, 'Sashimi Salmon', 8),
  (1, 'Sashimi Tuna', 8),
  (1, 'Dubao', 10),
  (1, 'Sake, Sho Chiku Bai', 9),
)


def bill():
  return sum(many * price for many, _, price in ORDER)
