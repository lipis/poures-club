import base64
from datetime import date
import json
import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from my_runs_test import line, run

import my_runs
import road
from my_runs import encode

# All made up, in the middle of the sea.
SEA = (36.5, 18.5)
HILL = [[0, 100], [500, 180], [1000, 300], [1500, 150], [2000, 100]]
WORDS = {'kicker': 'K', 'letter': 'You had {n}', 'sign': 'S'}


def ride(id, day, meters, pace=150, **more):
  return run(id, day, meters, pace, **more)


def trip(id, day, days=3, names=None, east=0.02, north=0.0):
  """So many days on the bike, each a piece of the same straight road."""
  points = line(days * 20 + 1, SEA, east, north)
  return {
    'id': id,
    'days': [
      {
        'at': '%s 0%d:00' % (day, n % 9),
        'end': '%s 1%d:00' % (day, n % 9),
        'm': 100000 + 1000 * n,
        'path': encode(points[20 * n : 20 * n + 21]),
      }
      for n in range(days)
    ],
    'names': names or [['Α%d' % n, 'A%d' % n] for n in range(days + 1)],
    'heights': [[0, 5], [1000, 900], [2000, -3]],
    'land': [encode([(36, 18), (36, 19), (37, 19)])],
  }


def photo(at, jpeg=b'\xff\xd8\xff and so on', **more):
  return {
    'at': at,
    'width': 30,
    'height': 40,
    'jpeg': base64.b64encode(jpeg).decode(),
    **more,
  }


def file(runs, rides=(), **more):
  words = {'el': WORDS, 'en': WORDS}
  return {'until': '2026-12-31', 'runs': runs, 'rides': rides, 'words': words, **more}


def clean(runs, rides=(), **more):
  return road.clean(file(list(runs), list(rides), **more))


class FileTest(unittest.TestCase):
  def test_only_one_adds_to_it(self):
    class Member:
      def __init__(self, username, admin=False, active=True):
        self.username, self.admin, self.active = username, admin, active

    self.assertTrue(road.can_add(Member(my_runs.OWNER, admin=True)))
    for other in (
      None,
      Member(None),
      Member('somebody', admin=True),
      Member(road.RIDER, admin=True),
      Member(my_runs.OWNER),
      Member(my_runs.OWNER, admin=True, active=False),
    ):
      self.assertFalse(road.can_add(other))

  def test_a_file_that_is_not_one(self):
    runs, rides = [run(1, '2026-01-01', 5000)], [ride(2, '2026-01-02', 303000)]
    good = file(runs, rides, trips=[trip(2, '2026-01-02')], photos=[photo('2026-01-01 09:05')])
    road.clean(good)
    far, day = trip(2, '2026-01-02'), trip(2, '2026-01-02')['days'][0]
    for wrong in (
      {'runs': []},
      {'runs': None},
      {'until': 'soon'},
      {'rides': None},
      {'rides': [dict(rides[0], at='yesterday')]},
      {'rides': [dict(rides[0], path='<svg>')]},
      {'rides': [dict(rides[0], m='far')]},
      {'runs': [dict(runs[0], heights=[[0, 1]])]},
      {'runs': [dict(runs[0], heights=[[0, 1], [0, 2]])]},
      {'runs': [dict(runs[0], heights=[[5, 1], [0, 2]])]},
      {'words': None},
      {'words': {'el': WORDS}},
      {'words': {'el': WORDS, 'en': {'letter': 'Only that'}}},
      {'trips': [dict(far, id=3)]},
      {'trips': [dict(far, days=[])]},
      {'trips': [dict(far, names=far['names'][1:])]},
      {'trips': [dict(far, names=[['Α']] * 4)]},
      {'trips': [dict(far, days=[dict(day, m=0)] * 3)]},
      {'trips': [dict(far, days=[dict(day, path=encode([SEA]))] * 3)]},
      {'trips': [dict(far, land=['<svg>'])]},
      {'trips': [dict(far, heights=[])]},
      {'photos': [photo('2026-01-01 09:05', b'<svg>')]},
      {'photos': [photo('2026-01-01 09:05', b'\xff\xd8\xff' + bytes(road.PHOTO_BYTES))]},
      {'photos': [photo('2026-01-01 09:05', width=0)]},
      {'photos': [dict(photo('2026-01-01 09:05'), jpeg='not base64')]},
    ):
      with self.assertRaises(ValueError, msg=wrong):
        road.clean(dict(good, **wrong))
    for data in (None, [], {}, 'all of it'):
      with self.assertRaises(ValueError, msg=data):
        road.clean(data)

  def test_what_is_kept_of_it(self):
    runs, rides, rest, jpegs = clean(
      [run(2, '2026-01-02', 5000, heights=HILL), run(1, '2026-01-01', 5000)],
      [
        ride(4, '2026-01-04', 303000),
        ride(3, '2026-01-03', 0, s=1800, path=''),  # going nowhere
        ride(5, '2026-01-05', 100, s=0),  # by mistake
      ],
      trips=[trip(4, '2026-01-04')],
      photos=[photo('2026-01-01 09:05')],
    )
    self.assertEqual([row['id'] for row in runs], [1, 2])
    self.assertEqual([row['id'] for row in rides], [3, 4])
    self.assertEqual(rest['heights'], {'2': HILL})
    self.assertEqual(rest['photos'], [{'at': '2026-01-01 09:05', 'width': 30, 'height': 40}])
    self.assertEqual(jpegs, [b'\xff\xd8\xff and so on'])
    self.assertEqual(rest['words']['en'], WORDS)

  def test_a_trip_goes_there_before_it_comes_back(self):
    days = {1: '2024-08-01', 2: '2025-07-20', 3: '2025-08-02'}
    rest = clean(
      [run(9, '2024-01-01', 5000)],
      [ride(id, day, 303000) for id, day in days.items()],
      trips=[trip(id, days[id]) for id in (3, 1, 2)],
    )[2]
    self.assertEqual([one['id'] for one in rest['trips']], [2, 3, 1])

  def test_long_rides(self):
    rides = [
      ride(1, '2026-01-01', 197000),
      ride(2, '2026-01-02', 199500),
      ride(3, '2026-01-03', 303000),
      ride(4, '2026-01-04', 400000, path=''),
    ]
    rest = clean([run(9, '2026-01-01', 5000)], rides, trips=[trip(3, '2026-01-03')])[2]
    # A trip has its own place.
    self.assertEqual([id for id, _ in rest['long']], [4, 2])
    self.assertEqual([route[:1] for _, route in rest['long']], ['M', 'M'])


class YearsTest(unittest.TestCase):
  def test_years(self):
    runs = clean(
      [
        run(1, '2024-12-31', 10000, up=300),
        run(2, '2026-01-01', 20000, up=100),
        run(3, '2026-02-01', 10000, up=50),
      ]
    )[0]
    rides = [ride(4, '2026-01-02', 30000, up=900)]
    now, empty, first = road.years(runs, rides, date(2026, 12, 31))
    self.assertEqual((now['year'], now['run'], now['ride'], now['up']), (2026, 30, 30, 150))
    self.assertEqual((empty['year'], empty['run'], empty['up_wide']), (2025, 0, 0))
    self.assertEqual((now['run_wide'], now['ride_wide'], now['up_wide']), (50, 50, 50))
    self.assertAlmostEqual(first['run_wide'], 100 / 6)
    self.assertEqual((first['ride_wide'], first['up_wide']), (0, 100))

  def test_the_map_plays_both(self):
    runs, rides, rest, _ = clean(
      [run(1, '2026-01-01', 42195), run(2, '2026-01-03', 5000)],
      [
        ride(3, '2026-01-01', 90000, hour='07:00'),
        ride(4, '2026-01-02', 303000, path=encode([(50, 5), (51, 6)])),
      ],
      trips=[trip(4, '2026-01-02')],
    )
    play = road.replay(runs, rides, rest['trips'], rest['box'])
    rows = [
      (row['name'], row['ride'], row['marathons'], row['special'], 'at' in row)
      for row in play['runs']
    ]
    self.assertEqual(
      rows,
      [
        ('', True, 0, False, False),
        ('Run 1', False, 1, False, False),
        ('Run 4', True, 0, True, False),
        ('', False, 0, False, False),
      ],
    )
    # The map is around where they run, however far they ride.
    self.assertEqual(play['box'], my_runs.replay(runs)['box'])


class MountainsTest(unittest.TestCase):
  def test_the_steepest_are_a_range(self):
    wall = [[0, 100], [10, 100 + road.JUMP], [2000, 100]]
    runs, _, rest, _ = clean(
      [
        run(1, '2026-01-03', 5000, up=900, heights=HILL),
        run(2, '2026-01-01', 5000, up=700, heights=[[0, 0], [2000, 400]]),
        run(3, '2026-01-02', 5000, up=5000, heights=wall),
        run(4, '2026-01-04', 5000, up=800),
      ]
    )
    range_ = road.mountains(runs, rest['heights'])
    # Neither the one that went up a wall nor the one without heights.
    self.assertEqual([row['run']['id'] for row in range_], [2, 1])
    # All at one scale: the 400 metres are the tallest, 200 of them are half.
    tops = [min(float(spot.split(',')[1]) for spot in row['shape'][1:-1].split()) for row in range_]
    self.assertEqual(tops, [0, 50])
    self.assertEqual(road.mountains(runs, {}), [])

  def test_no_more_than_fit(self):
    runs, _, rest, _ = clean(
      run(n, '2026-01-%02d' % (n % 28 + 1), 5000, up=n, heights=HILL)
      for n in range(1, road.RIDGES + 10)
    )
    found = road.mountains(runs, rest['heights'])
    self.assertEqual(len(found), road.RIDGES)
    self.assertEqual(min(row['run']['up'] for row in found), 10)

  def test_days_in_a_row(self):
    up = dict(up=road.STEEP, heights=HILL)
    rows = [
      run(1, '2026-01-01', 5000, **up),
      run(2, '2026-01-02', 5000, **up),
      run(3, '2026-01-10', 5000, **up),
      run(4, '2026-01-11', 5000, up=road.STEEP - 1, heights=HILL),
      run(5, '2026-01-11', 5000, up=road.STEEP + 1, heights=[[0, 100], [900, 700]], hour='17:00'),
      run(6, '2026-01-20', 5000, **up),
    ]
    runs, _, rest, _ = clean(rows)
    # As many as the first two, and higher.
    found = road.mountain_days(runs, rest['heights'])
    self.assertEqual([row['run']['id'] for row in found], [3, 5])
    self.assertEqual([row['top'] for row in found], [300, 700])
    # One alone is only a day.
    self.assertEqual(road.mountain_days(runs[-1:], rest['heights']), [])
    self.assertEqual(road.mountain_days(runs, {}), [])


class TripTest(unittest.TestCase):
  def test_a_trip_day_by_day(self):
    names = [['Αρχή', 'Start'], ['Μέση', 'Middle'], ['Τέλος', 'End']]
    rides, rest = clean(
      [run(9, '2026-01-01', 5000)],
      [ride(1, '2026-01-01', 201000)],
      trips=[trip(1, '2026-01-01', days=2, names=names)],
    )[1:3]
    [one] = rest['trips']
    for lang, expected in (('el', ['Αρχή', 'Μέση', 'Τέλος']), ('en', ['Start', 'Middle', 'End'])):
      told = road.tell_trip(one, rides, lang)
      self.assertEqual(told['names'], expected)
      self.assertEqual(
        [(day['start'], day['stop']) for day in told['days']][1], tuple(expected[1:])
      )
    self.assertEqual(told['ride']['id'], 1)
    self.assertEqual((told['first'], told['high']), (date(2026, 1, 1), 900))
    self.assertEqual(told['best']['m'], 101000)
    self.assertAlmostEqual(sum(day['wide'] for day in told['days']), 100)
    self.assertAlmostEqual(told['days'][1]['x'], told['days'][0]['wide'])

  def test_the_map_of_a_trip(self):
    for north, east in ((0, 0.02), (0.02, 0), (0.02, 0.02)):
      one = trip(1, '2026-01-01', east=east, north=north)
      paths = [day['path'] for day in one['days']]
      found = road.trip_map(paths, one['land'], one['names'])
      self.assertEqual(found['width'], 1000)
      self.assertTrue(420 <= found['height'] <= 800)
      self.assertEqual((len(found['days']), len(found['stops'])), (3, 4))
      for x, y in found['stops']:
        self.assertTrue(0 < x < 100 and 0 < y < 100)
      self.assertTrue(found['land'].endswith('Z'))

  def test_there_and_back_is_one_journey(self):
    names = [['Α', 'A'], ['Β', 'B'], ['Γ', 'C'], ['Δ', 'D']]
    trips = [
      trip(1, '2026-06-01', names=names),  # three days each
      trip(2, '2026-06-05', names=names[::-1]),
      trip(3, '2026-06-20', names=names),
      trip(4, '2025-06-01', names=names),
    ]
    for one in trips:
      for n, day in enumerate(one['days']):
        day['at'], day['end'] = (
          day[key].replace('-01 ', '-0%d ' % (n + 1)) for key in ('at', 'end')
        )
    rides = [ride(n, '2026-01-01', 303000) for n in range(1, 5)]
    ids = lambda rides: [[one['id'] for one in some] for some in road.journeys(trips, rides)]
    self.assertEqual(ids(rides), [[3], [1, 2], [4]])
    rides[1]['path'] = ''
    self.assertEqual(ids(rides), [[3], [1], [4]])

  def test_the_map_of_a_trip_goes_back_on_earth(self):
    points = line(61, SEA, 0.02, 0.01)
    _, rides, rest, _ = clean(
      [run(1, '2026-01-01', 5000)],
      [ride(2, '2026-01-02', 303000, path=encode(points))],
      trips=[trip(2, '2026-01-02', north=0.01)],
    )
    [one] = rest['trips']
    routes, land = road.on_earth(one, rides)
    found = [point for route in routes for point in route]
    for a, b in zip([found[0], found[-1]], [points[0], points[-1]], strict=True):
      self.assertAlmostEqual(a[0], b[0], places=2)
      self.assertAlmostEqual(a[1], b[1], places=2)
    self.assertAlmostEqual(max(lat for lat, _ in land[0]), 37, places=1)
    self.assertEqual(len(road.day_roads(one)), 3)
    self.assertEqual(road.day_roads(one)[0][0], [0, 5])

  def test_no_door_on_the_maps(self):
    # There and back again another day, and a run, from the same door.
    points = line(61, SEA, 0.02, 0.01)
    runs, rides, rest, _ = clean(
      [run(1, '2026-01-01', 5000)],
      [
        ride(2, '2026-01-02', 303000, path=encode(points)),
        ride(3, '2026-01-09', 199000, path=encode(points[::-1])),
      ],
      trips=[trip(2, '2026-01-02', north=0.01)],
    )
    before = json.loads(json.dumps(rest))
    road.hide_doors(runs, rides, rest, b'made up')
    [one], [old] = rest['trips'], before['trips']
    self.assertEqual(json.loads(json.dumps(one['exact'])), old['map'])
    # A spot of each road at both doors is gone, and the names are where the lines end now.
    spots = lambda path: path[1:].split()
    self.assertEqual(spots(one['map']['whole']), spots(old['map']['whole'])[1:-1])
    first, middle, last = one['map']['days']
    self.assertEqual(spots(first), spots(old['map']['days'][0])[1:])
    self.assertEqual(middle, old['map']['days'][1])
    self.assertEqual(spots(last), spots(old['map']['days'][2])[:-1])
    stops = [
      [round(x * 10, 1), round(y * one['map']['height'] / 100, 1)] for x, y in one['map']['stops']
    ]
    ends = [spots(first)[0], spots(middle)[0], spots(last)[0], spots(last)[-1]]
    self.assertEqual(stops, [[float(value) for value in spot.split(',')] for spot in ends])
    self.assertNotEqual(rest['long'], before['long'])
    # They are still where they were on earth, and it is still known where a run began.
    routes, _ = road.on_earth(one, rides)
    for a, b in zip(routes[0][0], points[1]):
      self.assertAlmostEqual(a, b, places=2)
    self.assertEqual(road.start_of(runs[0]), SEA)
    self.assertNotEqual(my_runs.line(runs[0])[0], SEA)
    once = json.dumps([runs, rides, rest])
    road.hide_doors(runs, rides, rest, b'made up')
    self.assertEqual(json.dumps([runs, rides, rest]), once)

  def test_the_names_stay_off_the_road(self):
    across = [(x, 200) for x in range(100, 901)]
    down = [(500, y) for y in range(100, 701)]
    names = ['One', 'Two', 'Three']
    sides = road.name_sides([(100, 200), (500, 200), (900, 200)], names, across, 1000, 400)
    self.assertIn(sides[1], ('top', 'bottom'))
    sides = road.name_sides([(500, 100), (500, 400), (500, 700)], names, down, 1000, 800)
    self.assertIn(sides[1], ('left', 'right'))
    # At the edge of the map a name goes the other way.
    self.assertEqual(road.name_sides([(995, 200)], ['Far away'], [], 1000, 400), ['left'])
    # Two next to each other keep apart.
    sides = road.name_sides([(500, 200), (510, 205)], ['One place', 'Another'], [], 1000, 400)
    self.assertNotEqual(*sides)


class TwoTest(unittest.TestCase):
  def setUp(self):
    self.here = encode(line())
    self.near = encode(line(start=(SEA[0] + 0.01, SEA[1])))
    self.far = encode(line(start=(SEA[0] + 1, SEA[1])))

  def test_together(self):
    runs = clean(
      [
        run(1, '2026-01-01', 10000, s=3000, path=self.here),
        run(2, '2026-01-02', 10000, s=3000, path=self.here),
        run(3, '2026-01-03', 10000, s=3000, path=self.here),
        run(4, '2026-01-04', 10000, s=3000, path=self.here),
        run(5, '2026-01-05', 10000, s=3000, path=self.here),
        run(6, '2026-01-06', 10000, s=3000, path=''),
        run(7, '2026-01-07', 10000, s=3000, path=self.here),
      ]
    )[0]
    others = clean(
      [
        run(11, '2026-01-01', 10000, s=3061, path=self.near, hour='09:05'),
        run(12, '2026-01-02', 10100, s=2900, path=self.near, hour='08:55'),
        run(13, '2026-01-03', 10000, s=3060, path=self.here),  # side by side
        run(14, '2026-01-04', 15000, s=4500, path=self.here),  # went on
        run(15, '2026-01-05', 10000, s=3000, path=self.far),
        run(16, '2026-01-06', 10000, s=3000, path=self.here),
        run(17, '2026-01-07', 10000, s=3000, path=self.here, hour='09:06'),
      ]
    )[0]
    found = [
      (row['run']['id'], row['other']['id'], row['first']) for row in road.together(runs, others)
    ]
    self.assertEqual(found, [(4, 14, None), (3, 13, None), (2, 12, 'other'), (1, 11, 'run')])
    self.assertEqual(road.together(runs, []), [])

  def test_the_same_race_years_later(self):
    runs = clean(
      [
        run(1, '2015-05-01', 42200, path=self.here),
        run(2, '2016-05-01', 42200, path=self.far),
        run(3, '2017-05-01', 42000, path=self.here),
        run(4, '2025-05-01', 42200, path=self.here),
      ]
    )[0]
    others = clean(
      [
        run(11, '2015-05-01', 42200, path=self.near),
        run(12, '2024-05-01', 42200, 280, path=self.near),
        run(13, '2025-05-01', 42200, 250, path=self.near),
        run(14, '2025-06-01', 21100, 200, path=self.near),
      ]
    )[0]
    # Not the one of the same year, and of the later ones the fastest.
    [race] = road.same_races(runs, others)
    self.assertEqual((race['run']['id'], race['other']['id'], race['years']), (1, 13, 10))
    self.assertEqual(len(race['routes']), 2)

  def test_who_was_first(self):
    runs = clean([run(n, '202%d-01-01' % n, 5000) for n in range(1, 6)])[0]
    self.assertEqual(road.head_start(runs, clean([run(9, '2024-01-01', 5000)])[0]), 3)
    self.assertEqual(road.head_start(runs, []), 0)

  def test_the_year_of_catching_up(self):
    runs = lambda *rows: clean([run(n, day, km * 1000) for n, (day, km) in enumerate(rows, 1)])[0]
    until = date(2024, 12, 31)
    before = runs(('2015-01-01', 500), ('2020-01-01', 100), ('2024-12-31', 100))
    # 400 closer in five years, and 100 to go: a year and a quarter more.
    after = runs(('2020-01-01', 100), ('2022-01-01', 200), ('2024-06-30', 300))
    self.assertEqual(road.caught_in(before, after, until), 2026)
    self.assertEqual(road.caught_in(before, after[:1] + runs(('2024-12-31', 200)), until), 2044)
    # What only one of the two files can have doesn't count.
    self.assertEqual(road.caught_in(before, after + runs(('2025-01-01', 900)), until), 2026)
    # It doesn't close, it takes too long, it is closed, there is nobody.
    for others in (after[:1] + runs(('2024-12-31', km)) for km in (50, 110)):
      self.assertIsNone(road.caught_in(before, others, until))
    self.assertIsNone(road.caught_in(after, before, until))
    self.assertIsNone(road.caught_in(before, [], until))
    self.assertIsNone(road.caught_in([], after, until))
    # Their first run came after that day.
    self.assertIsNone(road.caught_in(before, after, date(2019, 1, 1)))

  def test_the_photo_of_a_run(self):
    one, two = clean([run(1, '2026-01-01', 5000), run(2, '2026-02-01', 5000)])[0]
    photos = [{'at': '2026-02-01 09:10'}, {'at': '2026-03-01 09:10'}]
    self.assertEqual(road.photo_of(photos, two), 0)
    self.assertIsNone(road.photo_of(photos, one))

  def test_every_other_photo_has_a_place(self):
    on = lambda day, time='12:00': {'at': '2026-%s %s' % (day, time)}
    trips = [
      {'id': 1, 'days': [{'at': '2026-07-30 06:00', 'end': '2026-08-03 21:00'}]},
      {
        'id': 2,
        'days': [
          {'at': '2026-08-05 06:00', 'end': '2026-08-05 20:00'},
          {'at': '2026-08-06 06:00', 'end': '2026-08-06 20:00'},
        ],
      },
    ]
    early, late = run(3, '2026-05-01', 9000, hour='07:00'), run(4, '2026-05-01', 5000, hour='19:00')
    photos = [
      on('05-01', '19:10'),  # at the later run of that day
      on('05-01', '00:00'),  # somebody sent it without its time: the longest one
      on('08-07'),  # there, on the morning after
      on('08-05'),
      on('07-29'),
      on('08-01'),
      on('04-01'),
      on('08-09'),
    ]
    of_trips, others = road.album(photos, {5}, trips, [early, late])
    self.assertEqual(of_trips, {1: [(4, None)], 2: [(3, None), (2, None)]})
    self.assertEqual(others, [(6, None), (1, early), (0, late), (7, None)])
    self.assertEqual(road.album(photos[:1], [], [], []), ({}, [(0, None)]))
    self.assertEqual(road.album([], [], trips, [early]), ({}, []))


if __name__ == '__main__':
  unittest.main()
