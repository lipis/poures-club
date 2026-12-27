"""The euros of a slip (slips.py): what each side puts in, which match decides it, and
what a comeback is worth. Everything here is plain numbers, so the tests check that it's
fair without a datastore."""

from datetime import timedelta

import bet_places
import rating

POT = bet_places.LIMIT  # on the table, always: a dinner for two
WAIT_DAYS = 60  # a match that hasn't come by then decides nothing
SHORTEST = timedelta(minutes=20)  # nobody plays a match and logs it sooner than this


def chance(elo, other_elo):
  """Of winning the next match. The Elo knows the chance for one set, and our matches are
  sometimes one set and sometimes the best of three: halfway between the two.

  Tried on the 494 matches that had a winner until December 2026: whoever put their money
  on the favorite every single time would be up 21 cents a match. With the chance of one
  set it would be 3.90 €, and with the best of three they would lose 3.44 €."""
  one_set = rating.probability(other_elo, elo)
  best_of_three = one_set**2 * (3 - 2 * one_set)
  return (one_set + best_of_three) / 2


def price(elo, other_elo):
  """What it costs to be with a player, in euros. The other side puts in the rest."""
  return min(POT - 1, max(1, round(POT * chance(elo, other_elo))))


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


def ends(at):
  """Until when a match can decide what was put in at this moment."""
  return at + timedelta(WAIT_DAYS)


def deciders(starts, matches, day_of):
  """Which match decides each go of a slip, or None. starts: when each one was agreed.
  matches: the ones of the two with a winner, oldest first. Whatever was played before the
  yes doesn't count, also when it is logged after it, and one that is logged right after
  the yes had started before it. day_of: the day of a moment here."""
  found, left = [], list(matches)
  for at in starts:
    decider = next(
      (m for m in left if at + SHORTEST < m.created <= ends(at) and m.date >= day_of(at)),
      None,
    )
    if decider:
      left = left[left.index(decider) + 1 :]
    found.append(decider)
  return found
