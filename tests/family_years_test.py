"""What there is in each year of the family (main/family_years.py)."""

from collections import namedtuple
from datetime import date
from datetime import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import family_years

NOW = datetime(2026, 5, 10, 9, 0)  # noon in Greece
One = namedtuple('One', 'nickname birthday')
Shot = namedtuple('Shot', 'taken year_only created')


def shot(*taken, year_only=False):
  return Shot(datetime(*taken) if taken else None, year_only, NOW)


VERA = One('Vera', date(1948, 2, 29))
HUGO = One('Hugo', date(1976, 5, 20))
MINA = One('Mina', date(2016, 5, 10))
LEO = One('Leo', date(2016, 5, 10))
OLGA = One('Olga', None)
EVERYONE = [OLGA, MINA, HUGO, VERA, LEO]


def history(*shots, people=EVERYONE, now=NOW):
  return family_years.history(shots, people, now)


class FamilyYearsTest(unittest.TestCase):
  def test_a_birth_is_in_its_year_with_or_without_photos(self):
    years = history(shot(2016, 1, 3), shot(2020, 7, 7), shot())
    self.assertEqual([one.year for one in years], [2020, 2016, 1976, 1948, None])
    births = {one.year: [birth.text for birth in one.births] for one in years if one.births}
    # Twins are both there, and whose birthday isn't known is nowhere.
    self.assertEqual(births, {2016: ['👶 Mina', '👶 Leo'], 1976: ['👶 Hugo'], 1948: ['👶 Vera']})
    self.assertEqual([len(one.photos) for one in years], [1, 1, 0, 0, 1])
    self.assertEqual(history(people=[OLGA]), [])

  def test_the_news_come_as_they_did_at_the_time(self):
    for year, news in (
      (1912, 'telegram'),
      (1969, 'telegram'),
      (1970, 'instant'),
      (2004, 'instant'),
      (2005, 'message'),
      (2026, 'message'),
    ):
      [birth] = history(people=[One('Vera', date(year, 1, 2))])[0].births
      self.assertEqual(birth.news, news, year)

  def test_a_photo_knows_whose_birthday_it_is(self):
    def says(*taken, **more):
      [year] = history(shot(*taken, **more), people=[])
      self.assertEqual(year.photos[0].birthdays, [])  # of nobody here
      found = history(shot(*taken, **more))
      photo = next(photo for one in found for photo in one.photos)
      return [birthday.text for birthday in photo.birthdays]

    self.assertEqual(says(2020, 5, 20, 23, 59), ['🎂 Hugo, 44'])
    self.assertEqual(says(2020, 5, 21), [])
    self.assertEqual(says(2024, 5, 10), ['🎂 Mina, 8', '🎂 Leo, 8'])
    self.assertEqual(says(2016, 5, 10, 6), ['👶 Mina', '👶 Leo'])
    self.assertEqual(says(2015, 5, 10), [])
    # Two on the same day: the oldest first.
    both = family_years.birthdays(date(2020, 5, 20), [HUGO, One('Ivan', date(1941, 5, 20))])
    self.assertEqual([birthday.text for birthday in both], ['🎂 Ivan, 79', '🎂 Hugo, 44'])
    # On 29 February, and on 1 March when there is none.
    self.assertEqual(says(2024, 2, 29), ['🎂 Vera, 76'])
    self.assertEqual(says(2024, 3, 1), [])
    self.assertEqual(says(2025, 3, 1), ['🎂 Vera, 77'])
    # Of these nobody knows the day.
    self.assertEqual(says(2016, 5, 10, year_only=True), [])
    self.assertEqual(says(), [])
    self.assertEqual(says(2031, 5, 10), [])

  def test_the_first_photo_of_a_birthday_is_the_large_one(self):
    [year] = history(
      shot(2020, 5, 20, 21),
      shot(2020, 5, 20, 12),
      shot(2020, 5, 19),
      shot(2020, 2, 29),
      people=[HUGO],
    )[:1]
    self.assertEqual(
      [(len(photo.birthdays), photo.is_first) for photo in year.photos],
      [(1, True), (1, False), (0, False), (0, False)],
    )

  def test_the_round_birthdays_are_next_to_the_year(self):
    shots = [shot(year, 1, 1) for year in (1986, 1994, 1998, 2017, 2018, 2026)]
    found = {one.year: [birthday.text for birthday in one.round] for one in history(*shots)}
    self.assertEqual(
      found,
      {
        2026: ['🎂 Mina, 10', '🎂 Leo, 10'],  # today; that of Hugo is in ten days
        2018: ['🎂 Vera, 70'],
        2017: [],
        2016: ['🎂 Hugo, 40'],
        1998: ['🎂 Vera, 50'],
        1994: ['🎂 Hugo, 18'],
        1986: ['🎂 Hugo, 10'],
        1976: [],
        1948: [],
      },
    )
    later = history(shots[-1], now=datetime(2026, 5, 20, 9))[0]
    self.assertEqual(later.text, '🎂 Hugo, 50 · 🎂 Mina, 10 · 🎂 Leo, 10')
    self.assertEqual(history()[0].text, '👶 Mina · 👶 Leo · 🎂 Hugo, 40')


if __name__ == '__main__':
  unittest.main()
