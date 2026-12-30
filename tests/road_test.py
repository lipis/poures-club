import base64
from datetime import date
import json
import os
import re
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from PIL import Image

from my_runs_test import line, run

import my_runs
import road
from my_runs import encode

# All made up, in the middle of the sea.
SEA = (36.5, 18.5)
HILL = [[0, 100], [500, 180], [1000, 300], [1500, 150], [2000, 100]]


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
  return {'until': '2026-12-31', 'runs': runs, 'rides': rides, **more}


def clean(runs, rides=(), **more):
  return road.clean(file(list(runs), list(rides), **more))


class FileTest(unittest.TestCase):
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
      words='An older file has some',
    )
    self.assertEqual([row['id'] for row in runs], [1, 2])
    self.assertEqual([row['id'] for row in rides], [3, 4])
    self.assertEqual(rest['heights'], {'2': HILL})
    self.assertEqual(rest['photos'], [{'at': '2026-01-01 09:05', 'width': 30, 'height': 40}])
    self.assertEqual(jpegs, [b'\xff\xd8\xff and so on'])
    self.assertNotIn('words', rest)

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

  def test_a_pull_brings_the_days_since(self):
    runs, rides, rest, _ = clean(
      [run(1, '2026-01-01', 5000), run(2, '2026-02-01', 5000, heights=HILL)],
      [ride(3, '2026-01-30', 303000), ride(4, '2026-02-02', 20000)],
      trips=[trip(3, '2026-01-30')],
      photos=[photo('2026-01-01 09:05')],
      until='2026-02-02',
    )
    road.hide_doors(runs, rides, rest, b'made up')
    old = json.loads(json.dumps(rest | {'runs': runs, 'rides': rides, 'version': 'the last'}))
    self.assertTrue(any('exact' in row for row in old['runs'] + old['rides']))
    pull = {
      'since': '2026-01-20',
      'until': '2026-02-20',
      'runs': [run(5, '2026-02-10', 8000, heights=HILL, path=encode(line(east=0.01)))],
      'rides': [ride(6, '2026-02-12', 205000), ride(4, '2026-02-02', 21000)],
    }
    runs, rides, rest = road.add(json.loads(json.dumps(old)), pull)
    # The second run was taken off Garmin. A trip stays, whatever is there.
    self.assertEqual([row['id'] for row in runs], [1, 5])
    self.assertEqual(
      [(row['id'], row['m']) for row in rides], [(3, 303000), (4, 21000), (6, 205000)]
    )
    # It is all as it was before the doors, for them to be hidden again.
    self.assertFalse(any('exact' in row or 'seen' in row for row in runs + rides))
    self.assertEqual((rest['until'], rest['heights']), ('2026-02-20', {'5': HILL}))
    self.assertEqual(rest['box'], my_runs.map_box(runs))
    self.assertNotEqual(rest['box'], old['box'])
    for key in ('trips', 'photos', 'pictures', 'life', 'version', 'squares'):
      self.assertEqual(rest[key], old[key], key)
    self.assertFalse({'runs', 'rides'} & set(rest))
    road.hide_doors(runs, rides, rest, b'made up')
    self.assertEqual([id for id, _ in rest['long']], [6])

    # An older one than the last doesn't turn the date back.
    self.assertEqual(road.add(old, pull | {'until': '2026-02-01'})[2]['until'], '2026-02-02')
    for wrong in (
      {'runs': None},
      {'rides': None},
      {'until': 'soon'},
      {'rides': [dict(pull['rides'][0], at='yesterday')]},
      {'runs': [dict(pull['runs'][0], heights=[[0, 1]])]},
    ):
      with self.assertRaises(ValueError, msg=wrong):
        road.add(old, pull | wrong)


class YearsTest(unittest.TestCase):
  def test_the_whole_series_in_a_year(self):
    rides = [
      ride(1, '2024-03-01', 203000),
      ride(2, '2024-04-01', 305000),
      ride(3, '2024-05-01', 402000),
      # Next year all four, the longest first and one a bit shorter for the watch.
      ride(4, '2025-02-01', 605000),
      ride(5, '2025-03-01', 199000),
      ride(6, '2025-04-01', 301000),
      ride(7, '2025-05-01', 150000),
      ride(8, '2025-06-01', 410000),
      ride(9, '2025-07-01', 220000),
    ]
    ids = lambda rides: [one['id'] for one in road.series(rides)]
    self.assertEqual(ids(rides), [4, 5, 6, 8])
    self.assertEqual(ids(rides[:3]), [])
    # A longer one takes the place of none: each needs its own.
    self.assertEqual(ids(rides[3:7]), [])
    self.assertEqual(ids([]), [])

  def test_the_days_that_add_up(self):
    rows = [
      run(1, '2024-02-29', 5000),
      run(2, '2025-03-01', 9000),
      run(3, '2025-03-07', 4000),
      run(4, '2025-03-08', 8000),
      run(5, '2026-03-01', 1000),
    ]
    much, first, last = road.best_week(rows)
    self.assertEqual((much, first, last), (13, date(2025, 3, 1), date(2025, 3, 7)))
    # The first of March is one, whichever year.
    self.assertEqual(road.calendar(rows), 4)
    self.assertEqual(road.calendar([]), 0)

  def test_the_ones_that_went_nowhere(self):
    rides = [
      ride(1, '2025-01-01', 20000),
      ride(2, '2025-01-02', 0, path=''),
      # All of it was next to a door (doors.py).
      ride(3, '2025-01-03', 500, path='', exact=encode(line())),
      # The other watches say it (watches.py).
      ride(4, '2025-01-04', 9000, path='', off=False),
      ride(5, '2025-01-05', 9000, path='', off=True),
    ]
    self.assertEqual([one['id'] for one in road.indoors(rides)], [2, 5])

  def test_years(self):
    runs = clean(
      [
        run(1, '2024-12-31', 10000, up=300),
        run(2, '2026-01-01', 20000, up=100),
        run(3, '2026-02-01', 10000, up=50),
      ]
    )[0]
    rides = [ride(4, '2026-01-02', 30000, up=900)]
    now, empty, first = road.years(runs, rides)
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
    # Where the tops are: the first after half of the road and 300 of the 700 metres up.
    x, y = found[0]['peak']
    self.assertEqual((x, round(y, 1)), (50, 57.1))
    self.assertEqual(found[1]['peak'], (100, 0))
    self.assertEqual([(row['event'], row['name']) for row in found], [('', 'Run 3'), ('', 'Run 5')])
    # One alone is only a day.
    self.assertEqual(road.mountain_days(runs[-1:], rest['heights']), [])
    self.assertEqual(road.mountain_days(runs, {}), [])

  def test_how_high_a_mountain_is(self):
    for name, top, expected in (
      ('Παρνασσός', 2449, 2457),
      ('Parnassos', 2470, 2457),
      ('Λευκά Όρη, βόλτα', 2440, 2453),
      # Not on its top, not one of them, or only a part of a name.
      ('Παρνασσός', 1800, 1800),
      ('Παρνασσός', 2510, 2510),
      ('North', 2457, 2457),
      ('Όρη', 2450, 2450),
      ('', 300, 300),
    ):
      self.assertEqual(road.height_of(name, top), expected, name)

  def test_the_event_and_its_mountains(self):
    for names, expected in (
      (['Big Race North day 1', 'big race South day 2'], ('Big Race', ['North', 'South'])),
      (['Big Race #1 North Top', 'Big Race #2 South'], ('Big Race', ['North Top', 'South'])),
      (['Αγώνας Βορράς 1η μέρα', 'Αγώνας Νότος 2η μέρα'], ('Αγώνας', ['Βορράς', 'Νότος'])),
      # Nothing that they share, or nothing else.
      (['North Hill', 'South Hill'], ('', ['North Hill', 'South Hill'])),
      (['The Hill day 1', 'The Hill day 2'], ('', ['The Hill day 1', 'The Hill day 2'])),
      (['', ''], ('', ['', ''])),
    ):
      self.assertEqual(road.split_names(names), expected, names)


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

  def test_the_day_after(self):
    end = line(61, SEA, 0.02, 0)[-1]
    there, away = (encode(line(9, spot, 0, 0.01)) for spot in (end, (end[0] + 0.5, end[1])))
    whole = ride(1, '2026-01-01', 303000, path=encode(line(61, SEA, 0.02, 0)))
    after = lambda day, up=1200, path=there: ride(2, day, 40000, up=up, path=path)
    for one, expected in (
      (after('2026-01-02'), 2),
      # Too late, on the flat, from somewhere else or going nowhere.
      (after('2026-01-03'), None),
      (after('2026-01-02', up=500), None),
      (after('2026-01-02', path=away), None),
      (after('2026-01-02', path=''), None),
    ):
      _, rides, rest, _ = clean(
        [run(9, '2026-01-01', 5000)], [whole, one], trips=[trip(1, '2026-01-01')]
      )
      found = road.day_after(rest['trips'][0], rest['trips'], rides)
      self.assertEqual(found and found['id'], expected, one['at'])
      # What is a trip itself has a part of the page of its own.
      self.assertIsNone(road.day_after(rest['trips'][0], [*rest['trips'], {'id': 2}], rides))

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
    days, land = road.on_earth(one, rides)
    self.assertEqual([len(pieces) for pieces in days], [1, 1, 1])
    found = [point for pieces in days for piece in pieces for point in piece]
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
    days, _ = road.on_earth(one, rides)
    for a, b in zip(days[0][0][0], points[1]):
      self.assertAlmostEqual(a, b, places=2)
    self.assertEqual(road.start_of(runs[0]), SEA)
    self.assertNotEqual(my_runs.line(runs[0])[0], SEA)
    once = json.dumps([runs, rides, rest])
    road.hide_doors(runs, rides, rest, b'made up')
    self.assertEqual(json.dumps([runs, rides, rest]), once)

  def test_the_lines_of_a_drawing(self):
    self.assertEqual(road.lines('M1,2 3.5,-4M5,6 7,8Z'), [[(1, 2), (3.5, -4)], [(5, 6), (7, 8)]])
    self.assertEqual(road.lines('M1,2 3,4Z M5,6 7,8Z'), [[(1, 2), (3, 4)], [(5, 6), (7, 8)]])
    self.assertEqual(road.lines(''), [])

  def test_where_a_journey_turns_back(self):
    day = lambda *lons: [[(SEA[0], lon) for lon in lons]]
    there = [day(18, 19), day(19, 20.5)]
    self.assertEqual(road.turning_day([*there, day(20.5, 19), day(19, 18)]), 2)
    # It is never the last day, not even when that ends a bit too far.
    self.assertEqual(road.turning_day([day(18, 18.1), day(18.1, 18.2)]), 1)
    # One in two pieces, and one with nothing left of it (doors.py).
    self.assertEqual(road.turning_day([[*day(18, 18.4), *day(18.5, 19)], [], day(19, 18)]), 1)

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

  def test_the_year_that_comes(self):
    for month, day, year in ((1, 1, 2026), (6, 30, 2026), (7, 1, 2027), (12, 31, 2027)):
      self.assertEqual(road.season(date(2026, month, day)), year)

  def test_every_fan_is_drawn(self):
    with open(os.path.join(MAIN, 'static', 'img', 'road', 'fans.svg'), encoding='utf-8') as svg:
      wide, high = map(int, re.search(r'viewBox="0 0 (\d+) (\d+)"', svg.read()).groups())
    self.assertEqual(wide, 112 * len(road.FANS))
    with Image.open(os.path.join(MAIN, 'og', 'road', 'fans.png')) as picture:
      self.assertAlmostEqual(picture.width / picture.height, wide / high, 1)
      self.assertEqual(picture.width % len(road.FANS), 0)

  def test_the_photo_of_a_run(self):
    one, two = clean([run(1, '2026-01-01', 5000), run(2, '2026-02-01', 5000)])[0]
    photos = [{'at': '2026-02-01 09:10'}, {'at': '2026-03-01 09:10'}, {'at': ''}]
    album = road.album(photos, [], [], [one, two])[1]
    self.assertEqual(road.photo_of(album, two), 0)
    self.assertIsNone(road.photo_of(album, one))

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

    # The days that a part of the page is about, and one that nobody knows the day of.
    photos.insert(0, {'at': ''})
    parts = [
      ('one', date(2026, 4, 30), date(2026, 5, 2)),
      ('two', date(2026, 5, 1), date(2026, 8, 7)),
      ('three', date(2026, 8, 9), date(2026, 8, 9)),
    ]
    of_parts, others = road.album(photos, [], trips, [early, late], parts)
    self.assertEqual(
      of_parts,
      {
        'one': [(2, None), (1, None)],
        1: [(5, None), (6, None)],
        2: [(4, None), (3, None)],
        'three': [(8, None)],
      },
    )
    self.assertEqual(others, [(7, None), (0, None)])


if __name__ == '__main__':
  unittest.main()
