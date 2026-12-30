"""The crooked house (main/family_crooked.py): what it says, and what wakes up in it."""

import os
import re
import sys
import unittest
from datetime import date, timedelta

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_crooked  # noqa: E402
import i18n  # noqa: E402


def read(*path):
  with open(os.path.join(MAIN, *path), encoding='utf-8') as opened:
    return opened.read()


class FamilyCrookedTest(unittest.TestCase):
  def test_it_says_something_else_each_day(self):
    days = [date(2027, 1, 2) + timedelta(days=n) for n in range(len(family_crooked.SAYINGS))]
    self.assertEqual({family_crooked.says(day) for day in days}, set(family_crooked.SAYINGS))
    for said in family_crooked.SAYINGS:
      self.assertIn(said, i18n.EN)

  def test_the_bats_flap_all_the_way(self):
    self.assertEqual(family_crooked.flaps(timedelta(seconds=1)), family_crooked.FLAPS)
    self.assertEqual(family_crooked.flaps(timedelta(days=1)), 86400 * family_crooked.FLAPS)
    self.assertEqual(family_crooked.flaps(timedelta(milliseconds=10)), 0)

  def test_everything_that_is_tapped_has_a_name_and_a_sound(self):
    drawn = read('templates', 'macro', 'family_crooked.html')
    heard = read('static', 'src', 'script', 'site', 'family-crooked.ts')
    table = lambda name: set(
      re.findall(r"'(\w+)': ", re.search(r'# set %s = \{(.*?)\}' % name, drawn, re.S)[1])
    )
    sounds = lambda name: set(
      re.findall(
        r'^  (\w+): ', re.search(r'const %s: .*? = \{(.*?)\n\};' % name, heard, re.S)[1], re.M
      )
    )
    self.assertEqual(table('called'), table('spots'))
    # The clock strikes the hour that it is.
    self.assertEqual(sounds('SECRETS') | {'clock'}, table('spots'))
    self.assertEqual(table('drawings'), table('names'))
    self.assertEqual(sounds('ODD'), table('names'))


if __name__ == '__main__':
  unittest.main()
