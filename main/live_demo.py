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
import seasons

# Where it can be: the final of the Poures Finals, or of a Slam that looks like each of the
# real ones (seasons.py, LOOKS), on the surface that it has. '' is the normal court.
COURTS = {
  '': None,
  seasons.FINALS: seasons.HARD,
  'melbourne': seasons.HARD,
  'paris': seasons.CLAY,
  'london': seasons.GRASS,
  'new-york': seasons.HARD,
}
SERVE_EDGE = 0.07  # what the serve adds to the chance of a point

# Seconds: how long things take in a match that plays itself, a good deal
# quicker than for real.
RALLY = (2, 9)
BETWEEN = (4, 8)
REST = {'ends': 14, 'set': 24}


def play(start, chance=0.5, seed=1, actions=()):
  """The taps of a whole match, point by point, from `start`. With `actions`, the rest of
  the match that has these already. `chance` is side 0's chance to win a set."""
  dice = random.Random(seed)
  point = live_score.point_chance(chance)
  score, actions, now = live_score.replay(actions), list(actions), start

  def tap(kind, **values):
    action = dict(values, n=len(actions) + 1, kind=kind, at=live_score.stamp(now), by='')
    actions.append(action)
    score.apply(action)

  if score.server is None:
    tap(live_score.SERVE, side=dice.randrange(2), left=score.left)
  while score.winner is None:
    now += timedelta(seconds=dice.randint(*BETWEEN) + dice.randint(*RALLY))
    if score.pause:
      now += timedelta(seconds=REST[score.pause['kind']])
    mine = point + (SERVE_EDGE if score.serving == 0 else -SERVE_EDGE)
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


def match_of(sets, start, seed=1):
  """The first match from this seed on that comes to these sets, [side 0's, side 1's], and it
  stops there: the points of a result that has none (score_replay.py)."""
  for number in itertools.count(seed):
    score, actions = live_score.Score(), play(start, seed=number)
    for count, action in enumerate(actions, 1):
      score.apply(action)
      if score.sets_won == list(sets):
        return actions[:count]
