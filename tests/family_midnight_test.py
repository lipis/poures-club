"""New Year's Eve in the family (main/family_midnight.py, and the clock of its film in
main/static/src/script/site/family-midnight.ts). The second part needs node and
`pnpm install`, as the site does."""

from datetime import datetime, timedelta
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import family_midnight  # noqa: E402
import family_room  # noqa: E402

MIDNIGHT = datetime(2026, 12, 31, 22)  # in Greece it is two hours later
MOMENT = timedelta(seconds=1)


def sheet(at, year=None):
  """The id of what somebody drew then, in UTC."""
  return family_room.name_of(5, round((at - datetime(1970, 1, 1)).total_seconds() * 1000), year)


class FamilyMidnightTest(unittest.TestCase):
  def test_the_last_four_days_of_a_year(self):
    opens = datetime(2026, 12, 27, 22)
    for now in (opens - MOMENT, MIDNIGHT, MIDNIGHT + MOMENT, datetime(2027, 7, 1)):
      self.assertIsNone(family_midnight.eve(now), now)
    for now in (opens, datetime(2026, 12, 30, 12), MIDNIGHT - MOMENT):
      self.assertEqual(family_midnight.eve(now), (MIDNIGHT, 2027), now)

  def test_each_has_one_thing_left_to_do(self):
    morning = datetime(2026, 12, 30, 22)  # the first moment of the last day
    left = lambda now, small, own, missing: family_midnight.left(
      family_midnight.eve(now), now, small, own, missing
    )
    for now, last in ((morning - MOMENT, False), (morning, True), (MIDNIGHT - MOMENT, True)):
      with self.subTest(now):
        # The cards come first, their own or those they give a hand with.
        self.assertEqual(left(now, True, True, 1), 'card')
        self.assertEqual(left(now, False, False, 2), 'help')
        self.assertEqual(left(now, True, False, 0), 'count' if last else None)
        self.assertEqual(left(now, False, False, 0), 'film' if last else None)

  def test_a_card_is_a_secret_until_its_year_is_here(self):
    card = sheet(MIDNIGHT - timedelta(days=2), 2027)
    self.assertEqual(family_room.for_year(card), 2027)
    self.assertEqual(family_room.taken(card), MIDNIGHT - timedelta(days=2))
    self.assertTrue(family_midnight.is_secret(card, MIDNIGHT - MOMENT))
    self.assertFalse(family_midnight.is_secret(card, MIDNIGHT))
    self.assertEqual(family_midnight.opened(card), MIDNIGHT)
    # Everything else can be seen at once.
    plain = sheet(MIDNIGHT - timedelta(hours=1))
    self.assertIsNone(family_room.for_year(plain))
    self.assertFalse(family_midnight.is_secret(plain, MIDNIGHT - timedelta(hours=1)))
    self.assertEqual(family_midnight.opened(plain), MIDNIGHT - timedelta(hours=1))

  def test_at_midnight_the_card_is_the_latest(self):
    ago = lambda **time: MIDNIGHT - timedelta(**time)
    drawn = [sheet(ago(hours=1)), sheet(ago(days=2), 2027), sheet(ago(days=1), 2027)]
    drawn.append(sheet(MIDNIGHT + timedelta(hours=9)))
    self.assertEqual(sorted(reversed(drawn), key=family_midnight.order), drawn)


@unittest.skipUnless(shutil.which('node'), 'needs node')
class FilmTest(unittest.TestCase):
  def play(self, *films):
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'film_pace.js'), json.dumps(films)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return json.loads(done.stdout)

  def test_its_last_round_ends_when_the_ten_seconds_start(self):
    """Whenever it starts, however many photos there are and however late they come."""
    minute = 60_000
    films = [
      [int(minutes * minute), photos, speed, late]
      for minutes in (0.7, 1, 2, 3.5, 5, 6.5, 8, 11, 13, 20, 33, 61, 240)
      for photos in (12, 40, 75)
      for speed in (0.5, 1, 2)
      for late in (0, 300, 900)
    ]
    for film, last in zip(films, self.play(*films), strict=True):
      left, photos, speed, late = film
      with self.subTest(film):
        # The seconds come by the clock, so at worst the last of the faces don't get to leave.
        self.assertAlmostEqual(last['left'], 0, delta=2500)
        # From the first year to the last, and without holes when there is time for all and
        # they come about when they should.
        self.assertEqual((last['round'][0], last['round'][-1]), (0, photos - 1))
        if late <= 300 and left > photos * 5800 + 18_000:
          self.assertEqual(last['round'], list(range(photos)))
        self.assertGreaterEqual(min(last['rates'][-1]), 0.5 * min(speed, 1))
        self.assertLessEqual(max(last['rates'][-1]), 4 / 3)

  def test_all_evening_it_goes_about_as_fast_as_they_want(self):
    films = [
      [3 * 3600 * 1000 + begins * 20_000, photos, speed, late]
      for begins in range(12)
      for photos in (12, 75)
      for speed in (0.5, 1, 2)
      for late in (0, 300, 900)
    ]
    for film, played in zip(films, self.play(*films), strict=True):
      with self.subTest(film):
        early = [rate / film[2] for rates in played['rates'][:-6] for rate in rates]
        self.assertGreater(min(early), 0.9)
        self.assertLess(max(early), 1.12)


if __name__ == '__main__':
  unittest.main()
