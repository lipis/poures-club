"""A poker night on Poures TV, for whoever can't be at its table: New York, in the first
years of the 2000s. What is on at which moment is worked out here, from the clock and from
what the table taps. Plain module: no App Engine imports.

The night has five acts (ACTS). An hour before midnight the channel is in Times Square,
where a clock counts down. At midnight the old year goes out and the new one comes on, in
about a minute. From there on it is the programme of those years, its ads and its papers
(poker_press.py), until the first chips are on the table. Then a taxi takes everybody to the
cellar under a pub, and they see the game, until the last one has gone home.

Those who watch have no buttons that do anything to the game, and nothing here has an amount
of money in it: only who sits down, who takes more chips, who is out. Everybody at the table
is one of the characters (poker_cast.py), for every viewer: a TV can hang on a wall. They sit
at two final tables, the heroes at one and the villains at the other (sides()), and the chips in
front of them are a drawing that nobody can count money in (stacks()).

Their host starts it. From that button on there are ten minutes on every screen (COUNT): a big
clock, everybody who is expected and what the odds are on each of them, and at zero the
announcer (announcer.py).

The clock is the only thing that moves it on. So whoever opens the page finds what everybody
else sees at that moment, and nothing runs in the background."""

from collections import Counter
from collections import namedtuple
from datetime import timedelta
import hashlib
import statistics

import poker
import poker_tour

# What is on, in the order of the night.
SQUARE, CHANGE, SPOTS, ROOM, OVER = ACTS = ('square', 'change', 'spots', 'room', 'over')
# The ten minutes from the button of the host to the first hand, whenever they press it. They
# are a part of the room: from there on it is all about this night.
COUNT = 'count'

EVE = timedelta(hours=1)  # the square, before midnight
CLOSE = timedelta(seconds=60)  # and from here on the potato comes down its pole
CLUBS = timedelta(
  seconds=120
)  # before that it goes round all of the clubs (control/tv_new_year.py)
MINUTE = timedelta(seconds=78)  # the change of the year, with its show
LATE = timedelta(hours=3)  # after the hour of the start nobody comes any more
AFTER = timedelta(hours=14)  # the end stays on until everybody is awake
NIGHT = timedelta(hours=8)  # a first hand so long after midnight is still this night's
LEAD = timedelta(minutes=75)  # the programme before one of another day

# The heat: how many of the five stars are lit. The bigger the game gets, the closer they
# are, and nobody has to say how big it is.
STARS = 5


Times = namedtuple('Times', 'midnight starts')


def act_at(now, times, status, closed=None, is_called=False):
  """What is on at this moment, None when nothing of it is. status: of the night. is_called:
  its host has pressed the button, and times.starts is the end of the countdown."""
  if times.midnight <= now < times.midnight + MINUTE:
    return CHANGE
  if status == 'live':
    return ROOM
  if status == 'closed':
    return OVER if closed and closed <= now < closed + AFTER else None
  if is_called and not times.midnight - CLUBS <= now < times.midnight:
    return COUNT  # the old year has its own last minutes
  if times.midnight - EVE <= now < times.midnight:
    return SQUARE
  return SPOTS if first_spot(times) <= now < times.starts + LATE else None


def showtime(now, midnight, wait, show):
  """When the announcer comes on, for a host who presses the button now: after `wait`, unless he
  would talk over the change of the year. show: how long he does."""
  at, over = now + wait, midnight + MINUTE
  return over if midnight - CLUBS - show < at < over else at


def first_spot(times):
  """When the programme before the game begins: right after the change of the year, unless
  the game is on another day."""
  is_tonight = timedelta(0) <= times.starts - times.midnight <= NIGHT
  return times.midnight + MINUTE if is_tonight else times.starts - LEAD


###############################################################################
# The room
###############################################################################
# What a tap of the table looks like from outside.
SITS, AGAIN, MORE, BUSTED, LEAVES = 'sits', 'again', 'more', 'busted', 'leaves'
OUTS = (poker.OUT, poker_tour.BUST)
WORDS = {
  SITS: 'SITS DOWN',
  AGAIN: 'IS BACK',
  MORE: 'MORE CHIPS',
  BUSTED: 'MASHED',
  LEAVES: 'GOES HOME',
}

Event = namedtuple('Event', 'n at what who')
# bullets: how many times they went for more chips. since: when that was, or when they left.
Seat = namedtuple('Seat', 'who state bullets since')


def events(actions):
  """What happened at the table so far, the oldest first."""
  found, seen, playing = [], set(), set()
  for action in poker.live(actions):
    who, at = action['player'], poker.parse_time(action['at'])
    if action['kind'] in OUTS:
      what = LEAVES if action.get('cents') else BUSTED
      playing.discard(who)
    else:
      what = MORE if who in playing else AGAIN if who in seen else SITS
      playing.add(who)
      seen.add(who)
    found.append(Event(action['n'], at, what, who))
  return found


def seats(players, actions):
  """Everybody who has sat down so far, as they did: 'in' or 'out', and those who said that
  they come and haven't put a chip down yet, 'due'."""
  found = {}
  for event in events(actions):
    was = found.get(event.who)
    if event.what in (BUSTED, LEAVES):
      found[event.who] = Seat(event.who, 'out', was.bullets if was else 1, event.at)
    else:
      found[event.who] = Seat(event.who, 'in', (was.bullets if was else 0) + 1, event.at)
  due = [
    Seat(player['id'], 'due', 0, None) for player in players or [] if player['id'] not in found
  ]
  return list(found.values()) + due


def heat(actions):
  """How many stars are lit: one for the game itself, and one more each time that half of
  the first chips came in again."""
  taken = [event.what for event in events(actions)]
  first = taken.count(SITS)
  if not first:
    return 0
  more = taken.count(MORE) + taken.count(AGAIN)
  return min(STARS, 1 + int(2 * more / first))


def champion(players, actions):
  """Who went home with the most, once nobody is left. None when all of them are even."""
  lines = poker.ledger(players, actions)
  if not lines or any(line['playing'] for line in lines.values()):
    return None
  best = max(lines, key=lambda who: lines[who]['net'])
  return best if lines[best]['net'] > 0 else None


# There are two final tables, one for the heroes (poker_heroes.py) and one for the villains, as
# soon as there is somebody to sit next to at both of them.
HEROES, VILLAINS = 'heroes', 'villains'
TWO_TABLES = 4


def sides(players):
  """{player id: HEROES or VILLAINS}. On a night with more than one table it is the one that
  they really sit at, and else it is one here and one there, in the order that they said that
  they come. So nobody changes sides because somebody else sits down."""
  players = players or []
  if len(players) < TWO_TABLES:
    return {player['id']: HEROES for player in players}
  tables = {player['id']: poker.table_of(player.get('seat')) for player in players}
  sizes = Counter(table for table in tables.values() if table)
  if len(sizes) < 2:
    return {player['id']: (HEROES, VILLAINS)[n % 2] for n, player in enumerate(players)}
  for who, table in tables.items():
    if not table:  # no seat yet: where there are the fewest
      tables[who] = min(sizes, key=lambda one: (sizes[one], one))
      sizes[tables[who]] += 1
  return {who: (HEROES, VILLAINS)[(table - 1) % 2] for who, table in tables.items()}


# Chips in the stack of whoever has the usual first chips in front of them, and in the tallest.
USUAL, TALLEST = 10, 24


def stacks(actions):
  """{player id: how many chips there are in the drawing of their stack}, of whoever is still
  at the table. It is as tall as what they sat down with and what they took since, next to what
  most of them began with. So it says who has more, and never how much: no chip is worth
  anything, and nobody can tell what the usual one is."""
  brought, first = {}, []
  for action in poker.live(actions):
    # In a tournament it is the chips that they got, and not what they paid for them.
    who, cents = action['player'], action.get('chips') or action.get('cents')
    if action['kind'] in OUTS:
      brought.pop(who, None)
      continue
    if who not in brought:
      first.append(cents)
    brought[who] = brought.get(who, 0) + cents
  usual = statistics.median(first) if first else 0
  return {
    who: min(TALLEST, max(1, round(USUAL * cents / usual))) if usual else 1
    for who, cents in brought.items()
  }


###############################################################################
# The line
###############################################################################
# The way they write it on a board: what you get for what you put.
FRACTIONS = [
  (0.60, '1/2'), (0.52, '4/5'), (0.46, 'EVENS'), (0.38, '6/4'), (0.31, '2/1'), (0.27, '5/2'),
  (0.22, '3/1'), (0.18, '4/1'), (0.15, '5/1'), (0.12, '7/1'), (0.095, '9/1'), (0.075, '12/1'),
  (0.055, '16/1'), (0.04, '20/1'), (0.028, '33/1'), (0.018, '50/1'), (0, '100/1'),
]  # fmt: skip


def line(table, elos, now, start=None):
  """{who: '7/1'}, what it pays that they are the one who goes home with the most. Out of
  their Elo, of how often they have been back for more chips, and of who is still there.
  It is the only number here that nobody has to believe."""
  weights = {}
  for seat in table:
    if seat.state == 'out':
      continue
    elo = elos.get(seat.who) or 1500
    weights[seat.who] = 10 ** ((elo - 1500) / 400) * 0.82 ** max(0, seat.bullets - 1)
  total = sum(weights.values())
  return {
    who: next(text for least, text in FRACTIONS if weight / total >= least)
    for who, weight in weights.items()
  }


###############################################################################
# Luck that is the same for everybody
###############################################################################
def luck(*what):
  """A number from 0 to 1 that is always the same for the same things."""
  text = ' '.join(str(one) for one in what)
  return int.from_bytes(hashlib.sha256(text.encode()).digest()[:6]) / 2**48
