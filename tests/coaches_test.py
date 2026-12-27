"""The coaches (coaches.py): their days, their record and what the board says. Their
pages are in app_test.py."""

import os
import re
import sys
import unittest
import zipfile
from collections import namedtuple
from datetime import date

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import coaches  # noqa: E402
import flags  # noqa: E402
import i18n  # noqa: E402
import model  # noqa: E402

TODAY = date(2026, 12, 27)
Played = namedtuple('Played', 'date result elo_diff')


def days(*pairs):
  """The periods between these days, written 'month-day' of 2026 or whole."""

  def day(text):
    return date.fromisoformat(text if len(text) > 5 else '2026-' + text) if text else None

  return [model.Period(since=day(since), until=day(until)) for since, until in pairs]


def rows(*pairs):
  return [(one.since, one.until) for one in days(*pairs)]


def job(*pairs, sport='tennis', kind='main'):
  coaching_db = model.Coaching(
    id='ref',
    user_key=model.User(id=1).key,
    coach_key=model.User(id=2).key,
    sport=sport,
    kind=kind,
    periods=days(*pairs),
  )
  return coaches.Job(coaching_db, None)


def played(*matches):
  """Matches as control.player.played_matches() has them, the newest first."""
  return [Played(days((day, ''))[0].since, result, elo) for day, result, elo in matches]


class DaysTest(unittest.TestCase):
  def test_hired_and_gone(self):
    mine = coaches.started([], TODAY)
    self.assertEqual(mine, days(('12-27', '')))
    self.assertEqual(coaches.ended(days(('03-01', '')), TODAY), days(('03-01', '12-27')))

  def test_whoever_comes_back_starts_a_new_period(self):
    before = days(('01-10', '06-30'))
    self.assertEqual(coaches.started(before, TODAY), days(('01-10', '06-30'), ('12-27', '')))
    # Unless they had left only today or yesterday: then they never did.
    for left in ('12-26', '12-27'):
      self.assertEqual(coaches.started(days(('01-10', left)), TODAY), days(('01-10', '')))
    self.assertEqual(before, days(('01-10', '06-30')))

  def test_days_go_as_far_back_as_anybody_likes(self):
    self.assertEqual(
      coaches.checked(rows(('12-01', ''), ('2009-05-01', '2012-05-01')), TODAY),
      days(('2009-05-01', '2012-05-01'), ('12-01', '')),
    )
    # Leaving and coming back on the same day is fine, and so is a coach for one day.
    same_day = rows(('01-01', '05-05'), ('05-05', '05-05'), ('05-05', ''))
    self.assertEqual(len(coaches.checked(same_day, TODAY)), 3)

  def test_what_can_not_be(self):
    for wrong, why in (
      (rows(('', '05-05')), 'πρόσληψη'),
      (rows(('2027-01-01', '')), 'μέχρι σήμερα'),
      (rows(('12-01', '2027-01-01')), 'μέχρι σήμερα'),
      (rows(('0202-01-01', '')), 'ημερομηνία'),
      (rows(('05-05', '05-04')), 'πριν έρθει'),
      (rows(('01-01', '05-05'), ('05-04', '')), 'πάνω στην άλλη'),
      # Nobody comes back who hasn't left.
      (rows(('01-01', ''), ('05-05', '')), 'πάνω στην άλλη'),
    ):
      with self.assertRaisesRegex(ValueError, why) as caught:
        coaches.checked(wrong, TODAY)
      self.assertIn(str(caught.exception), i18n.EN)


class RecordTest(unittest.TestCase):
  def test_only_the_matches_of_their_days_count(self):
    matches = played(
      ('12-01', 'win', 12.0),
      ('08-01', 'loss', -50.0),
      ('06-30', 'draw', 1.5),
      ('01-10', 'loss', -4.0),
      ('01-09', 'win', 30.0),
    )
    periods = days(('01-10', '06-30'), ('11-01', ''))
    self.assertEqual(coaches.record(matches, periods), coaches.Record(1, 1, 1, 9.5))
    self.assertIsNone(coaches.record(matches, days(('12-20', ''))))

  def test_the_board_speaks_after_three_losses(self):
    main = job(('11-01', ''))
    losses = [('12-20', 'loss', -9.0), ('12-12', 'loss', -8.0), ('12-05', 'loss', -7.0)]
    older = [('11-20', 'win', 9.0)]
    self.assertIs(coaches.supported([main], played(*losses, *older)), main)
    self.assertIsNone(coaches.supported([main], played(*losses[:2], *older)))
    # One win and it is over. A draw changes nothing, as in the player's form.
    self.assertIsNone(coaches.supported([main], played(('12-21', 'win', 9.0), *losses)))
    draw = ('12-10', 'draw', 0.0)
    self.assertIs(coaches.supported([main], played(*losses[:2], draw, losses[2])), main)
    self.assertIsNone(coaches.supported([main], played(*losses[:2], draw, *older)))
    # Not for losses from before they came, or after they left, or in another sport.
    self.assertIsNone(coaches.supported([job(('12-10', ''))], played(*losses)))
    self.assertIsNone(coaches.supported([job(('11-01', '12-21'))], played(*losses)))
    self.assertIsNone(coaches.supported([job(('11-01', ''), sport='cycling')], played(*losses)))

  def test_a_farewell_is_up_for_a_week(self):
    self.assertEqual(coaches.farewells([job(('01-01', ''))], TODAY), [])
    for left, is_up in (('12-27', True), ('12-21', True), ('12-20', False), ('2025-12-27', False)):
      one = job(('2024-01-01', left))
      self.assertEqual(coaches.farewells([one], TODAY), [one] if is_up else [], left)


class FlagsTest(unittest.TestCase):
  def test_every_flag_can_be_drawn(self):
    with open(os.path.join(MAIN, 'static', 'src', 'style', 'flags.css'), encoding='utf-8') as css:
      rules = set(re.findall(r'\.fi-([a-z0-9-]+)', css.read()))
    with zipfile.ZipFile(os.path.join(MAIN, 'og', 'flags.zip')) as pictures:
      drawn = {name.removesuffix('.webp') for name in pictures.namelist()}
    keys = [key for key, _ in flags.WORLD]
    self.assertEqual(len(keys), len(set(keys)))
    self.assertEqual(set(keys) - rules, set())
    self.assertEqual(set(keys), drawn)

  def test_what_is_no_flag(self):
    self.assertEqual(flags.clean('JP'), 'jp')  # as Google says where somebody is
    for wrong in ('', None, 'xx', 'jp"><script>'):
      self.assertFalse(flags.clean(wrong))


class WordsTest(unittest.TestCase):
  def test_every_kind_and_sport_has_its_words(self):
    for name in [kind.name for kind in coaches.KINDS] + list(coaches.SPORTS.values()):
      self.assertIn(name, i18n.EN)


if __name__ == '__main__':
  unittest.main()
