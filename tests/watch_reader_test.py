"""What a member's own device takes out of the file they bring
(main/static/src/script/watch). Needs node and `pnpm install`, as the site does."""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import timedelta
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import watch_samples as made  # noqa: E402

DAY = made.athens(2026, 3, 2, 6, 0)
HOUR = timedelta(hours=1)
# Six minutes a kilometre, with one of four and a half in the middle.
EASY = [360] * 200 + [270] * 100 + [360] * 220


def apple_run():
  """5.2 km with two minutes at a red light, in the metres of the watch."""
  points = made.steps(DAY, EASY)
  waited = [
    (when + timedelta(minutes=2 if i > 350 else 0), far) for i, (when, far) in enumerate(points)
  ]
  # Nothing is written while they wait.
  metres = made.records(waited[:351]) + made.records(
    [(waited[350][0] + timedelta(minutes=2), 3500.0), *waited[351:]]
  )
  return waited, metres


def files():
  """Each file by its name."""
  made_of = {}
  waited, metres = apple_run()
  end = waited[-1][0]
  run = made.workout(DAY, end, 5.2, about={'HKElevationAscended': '6575 cm'})
  copy = made.workout(DAY + timedelta(seconds=20), end, 5.25, source='An app', device='iPhone')
  made_of['run'] = made.health(metres, run, copy)
  made_of['raw.xml'] = unzipped(made_of['run'], 'apple_health_export/export.xml')

  # Two years later the phone keeps the metres in lumps, and the route is there.
  old = made.athens(2024, 5, 5, 9, 0)
  points = made.steps(old, [300] * 1200)
  lumps = made.records([points[0], points[600], points[-1]])
  route = 'route_2024-05-05_9.58am.gpx'
  inside = (
    f'  <WorkoutRoute sourceName="{made.WATCH}"><MetadataEntry key="HKIndoorWorkout" value="1"/>'
    f'<FileReference path="/workout-routes/{route}"/></WorkoutRoute>\n'
  )
  made_of['old'] = made.health(
    lumps,
    made.workout(old, points[-1][0], 12, inside=inside, old=True),
    name='exportar.xml',
    files={route: made.gpx(points)},
  )

  # Without the metres and without a route: only if all of it is about that far.
  made_of['bare'] = made.health(
    made.workout(DAY, DAY + HOUR, 10.1),
    made.workout(DAY + 24 * HOUR, DAY + 25 * HOUR, 12),
  )

  far = made.athens(2026, 7, 1, 20, 30)  # half past one after noon in New York
  ride = made.steps(DAY + 48 * HOUR, [120] * 4100)
  parts = (
    f'  <WorkoutActivity uuid="1" startDate="{made.stamp(DAY)}"><WorkoutStatistics'
    ' type="HKQuantityTypeIdentifierDistanceCycling" sum="41" unit="km"/></WorkoutActivity>\n'
  )
  made_of['more'] = made.health(
    made.records(ride, 'Cycling', unit='mi'),
    made.workout(ride[0][0], ride[-1][0], 41, made.RIDE, inside=parts),
    made.workout(far, far + HOUR, 11, about={'HKTimeZone': 'America/New_York'}),
    made.workout(DAY, DAY + HOUR, 9, about={'HKIndoorWorkout': '1'}),
    made.workout(DAY + 72 * HOUR, DAY + 73 * HOUR, 4, made.WALK),
  )
  made_of['nothing'] = made.health(made.workout(DAY, DAY + HOUR, 4, made.WALK))

  # Strava: a list, and a file of each kind.
  ten = made.steps(DAY, [360] * 300 + [240] * 500 + [360] * 250)
  ride = made.steps(DAY + 24 * HOUR, [100] * 2000 + [90] * 2500)
  utc = 'Mar {}, 2026, 4:00:00 AM'
  rows = [
    made.activity(utc.format(2), 'Run', 10500.0, 3400, 3500, 80, 'activities/1.fit.gz'),
    made.activity(utc.format(3), 'Ride', 45000.0, 4000, 4300, 512.6, 'activities/2.tcx.gz'),
    made.activity(utc.format(4), 'Trail Run', 10500.0, 3400, 3500, 80, 'activities/3.gpx'),
    made.activity(utc.format(5), 'Virtual Ride', 60000.0, 5000, file='activities/4.fit.gz'),
    made.activity(utc.format(6), 'Run', 10000.0, 1900),  # typed in
    made.activity(utc.format(7), 'Swim', 1500.0, 1800, file='activities/5.fit.gz'),
    # They forgot to stop it and drove home, and cut that part out later.
    made.activity(utc.format(8), 'Run', 5000.0, 1700, 1800, file='activities/6.fit.gz'),
  ]
  drive = made.steps(DAY + 144 * HOUR, [340] * 500 + [60] * 1500)
  made_of['strava'] = made.strava(
    rows,
    {
      'activities/1.fit.gz': made.fit(ten, ahead=7200),
      'activities/2.tcx.gz': made.tcx(ride, 'Biking'),
      'activities/3.gpx': made.gpx(ten),
      'activities/4.fit.gz': b'never opened',
      'activities/6.fit.gz': made.fit(drive),
    },
    comment=b'made up',
  )
  # In another language, zipped again on a Mac, from older watches.
  german = [
    made.activity(
      '02.03.2026, 04:00:00', 'Lauf', 10500.0, 3400, 3500, 80, 'activities/1.fit.gz', '10,50'
    ),
    made.activity(
      '03.03.2026, 04:00:00', 'Løb', 10500.0, 3400, 3500, 80, 'activities/2.fit.gz', '10,50'
    ),
    made.activity(
      '04.03.2026, 04:00:00', 'Elsykkeltur', 50000.0, 3400, 3500, 80, 'activities/3.fit.gz'
    ),
    made.activity('irgendwann', 'Spaziergang', 3000.0, 3400, file='activities/4.gpx.gz'),
  ]
  made_of['german'] = made.strava(
    german,
    {
      'activities/1.fit.gz': made.fit(ten, order='>', short=True),
      'activities/2.fit.gz': made.fit(ten, metres=False, ahead=-3 * 3600),
      'activities/3.fit.gz': made.fit(ten, sport=21, sub=28),
      'activities/4.gpx.gz': made.gpx(ten, 'walking'),
      '__MACOSX/._1.csv': b'\0\5\x16\7',
    },
    heads='de',
    top='export_1/',
  )
  made_of['list.csv'] = unzipped(made_of['strava'], 'activities.csv')

  long = made.steps(DAY, [300] * 4240)
  made_of['marathon'] = made.strava(
    [made.activity(utc.format(2), 'Run', 42400.0, 12000, 12720, file='activities/1.fit.gz')],
    {'activities/1.fit.gz': made.fit(long)},
  )

  # With its numbers where a file of many gigabytes has them.
  with mock.patch.object(zipfile, 'ZIP64_LIMIT', 10):
    made_of['big'] = made.health(metres, run)
  made_of['letter.txt'] = b'Dear Sir, not this one.'
  made_of['photos'] = made.zipped({'one.jpg': b'\xff\xd8'})
  made_of['empty'] = b''
  return made_of


def unzipped(data, name):
  with zipfile.ZipFile(io.BytesIO(data)) as pack:
    return pack.read(name)


@unittest.skipUnless(shutil.which('node'), 'needs node')
class WatchReaderTest(unittest.TestCase):
  @classmethod
  def setUpClass(cls):
    with tempfile.TemporaryDirectory() as folder:
      paths = {}
      for name, data in files().items():
        paths[name] = os.path.join(folder, name)
        with open(paths[name], 'wb') as out:
          out.write(data)
      told = subprocess.run(
        ['node', os.path.join(ROOT, 'tests', 'watch_reader.js'), *paths.values()],
        capture_output=True,
        check=True,
        cwd=ROOT,
        env=os.environ | {'TZ': 'Europe/Athens'},
      )
      answers = json.loads(told.stdout)
      cls.answers = {name: answers[path] for name, path in paths.items()}

  def only(self, name, sport='runs'):
    rows = self.answers[name][sport]
    self.assertEqual(len(rows), 1)
    return rows[0]

  def test_a_run_of_the_watch(self):
    self.assertEqual(
      self.only('run'),
      {
        'at': '2026-03-02 06:00',
        'm': 5200,
        's': 1902,
        'up': 66,
        # The fast kilometre, and the red light counts in the longer ones.
        'best': {'1000': 270, '1609': 489, '5000': 1830},
      },
    )
    self.assertEqual(self.answers['run']['total'], 5200)
    self.assertEqual(self.answers['run']['source'], 'apple')
    self.assertEqual(self.answers['run']['rides'], [])

  def test_out_of_its_zip(self):
    self.assertEqual(self.answers['raw.xml']['runs'], self.answers['run']['runs'])

  def test_the_numbers_of_a_big_zip(self):
    self.assertEqual(self.answers['big']['runs'], self.answers['run']['runs'])

  def test_an_old_run_by_its_route(self):
    run = self.only('old')
    # It was summer time.
    self.assertEqual((run['at'], run['m']), ('2024-05-05 10:00', 12000))
    self.assertEqual(run['best'], {'1000': 300, '1609': 483, '5000': 1500, '10000': 3000})

  def test_without_the_metres(self):
    ten, twelve = self.answers['bare']['runs']
    self.assertEqual(ten['best'], {'10000': 3564})
    self.assertEqual(twelve['best'], {})

  def test_the_rest_of_a_watch(self):
    more = self.answers['more']
    self.assertEqual(more['total'], 41000 + 11000 + 9000 + 4000)
    self.assertEqual(self.only('more', 'rides')['best'], {'40000': 4800})
    indoors, abroad = more['runs']
    self.assertEqual((indoors['off'], indoors['best']), (True, {}))
    self.assertEqual(abroad['at'], '2026-07-01 14:30')

  def test_strava(self):
    strava = self.answers['strava']
    self.assertEqual(strava['source'], 'strava')
    self.assertEqual(strava['total'], 10500 + 45000 + 10500 + 60000 + 10000 + 1500 + 5000)
    first, trail, typed, cut = strava['runs']
    self.assertEqual((first['at'], first['s'], first['up']), ('2026-03-02 06:00', 3400, 80))
    for run in (first, trail):
      best = {'1000': 240, '1609': 386, '5000': 1200, '10000': 2996}
      for metres, seconds in best.items():
        self.assertAlmostEqual(run['best'][metres], seconds, delta=6)
    self.assertEqual((typed['off'], typed['best']), (True, {}))
    # By its own time, not by that of the car.
    self.assertEqual(cut['best'], {'5000': 1800})
    ride, screen = strava['rides']
    self.assertEqual((ride['m'], ride['up']), (45000, 513))
    self.assertAlmostEqual(ride['best']['40000'], 15000 * 0.1 + 25000 * 0.09, delta=2)
    self.assertEqual((screen['off'], screen['best']), (True, {}))

  def test_strava_in_another_language(self):
    first, second = self.answers['german']['runs']
    self.assertEqual(first['at'], '2026-03-02 06:00')
    # The clocks of the place, three hours behind.
    self.assertEqual(second['at'], '2026-03-02 01:00')
    for run in (first, second):
      self.assertAlmostEqual(run['best']['1000'], 240, delta=4)
      self.assertAlmostEqual(run['best']['10000'], 2996, delta=6)
    self.assertEqual(self.only('german', 'rides')['off'], True)
    self.assertEqual(self.answers['german']['total'], 10500 * 2 + 50000 + 3000)

  def test_the_kilometres_of_a_marathon(self):
    run = self.only('marathon')
    self.assertAlmostEqual(run['best']['42195'], 42.195 * 300, delta=2)
    self.assertEqual([metres for metres, _ in run['laps']], [1000] * 42 + [400])
    self.assertEqual(sum(seconds for _, seconds in run['laps']), 12720)
    self.assertNotIn('laps', self.only('run'))

  def test_only_the_list_of_strava(self):
    first = self.answers['list.csv']['runs'][0]
    self.assertEqual((first['at'], first['m']), ('2026-03-02 06:00', 10500))
    self.assertEqual(first['best'], {})

  def test_nothing_else_leaves(self):
    text = json.dumps(self.answers)
    for private in ('Never', 'Old shoes', 'Somebody', 'Δοκιμής', '171', '18.5'):
      self.assertNotIn(private, text)

  def test_how_much_is_read(self):
    for name in ('run', 'strava', 'more'):
      shares = self.answers[name]['shares']
      self.assertEqual(shares, sorted(shares))
      self.assertTrue(all(0 <= share <= 1 for share in shares))

  def test_other_files(self):
    for name in ('letter.txt', 'photos', 'empty'):
      self.assertEqual(self.answers[name], {'trouble': 'file'}, name)
    self.assertEqual(self.answers['nothing'], {'trouble': 'empty'})


if __name__ == '__main__':
  unittest.main()
