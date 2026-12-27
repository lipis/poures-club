"""The euros of a slip (slips.py): what each side puts in, what a comeback is worth, and
what was played too early to count. Everything here is plain numbers, so the tests check
that it's fair without a datastore."""

from datetime import timedelta

import bet_places

POT = bet_places.LIMIT  # on the table, always: a dinner for two
SHORTEST = timedelta(minutes=20)  # nobody plays a match and logs it sooner than this
WAIT_DAYS = 60  # what is on a match and not on a bet waits for it this long


def prices(chance):
  """What it costs to be with each of the two, in euros. chance: of the first to win."""
  first = min(POT - 1, max(1, round(POT * chance)))
  return [first, POT - first]


def comeback(owed, cost):
  """(less, more): how much less somebody owes if their player wins this time, and how much
  more if not, with a player of that price. None when they owe the whole dinner already.

  They get back what the other side puts in, up to all of it, and put in their own price
  for it. But nobody ever owes more than the POT, and with a favorite that is a little on
  the side of whoever is behind: being fair to the cent, one of 80 € that lost would get
  back 5 € for a win, which is no comeback."""
  if owed >= POT:
    return None
  less = min(owed, POT - cost)
  return less, min(POT - owed, max(1, round(less * cost / (POT - cost))))


def had_started(match, at, day_of):
  """Whether a match that was logged after this moment had started before it: it is from an
  earlier day, or it came in too soon. day_of: the day of a moment here."""
  return at < match.created and (match.date < day_of(at) or match.created <= at + SHORTEST)


def next_match(at, matches, day_of):
  """The match that decides what is on the next one since this moment, or None. matches: the
  ones of the two with a winner, oldest first."""
  last = at + timedelta(WAIT_DAYS)
  return next(
    (m for m in matches if at < m.created <= last and not had_started(m, at, day_of)), None
  )
