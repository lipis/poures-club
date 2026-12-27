"""The clocks of the family (main/family_clock.py)."""

from collections import namedtuple
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import family_clock
import i18n
import kin
import panta_rhei

NOW = datetime(2026, 5, 10, 9, 0)  # noon in Greece
One = namedtuple('One', 'id relation')


def life(*birthday, hour=None, now=NOW):
  return family_clock.Life(date(*birthday), hour, now)


def ahead(*birthday, most=4, **more):
  return [mark.title for mark in life(*birthday, **more).coming()[:most]]


class FamilyClockTest(unittest.TestCase):
  def setUp(self):
    speaking = mock.patch.object(i18n, 'get_lang', return_value='en')
    speaking.start()
    self.addCleanup(speaking.stop)

  def test_the_numbers_are_round_in_tens(self):
    for unit, numbers in family_clock.NUMBERS.items():
      self.assertEqual(list(numbers), sorted(set(numbers)), unit)
      for number in numbers:
        if unit != 'years' and not (unit == 'months' and number < 12):
          self.assertLessEqual(len(str(number).rstrip('0')), 2, (unit, number))

  def test_there_is_something_for_every_age(self):
    self.assertEqual(ahead(2026, 5, 9), ['1,000,000 seconds', '1 month', '1,000 hours', '2 months'])
    self.assertEqual(ahead(2025, 5, 20, most=3), ['1 year', '400 days', '10,000 hours'])
    self.assertEqual(ahead(2018, 9, 1, most=3), ['70,000 hours', '8 years', '3,000 days'])
    self.assertEqual(ahead(1944, 3, 3, most=2), ['83 years', '1,000 months'])
    # As old as anybody may be.
    self.assertTrue(ahead(1916, 1, 1))

  def test_a_number_comes_on_its_second_and_a_birthday_for_the_day(self):
    born = life(2000, 5, 10, hour=time(7, 30))
    self.assertEqual(born.at(1000, 'hours'), born.start + timedelta(hours=1000))
    self.assertEqual(panta_rhei.to_local(born.at(26, 'years')), panta_rhei.to_local(born.midnight))
    # All day long it is the birthday that shows, and then what comes after it.
    for now, title, reached in (
      (datetime(2026, 5, 9, 20, 59), '26 years', False),
      (datetime(2026, 5, 9, 21, 0), '26 years', True),
      (datetime(2026, 5, 10, 20, 59), '26 years', True),
      (datetime(2026, 5, 10, 21, 0), '27 years', False),
    ):
      somebody = One(1, kin.BY_KEY['sister'])
      clock = family_clock.clock([somebody], {1: life(2000, 5, 10, now=now)})
      self.assertEqual((clock.mark.title, clock.reached), (title, reached), now)
      self.assertTrue(0 <= clock.share <= 1)
      self.assertEqual(clock.share == 1, reached)

  def test_the_same_moment_is_there_once(self):
    titles = [mark.title for mark in life(1990, 1, 1).marks]
    for stays, goes in (
      ('100 weeks', '700 days'),
      ('1,000 weeks', '7,000 days'),
      ('5,000 days', '120,000 hours'),
      ('50 years', '600 months'),
    ):
      self.assertIn(stays, titles)
      self.assertNotIn(goes, titles)

  def test_the_last_day_of_a_month(self):
    self.assertEqual(family_clock.months_later(date(2025, 11, 30), 3), date(2026, 2, 28))
    self.assertEqual(family_clock.months_later(date(2025, 12, 31), 1), date(2026, 1, 31))
    leap = life(2004, 2, 29)
    self.assertEqual(panta_rhei.to_local(leap.at(23, 'years')).date(), date(2027, 3, 1))
    self.assertEqual(panta_rhei.to_local(leap.at(24, 'years')).date(), date(2028, 2, 29))

  def test_a_toy_grows_with_its_owner(self):
    looks = []
    for years in range(19):
      day = date(2026 - years, 5, 10)
      # On the birthday itself they are already older.
      toy = family_clock.Life(day, None, NOW).toy
      looks.append(toy.look if toy else None)
    self.assertEqual(
      looks,
      ['moon']
      + ['duck'] * 2
      + ['dino'] * 3
      + ['rocket'] * 4
      + ['pixel'] * 3
      + ['neon'] * 5
      + [None],
    )
    self.assertEqual(life(2020, 5, 11).toy.look, 'dino')

  def test_a_list_has_the_next_birthday_and_then_only_the_big_ones(self):
    marks = family_clock.picked(life(2012, 9, 1).coming(), most=20)
    birthdays = [mark.number for mark in marks if mark.unit == 'years']
    self.assertEqual(birthdays[:3], [14, 18, 20])
    self.assertIn('5,000 days', [mark.title for mark in marks[:4]])
    # A baby has all of its months.
    months = [mark.number for mark in family_clock.picked(life(2026, 5, 1).coming())]
    self.assertTrue({1, 2, 3} <= set(months))

  def test_a_floor_for_each_generation(self):
    rows = [
      [One(key, kin.BY_KEY[key]) for key in keys]
      for keys in (['grandmother'], ['father', 'mother'], ['sister'], ['son', 'nephew', 'niece'])
    ]
    lives = {
      'grandmother': life(1940, 6, 1),
      'father': life(1955, 7, 1),
      'mother': life(1960, 6, 1),
      'son': life(2001, 1, 1),
      'nephew': life(2014, 1, 1),
      'niece': life(2024, 1, 1),
    }
    floors = family_clock.floors(rows, lives)
    self.assertEqual([floor.look for floor in floors], ['pendulum', 'flaps', 'radio', 'phone'])
    ids = lambda people: [one.id for one in people]
    # The clock of a floor is for whatever comes first to the grown-ups on it.
    self.assertEqual(ids(floors[1].people), ['father', 'mother'])
    self.assertEqual(ids(floors[1].clock.people), ['mother'])
    # Nobody's birthday is known here.
    self.assertEqual(ids(floors[2].people), ['sister'])
    self.assertIsNone(floors[2].clock)
    # Each of the small ones has their own.
    self.assertEqual(ids(floors[3].people), ['son'])
    self.assertEqual(ids(floors[3].clock.people), ['son'])
    self.assertEqual([one.toy.look for one in floors[3].small], ['pixel', 'duck'])
    self.assertEqual([one.clock.people for one in floors[3].small], [[one] for one in rows[3][1:]])

  def test_what_is_coming_to_everyone(self):
    twins = [One(key, kin.BY_KEY['niece']) for key in ('one', 'two')]
    baby = One('baby', kin.BY_KEY['son'])
    unknown = One('unknown', kin.BY_KEY['aunt'])
    lives = {'one': life(2016, 12, 30), 'two': life(2016, 12, 30), 'baby': life(2026, 4, 1)}
    years = family_clock.timeline([*twins, unknown, baby], lives)
    marks = [(mark, [one.id for one in who]) for _year, found in years for mark, who in found]
    self.assertEqual([mark for mark, _who in marks], sorted(mark for mark, _who in marks))
    self.assertTrue(all(mark.day.year == year for year, found in years for mark, _who in found))
    # Twins come to everything together.
    self.assertIn(('10 years', ['one', 'two']), [(mark.title, who) for mark, who in marks])
    # Only the next few of each: a baby has something every other week.
    each = [who for _mark, who in marks]
    self.assertEqual(each.count(['baby']), family_clock.EACH)
    self.assertEqual(each.count(['one', 'two']), family_clock.EACH)
    self.assertEqual(len(each), 2 * family_clock.EACH)
    self.assertEqual(sum(len(found) for _year, found in family_clock.timeline(twins, lives, 2)), 2)
    self.assertEqual(family_clock.timeline([unknown], lives), [])
    self.assertIsNone(family_clock.clock([unknown], lives))


if __name__ == '__main__':
  unittest.main()
