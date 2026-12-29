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
    self.assertEqual(ahead(2018, 9, 1, most=3), ['70,000 hours', '8 years', '3rd grade'])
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

  def test_a_toy_has_what_they_have_picked_for_their_room(self):
    toy = lambda *birthday, **picked: family_clock.Life(date(*birthday), None, NOW, **picked).toy
    plain = toy(2021, 1, 1)
    self.assertEqual((plain.hue, plain.is_animal), ('', False))
    self.assertEqual(toy(2021, 1, 1, hue='pink'), plain._replace(hue='pink'))
    fox = toy(2021, 1, 1, animal='🦊')
    self.assertEqual((fox.look, fox.figure, fox.goal), (plain.look, '🦊', '🍇'))
    self.assertTrue(fox.is_animal)
    # It stays when the rest changes with their age, and goes when they have grown up.
    self.assertEqual(toy(2010, 1, 1, animal='🦊').figure, '🦊')
    self.assertIsNone(toy(2008, 5, 10, hue='pink', animal='🦊'))
    # One that isn't in the box any more is none at all.
    self.assertEqual(toy(2021, 1, 1, hue='mauve', animal='🦠'), plain)

  def test_how_old_somebody_was_on_a_day(self):
    on = lambda *day: family_clock.age_on(date(2016, 2, 29), date(*day))
    self.assertEqual([on(2016, 2, 29), on(2017, 2, 28), on(2017, 3, 1)], [0, 0, 1])
    self.assertEqual([on(2020, 2, 28), on(2020, 2, 29)], [3, 4])
    self.assertLess(on(2015, 12, 31), 0)

  def test_the_schools_open_on_a_weekday(self):
    for year, day in ((2026, 11), (2027, 13), (2033, 12)):
      self.assertEqual(family_clock.first_bell(year), date(year, 9, day))
      self.assertLess(family_clock.first_bell(year).weekday(), 5)
    # On the day itself they are still to open, and from the next one it is a year.
    for day, bell in ((11, (2026, 11)), (12, (2027, 13))):
      found = family_clock.next_bell(date(2026, 9, day))
      self.assertEqual((found.year, found.day), bell)

  def test_the_classes(self):
    self.assertTrue(set(family_clock.SCHOOLS) < set(family_clock.CLASSES))
    said = lambda mark: mark and mark.grade
    # A year of somebody's: the class they are in until the middle of June, and what the
    # next one is. On its first day they are in it, and it is still what is coming.
    for now, grade, coming in (
      (datetime(2026, 9, 10, 9), None, '5th grade'),
      (datetime(2026, 9, 10, 21), '5th grade', '5th grade'),
      (datetime(2026, 9, 12, 9), '5th grade', '6th grade'),
      (datetime(2026, 12, 29, 9), '5th grade', '6th grade'),
      (datetime(2027, 6, 15, 9), '5th grade', '6th grade'),
      (datetime(2027, 6, 15, 21), None, '6th grade'),
      (datetime(2027, 9, 12, 9), None, '6th grade'),
      (datetime(2027, 9, 13, 9), '6th grade', '6th grade'),
      (datetime(2027, 9, 14, 9), '6th grade', 'First day of middle school'),
    ):
      kid = life(2016, 11, 30, now=now)
      self.assertEqual((said(kid.grade), kid.school.title), (grade, coming), now)
      self.assertTrue(kid.starts_soon, now)
      steps = [mark.grade.split()[0] for mark in kid.grades]
      self.assertEqual(steps, ['1st', '2nd', '3rd', '4th', '5th', '6th'], now)
    # In the summer between two schools it is already the next one.
    between = life(2015, 3, 1, now=datetime(2027, 7, 10, 9))
    self.assertEqual(
      [mark.grade for mark in between.grades], ['7th grade', '8th grade', '9th grade']
    )
    self.assertIsNone(between.grade)

  def test_every_age_has_its_class(self):
    now = datetime(2026, 12, 29, 9)
    found = [life(2026 - turned, 6, 1, now=now) for turned in range(2, 20)]
    grades = [born.grade.grade if born.grade else None for born in found]
    middle = ['Pre-K', 'Kindergarten', '1st grade', '2nd grade', '3rd grade', '4th grade']
    middle += ['5th grade', '6th grade', '7th grade', '8th grade', '9th grade']
    middle += ['10th grade', '11th grade', '12th grade']
    self.assertEqual(grades, [None, None, *middle, None, None])
    # How many there are at the school of each, and one that is years away is none of it.
    steps = [len(born.grades) for born in found]
    self.assertEqual(steps, [0, 2, 2, 2, *[6] * 6, *[3] * 6, 0, 0])
    self.assertEqual(found[0].school.title, 'First day of kindergarten')
    self.assertFalse(found[0].starts_soon)
    # The last one has nothing after it.
    self.assertIsNone(found[15].school)

  def test_the_first_day_of_school(self):
    # Whoever is born in the same year starts on the same day, however old.
    for born in (life(2020, 1, 1), life(2020, 12, 31)):
      self.assertEqual(born.school.title, 'First day of school')
      self.assertEqual((born.school.day, born.school.is_day), (date(2026, 9, 11), True))
      self.assertTrue(born.starts_soon)
      schools = [mark for mark in born.marks if mark.is_school]
      self.assertEqual([mark.day.year for mark in schools], list(range(2024, 2038)))
      names = [mark.title for mark in schools if mark.number in family_clock.SCHOOLS]
      self.assertEqual([name.startswith('First day of') for name in names], [True] * 4)
    twins = [One(key, kin.BY_KEY['niece']) for key in ('one', 'two')]
    lives = {'one': life(2020, 1, 1), 'two': life(2020, 12, 31)}
    together = [
      (mark.number, [one.id for one in who])
      for _year, found in family_clock.timeline(twins, lives)
      for mark, who in found
      if mark.is_school
    ]
    self.assertEqual(together, [(6, ['one', 'two'])])
    # One that is years away, and none any more.
    self.assertEqual(life(2024, 3, 1).school.title, 'First day of kindergarten')
    self.assertFalse(life(2024, 3, 1).starts_soon)
    self.assertIsNone(life(2005, 3, 1).school)
    self.assertFalse(life(2005, 3, 1).starts_soon)

  def test_the_clock_of_a_day_of_school(self):
    kid = One('kid', kin.BY_KEY['niece'])
    clock = lambda *birthday, now: family_clock.clock([kid], {'kid': life(*birthday, now=now)})
    # All day long, as a birthday is.
    morning = datetime(2026, 9, 11, 5, 0)
    found = clock(2020, 12, 31, now=morning)
    self.assertEqual((found.mark.number, found.reached, found.mark.goal), (6, True, '🏫'))
    self.assertFalse(found.mark.is_big)
    # On their birthday there is that as well.
    both = life(2020, 9, 11, now=morning).coming()[:2]
    self.assertEqual([mark.title for mark in both], ['6 years', 'First day of school'])
    self.assertEqual(clock(2020, 9, 11, now=morning).mark.goal, '🎂')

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
    # Only the next few of each: a baby has something every other week. Their next class
    # takes the place of none of them.
    each = [who for mark, who in marks if not mark.is_school]
    self.assertEqual(each.count(['baby']), family_clock.EACH)
    self.assertEqual(each.count(['one', 'two']), family_clock.EACH)
    self.assertEqual(len(each), 2 * family_clock.EACH)
    classes = [(mark.title, who) for mark, who in marks if mark.is_school]
    self.assertEqual(classes, [('5th grade', ['one', 'two'])])
    self.assertEqual(sum(len(found) for _year, found in family_clock.timeline(twins, lives, 2)), 2)
    self.assertEqual(family_clock.timeline([unknown], lives), [])
    self.assertIsNone(family_clock.clock([unknown], lives))


if __name__ == '__main__':
  unittest.main()
