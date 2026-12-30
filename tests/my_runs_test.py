import base64
from datetime import date
import json
import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import my_runs
from my_runs import encode

# All made up, in the middle of the sea.
SEA = (36.5, 18.5)


def line(points=40, start=SEA, east=0.004, north=0.001):
  return [(start[0] + north * i, start[1] + east * i) for i in range(points)]


def laps(meters, pace, stops=0, up=0, down=0):
  """A lap for every kilometre and one for the rest, all at that pace, with as
  many seconds of standing still at the end of each."""
  parts = [1000] * (meters // 1000) + ([meters % 1000] if meters % 1000 else [])
  return [[m, pace * m / 1000, pace * m / 1000 + stops, 150, up, down] for m in parts]


def run(id, day, meters, pace=300, **more):
  row = {
    'id': id,
    'at': '%s %s' % (day, more.pop('hour', '09:00')),
    'm': meters,
    's': round(meters * pace / 1000),
    'place': 'Sea',
    'name': 'Run %d' % id,
    'path': encode(line()),
  }
  row.update(more)
  return row


def film(photos, stops, frames=100, **more):
  """A film with those photos, [(when, first frame)], as the file has it."""
  jpeg = base64.b64encode(b'\xff\xd8\xff and so on').decode()
  return {
    'frames': frames,
    'seconds': 4.2,
    'width': 80,
    'height': 100,
    'photos': photos,
    'stops': stops,
    'cover': jpeg,
    'medals': jpeg,
    **more,
  }


def log(*rows, until='2026-12-31'):
  data = json.loads(json.dumps({'until': until, 'runs': rows}))
  return my_runs.merge(None, my_runs.clean(data))['runs']


class Member:
  known_as, admin, active = my_runs.OWNER, True, True


class LogTest(unittest.TestCase):
  def test_whose_they_are(self):
    owner = Member()
    self.assertTrue(my_runs.is_owner(owner))
    self.assertFalse(my_runs.is_owner(None))
    for name, value in (('known_as', 'somebody'), ('admin', False), ('active', False)):
      other = Member()
      setattr(other, name, value)
      self.assertFalse(my_runs.is_owner(other), name)

  def test_the_egg_is_the_sub_3_of_the_owner(self):
    owner, other = Member(), Member()
    other.known_as = 'somebody'

    def boards(*rows, key='marathon'):
      rows = [{'member': member, 'value': value} for member, value in rows]
      half = {'key': 'half', 'rows': [{'member': owner, 'value': 5000}]}
      return [half, {'key': key, 'rows': rows}]

    for place, rows in enumerate(([(owner, 10799.9)], [(other, 9000), (owner, 10700)])):
      found = my_runs.egg(boards(*rows))
      self.assertIs(found['member'], owner)
      self.assertEqual(found['value'], rows[place][1])
    self.assertIsNone(my_runs.egg(boards((owner, 10800))))
    self.assertIsNone(my_runs.egg(boards((other, 9000))))
    self.assertIsNone(my_runs.egg(boards((owner, 10700), key='farthest')))
    self.assertIsNone(my_runs.egg([]))

  def test_a_file_that_is_not_one(self):
    good = run(1, '2026-01-01', 5000)
    self.assertEqual(len(my_runs.clean({'until': '2026-01-02', 'runs': [good]})['runs']), 1)
    for data in (
      None,
      [],
      {},
      {'until': '2026-01-02'},
      {'until': '2026-01-02', 'runs': []},
      {'until': 'yesterday', 'runs': [good]},
      {'until': '2026-01-02', 'runs': [dict(good, at='2026-01-01')]},
      {'until': '2026-01-02', 'runs': [dict(good, m=0)]},
      {'until': '2026-01-02', 'runs': [dict(good, m=float('inf'))]},
      {'until': '2026-01-02', 'runs': [dict(good, path='_p~iF~ps|')]},
      {'until': '2026-01-02', 'runs': [dict(good, path='<svg>')]},
      {'until': '2026-01-02', 'runs': [dict(good, laps=[[1000, 300]])]},
      {'until': '2026-01-02', 'runs': [dict(good, laps=[[1000, 0, 0, 0, 0, 0]])]},
      {'until': '2026-01-02', 'runs': [dict(good, laps=[[1000, float('nan'), 0, 0, 0, 0]])]},
      {'until': '2026-01-02', 'runs': [dict(good, extra='some more')]},
      {'until': '2026-01-02', 'runs': [dict(good, video='https://youtu.be/12345678901')]},
      {'until': '2026-01-02', 'runs': [dict(good, video='"onclick="')]},
      {'until': '2026-01-02', 'runs': 'all of them'},
    ):
      with self.assertRaises(ValueError, msg=data):
        my_runs.clean(data)

  def test_what_garmin_did_not_know_is_empty(self):
    [row] = my_runs.clean(
      {'until': '2026-01-02', 'runs': [{'id': '7', 'at': '2026-01-01 09:00', 'm': 5000, 's': 1500}]}
    )['runs']
    self.assertEqual((row['id'], row['up'], row['hr'], row['steps']), (7, 0, 0, 0))
    self.assertEqual((row['name'], row['place'], row['path']), ('', '', ''))
    self.assertEqual((row['best'], row['laps']), ({}, []))

  def test_a_new_file_adds_to_the_old(self):
    old = my_runs.merge(
      None,
      my_runs.clean(
        {
          'until': '2026-01-05',
          'runs': [run(2, '2026-01-02', 5000), run(1, '2026-01-01', 5000)],
        }
      ),
    )
    self.assertEqual([row['id'] for row in old['runs']], [1, 2])
    new = my_runs.clean(
      {'until': '2026-01-04', 'runs': [run(2, '2026-01-02', 6000), run(3, '2026-01-04', 5000)]}
    )
    both = my_runs.merge(old, new)
    self.assertEqual(
      [(row['id'], row['m']) for row in both['runs']], [(1, 5000), (2, 6000), (3, 5000)]
    )
    self.assertEqual(both['until'], '2026-01-05')

  def test_a_pull_has_everything_since_a_day(self):
    old = log(
      run(1, '2026-01-31', 5000),
      run(2, '2026-02-01', 5000),
      run(3, '2026-02-02', 5000, extra=300),
      run(4, '2026-02-03', 5000),
    )
    new = log(run(5, '2026-02-04', 5000), run(3, '2026-02-02', 6000))
    # Of those since that day the second isn't there any more, and neither is the one to keep.
    both = my_runs.mix(old, new, '2026-02-01', keep={4})
    self.assertEqual(
      [(row['id'], row['m']) for row in both], [(1, 5000), (3, 6000), (4, 5000), (5, 5000)]
    )
    self.assertEqual(both[1]['extra'], 300)
    ids = lambda rows: [row['id'] for row in rows]
    self.assertEqual(ids(my_runs.mix(old, new, '')), [3, 5])  # since ever
    self.assertEqual(ids(my_runs.mix(old, new)), [1, 2, 3, 4, 5])  # a file that only adds
    data = my_runs.merge(
      {'until': '2026-02-03', 'runs': old, 'squares': ['36.500 18.500']},
      {'until': '2026-02-05', 'runs': new},
      '2026-02-02',
    )
    self.assertEqual((data['until'], ids(data['runs'])), ('2026-02-05', [1, 2, 3, 5]))
    self.assertEqual(data['squares'], ['36.500 18.500'])  # for doors.py


class CountingTest(unittest.TestCase):
  def test_what_was_added_by_hand_stays(self):
    by_hand = {'official': 11000, 'extra': 300, 'video': 'a-Video_123'}
    old = my_runs.merge(
      None, {'until': '2026-01-01', 'runs': log(run(1, '2026-01-01', 5000, **by_hand))}
    )
    self.assertEqual({key: old['runs'][0][key] for key in my_runs.EXTRAS}, by_hand)
    # Garmin has the same run again, with another name and nothing of that.
    new = my_runs.clean(
      {
        'until': '2026-01-02',
        'runs': [run(1, '2026-01-01', 5000, name='New'), run(2, '2026-01-02', 5000)],
      }
    )
    first, second = my_runs.merge(old, new)['runs']
    self.assertEqual((first['name'], first['video'], first['extra']), ('New', 'a-Video_123', 300))
    self.assertFalse(set(my_runs.EXTRAS) & set(second))
    # And what they add later counts.
    [again] = my_runs.merge(
      old, {'until': '2026-01-01', 'runs': log(run(1, '2026-01-01', 5000, extra=400))}
    )['runs']
    self.assertEqual((again['extra'], again['official']), (400, 11000))

  def test_what_the_legs_did_counts(self):
    for meters, halves, marathons, step in (
      (9999, 0, 0, 'short'),
      (21000, 0, 0, 'ten'),
      (21098, 1, 0, 'half'),
      (42194, 1, 0, 'thirty'),
      (42195, 2, 1, 'marathon'),
      (50000, 2, 1, 'ultra'),
      (100000, 4, 2, 'ultra'),
    ):
      found = my_runs.halves(meters), my_runs.marathons(meters), my_runs.step_of(meters)
      self.assertEqual(found, (halves, marathons, step), meters)

  def test_years(self):
    runs = log(
      run(1, '2025-12-30', 10000),
      run(2, '2025-12-31', 42195),
      run(3, '2027-01-10', 22000),
    )
    now, empty, first = my_runs.years(runs, date(2027, 1, 20))
    self.assertEqual((first['year'], first['runs'], first['halves']), (2025, 2, 2))
    self.assertEqual((first['marathons'], first['thirties'], first['ultras']), (1, 1, 0))
    self.assertAlmostEqual(first['day'], 52.195 / 365)
    self.assertAlmostEqual(first['every'], 365 / 2)
    self.assertFalse(first['running'])
    self.assertEqual((empty['year'], empty['km'], empty['every']), (2026, 0, None))
    # Only its days so far count in the year that is still running.
    self.assertTrue(now['running'])
    self.assertAlmostEqual(now['week'], 22 / 20 * 7)
    self.assertAlmostEqual(now['heading'], 22 / 20 * 365)
    # A new year waits for its first run.
    ahead = my_runs.years(runs, date(2028, 1, 2))
    self.assertEqual([row['year'] for row in ahead], [2027, 2026, 2025])
    self.assertFalse(ahead[0]['running'])
    whole = my_runs.total(runs, date(2027, 1, 20))
    self.assertAlmostEqual(whole['km'], 74.195)
    self.assertAlmostEqual(whole['day'], 74.195 / 387)

  def test_next_round(self):
    self.assertEqual(my_runs.next_round(7, 5), {'goal': 10, 'left': 3})
    self.assertEqual(my_runs.next_round(10, 5), {'goal': 15, 'left': 5})

  def test_calendar(self):
    runs = log(
      run(1, '2024-02-29', 5000),
      run(2, '2024-02-29', 22000, name='The long one'),
      run(3, '2025-01-01', 5000),
    )
    now, leap = my_runs.calendar(runs, date(2025, 1, 6))
    self.assertEqual((now['year'], len(now['cells'])), (2025, 6))
    self.assertEqual((leap['year'], len(leap['cells']), len(leap['months'])), (2024, 366, 12))
    [day] = [cell for cell in leap['cells'] if cell['step']]
    self.assertEqual((day['day'], day['step'], day['km']), (date(2024, 2, 29), 'half', 27))
    self.assertEqual(day['name'], 'The long one')
    self.assertEqual(day['row'], 3)  # a Thursday
    # 1 January 2025 was a Wednesday: the next Monday starts a column.
    self.assertEqual([(c['column'], c['row']) for c in now['cells'][-2:]], [(0, 6), (1, 0)])

  def test_a_year_against_the_other(self):
    runs = log(run(1, '2025-01-02', 5000), run(2, '2025-01-03', 6000), run(3, '2026-01-01', 7000))
    lines = my_runs.race_of_years(runs, date(2026, 1, 2))
    self.assertEqual(lines[0]['km'][:4], [0, 5, 11, 11])
    self.assertEqual(len(lines[0]['km']), 365)
    self.assertEqual(lines[1], {'year': 2026, 'km': [7, 7]})
    # The names at the end of the lines never sit on each other.
    many = [{'year': 2020 + i, 'km': [100 - i]} for i in range(5)]
    spots = my_runs.end_labels(many)
    self.assertEqual(spots[2020], 0)
    self.assertTrue(all(spots[2021 + i] - spots[2020 + i] >= 6 for i in range(4)))

  def test_in_a_row(self):
    runs = log(
      run(1, '2026-01-01', 5000),
      run(2, '2026-01-02', 30000),
      run(3, '2026-01-03', 22000),
      run(4, '2026-01-03', 1000),
      run(5, '2026-01-10', 43000),
    )
    self.assertEqual(my_runs.streak(runs), (3, date(2026, 1, 1), date(2026, 1, 3)))
    self.assertEqual(my_runs.streak(runs, my_runs.HALF), (2, date(2026, 1, 2), date(2026, 1, 3)))
    self.assertEqual(my_runs.streak(runs, my_runs.ULTRA), (0, None, None))
    km = lambda row: row['m'] / 1000
    self.assertEqual(my_runs.best_days(runs, 7, km), (58, date(2025, 12, 28), date(2026, 1, 3)))
    self.assertEqual(my_runs.best_days(runs, 10, km)[0], 101)

  def test_on_this_day(self):
    runs = log(
      run(1, '2024-05-05', 5000),
      run(2, '2025-05-05', 5000),
      run(3, '2025-05-05', 9000),
      run(4, '2025-05-06', 9000),
      run(5, '2026-05-05', 9000),
    )
    self.assertEqual([row['id'] for row in my_runs.on_this_day(runs, date(2026, 5, 5))], [3, 1])


class BestTest(unittest.TestCase):
  def test_the_fastest(self):
    runs = log(
      run(1, '2026-01-01', 10000, best={'1000': 240, '5000': 1300}),
      # The GPS jumped: nobody runs a kilometre in a minute.
      run(2, '2026-01-02', 10000, best={'1000': 60, '5000': 1290}),
    )
    self.assertEqual(
      [(meters, seconds, row['id']) for meters, seconds, row in my_runs.bests(runs)],
      [(1000, 240, 1), (5000, 1290, 2)],
    )

  def test_the_story(self):
    runs = log(
      run(1, '2026-01-01', 3000),
      run(2, '2026-01-05', 12000),
      run(3, '2026-01-09', 22000),
      # The first of 30 and the first marathon in one.
      run(4, '2026-02-01', 42195, pace=320),
      run(5, '2026-03-01', 42195, pace=250),
      run(6, '2026-04-01', 60000, pace=400),
      run(7, '2026-05-01', 90000, pace=400),
    )
    found = my_runs.story(runs)
    self.assertEqual(
      [(moment['run']['id'], moment['what'], moment['value']) for moment in found],
      [
        (1, 'first', 0),
        (2, 'ten', 0),
        (3, 'half', 0),
        (4, 'marathon', 0),
        (5, 'under', my_runs.THREE_HOURS),
        (6, 'ultra', 0),
        (7, 'longest', 0),
      ],
    )
    self.assertEqual([moment['day'] for moment in found][:3], [1, 5, 9])

  def test_every_so_many_kilometres(self):
    runs = log(*[run(i, '2026-01-%02d' % i, 900000) for i in range(1, 13)])
    whole = {moment['run']['id']: moment['value'] for moment in my_runs.story(runs)}
    self.assertEqual((whole[6], whole[12]), (5000, 10000))

  def test_the_chart_fits(self):
    self.assertEqual(my_runs.paces(log(run(1, '2026-01-01', 5000)))['marks'], [])
    runs = log(
      run(1, '2024-12-31', 5000),
      run(2, '2025-01-01', 22000, pace=240),
      run(3, '2026-12-31', 60000, pace=600),
    )
    chart = my_runs.paces(runs)
    fast, slow = chart['marks']
    self.assertEqual((fast['run']['id'], fast['x'], slow['step']), (2, 0, 'ultra'))
    self.assertLess(fast['y'], slow['y'])
    for mark in chart['marks']:
      self.assertTrue(0 <= mark['x'] < 100 and 0 < mark['y'] < 100)
    self.assertEqual([year for year, _, _ in chart['years']], [2025, 2026])
    self.assertEqual((chart['lines'][0][1], round(chart['lines'][-1][1])), (0, 100))


class StageTest(unittest.TestCase):
  def test_under_three_hours(self):
    slow = run(1, '2026-01-01', 42195, pace=256, laps=laps(42195, 256))
    self.assertIsNone(my_runs.under_three(log(slow)))
    # Faster, but Garmin has no laps for it.
    self.assertIsNone(my_runs.under_three(log(run(2, '2026-01-02', 42195, pace=240))))
    # The first half a little behind, the second well ahead.
    race = laps(42195, 260)[:21] + laps(42195, 250)[21:]
    found = my_runs.under_three(
      log(slow, run(3, '2026-01-03', 42195, pace=255, laps=race), run(4, '2026-01-04', 80000))
    )
    self.assertEqual(found['run']['id'], 3)
    seconds = sum(lap[1] for lap in race)
    self.assertAlmostEqual(found['spare'], my_runs.THREE_HOURS - seconds)
    self.assertAlmostEqual(sum(found['halves']), seconds)
    self.assertGreater(*found['halves'])
    self.assertAlmostEqual(found['behind'], 42195 * found['spare'] / my_runs.THREE_HOURS)
    self.assertEqual(found['least']['km'], 21)
    self.assertLess(found['least']['ahead'], 0)
    self.assertIs(found['most'], found['points'][-1])
    self.assertAlmostEqual(found['points'][-1]['ahead'], found['spare'])
    # Where the page draws it: one more than the laps, and ahead is up.
    self.assertEqual(len(found['ys']), len(found['laps']) + 1)
    self.assertTrue(all(0 < y < 100 for y in found['ys']))
    self.assertLess(found['ys'][-1], found['zero'])
    self.assertAlmostEqual(found['points'][-1]['x'], 100)

  def test_a_finish_further_than_the_watch(self):
    race = run(1, '2026-01-01', 42200, pace=250, laps=laps(42200, 250))
    self.assertIsNone(my_runs.under_three(log(race))['more'])
    # The race has it under three hours too: nothing was lost.
    under = my_runs.under_three(log(dict(race, official=10700, extra=500)))
    self.assertIsNone(under['more'])
    self.assertAlmostEqual(under['points'][-1]['x'], 100)
    found = my_runs.under_three(log(dict(race, official=10860, extra=500)))
    more = found['more']
    self.assertEqual((more['meters'], more['seconds'], more['ahead']), (500, 10860 - 10550, -60))
    self.assertAlmostEqual(found['spare'], 250)
    # One more lap for the page to play, and it ends under the line.
    self.assertEqual(found['laps'][-1], [500, 310, 310])
    self.assertEqual(len(found['laps']), len(race['laps']) + 1)
    self.assertEqual(len(found['ys']), len(found['laps']) + 1)
    self.assertEqual(found['ys'][-1], more['y'])
    self.assertTrue(found['zero'] < more['y'] < 100)
    self.assertAlmostEqual(found['points'][-1]['x'], 100 * 42200 / 42700)

  def test_the_longest(self):
    short = run(1, '2026-01-01', 5000)
    self.assertIsNone(my_runs.longest(log(short)))
    row = laps(90000, 300, stops=60, up=2)
    for lap in row[42:]:
      lap[1:3] = [280, 340]
    found = my_runs.longest(log(short, run(2, '2026-06-01', 90000, hour='05:00', laps=row)))
    self.assertEqual(found['run']['id'], 2)
    self.assertEqual(
      (found['start'], len(found['halves']), len(found['marathons'])), ('05:00', 4, 2)
    )
    self.assertEqual(found['stops'], 90 * 60)
    first, second = found['marathons']
    self.assertEqual(first, round(42 * 300 + 0.195 * 280))
    self.assertLess(second, first)
    # 21 laps with their stops, and 97.5 metres more.
    self.assertEqual(found['halves'][0]['seconds'], round(21.0975 * 300))
    self.assertEqual(found['halves'][0]['clock'], '07:06')
    self.assertEqual(found['finish'], my_runs.clock(found['run'], 42 * 360 + 48 * 340))
    # Uphill all the way.
    self.assertEqual(len(found['ys']), 91)
    self.assertEqual((found['ys'][0], found['ys'][-1]), (50, 20))
    self.assertEqual(found['ys'], sorted(found['ys'], reverse=True))
    self.assertIn('--night', found['sky'][0][0])
    self.assertIn('--day', found['sky'][-1][0])

  def test_the_map_of_a_stage(self):
    row = run(1, '2026-01-01', 45000, laps=laps(45000, 300), path=encode(line(400)))
    [row] = log(row)
    drawn = my_runs.stage_map(row)
    self.assertEqual(len(drawn['pieces']), 45)
    (left, _), (right, _) = drawn['ends']
    self.assertLess(left, right)

  def test_without_a_route_it_is_a_lap_of_a_track(self):
    row = run(1, '2026-01-01', 45000, laps=laps(45000, 300), path='')
    [row] = log(row)
    drawn = my_runs.stage_map(row)
    self.assertEqual(len(drawn['pieces']), 45)
    self.assertEqual(*drawn['ends'])  # it ends where it starts
    self.assertGreater(drawn['width'], drawn['height'])
    [one] = my_runs.wall([row])
    self.assertTrue(one['route'].startswith('M'))
    # To the left, as everybody runs it: then what is inside of it counts as more than 0.
    track = my_runs.track()
    inside = sum(a[1] * b[0] - b[1] * a[0] for a, b in zip(track, track[1:]))
    self.assertGreater(inside, 0)

  def test_there_is_light_all_day(self):
    [row] = log(run(1, '2026-01-01', 5000, hour='00:00'))
    for minute in range(0, 24 * 60, 7):
      self.assertRegex(my_runs.light(row, minute * 60), r'^color-mix\(in srgb, var\(--\w+\) \d+%')
    self.assertEqual(my_runs.clock(row, 25 * 3600 + 61), '01:01')

  def test_every_light_has_its_colours(self):
    with open(os.path.join(MAIN, 'static', 'src', 'style', 'my-runs.css'), encoding='utf-8') as css:
      style = css.read()
    for name in {name for _, name in my_runs.LIGHT}:
      # On the map and in the sky.
      self.assertEqual(style.count('--%s:' % name), 2, name)

  def test_the_stops_are_at_the_end_of_a_lap(self):
    row = [[1000, 300, 360, 0, 0, 0], [500, 150, 150, 0, 0, 0]]
    self.assertEqual(my_runs.passed(row, 500), 150)
    self.assertEqual(my_runs.passed(row, 1000, stops=True), 300)
    self.assertEqual(my_runs.passed(row, 1250), 375)
    self.assertEqual(my_runs.passed(row, 1250, stops=True), 435)


class RouteTest(unittest.TestCase):
  def test_a_film(self):
    good = film(
      [['2026-01-01 10:00', 0], ['2026-01-02 10:00', 1], ['2026-01-03 10:00', 31]],
      [{'photo': 1, 'frame': 1, 'frames': 30, 'medal': 0, 'name': 'The gold one'}],
    )
    found, pictures = my_runs.clean_film(json.loads(json.dumps(good)))
    self.assertEqual((found['frames'], found['seconds']), (100, 4.2))
    self.assertEqual(found['photos'][2], ['2026-01-03 10:00', 31])
    self.assertEqual((found['stops'][0]['medal'], found['stops'][0]['name']), (0, 'The gold one'))
    self.assertEqual(set(pictures), {'cover', 'medals'})
    self.assertTrue(all(jpeg.startswith(b'\xff\xd8') for jpeg in pictures.values()))
    self.assertNotIn('cover', found)
    stop = good['stops'][0]
    for data in (
      None,
      {},
      dict(good, frames=0),
      dict(good, frames=31),
      dict(good, seconds=float('inf')),
      dict(good, height='tall'),
      dict(good, photos=[]),
      dict(good, photos=[['2026-01-01 10:00', 5]]),
      dict(good, photos=[['2026-01-01', 0]]),
      dict(good, photos=good['photos'][::-1]),
      dict(good, stops=[dict(stop, photo=3)]),
      dict(good, stops=[dict(stop, frames=100)]),
      dict(good, stops=[dict(stop, frames=0)]),
      dict(good, stops=[dict(stop, medal=-1)]),
      dict(good, stops=[dict(stop, medal='gold')]),
      dict(good, cover='<svg>'),
      dict(good, medals=base64.b64encode(b'<svg>').decode()),
    ):
      with self.assertRaises(ValueError, msg=data):
        my_runs.clean_film(data)
    self.assertTrue(my_runs.is_film(b'\0\0\0\x20ftypisom'))
    self.assertFalse(my_runs.is_film(b'{"until": "2026-01-01"}'))
    self.assertFalse(my_runs.is_film(b''))

  def test_whose_photo_it_is(self):
    runs = log(
      run(1, '2026-01-01', 10000, hour='08:00'),  # until 8:50
      run(2, '2026-01-01', 10000, hour='18:00'),
      run(3, '2026-01-02', 10000, hour='08:00'),
    )
    for at, id in (
      ('2026-01-01 08:20', 1),
      ('2026-01-01 09:30', 1),
      ('2026-01-01 17:55', 2),
      ('2026-01-01 14:30', 2),
      ('2026-01-02 03:30', 3),
      ('2026-01-01 02:30', None),
      ('2026-01-05 08:00', None),
    ):
      found = my_runs.run_of(at, runs)
      self.assertEqual(found and found['id'], id, at)
    self.assertIsNone(my_runs.run_of('2026-01-01 08:20', []))

  def test_the_film_knows_the_runs(self):
    runs = log(
      run(1, '2026-01-01', 10400), run(2, '2026-01-02', 10400), run(3, '2026-02-02', 50000)
    )
    found, _ = my_runs.clean_film(
      film(
        [
          ['2025-12-31 10:00', 0],
          ['2026-01-01 09:50', 1],
          ['2026-01-02 10:00', 2],
          ['2026-01-02 10:05', 22],
          ['2026-01-20 10:00', 42],
          ['2026-02-02 11:00', 62],
        ],
        [
          {'photo': 2, 'frame': 2, 'frames': 20, 'medal': 0},
          {'photo': 3, 'frame': 22, 'frames': 20},
          {'photo': 4, 'frame': 42, 'frames': 20},
          {'photo': 5, 'frame': 62, 'frames': 20, 'medal': 1},
        ],
      )
    )
    page = my_runs.timelapse(found, runs)
    self.assertEqual([row[0] for row in page['photos']], [0, 1, 2, 22, 42, 62])
    self.assertEqual([row[1] for row in page['photos']][::5], ['2025-12', '2026-02'])
    self.assertEqual([row[2] for row in page['photos']], [0, 10, 21, 21, 21, 71])
    # Two photos of one medal, one from no run at all, and another medal.
    self.assertEqual(
      [(stop['frame'], stop['place']) for stop in page['stops']], [(2, 0), (22, 0), (62, 1)]
    )
    self.assertEqual([stop['run']['id'] for stop in page['shelf']], [2, 3])
    self.assertEqual(page['medals'], 2)

  def test_decode_and_encode(self):
    # The example of Google's own page about it.
    path = '_p~iF~ps|U_ulLnnqC_mqNvxq`@'
    points = [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]
    self.assertEqual(my_runs.decode(path), points)
    self.assertEqual(encode(points), path)
    self.assertEqual((my_runs.decode(''), encode([])), ([], ''))
    there = [(round(lat, 5), round(lon, 5)) for lat, lon in line()]
    self.assertEqual(my_runs.decode(encode(there)), there)

  def test_a_route_in_pieces(self):
    there = [(round(lat, 5), round(lon, 5)) for lat, lon in line(9)]
    row = {'path': ' '.join(map(encode, (there[1:4], there[6:8]))), 'exact': encode(there)}
    self.assertEqual(my_runs.pieces(row), [there[1:4], there[6:8]])
    self.assertEqual(my_runs.line(row), there[1:4] + there[6:8])
    self.assertEqual(my_runs.exact(row), there)
    self.assertEqual(my_runs.exact({'path': encode(there)}), there)
    self.assertEqual(my_runs.pieces({'path': ''}), [])

  def test_a_frame_goes_both_ways(self):
    spot, point = my_runs.frame(line(), 300, 200, 10)
    for one in line():
      for a, b in zip(point(spot(one)), one):
        self.assertAlmostEqual(a, b)

  def test_a_drawing_stays_in_its_box(self):
    self.assertEqual(my_runs.drawing([[], [SEA]]), [])
    paths = my_runs.drawing([line(), line(start=(37, 19), north=-0.01)], 300, 200, 10)
    self.assertEqual(len(paths), 2)
    for path in paths:
      for spot in path[1:].split(' '):
        x, y = map(float, spot.split(','))
        self.assertTrue(9.9 <= x <= 290.1 and 9.9 <= y <= 190.1, spot)
    # North is up.
    [path] = my_runs.drawing([[(36, 18), (37, 18)]])
    first, last = (float(spot.split(',')[1]) for spot in path[1:].split(' '))
    self.assertGreater(first, last)

  def test_thin_keeps_the_ends(self):
    route = line(1000)
    less = my_runs.thin(route, 100)
    self.assertLess(len(less), 110)
    self.assertEqual((less[0], less[-1]), (route[0], route[-1]))
    self.assertEqual(my_runs.thin([], 100), [])

  def test_the_wall(self):
    runs = log(
      run(1, '2026-01-01', 42195, pace=300),
      run(2, '2026-01-02', 41000, pace=200),
      # Two in one: the faster of them counts.
      run(3, '2026-01-03', 90000, pace=320, best={'42195': 12000}),
    )
    double, single = my_runs.wall(runs)
    self.assertEqual((double['run']['id'], double['place'], double['marathon']), (3, 1, 12000))
    self.assertEqual((single['run']['id'], single['place']), (1, 2))
    self.assertTrue(single['route'].startswith('M'))
    # A gap or two are too small to see, but not round and round.
    for count, lines in ((3, 1), (4, 4)):
      runs[0]['path'] = ' '.join([encode(line())] * count)
      self.assertEqual(my_runs.wall(runs)[1]['route'].count('M'), lines)

  def test_places(self):
    far = encode(line(start=(37.5, 19.5)))
    runs = log(
      run(1, '2026-01-01', 5000),
      run(2, '2026-01-02', 5000),
      run(3, '2026-01-03', 5000, path=far),
      run(4, '2026-01-04', 9000, place='Another sea', path=far),
      run(5, '2026-01-05', 9000, place='', path=far),
    )
    sea, other = my_runs.places(runs)
    # The one at the other end of the same place would leave the rest two dots.
    self.assertEqual((sea['name'], sea['runs'], sea['km'], len(sea['routes'])), ('Sea', 3, 15, 2))
    self.assertEqual((other['name'], other['runs']), ('Another sea', 1))
    # Where nothing is left of a route there is a lap of a track.
    [nothing] = my_runs.places(log(run(6, '2026-01-06', 7000, path='')))
    self.assertEqual(nothing['routes'], my_runs.drawing([my_runs.track()]))

  def test_replay(self):
    far = encode(line(start=(50, 5)))
    runs = log(
      run(1, '2026-01-01', 5000),
      run(2, '2026-01-02', 42195, pace=250, laps=laps(42195, 250)),
      run(3, '2026-01-03', 60000, path=far),
      run(4, '2026-01-04', 5000, path=''),
    )
    found = my_runs.replay(runs)
    south, west, north, east = found['box']
    self.assertTrue(36 < south < north < 37 and 18 < west < east < 19)
    self.assertEqual([row['special'] for row in found['runs']], [False, True, True, False])
    self.assertEqual([row['marathons'] for row in found['runs']], [0, 1, 1, 0])
    self.assertEqual([row['ultra'] for row in found['runs']], [False, False, True, False])
    # Only the ones that the page says something about have a name and a time.
    self.assertEqual([row['name'] for row in found['runs']], ['', 'Run 2', 'Run 3', ''])
    self.assertEqual([bool(row['seconds']) for row in found['runs']], [False, True, True, False])
    nowhere = my_runs.replay(log(run(1, '2026-01-01', 5000, path='')))
    self.assertIsNone(nowhere['box'])
    self.assertEqual(len(nowhere['runs']), 1)

  def test_the_kilometres_of_the_map(self):
    runs = log(
      run(1, '2025-01-01', 5000),
      run(2, '2025-01-02', 10000),
      run(3, '2025-01-03', 7000),
      run(4, '2026-01-01', 42195),
      run(5, '2026-01-02', 6000),
      run(6, '2026-01-03', 900),
    )
    self.assertEqual(my_runs.counted(runs), [run['m'] for run in runs])
    for one, seen in zip(runs, (4000, 8000, None, 41000, 5200, 0)):
      if seen is not None:
        one['seen'] = seen
    found = my_runs.counted(runs, {4})
    # Each as long as its line, and a year is as long as it was.
    self.assertEqual(found[:3], [5000, 10000, 7000])
    self.assertEqual(found[3:], [42195, 6000, 900])
    runs[1]['seen'] = 9000
    one, two, three = my_runs.counted(runs, {4})[:3]
    self.assertEqual((one + two, three), (15000, 7000))
    self.assertAlmostEqual(two / one, 9 / 4, places=3)


if __name__ == '__main__':
  unittest.main()
