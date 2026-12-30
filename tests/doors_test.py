import copy
import json
import math
import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from my_runs_test import run

import doors
import my_runs

# All made up: a door in the middle of the sea.
HOME = (36.5, 18.5)
SECRET = b'made up'


def spot(north, east):
  """So many metres from the door."""
  squeeze = math.cos(math.radians(HOME[0]))
  return HOME[0] + north / doors.DEGREE, HOME[1] + east / doors.DEGREE / squeeze


def road(*corners, every=20):
  """A route through some spots, (metres north, metres east) of the door, with a point
  every so many metres."""
  points = [corners[0]]
  for (north, east), (up, right) in zip(corners, corners[1:]):
    steps = math.ceil(math.hypot(up - north, right - east) / every)
    for n in range(1, steps + 1):
      points.append((north + (up - north) * n / steps, east + (right - east) * n / steps))
  return [spot(*point) for point in points]


def a_run(id, *corners, m=0, **more):
  points = road(*corners)
  m = m or round(doors.length(points))
  return run(id, '2026-01-01', m, path=my_runs.encode(points), **more)


def loop(id, north, east, **more):
  """Out of the door, to there, a little further on and back."""
  return a_run(id, (0, 0), (north, east), (north + 500, east + 500), (0, 0), **more)


def nearest(row, place=HOME):
  """How near to a place its line comes, in metres."""
  return min(doors.metres(place, point) for point in my_runs.line(row))


class DoorsTest(unittest.TestCase):
  def test_a_line_begins_a_little_into_the_road(self):
    rows = [loop(1, 3000, 0), loop(2, 0, -4000), a_run(3, (0, 0), (-2000, 900))]
    paths = [row['path'] for row in rows]
    [(door, middle)] = doors.hide(rows, [], SECRET).values()
    self.assertLess(doors.metres(door, HOME), 5)
    for row, path in zip(rows, paths):
      [line] = my_runs.pieces(row)
      self.assertGreater(nearest(row), doors.PLACE - 5)
      # All the rest of the road is there, and the whole of it for whoever counts.
      self.assertEqual(row['exact'], path)
      gone = [point for point in my_runs.exact(row) if point not in line]
      self.assertTrue(all(doors.metres(middle, point) < doors.CIRCLE for point in gone))
      self.assertTrue(all(doors.metres(middle, point) >= doors.CIRCLE for point in line))
      self.assertAlmostEqual(row['seen'], doors.length(line), delta=1)
    # The last one doesn't come back, so its other end is where it was.
    self.assertEqual(my_runs.line(rows[2])[-1], my_runs.exact(rows[2])[-1])

  def test_the_door_is_not_in_the_middle(self):
    found = []
    for secret in (b'%d' % n for n in range(50)):
      [(_, middle)] = doors.hide([loop(1, 3000, 0), loop(2, 0, -4000)], [], secret).values()
      self.assertTrue(74 < doors.metres(HOME, middle) < 151)
      found.append(middle)
    # Another secret, another side of it: they are all around.
    self.assertEqual(len(set(found)), 50)
    for axis in (0, 1):
      sides = [middle[axis] > HOME[axis] for middle in found]
      self.assertTrue(10 < sum(sides) < 40)

  def test_a_door_has_one_circle(self):
    rows = [loop(1, 3000, 0), loop(2, 0, -4000)]
    [(_, middle)] = doors.hide(copy.deepcopy(rows), [], SECRET).values()
    # More routes don't move it, and neither do those that begin across the street.
    more = [loop(n, 1000 * n, 500) for n in range(3, 9)]
    more += [a_run(9, (20, 30), (2000, -900), (20, 30)), a_run(10, (0, 70), (2000, 900), (3, 60))]
    [(_, same)] = doors.hide(rows + more, [], SECRET).values()
    self.assertLess(doors.metres(middle, same), 15)

  def test_a_door_keeps_its_circle(self):
    first = [loop(1, 3000, 0), loop(2, 0, -4000)]
    circles = doors.hide(first, [], SECRET)
    [(square, (_, middle))] = circles.items()
    # From one week to the next most of them begin a bit further down the street.
    there = lambda n: a_run(n, (90, 60), (3000, 100 * n), (90, 60))
    rows = first + [there(n) for n in range(3, 9)]
    [other] = doors.hide(copy.deepcopy(rows), [], SECRET)
    self.assertNotEqual(other, square)
    [(same, (_, still))] = doors.hide(rows, [], SECRET, circles).items()
    self.assertEqual(same, square)
    self.assertLess(doors.metres(middle, still), 1)
    self.assertGreater(min(map(nearest, rows)), doors.PLACE - 5)
    self.assertTrue(all('exact' in row for row in rows))
    # Even when the first ones go, or all but one end.
    for left in (rows[2:], [a_run(9, (90, 60), (3000, 0))]):
      [(same, (_, still))] = doors.hide(left, [], SECRET, circles).items()
      self.assertEqual(same, square)
      self.assertLess(doors.metres(middle, still), 80)
      self.assertGreater(min(nearest(row, spot(90, 60)) for row in left), 50)
    # A door where nobody is any more is forgotten, and a new one comes after the old.
    far = [loop(n, 3000, 500 * n) for n in (10, 11)]
    for row in far:
      row['path'] = my_runs.encode([(lat + 1, lon) for lat, lon in my_runs.decode(row['path'])])
    self.assertNotIn(square, doors.hide(copy.deepcopy(far), [], SECRET, circles))
    self.assertEqual(list(doors.hide(far * 5 + rows, [], SECRET, circles))[0], square)

  def test_the_pen_is_lifted_by_the_door(self):
    round_and_round = a_run(1, (0, 0), (2000, 0), (2000, 500), (0, 0), (-2000, 0), (0, 0))
    doors.hide([round_and_round], [], SECRET)
    self.assertEqual(len(my_runs.pieces(round_and_round)), 2)
    self.assertGreater(nearest(round_and_round), doors.PLACE - 5)

  def test_who_only_passes_by(self):
    passing = a_run(3, (-3000, 0), (3000, 0))
    path = passing['path']
    doors.hide([loop(1, 3000, 0), loop(2, 0, -4000), passing], [], SECRET)
    self.assertEqual(passing['path'], path)
    self.assertNotIn('exact', passing)
    self.assertNotIn('seen', passing)
    self.assertLess(nearest(passing), 20)

  def test_one_end_is_no_door(self):
    rows = [a_run(1, (0, 0), (3000, 0)), a_run(2, (1000, 5000), (5000, 5000))]
    before = copy.deepcopy(rows)
    self.assertEqual(doors.hide(rows, [], SECRET), {})
    self.assertEqual(rows, before)

  def test_an_end_has_the_nearest_door(self):
    here = [loop(1, 3000, 0), loop(2, 0, -4000)]
    there = [
      a_run(n, (0, 250), (far, 1000), (far, 1500), (0, 250)) for n, far in ((3, 3000), (4, -3000))
    ]
    circles = doors.hide(here + there, [], SECRET)
    self.assertEqual(len(circles), 2)
    by_distance = sorted(circles.values(), key=lambda row: doors.metres(row[0], HOME))
    for rows, (door, middle) in zip((here, there), by_distance):
      for row in rows:
        self.assertEqual(doors.own(my_runs.exact(row), circles), [middle])
        self.assertGreater(nearest(row, door), doors.PLACE - 5)

  def test_where_a_race_begins(self):
    race = lambda **more: loop(1, 3000, 0, m=42195, **more)
    alone = race()
    self.assertEqual(doors.hide([alone], [], SECRET), {})
    self.assertNotIn('exact', alone)
    # From somebody's door it is like all of them, and so are what is longer and a ride.
    with_others = [race(), loop(2, 0, -4000), loop(3, -4000, 0)]
    doors.hide(with_others, [], SECRET)
    self.assertIn('exact', with_others[0])
    longer = loop(1, 3000, 0, m=my_runs.ULTRA)
    doors.hide([longer], [], SECRET)
    self.assertIn('exact', longer)
    ride = race()
    doors.hide([], [ride], SECRET)
    self.assertIn('exact', ride)

  def test_the_laps_of_a_track(self):
    track = [(0, 0), (100, 0), (100, 70), (0, 70), (0, 0)]
    laps = lambda first: [a_run(n, *track * 8) for n in range(first, first + 12)]
    rows = laps(1)
    doors.hide(rows, [], SECRET)
    for row in rows:
      # Only without its first and its last bit.
      self.assertAlmostEqual(row['m'] - row['seen'], 2 * doors.CIRCLE, delta=80)
      self.assertEqual(len(my_runs.pieces(row)), 1)
    # Where many go further away as well, it is somebody's door.
    rows = laps(1) + [loop(n, 1000 * (n - 10), 0) for n in range(13, 16)]
    doors.hide(rows, [], SECRET)
    self.assertEqual({(row['path'], row['seen']) for row in rows[:12]}, {('', 0)})
    self.assertGreater(min(map(nearest, rows[12:])), doors.PLACE - 5)

  def test_a_file_goes_through_it_again(self):
    rows = [loop(1, 3000, 0), loop(2, 0, -4000), a_run(3, (-3000, 0), (3000, 0))]
    rides = [loop(4, 9000, 2000), run(5, '2026-01-02', 20000, path='')]
    before = copy.deepcopy((rows, rides))
    doors.hide(rows, rides, SECRET)
    once = json.dumps([rows, rides])
    doors.hide(rows, rides, SECRET)
    self.assertEqual(json.dumps([rows, rides]), once)
    # With another secret they are cut somewhere else, out of the same routes.
    doors.hide(rows, rides, b'another')
    self.assertNotEqual(json.dumps([rows, rides]), once)
    for row, old in zip(rows + rides, before[0] + before[1]):
      self.assertEqual(row.get('exact', row['path']), old['path'])
    # And there is a way back.
    doors.whole(rows + rides)
    self.assertEqual((rows, rides), before)

  def test_without(self):
    left = lambda spot: spot[0] < 2
    self.assertEqual(doors.without('M1.0,1.0 2.0,1.5 3.0,2.0', left), 'M2.0,1.5 3.0,2.0')
    self.assertEqual(doors.without('M3.0,1.0 1.0,1.5 3.0,2.0', left), 'M3.0,1.0 3.0,2.0')
    self.assertEqual(doors.without('M1.0,1.0 0.0,1.5', left), '')


if __name__ == '__main__':
  unittest.main()
