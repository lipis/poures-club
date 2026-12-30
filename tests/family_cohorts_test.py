"""The generations by their names (main/family_cohorts.py): who is in which, and what the
cards say."""

import os
import re
import sys
import unittest
from collections import namedtuple
from datetime import date

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_cohorts  # noqa: E402
import family_space  # noqa: E402
import i18n  # noqa: E402

One = namedtuple('One', 'nickname birthday')
TODAY = date(2026, 12, 30)


def key_of(birthday):
  cohort = family_cohorts.of(birthday)
  return cohort and cohort.key


def source(*path):
  with open(os.path.join(MAIN, *path), encoding='utf-8') as file:
    return file.read()


class WhoTest(unittest.TestCase):
  def test_by_the_year_somebody_was_born_in(self):
    for first, last, key in (
      (1928, 1945, 'silent'),
      (1946, 1964, 'boomers'),
      (1965, 1980, 'x'),
      (1981, 1996, 'millennials'),
      (1997, 2012, 'z'),
      (2013, 2024, 'alpha'),
      (2025, 2039, 'beta'),
    ):
      self.assertEqual(key_of(date(first, 1, 1)), key)
      self.assertEqual(key_of(date(last, 12, 31)), key)

  def test_there_is_no_year_between_two_of_them(self):
    for one, following in zip(family_cohorts.ALL, family_cohorts.ALL[1:]):
      self.assertEqual(one.last + 1, following.first)

  def test_nobody_is_put_in_one_by_a_guess(self):
    for birthday in (None, date(1927, 12, 31), date(2040, 1, 1)):
      self.assertIsNone(family_cohorts.of(birthday), birthday)

  def test_who_of_us_is_in_each_the_oldest_first(self):
    people = [
      One('Kid', date(2016, 5, 1)),
      One('Nobody knows', None),
      One('Older kid', date(2014, 5, 1)),
      One('Grandmother', date(1952, 5, 1)),
    ]
    found = family_cohorts.members(people)
    self.assertEqual([cohort for cohort, _ours in found], list(family_cohorts.ALL))
    ours = {cohort.key: [one.nickname for one in ours] for cohort, ours in found if ours}
    self.assertEqual(ours, {'boomers': ['Grandmother'], 'alpha': ['Older kid', 'Kid']})

  def test_how_old_they_get_this_year(self):
    ages = {cohort.key: family_cohorts.ages(cohort, TODAY) for cohort in family_cohorts.ALL}
    self.assertEqual(ages['boomers'], (62, 80))
    self.assertEqual(ages['alpha'], (2, 13))
    self.assertEqual(ages['beta'], (0, 1))

  def test_what_they_had_or_have_or_will(self):
    grew = lambda key, year: family_cohorts.grew(family_cohorts.BY_KEY[key], date(year, 6, 1))
    self.assertEqual(grew('z', 2026), 'Μεγάλωσαν με')
    self.assertEqual(grew('alpha', 2026), 'Μεγαλώνουν με')
    self.assertEqual(grew('alpha', 2031), 'Μεγάλωσαν με')
    self.assertEqual(grew('beta', 2026), 'Θα μεγαλώσουν με')
    self.assertEqual(grew('beta', 2040), 'Μεγαλώνουν με')


class SpaceTest(unittest.TestCase):
  def test_which_of_them_took_each_step(self):
    took = [(rocket.key, key_of(rocket.born)) for rocket in family_space.ROCKETS]
    self.assertEqual(
      took,
      [
        ('vostok', 'silent'),
        ('saturn-v', 'silent'),
        ('shuttle', 'silent'),
        ('soyuz', 'boomers'),
        ('falcon-9', 'x'),
        ('sls', 'x'),
        ('starship', 'x'),
      ],
    )

  def test_which_may_take_the_next(self):
    self.assertEqual(family_space.next_cohort(TODAY).key, 'alpha')
    self.assertEqual(family_space.next_cohort(date(2035, 1, 1)).key, 'beta')


class CardsTest(unittest.TestCase):
  def test_every_text_is_in_all_the_languages(self):
    told = []
    for one in family_cohorts.ALL:
      told += [one.name, one.one, one.why, one.writes, one.means, one.power, one.weak, one.win]
      told += [one.says, family_cohorts.grew(one, TODAY), *(what for _icon, what in one.grew)]
    # A message can be all emoji.
    told = [text for text in told if re.search(r'\w', text)]
    for words in (i18n.EN, i18n.WORDS['es'], i18n.WORDS['da']):
      self.assertEqual([text for text in told if text not in words], [])

  def test_every_one_has_its_wall_its_thing_and_its_sound(self):
    walls = source('static', 'src', 'style', 'family-clock.css')
    walls += source('static', 'src', 'style', 'family-cohorts.css')
    things = source('templates', 'macro', 'family_cohorts.html')
    sounds = source('static', 'src', 'script', 'site', 'family-cohorts.ts').split('THINGS')[1]
    for one in family_cohorts.ALL:
      self.assertIn("&[data-look='%s']" % one.look, walls)
      self.assertIn('# macro %s()' % one.key, things)
      self.assertRegex(sounds, r'(?m)^  %s: \{' % one.key)


if __name__ == '__main__':
  unittest.main()
