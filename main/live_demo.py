"""A live match that plays itself, to see the broadcast without a court.

All of its taps are made at once, the later ones with a time that hasn't come
yet, and live_score.replay() leaves out whatever is still in the future. So it
needs nothing that runs in the background: whoever opens the page sees the
match as far as it has got. Plain module: no App Engine imports.
"""

from datetime import timedelta
import itertools
import random

import live_score

FIRST_SERVE_IN = 0.64
SECOND_SERVE_IN = 0.9
ACE = 0.09  # of the first serves that are in
SERVE_EDGE = 0.06  # what the serve adds to the chance of a point

# Seconds: how long things take in a match that plays itself, a good deal
# quicker than for real.
RALLY = (2, 9)
BETWEEN = (4, 8)
REST = {'ends': 14, 'set': 24}


def play(start, chance=0.5, seed=1):
  """The taps of a whole match from `start`, with an umpire in the chair.
  `chance` is side 0's chance to win a set."""
  dice = random.Random(seed)
  point = live_score.point_chance(chance)
  score, actions, now = live_score.Score(), [], start

  def tap(kind, **values):
    action = dict(
      values, n=len(actions) + 1, kind=kind, at=live_score.stamp(now), by='', chair=True
    )
    actions.append(action)
    score.apply(action)

  tap(live_score.SERVE, side=dice.randrange(2), left=0)
  while score.winner is None:
    now += timedelta(seconds=dice.randint(*BETWEEN))
    if score.pause:
      now += timedelta(seconds=REST[score.pause['kind']])
    server = score.serving
    tap(live_score.PLAY)
    if dice.random() > (SECOND_SERVE_IN if score.faults else FIRST_SERVE_IN):
      now += timedelta(seconds=1)
      tap(live_score.FAULT)
      continue
    if not score.faults and dice.random() < ACE:
      now += timedelta(seconds=1)
      tap(live_score.POINT, side=server, ace=True)
      continue
    now += timedelta(seconds=dice.randint(*RALLY))
    mine = point + (SERVE_EDGE if server == 0 else -SERVE_EDGE)
    tap(live_score.POINT, side=0 if dice.random() < mine else 1)
  return actions


def good_match(start, chance=0.5, seed=1):
  """The first match from this seed on that is worth watching: three sets, a
  tie-break and a match point saved."""
  for number in itertools.count(seed):
    actions = play(start, chance, number)
    score = live_score.replay(actions)
    saved = sum(score.count['match_chances']) - sum(score.count['match_taken'])
    if len(score.sets) == 3 and saved and any(one['tiebreak'] for one in score.sets):
      return actions
