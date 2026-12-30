"""A game inside the night on Poures TV (poker_tv.py), for whoever finds it. Plain module:
no App Engine imports.

Now and then the owner of the room is somewhere in the picture, for a minute, with a
cookie. Whoever taps him gets a question about what the table does next, and says da or
nyet. The table answers it a little later, without knowing that anybody has asked. When
most of them were right the house has won the cookie, and otherwise the table has.

It is only for those who watch. Nobody at the table hears of it, no page of the night has a
word about it, and nothing on the site says that it is there."""

from collections import namedtuple
from datetime import timedelta

import poker_tv

SEEN = timedelta(seconds=75)  # how long he stays
EATS = timedelta(minutes=10)  # and how long the table has to answer
FIRST = timedelta(minutes=6)  # from the first chips to the first cookie
APART = timedelta(minutes=16)  # from one to the next
LOOSE = timedelta(minutes=5)  # and up to so much later
EARLY = timedelta(minutes=14)  # after midnight, before the game
GRACE = timedelta(minutes=5)  # on time, for people who play poker

# What he asks. START: whether they begin on time. MORE: whether anybody takes chips.
# GONE: whether anybody is out.
START, MORE, GONE = 'start', 'more', 'gone'
DA, NYET = 'da', 'nyet'
# Where he may be: in the square, and in the room.
OUTSIDE = ('crowd',)
INSIDE = ('tree', 'fridge', 'stairs', 'set', 'crates')

Round = namedtuple('Round', 'n asks place opens shuts ends')


def rounds(night, times, began, now, pace=1):
  """Every cookie so far, and the one that is out now. night: what it is told apart by.
  began: when the first chips came on the table. pace: how much faster than life."""
  found = []

  def add(asks, places, opens, ends=None):
    n = len(found)
    place = places[int(poker_tv.luck(night, 'place', n) * len(places))]
    shuts = opens + SEEN / min(pace, 6)
    found.append(Round(n, asks, place, opens, shuts, ends or shuts + EATS / pace))

  early = times.midnight + EARLY / pace
  if early + SEEN < times.starts and early <= now:
    add(START, OUTSIDE, early, times.starts + GRACE / pace)
  opens = began + FIRST / pace if began else None
  while opens and opens <= now:
    late = opens - began > timedelta(hours=2) / pace
    add(GONE if late and len(found) % 2 else MORE, INSIDE, opens)
    opens += (APART + LOOSE * poker_tv.luck(night, 'later', len(found))) / pace
  return found


def answer(one, events, began, now):
  """What the table said to it: DA or NYET, None while it may still say something."""
  if one.asks == START:
    if began and began <= one.ends:
      return DA
  else:
    ways = (poker_tv.BUSTED, poker_tv.LEAVES)
    ours = [event for event in events if (event.what in ways) == (one.asks == GONE)]
    if any(one.shuts < event.at <= one.ends for event in ours):
      return DA
  return NYET if now > one.ends else None


def score(found, picks, events, began, now):
  """(cookies of the house, cookies of the table). picks: {round: {who: DA or NYET}}. One
  that nobody found is nobody's: he eats it himself."""
  house = table = 0
  for one in found:
    said = list((picks.get(str(one.n)) or {}).values())
    true = answer(one, events, began, now)
    if not said or not true:
      continue
    if said.count(true) * 2 > len(said):
      house += 1
    else:
      table += 1
  return house, table
