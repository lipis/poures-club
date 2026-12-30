"""Where a route begins is most often somebody's door, and no map has to say which one.
Every file with routes goes through hide() before it is saved: those of my_runs.py, road.py
and duo.py.

A door is a place where two or more routes begin or end: one that comes back to where it
began is enough. Around it goes a circle, and a route has nothing in the circles of its
own two doors. Its line begins a little into the road, and the pen is lifted whenever it
comes by the door again. The door is never in the middle of its circle, but some way off,
to a side that only the site knows (its secret key).

One door has one circle, always the same, and an end has one door, the nearest. Whoever saw
two circles for one place would know that it is where they meet. So a file keeps the
`squares` of the map that its doors are in, for when more routes come (road.py, my_runs.py).

What stays as it was:

- A route that only passes by. It says nothing about who lives there.
- Where a race of 42 km begins, as the whole town knows it: alone it makes no door. When
  other routes begin there too, it is like all of them.
- The laps of a running track, a place that hardly any route ever leaves. They only lose
  their first and their last bit.

So a row may have two routes. `path` is for the maps, in pieces with a space between them
(my_runs.pieces()). `exact` is all of it, when there is more: only for counting, and it
never leaves the site. `seen` is how many metres of it are on the map (my_runs.counted()).
"""

import collections
import hashlib
import hmac
import itertools
import math

import my_runs

# Goes up with every change to what hide() does: then it goes through every file again.
EDITION = 2

CIRCLE = 300  # metres: how far around its middle there is nothing
ASIDE = 75, 150  # metres: how far from there the door is, at least and at most
PLACE = CIRCLE - ASIDE[1]  # ends as near to each other as this are at one door
ENDS = 2  # that make a door

# A running track: so many routes have an end there, and this much of them never goes any
# further away.
LAPS = 10
STAY = 0.9
AWAY = 2 * CIRCLE

DEGREE = 111195  # metres, from south to north


def metres(one, two):
  """Between two spots that are not too far from each other."""
  squeeze = math.cos(math.radians(one[0]))
  return DEGREE * math.hypot(one[0] - two[0], (one[1] - two[1]) * squeeze)


def length(route):
  return sum(metres(one, two) for one, two in zip(route, route[1:]))


def doors(ends, known=()):
  """Every place with ENDS or more of them: {the square of the map with the most: where the
  door is}. The busiest one takes all the ends around it, and so on. The `known` squares, of
  the last time, come before all the others, and one end is enough for them."""
  ends, known = [('%.3f %.3f' % end, end) for end in ends], list(known)
  found = {}
  while ends:
    enough = 1 if known else ENDS
    if known:
      square = known.pop(0)
    else:
      [(square, _)] = collections.Counter(square for square, _ in ends).most_common(1)
    there = [end for where, end in ends if where == square] or [tuple(map(float, square.split()))]
    door = tuple(sum(values) / len(there) for values in zip(*there))
    left = [row for row in ends if row[0] != square and metres(door, row[1]) >= PLACE]
    if len(ends) - len(left) >= enough:
      found[square] = door
    ends = left
  return found


def circle(square, door, secret):
  """The middle of the circle around a door."""
  told = hmac.new(secret, square.encode(), hashlib.sha256).digest()
  turn, far = (int.from_bytes(told[at : at + 4]) / 2**32 for at in (0, 4))
  far = (ASIDE[0] + far * (ASIDE[1] - ASIDE[0])) / DEGREE
  north, east = far * math.cos(2 * math.pi * turn), far * math.sin(2 * math.pi * turn)
  return door[0] + north, door[1] + east / math.cos(math.radians(door[0]))


def own(route, circles):
  """The middles of the circles that its two ends are in, of {square: (door, middle)}."""
  far, found = (CIRCLE + ASIDE[1]) / DEGREE, []
  for end in (route[0], route[-1]):
    near = [row for row in circles.values() if abs(row[0][0] - end[0]) < far]
    if near:
      _, middle = min(near, key=lambda row: metres(row[0], end))
      if is_in(end, [middle]) and middle not in found:
        found.append(middle)
  return found


def is_in(spot, middles):
  return any(metres(middle, spot) < CIRCLE for middle in middles)


def lift(route, hidden):
  """A route in pieces, without the spots that are hidden()."""
  pieces = (list(some) for off, some in itertools.groupby(route, hidden) if not off)
  return [piece for piece in pieces if len(piece) > 1]


def without(line, hidden):
  """A line of an SVG path without the spots, (x, y), that are hidden(). It goes straight
  over a gap, as the drawing of such a long road is too small to show one."""
  spots = [spot for spot in line[1:].split() if not hidden(tuple(map(float, spot.split(','))))]
  return 'M' + ' '.join(spots) if spots else ''


def shorter(route, meters):
  """A route without so many metres at each end."""
  for _ in range(2):
    left = meters
    while len(route) > 1 and left > 0:
      left -= metres(*route[:2])
      route = route[1:]
    route = route[::-1]
  return route


def show(row, routes):
  """Only these pieces of its route are on the maps from now on."""
  routes = [route for route in routes if len(route) > 1]
  row['path'] = ' '.join(map(my_runs.encode, routes))
  row['seen'] = round(sum(map(length, routes)))


def whole(rows):
  """The rows as they were before hide()."""
  for row in rows:
    row['path'] = row.pop('exact', row['path'])
    row.pop('seen', None)


def hide(runs, rides, secret, squares=()):
  """Gives every row the path that a map may have, and returns the circles: {square: (door,
  middle)}. It can go through the same rows again, with more of them and with the `squares`
  of the last time."""
  found, ends = [], []
  whole(runs)
  whole(rides)
  for rows, on_foot in ((runs, True), (rides, False)):
    for row in rows:
      route = my_runs.decode(row['path'])
      if len(route) < 2:
        continue
      found.append((row, route[0], route[-1]))
      if not on_foot or not my_runs.MARATHON <= row['m'] < my_runs.ULTRA:
        ends += [route[0], route[-1]]
  circles = {
    square: (door, circle(square, door, secret)) for square, door in doors(ends, squares).items()
  }
  visits, stays, laps = collections.Counter(), collections.Counter(), []
  for row, *both in found:
    middles = own(both, circles)
    if not middles:
      continue
    row['exact'] = row['path']
    route = my_runs.exact(row)
    show(row, lift(route, lambda spot, middles=middles: is_in(spot, middles)))
    here = [middle for middle in middles if all(metres(middle, spot) < AWAY for spot in route)]
    visits.update(middles)
    stays.update(here)
    if here:
      laps.append((row, middles))
  tracks = {middle for middle, n in visits.items() if n >= LAPS and stays[middle] >= STAY * n}
  for row, middles in laps:
    if tracks.issuperset(middles):
      show(row, [shorter(my_runs.exact(row), CIRCLE)])
  return circles
