"""The numbers of a slip (slips.py): how likely each of two players is to win their next
match, what goes in against the euros that somebody puts on one of them, and which match
decides it. Everything here is plain numbers, so the tests check that it's fair without a
datastore."""

from datetime import timedelta

import bet_places
import rating

START = 10  # euros, until whoever starts says something else
LIMIT = bet_places.LIMIT  # nobody puts in more, as with the dinner of a bet
CLOSE = 5  # closer to 50% than this, and neither of the two is an underdog
WAIT_DAYS = 14  # a slip waits for the match this long
SHORTEST = timedelta(minutes=20)  # nobody plays a match and logs it sooner than this


def chance(elo, other_elo):
  """Of winning the next match. The Elo knows the chance for one set, and our matches are
  sometimes one set and sometimes the best of three: halfway between the two.

  Tried on the 494 matches that had a winner until December 2026, with 100 € on the table:
  whoever put their money on the favorite every single time would be up 21 cents a match.
  With the chance of one set it would be 3.90 €, and with the best of three they would lose
  3.44 €."""
  one_set = rating.probability(other_elo, elo)
  best_of_three = one_set**2 * (3 - 2 * one_set)
  return (one_set + best_of_three) / 2


def percents(elo, other_elo):
  """The chances of the two, in whole numbers: the euros come out of what everybody sees."""
  first = min(99, max(1, round(100 * chance(elo, other_elo))))
  return [first, 100 - first]


def against(euros, percent):
  """What goes in on the other side of so many euros on somebody with this chance: 20 €
  against 10 € on 33%. Over time neither side is ahead. smash.ts does the same sum."""
  return max(1, (2 * euros * (100 - percent) + percent) // (2 * percent))


def most(percent):
  """The most euros on somebody with this chance, for neither side to put in more than the
  LIMIT."""
  return max(euros for euros in range(1, LIMIT + 1) if against(euros, percent) <= LIMIT)


def is_underdog(percent):
  return percent < 50 - CLOSE


def last_day(at, day_of):
  """Until when a slip waits for the match, from the moment of the yes. day_of: the day of a
  moment here."""
  return day_of(at) + timedelta(WAIT_DAYS)


def decider(at, matches, day_of):
  """The match that decides a slip, or None while there is none: the first that the two
  played since the yes. matches: all of theirs, oldest first."""
  first, last = day_of(at), last_day(at, day_of)
  return next((m for m in matches if at < m.created and first <= m.date <= last), None)


def is_early(match, at):
  """Whether the two were on court already at that moment: it was logged too soon after."""
  return match.created <= at + SHORTEST
