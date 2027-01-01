"""What the page of Metrisis works out (main/metrisis.py and main/static/src/script/site/vo2.ts)."""

from datetime import datetime
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import metrisis


class MetrisisTest(unittest.TestCase):
  def test_the_races_of_somebody(self):
    data = {'people': {'ann': {'2': {'value': 400}, '4': {'value': 2700}, '7': {'value': 9000}}}}
    self.assertEqual(metrisis.times_of('Ann', data), [[10000.0, 2700]])
    for nobody in ('bob', '', None):
      self.assertEqual(metrisis.times_of(nobody, data), [])

  def test_they_are_closed_on_a_weekend(self):
    for day, goes in ((1, 8), (2, 11), (3, 11), (4, 11)):  # January 1st 2027 is a Friday
      found = metrisis.next_day(datetime(2027, 1, day, 23, 30))
      self.assertEqual(found, datetime(2027, 1, goes, 18))

  @unittest.skipUnless(shutil.which('node'), 'needs node')
  def test_what_a_race_says(self):
    races = [[5000, 1200], [10000, 2486], [42195, 11448], [5000, 1837]]
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'vo2.js'), json.dumps(races)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    found = json.loads(done.stdout)
    # As in the tables of Daniels: 50 is 41:21 for 10 km and 3:10:49 for a marathon, 30 is 30:40.
    for (vo2, _time, _speed), says in zip(found, (49.8, 49.9, 50.0, 30.0), strict=True):
      self.assertAlmostEqual(vo2, says, delta=0.3)
    self.assertEqual([row[1] for row in found], ['20:00', '41:26', '3:10:48', '30:37'])
    self.assertAlmostEqual(found[2][2], 15.5, delta=0.6)


if __name__ == '__main__':
  unittest.main()
