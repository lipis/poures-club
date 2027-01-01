"""The river of the last twelve months (main/flow.py)."""

from datetime import date
from datetime import timedelta
import itertools
import operator
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import flow

YEAR_END, MID_MONTH = date(2026, 12, 31), date(2027, 1, 10)


def months(hours, last=YEAR_END, km=0):
  """The thirteen months up to that day, with as many hours each."""
  hours = hours if isinstance(hours, list) else [hours] * 13
  return {flow.key_of(last, 12 - n): [hour * flow.HOUR, km * 1000] for n, hour in enumerate(hours)}


def person(name, hours, km=0, **more):
  return flow.Person(name, flow.lately(months(hours, km=km), YEAR_END), None, **more)


def points(path, parts=20):
  """The places that a line of Bézier curves goes through."""
  numbers = [float(n) for n in re.findall(r'-?\d+', path)]
  spot, rest = numbers[:2], numbers[2:]
  found = [tuple(spot)]
  for i in range(0, len(rest), 6):
    curve = [spot, rest[i : i + 2], rest[i + 2 : i + 4], rest[i + 4 : i + 6]]
    for n in range(1, parts + 1):
      t = n / parts
      share = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3
      spots = zip(*curve, strict=True)
      found.append(
        tuple(round(sum(map(operator.mul, share, axis, strict=True)), 3) for axis in spots)
      )
    spot = curve[3]
  return found


def banks(stream):
  """Its two sides, both from the left to the right."""
  near, far = stream['path'].rstrip('z').split('L')
  return points(near), points('M' + far)[::-1]


class FlowTest(unittest.TestCase):
  def test_what_a_pull_brings(self):
    file = {
      'until': '2027-01-03',
      'people': {
        'Fast': {'2026-12': [3600.4, 10000.6], '2027-01': [0, 0], 'all': [1, 2]},
        'secret': {},
        'odd': {'2026-12': [10**9, -5]},
      },
    }
    self.assertEqual(
      flow.clean(file),
      {
        'until': '2027-01-03',
        'people': {
          'fast': {'2026-12': [3600, 10001], '2027-01': [0, 0]},
          'odd': {'2026-12': [flow.MOST_SECONDS, 0]},
          'secret': {},
        },
      },
    )
    fine = {'until': '2027-01-03', 'people': {}}
    self.assertEqual(flow.clean(fine), fine)
    for wrong in (
      None,
      [],
      {},
      {'until': '2027-01-03'},
      fine | {'until': 'today'},
      fine | {'until': 5},
      fine | {'people': ['fast']},
      fine | {'people': {'fast': []}},
      fine | {'people': {'fast': {'2026-12': 5}}},
      fine | {'people': {'fast': {'2026-12': [1]}}},
      fine | {'people': {'fast': {'2026-12': ['1', 2]}}},
      fine | {'people': {'fast': {'2026-12': [float('nan'), 2]}}},
      fine | {'people': {'fast': {5: [1, 2]}}},
    ):
      with self.assertRaises(ValueError, msg=wrong):
        flow.clean(wrong)

  def test_months_of_a_file(self):
    row = lambda at, metres, seconds, **more: {'at': at, 'm': metres, 's': seconds, **more}
    log = {
      'runs': [row('2026-11-30 07:00', 10000, 3600), row('2026-12-01 07:00', 5000, 1800, off=1)],
      'rides': [row('2026-12-31 23:59', 40000, 5400)],
      'hikes': [],
    }
    self.assertEqual(flow.of_log(log), {'2026-11': [3600, 10000], '2026-12': [7200, 45000]})
    self.assertEqual(flow.of_log({}), {})

  def test_twelve_months_to_the_day(self):
    self.assertEqual(
      [flow.key_of(MID_MONTH, back) for back in (0, 1, 12, 13)],
      ['2027-01', '2026-12', '2026-01', '2025-12'],
    )
    # On the last day of a month they are those of the calendar.
    hours = list(range(1, 14))
    of = lambda pairs: [round(pair[0] / flow.HOUR, 2) if pair else None for pair in pairs]
    self.assertEqual(of(flow.lately(months(hours), YEAR_END)), hours[1:])
    # On the 10th each has the rest of one of them, and as much of the next. Of the month that
    # we are in, all that there is.
    got = of(flow.lately(months(hours, MID_MONTH), MID_MONTH))
    gone = 10 / 31
    self.assertEqual(got[0], round(1 * (1 - gone) + 2 * gone, 2))
    self.assertEqual(got[-1], round(12 * (1 - gone) + 13, 2))
    whole = sum(hours[1:]) + hours[0] * (1 - gone)
    self.assertAlmostEqual(sum(got), whole, 1)
    # A day later hardly anything has changed.
    later = of(flow.lately(months(hours, MID_MONTH), MID_MONTH + timedelta(days=1)))
    self.assertTrue(all(abs(a - b) < 1 for a, b in zip(got, later, strict=True)))

    self.assertEqual(flow.spans(YEAR_END)[-1], (date(2026, 12, 1), YEAR_END))
    self.assertEqual(flow.spans(YEAR_END)[1], (date(2026, 2, 1), date(2026, 2, 28)))
    spans = flow.spans(MID_MONTH)
    self.assertEqual((len(spans), spans[-1]), (12, (date(2026, 12, 11), MID_MONTH)))
    for (_, end), (start, _) in itertools.pairwise(spans):
      self.assertEqual(start - end, timedelta(days=1))

    # A month without anything is nothing, and one that we know nothing of is not.
    some = {'2026-12': [flow.HOUR, 0]}
    self.assertEqual(of(flow.lately(some, YEAR_END)), [0] * 11 + [1])
    until = date(2026, 10, 5)
    got = flow.lately(months(5, date(2026, 10, 31)), YEAR_END, until)
    self.assertEqual(of(got)[8:], [5, 5, None, None])
    self.assertEqual(flow.lately({}, YEAR_END), [(0, 0)] * 12)

  def test_in_words(self):
    for number, shown in (
      (16234, 16000),
      (15501, 16000),
      (2345, 2000),
      (547, 500),
      (960, 1000),
      (99.6, 100),
      (184, 180),
      (43, 40),
      (12.7, 13),
      (7.4, 7),
      (1, 1),
      (0.7, 0),
      (0, 0),
    ):
      self.assertEqual(repr(flow.about(number)), repr(shown), number)
    self.assertEqual(flow.about(38765, 2), 39000)
    self.assertEqual(flow.about(4, 2), 4)

  def test_nobody_is_first(self):
    people = [person(name, 5) for name in 'abcdefg']
    order = lambda day, some=people: ''.join(
      one.member for one in flow.shuffled(some, key=lambda one: one.member, today=day)
    )
    days = [YEAR_END + timedelta(days=n) for n in range(30)]
    # The same one all day long, however they came.
    self.assertEqual(order(YEAR_END), order(YEAR_END, people[::-1]))
    self.assertGreater(len({order(day) for day in days}), 25)
    self.assertGreater(len({order(day)[0] for day in days}), 4)
    self.assertEqual({''.join(sorted(order(day))) for day in days}, {'abcdefg'})
    self.assertEqual(order(YEAR_END, []), '')

  def test_all_of_us_together(self):
    one = person('a', [0] + [10] * 5 + [90] + [10] * 6, km=100)
    two = person('b', 20, km=1000)
    rests = person('c', [0] * 13)
    late = person('d', [5] * 12 + [0])
    whole = flow.together([one, two, rests, late])
    hours = 200 + 240 + 55
    self.assertEqual(whole['hours'], flow.about(hours, 2))
    self.assertEqual(whole['days'], round(whole['hours'] / 24))
    self.assertEqual((whole['km'], whole['metres']), (13000, 13_200_000))
    self.assertEqual((whole['moving'], whole['most']), (2, 5))
    self.assertEqual(flow.together([rests])['most'], None)
    self.assertEqual(flow.together([])['moving'], 0)
    # Of whoever we know nothing lately, nothing is said.
    old = flow.Person('e', [(flow.HOUR, 0)] * 10 + [None] * 2, YEAR_END)
    self.assertEqual(flow.together([old, two])['moving'], 1)

  def test_the_river(self):
    self.assertEqual(flow.river([]), [])
    crews = {
      'one': [person('a', 10)],
      'nobody moves': [person('a', 0), person('b', 0)],
      'a big one and a small one': [person('a', 60), person('b', 2)],
      'all sorts': [
        person('a', [0, 1, 90, 0, 0, 40, 41, 3, 0, 12, 200, 0, 5]),
        person('b', [12, 0, 0, 60, 10, 0, 1, 30, 9, 12, 0, 80, 3]),
        flow.Person('c', [(20 * flow.HOUR, 0)] * 7 + [None] * 5, YEAR_END),
        person('d', [0] * 12 + [44]),
      ],
      'a crowd': [person(str(n), [(n * k) % 37 for k in range(13)]) for n in range(24)],
    }
    for name, people in crews.items():
      with self.subTest(name):
        streams = flow.river(people)
        self.assertEqual(len(streams), len(people))
        sides = [side for stream in streams for side in banks(stream)]
        for along, across in itertools.chain(*sides):
          self.assertTrue(-1 <= along <= flow.SIZE + 1 and -1 <= across <= flow.SIZE + 1)
        # Nobody's water goes over somebody else's, and each has some all the way.
        for near, far in itertools.pairwise(sides):
          self.assertEqual([spot[0] for spot in near], [spot[0] for spot in far])
          self.assertTrue(all(b[1] - a[1] > -2 for a, b in zip(near, far, strict=True)))
        for stream in streams:
          near, far = banks(stream)
          thin = min(b[1] - a[1] for a, b in zip(near, far, strict=True) if a[0] <= flow.NOW)
          self.assertGreaterEqual(thin, flow.THREAD - 2)
        # Each to a place of its own, in the order that they came.
        ends = [stream['at'] for stream in streams]
        self.assertEqual(ends, sorted(ends))
        gap = min([b - a for a, b in itertools.pairwise(ends)], default=100)
        self.assertAlmostEqual(gap, 100 / len(people))
        tones = [stream['tone'] for stream in streams]
        self.assertTrue(all(a != b for a, b in itertools.pairwise(tones)))
        self.assertEqual(max(tones), min(len(people), flow.TONES) - 1)

  def test_how_much_shows(self):
    """The big ones are wider, and the small ones are not lost."""
    streams = flow.river([person('a', 60), person('b', 10), person('c', 2), person('d', 0)])
    wide = []
    for stream in streams:
      near, far = banks(stream)
      middle = len(near) // 2
      wide.append(far[middle][1] - near[middle][1])
    self.assertEqual(wide, sorted(wide, reverse=True))
    self.assertGreater(wide[0], 2 * wide[1])
    self.assertGreater(wide[2], 2 * wide[3])
    self.assertGreater(wide[2], wide[0] / 12)

  def test_what_grows_around_it(self):
    people = [person('a', 60), person('b', [40, 5, 1, 0, 0, 0, 90, 30, 2, 2, 2, 60, 50])]
    trees = flow.trees(people)
    self.assertEqual(trees, flow.trees(people))
    self.assertGreater(len(trees), 6)
    beds = flow.beds(people)
    for kind, size, on, at in trees:
      self.assertIn(kind, (0, 1))
      self.assertTrue(0.8 <= size <= 1.2 and 0 < on < 86 and 0 < at < 100)
      # Never in the water, from one end of it to the other. On a phone it takes the most.
      for t in range(round(10 * on - 32 * size), round(10 * on + 32 * size)):
        near, far = beds[0][0].at(t), beds[-1][1].at(t)
        self.assertTrue(10 * at + 46 * size < near or 10 * at - 46 * size > far)
    self.assertEqual(flow.trees([]), [])

  def test_the_same_river_for_a_picture(self):
    people = [person('a', [3, 60, 20, 20, 0, 9, 70, 8, 5, 5, 12, 40, 33]), person('b', 7)]
    for (tone, spots), stream in zip(flow.outlines(people), flow.river(people), strict=True):
      self.assertEqual(tone, stream['tone'])
      near = dict(banks(stream)[0])
      for along, across in spots[: len(spots) // 2]:
        close = min(near, key=lambda t: abs(t - along))
        self.assertLess(abs(near[close] - across), 12)
      self.assertEqual((spots[0][0], spots[-1][0]), (0, 0))

  def test_where_the_months_are(self):
    marks = flow.month_marks(YEAR_END)
    self.assertEqual([month for month, _ in marks], list(range(1, 13)))
    places = [place for _, place in marks]
    self.assertEqual(places, sorted(places))
    self.assertTrue(0 < places[0] and places[-1] < 100 * flow.NOW / flow.SIZE)
    # In the middle of a month it is there twice, a year apart, and with a few days of it once.
    self.assertEqual([month for month, _ in flow.month_marks(date(2027, 5, 16))][::12], [5, 5])
    self.assertEqual(len(flow.month_marks(MID_MONTH)), 12)
    for days in range(400):
      now = MID_MONTH + timedelta(days=days)
      places = [place for _, place in flow.month_marks(now)]
      self.assertIn(len(places), (12, 13))
      self.assertGreater(min(b - a for a, b in itertools.pairwise(places)), 4)

  def test_around_the_world(self):
    self.assertTrue(40000 < flow.AROUND < 43000)
    names = [stop.name for stop in flow.STOPS]
    self.assertEqual(names[0], names[-1])
    self.assertLessEqual(flow.SLAMS, set(names))
    # Always to the east, and never off the map.
    places = [spot[1:] for spot in flow.LINE]
    self.assertTrue(all(a[0] < b[0] for a, b in itertools.pairwise(places)))
    self.assertTrue(all(0 < x < flow.WIDE and 0 < y < flow.HIGH for x, y in places))

    start = flow.trip(0)
    self.assertEqual(
      (start['laps'], start['last'], start['done']), (0, names[0], 'M35.8 160.1L35.8 160.1')
    )
    self.assertEqual([stop['done'] for stop in start['stops']], [True] + [False] * 14)
    half = flow.trip((flow.AT[5] + 100) * 1000)
    self.assertEqual((half['last'], half['next']), ('Μελβούρνη', 'Ώκλαντ'))
    self.assertEqual(half['left'], flow.about(flow.AT[6] - flow.AT[5] - 100))
    self.assertEqual(sum(stop['done'] for stop in half['stops']), 6)
    self.assertTrue(half['stops'][5]['x'] < half['x'] < half['stops'][6]['x'])
    # The line that is done ends where the one that is ahead starts.
    self.assertEqual(half['done'].rsplit('L', 1)[1], half['ahead'][1:].split('L', 1)[0])
    # Back home it starts again, and every stop stays done.
    again = flow.trip(2 * flow.AROUND * 1000 + 5000)
    self.assertEqual((again['laps'], again['last']), (2, names[0]))
    self.assertTrue(all(stop['done'] for stop in again['stops']))
    for metres in range(0, 90_000_000, 777_777):
      found = flow.trip(metres)
      self.assertTrue(0 < found['x'] < 100 and 0 < found['y'] < 100)
      self.assertNotEqual(found['last'], found['next'])

  def test_the_map_is_of_the_same_world(self):
    with open(os.path.join(ROOT, 'main', 'static', 'img', 'flow', 'world.svg')) as text:
      box = re.search(r'viewBox="0 0 (\d+) (\d+)"', text.read())
    self.assertEqual(tuple(map(int, box.groups())), (flow.WIDE, flow.HIGH))
    with open(os.path.join(ROOT, 'bin', 'world_map.mjs')) as text:
      script = text.read()
    for name in ('WEST', 'EAST', 'NORTH', 'SOUTH', 'STRETCH'):
      [value] = re.findall(r'\b%s = (-?[\d.]+)' % name, script)
      self.assertEqual(float(value), getattr(flow, name), name)


if __name__ == '__main__':
  unittest.main()
