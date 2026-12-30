"""The numbers of a slip (slips.py): what goes in against the euros that somebody puts on one
of the two of a match, and which match decides the older ones. Everything here is plain
numbers, so the tests check that it's fair without a datastore. The chances themselves come
from the live score (live_score.win_chance())."""

from datetime import timedelta

import bet_places

START = 10  # euros, until whoever starts says something else
LIMIT = bet_places.LIMIT  # nobody puts in more, as with the dinner of a bet
CLOSE = 5  # closer to 50% than this, and neither of the two is an underdog
SURE = 5  # with less than this, or as close to 100%, the match is as good as over
# Until when in a match somebody can still bet, as the owner of Stoixismash says: the middle of
# the first set, its end, or for as long as is_open() says.
HALF, SET, MATCH = UNTIL = ('half', 'set', 'match')
HALF_GAMES = 6  # the middle of a set
WAIT_DAYS = 14  # a slip on the next match waits for it this long
SHORTEST = timedelta(minutes=20)  # nobody plays a match and logs it sooner than this


def is_open(percent):
  """Whether there is still something to bet on."""
  return SURE <= percent <= 100 - SURE


def is_in_time(until, sets, games):
  """Whether a match with so many sets over, and so many games in the one they play, is still
  early enough for a bet."""
  return until == MATCH or not sets and (until == SET or games < HALF_GAMES)


def against(euros, percent):
  """What goes in on the other side of so many euros on somebody with this chance: 20 €
  against 10 € on 33%. Over time neither side is ahead. smash.ts does the same sum."""
  return max(1, (2 * euros * (100 - percent) + percent) // (2 * percent))


def most(percent):
  """The most euros on somebody with this chance, for neither side to put in more than the
  LIMIT."""
  return max(euros for euros in range(1, LIMIT + 1) if against(euros, percent) <= LIMIT)


def both(euros, percent):
  """What the two put in, when so many euros go on somebody with this chance: fewer when it
  would take somebody over the LIMIT."""
  euros = min(euros, most(percent))
  return euros, against(euros, percent)


def is_underdog(percent):
  return percent < 50 - CLOSE


def last_day(at, day_of):
  """Until when a slip on the next match waits for it, from the moment of the yes. day_of: the day of a
  moment here."""
  return day_of(at) + timedelta(WAIT_DAYS)


def decider(at, matches, day_of):
  """The match that decides a slip on the next one, or None while there is none: the first that the two
  played since the yes. matches: all of theirs, oldest first."""
  first, last = day_of(at), last_day(at, day_of)
  return next((m for m in matches if at < m.created and first <= m.date <= last), None)


def is_early(match, at):
  """Whether the two were on court already at that moment: it was logged too soon after."""
  return match.created <= at + SHORTEST
