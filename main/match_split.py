# coding: utf-8
"""Split a match that is longer than best of five into matches that fit.

Pure helpers, free of App Engine imports so they can be unit tested.

We always play best of five at most: whoever wins 3 sets wins the match, so
a single match can't have more than 3 sets for one player or more than 5
sets in all. Some old entries are a whole day logged as one match (5-3,
6-2...). They can be split into several matches on the same day with the
same total of sets each, and the Elo stays exactly the same because every
set counts on its own and every match of a day is rated with the Elo of the
start of the day.
"""

MAX_SETS = 3  # sets to win a best of five


def fits(sets1, sets2):
  """True if a sets1-sets2 score can be one best of five match."""
  if sets1 < 0 or sets2 < 0 or sets1 + sets2 == 0:
    return False
  if max(sets1, sets2) > MAX_SETS:
    return False
  return not (sets1 == MAX_SETS and sets2 == MAX_SETS)


def too_long(sets1, sets2):
  """True if the score is more than one best of five match."""
  sets1, sets2 = sets1 or 0, sets2 or 0
  return sets1 + sets2 > 0 and not fits(sets1, sets2)


def min_parts(sets1, sets2):
  """The fewest best of five matches that can hold sets1-sets2."""
  if not too_long(sets1, sets2):
    return 1
  parts = 2
  while not _splits(sets1, sets2, parts, (MAX_SETS, MAX_SETS + 1)):
    parts += 1
  return parts


def _splits(sets1, sets2, parts, upper):
  """Every way to split sets1-sets2 in exactly `parts` scores that fit,
  as lists ordered from the biggest score down (so no duplicates)."""
  if parts == 0:
    return [[]] if sets1 == sets2 == 0 else []
  # Too many sets left for what the remaining parts can hold.
  if sets1 > MAX_SETS * parts or sets2 > MAX_SETS * parts or sets1 + sets2 > 5 * parts:
    return []
  result = []
  for a in range(min(sets1, MAX_SETS), -1, -1):
    for b in range(min(sets2, MAX_SETS), -1, -1):
      if not fits(a, b) or (a, b) > upper:
        continue
      for rest in _splits(sets1 - a, sets2 - b, parts - 1, (a, b)):
        result.append([(a, b)] + rest)
  return result


def _score(split, sets1, sets2):
  """Lower is more likely. Prefer no part won by the overall loser, then
  more finished matches (someone got to 3), then even margins. For a draw
  even margins come first (4-4 is more likely 2-2 + 2-2 than 3-1 + 1-3)."""
  if sets1 > sets2:
    flips = sum(1 for a, b in split if b > a)
  elif sets2 > sets1:
    flips = sum(1 for a, b in split if a > b)
  else:
    flips = 0
  finished = sum(1 for a, b in split if max(a, b) == MAX_SETS)
  margins = [a - b for a, b in split]
  spread = max(margins) - min(margins)
  if sets1 == sets2:
    return (flips, spread, -finished)
  return (flips, -finished, spread)


def options(sets1, sets2):
  """Every sensible split of a too long match, the most likely first.

  Each option is a list of (sets1, sets2) scores, finished matches first,
  that add up to sets1-sets2 and use the fewest matches possible. A match
  that already fits returns []."""
  sets1, sets2 = sets1 or 0, sets2 or 0
  if not too_long(sets1, sets2):
    return []
  splits = _splits(sets1, sets2, min_parts(sets1, sets2), (MAX_SETS, MAX_SETS + 1))
  return sorted(splits, key=lambda split: (_score(split, sets1, sets2), [(-a, -b) for a, b in split]))


def suggest(sets1, sets2):
  """The most likely split, or [] if the match already fits."""
  found = options(sets1, sets2)
  return found[0] if found else []


def label(split):
  return ' + '.join('%d-%d' % part for part in split)


def parse(value):
  """'3-2+2-1' -> [(3, 2), (2, 1)]; None if it can't be read."""
  try:
    split = []
    for part in value.replace(' ', '').split('+'):
      a, b = part.split('-')
      split.append((int(a), int(b)))
    return split
  except (AttributeError, ValueError):
    return None
