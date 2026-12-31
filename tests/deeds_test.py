"""What the page of an athlete can be for, and how it is played again (main/deeds.py). The page
itself is in app_test.py."""

from datetime import date
from datetime import timedelta
import os
import re
import sys
import unittest

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import coach  # noqa: E402
from coach import CLIMB  # noqa: E402
from coach import FAR_RIDE  # noqa: E402
from coach import FAR_RUN  # noqa: E402
from coach import FIVE_K  # noqa: E402
from coach import FORTY_K  # noqa: E402
from coach import HALF  # noqa: E402
from coach import MARATHON  # noqa: E402
from coach import TEN_K  # noqa: E402
import deeds  # noqa: E402
from deeds import KM  # noqa: E402
from deeds import MILE  # noqa: E402
import garmin_club  # noqa: E402
import i18n  # noqa: E402

TODAY = date(2026, 12, 30)


def athlete(records, km=None):
  """records: {type_id: (value, days ago)}."""
  rows = {
    type_id: coach.Record(value, None if days is None else TODAY - timedelta(days))
    for type_id, (value, days) in records.items()
  }
  return coach.Athlete(rows, km)


def ids(who, places=None):
  """What it can be for, the best first."""
  return [deed.type_id for deed in deeds.deeds(who, places or {}, TODAY)]


def deed(type_id, value):
  return deeds.of_record(type_id, coach.Record(value))


def signs(one):
  return [(round(at), name) for at, name in deeds.stage(one).signs]


class DeedsTest(unittest.TestCase):
  def test_a_new_record_is_before_what_they_are_about(self):
    who = athlete({MARATHON: (14000, 400), TEN_K: (2900, 400), FIVE_K: (1300, 12)})
    self.assertEqual(ids(who), [FIVE_K, MARATHON, TEN_K])
    # A while later it is one of the others.
    who = athlete({MARATHON: (14000, 400), TEN_K: (2900, 400), FIVE_K: (1300, 61)})
    self.assertEqual(ids(who), [MARATHON, TEN_K, FIVE_K])
    # Of more new ones, what they are about.
    who = athlete({MARATHON: (14000, 12), FIVE_K: (1300, 12)})
    self.assertEqual(ids(who), [MARATHON, FIVE_K])

  def test_the_rest_go_by_their_place(self):
    who = athlete({MARATHON: (14000, 400), HALF: (6000, 400), TEN_K: (2900, 400)})
    self.assertEqual(ids(who, {MARATHON: 4, HALF: 3, TEN_K: 1}), [MARATHON, TEN_K, HALF])
    # Two that are as good: the big one.
    self.assertEqual(ids(who, {MARATHON: 4, HALF: 1, TEN_K: 1}), [MARATHON, HALF, TEN_K])

  def test_one_run_is_there_once(self):
    race = {MARATHON: (14000, 400), FAR_RUN: (42600, 400)}
    self.assertEqual(ids(athlete(race)), [MARATHON])
    self.assertEqual(ids(athlete({HALF: (6000, 40), FAR_RUN: (21300, 40)})), [HALF])
    # On another day it was another one, and without a day nobody knows.
    self.assertEqual(ids(athlete(race | {FAR_RUN: (61000, 90)})), [MARATHON, FAR_RUN])
    self.assertEqual(ids(athlete(race | {FAR_RUN: (42600, None)})), [MARATHON, FAR_RUN])

  def test_all_of_it_is_the_last_one(self):
    found = deeds.deeds(athlete({FAR_RIDE: (120000, 90)}, km=24310), {}, TODAY)
    self.assertEqual([one.key for one in found], [str(FAR_RIDE), deeds.ALL])
    self.assertEqual((found[-1].metres, found[-1].seconds), (24310000, None))
    self.assertEqual(deeds.deeds(athlete({}), {}, TODAY), [])

  def test_whoever_they_were_is_behind_them(self):
    run, ride = deed(MARATHON, 13500), deed(FAR_RIDE, 210000)
    self.assertAlmostEqual(deeds.ghost(run, 15000), 0.9)
    self.assertAlmostEqual(deeds.ghost(ride, 189000), 0.9)
    # Nobody races themselves on the same day, or after a worse one.
    for one, some in ((run, (13500, 12000)), (ride, (210000, 230000))):
      for was in (*some, None):
        self.assertIsNone(deeds.ghost(one, was))

  def test_the_day_comes_back_every_year(self):
    on = lambda day: deeds.of_record(MARATHON, coach.Record(13500, day))
    for day, is_it in (
      (date(2025, 12, 30), True),
      (date(2009, 12, 30), True),
      (TODAY, False),
      (date(2025, 12, 29), False),
      (date(2025, 11, 30), False),
      (None, False),
    ):
      self.assertEqual(deeds.is_the_day(on(day), TODAY), is_it, day)

  def test_what_a_deed_is(self):
    """How far and in how long, whichever of the two the record is about."""
    run, ride, climb = deed(MARATHON, 13500), deed(FAR_RIDE, 210000), deed(CLIMB, 3200)
    self.assertEqual((round(run.metres), run.seconds), (42195, 13500))
    self.assertEqual((ride.metres, ride.seconds), (210000, None))
    self.assertEqual([deeds.is_time(one) for one in (run, ride, climb)], [True, False, False])
    self.assertEqual([deeds.is_ride(one) for one in (run, ride, climb)], [False, True, True])
    for key in (None, '', deeds.ALL, 'nonsense', str(MARATHON)):
      self.assertFalse(deeds.on_wheels(key), key)
    self.assertTrue(deeds.on_wheels(str(FORTY_K)))

  def test_the_way_has_round_signs(self):
    self.assertEqual(signs(deed(MARATHON, 13500)), [(10000, ''), (20000, ''), (30000, '')])
    self.assertEqual([at for at, _name in signs(deed(FIVE_K, 1300))], [1000, 2000, 3000, 4000])
    self.assertEqual([at for at, _name in signs(deed(KM, 220))], [200, 400, 600, 800])
    everything = {
      **{type_id: 1000 for type_id in garmin_club.LENGTHS},
      FAR_RUN: 8300,
      FAR_RIDE: 236400,
      CLIMB: 640,
    }
    for type_id, value in everything.items():
      one = deed(type_id, value)
      on_the_way = [at for at, _name in signs(one)]
      with self.subTest(type_id):
        self.assertTrue(2 <= len(on_the_way) <= 8, on_the_way)
        self.assertEqual(on_the_way, sorted(set(on_the_way)))
        self.assertLess(on_the_way[-1], one.metres)

  def test_only_a_marathon_has_a_wall(self):
    walls = [one for one in deeds.names() if one and deeds.stage(deed(one, 50000)).wall]
    self.assertEqual(walls, [MARATHON])
    self.assertIn((deeds.WALL, ''), signs(deed(MARATHON, 13500)))

  def test_the_mountains_on_the_way_up(self):
    kind = lambda one: deeds.stage(one).kind
    self.assertEqual(kind(deed(CLIMB, 3225)), 'climb')
    names = [name for _at, name in signs(deed(CLIMB, 3225))]
    self.assertEqual(names, ['Χορτιάτης', 'Άθως', 'Όλυμπος'])
    # The three highest of those that they left behind.
    names = [name for _at, name in signs(deed(CLIMB, 6100))]
    self.assertEqual(names, ['Όλυμπος', 'Mont Blanc', 'Κιλιμάντζαρο'])
    # The top of one that is as high as they went still shows, under the flag.
    at, name = signs(deed(CLIMB, 2918))[-1]
    self.assertEqual((name, at < 2918), ('Όλυμπος', True))
    # Below all of them, how high it is.
    self.assertEqual(signs(deed(CLIMB, 800))[0][1], '')
    others = (deed(FORTY_K, 4400), deed(FIVE_K, 1300), deeds.deeds(athlete({}, 90), {}, TODAY)[0])
    self.assertEqual([kind(one) for one in others], ['ride', 'run', 'all'])

  def test_what_the_blackboard_says_by_itself(self):
    self.assertEqual(deeds.LINES.keys(), deeds.names().keys())
    self.assertEqual(set(deeds.LINES) - {None}, set(coach.NAMES))
    self.assertEqual(set(deeds.ORDER), set(coach.NAMES))
    lines = [*deeds.LINES.values(), deeds.NOTHING]
    self.assertEqual(len(set(lines)), len(lines))
    self.assertEqual(deeds.line_of(None), deeds.NOTHING)
    self.assertEqual(deeds.line_of(deed(MILE, 400)), deeds.LINES[MILE])
    for line in lines:
      # Others read it too, so it isn't said to anybody.
      self.assertNotRegex(line, r'\b(σου|εσύ|έκανες|έτρεξες)\b')
      self.assertLessEqual(len(line), deeds.LONGEST)
      for lang, words in i18n.WORDS.items():
        self.assertIn(line, words, lang)
        self.assertLessEqual(len(words[line]), deeds.LONGEST, lang)

  def test_what_somebody_typed(self):
    self.assertEqual(deeds.clean('  Δύο\n γραμμές\t και κάτι  '), 'Δύο γραμμές και κάτι')
    self.assertEqual(deeds.clean(None), '')
    self.assertEqual(deeds.clean(' \n '), '')
    self.assertEqual(len(deeds.clean('abc ' * 100)), deeds.LONGEST - 1)  # no space at the end
    self.assertTrue(re.fullmatch('a+', deeds.clean('a' * 500)))


if __name__ == '__main__':
  unittest.main()
