"""When the giant potato of Poures MTV comes down (main/static/src/script/site/mtv-drop.ts). It needs
node and `pnpm install`, as the site does."""

import datetime
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def ms(*when):
  """A time in Greenwich."""
  return int(datetime.datetime(*when, tzinfo=datetime.UTC).timestamp() * 1000)


@unittest.skipUnless(shutil.which('node'), 'needs node')
class DropTest(unittest.TestCase):
  def drops(self, *moments, zone='Europe/Athens'):
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'mtv_drop.js'), json.dumps(moments)],
      capture_output=True,
      cwd=ROOT,
      env={**os.environ, 'TZ': zone},
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return json.loads(done.stdout)

  def test_it_is_down_when_the_year_changes(self):
    summer, before, party, after = self.drops(
      ms(2026, 7, 1), ms(2026, 12, 31, 21, 59, 30), ms(2026, 12, 31, 22, 0, 13), ms(2027, 1, 1, 12)
    )
    here = ms(2026, 12, 31, 22)
    self.assertEqual(before, summer)
    self.assertEqual(party, summer)
    self.assertEqual((summer['lands'], summer['year'], summer['isThere']), (here, 2027, False))
    self.assertEqual((summer['starts'], summer['ends']), (here - 60_000, here + 14_000))
    self.assertEqual((after['lands'], after['year']), (ms(2027, 12, 31, 22), 2028))

  def test_once_more_together_with_the_one_in_idaho(self):
    first, second, late = self.drops(
      ms(2026, 12, 31, 22, 0, 14), ms(2027, 1, 1, 7, 0, 13), ms(2027, 1, 1, 7, 0, 14)
    )
    self.assertEqual(second, first)
    self.assertEqual((first['lands'], first['isThere']), (ms(2027, 1, 1, 7), True))
    self.assertEqual((first['year'], late['year']), (2027, 2028))
    self.assertFalse(late['isThere'])

  def test_it_goes_by_the_clock_of_whoever_watches(self):
    evening = ms(2026, 12, 31, 12)
    for zone, lands in (
      ('Europe/Copenhagen', ms(2026, 12, 31, 23)),
      ('Asia/Tokyo', ms(2026, 12, 31, 15)),
      ('America/New_York', ms(2027, 1, 1, 5)),
    ):
      (found,) = self.drops(evening, zone=zone)
      self.assertEqual((found['lands'], found['isThere']), (lands, False), zone)
