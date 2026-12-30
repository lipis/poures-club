"""What the next match can end (Lipis, 2026-12-30: "current status for the bets, if we might
have a winner in the next match and keep the momentum going"): a bet whose last sets fit in
one match, and a Slam or the Finals when only the final is left. From then until it is settled
Poures TV has a red light on in its corner (control/tv_programme.py), and every evening a show
that builds up to it (control/tv_shows.py)."""

import collections

import bets
import slam_store
import slams

# players: the two who play it. bet: a bets.One, or None. slam: the Slam, or None.
Point = collections.namedtuple('Point', 'players bet slam', defaults=(None, None))
# A Slam that is being played. rounds: slam_store.bracket(). left: the matches that can be
# played now, [(the round it is in, the slot)].
Cup = collections.namedtuple('Cup', 'slam rounds left')


def bets_on():
  """Every bet that is on, the ones that are closest to their end first."""
  found = [shown for shown in bets.everything() if shown.stage == 'on']
  return sorted(found, key=lambda shown: sorted(shown.now['left']))


def cups_on():
  """The Finals before a Slam."""
  found = []
  for slam_db in (slam_store.running_finals(), slam_store.running()):
    if slam_db and slam_db.status == 'playing':
      rounds = slam_store.bracket(slam_db)
      left = [
        (n, slot)
        for n, slots in enumerate(rounds)
        for slot in slots
        if slot['state'] in slams.OPEN_STATES
      ]
      found.append(Cup(slam_db, rounds, left))
  return found


def is_last(cup):
  """Whether the only match that is left is the final."""
  return slams.final(cup.rounds)['state'] in slams.OPEN_STATES


def points(sees_bets=True):
  """A cup comes before a dinner. sees_bets: bets.can_see() of whoever looks."""
  found = []
  for cup in filter(is_last, cups_on()):
    final = slams.final(cup.rounds)
    people = slam_store.people([final['a'], final['b']])
    found.append(Point([people[final['a']], people[final['b']]], slam=cup.slam))
  if sees_bets:
    found += [Point(shown.players, bet=shown) for shown in bets_on() if shown.now['one_match']]
  return found
