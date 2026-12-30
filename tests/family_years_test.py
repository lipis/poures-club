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
One.id = property(lambda one: one.nickname.lower())
Shot = namedtuple('Shot', 'taken year_only created taken_hour')
Big = namedtuple('Big', 'day text whose created')


def shot(*taken, year_only=False):
  return Shot(datetime(*taken) if taken else None, year_only, NOW, len(taken) > 3)


def big(*day, text='🎓 A diploma', whose='vera', created=NOW):
  return Big(date(*day), text, whose, created)


VERA = One('Vera', date(1948, 2, 29))
HUGO = One('Hugo', date(1976, 5, 20))
MINA = One('Mina', date(2016, 5, 10))
LEO = One('Leo', date(2016, 5, 10))
OLGA = One('Olga', None)
EVERYONE = [OLGA, MINA, HUGO, VERA, LEO]


def history(*shots, people=EVERYONE, now=NOW, days=()):
  return family_years.history(shots, people, now, days)


def told(year):
  """A year from the top: the hour of each photo, and of a big day what it is and its own."""
  hour = lambda photo: photo.db.taken.strftime('%d/%m %H')
  is_day = lambda row: isinstance(row, family_years.Day)
  return [
    (row.text, [hour(photo) for photo in row.photos]) if is_day(row) else hour(row)
    for row in year.rows
  ]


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

  def test_a_big_day_has_its_photos_in_the_middle_of_its_year(self):
    shots = [
      shot(2022, 3, 1, 11),
      shot(2022, 6, 18, 10),
      shot(2022, 6, 18, 23),
      shot(2022, 6, 19, 1),  # it isn't over yet
      shot(2022, 6, 19, 7),
      shot(2022, 6, 19),  # nobody knows when
      shot(2022, 8, 2, 9),
      shot(2022, 1, 1, year_only=True),
    ]
    diploma = big(2022, 6, 18)
    [year] = history(*shots, days=[diploma], people=[])
    self.assertEqual(
      told(year),
      [
        '02/08 09',
        '19/06 07',
        '19/06 00',
        ('🎓 A diploma', ['19/06 01', '18/06 23', '18/06 10']),
        '01/03 11',
        '01/01 00',
      ],
    )
    self.assertEqual([len(part) for part in year.parts], [3, 1, 2])
    self.assertEqual(len(year.photos), len(shots))
    # Without it they are where they always were.
    [year] = history(*shots, people=[])
    self.assertEqual([len(part) for part in year.parts], [len(shots)])

    # What happens after midnight is of that day when the evening before was nothing special.
    night = shot(2022, 6, 19, 2)
    birth, party = big(2022, 6, 19, text='A'), big(2022, 6, 18, text='B')
    for days, whose in (([birth], 'A'), ([party], 'B'), ([birth, party], 'B')):
      [year] = history(night, days=days, people=[])
      found = {row.db.text: len(row.photos) for row in year.rows}
      self.assertEqual(found, {**{db.text: 0 for db in days}, whose: 1})
    # And midnight itself starts another year.
    years = history(shot(2023, 1, 1, 0, 20), days=[big(2022, 12, 31)], people=[])
    self.assertEqual([told(year) for year in years], [['01/01 00'], [('🎓 A diploma', [])]])

  def test_a_big_day_needs_no_photos(self):
    moved = big(1991, 9, 14, text='🏡 Another house', whose=family_years.EVERYBODY)
    [year, *_rest] = history(days=[moved], people=[HUGO])
    self.assertEqual((year.year, year.text, year.photos), (1991, '🏡 Another house', []))
    # It is among the photos of its year, before those that only have the year.
    shots = [shot(1991, 1, 1, year_only=True), shot(1991, 12, 25), shot(1991, 2, 2)]
    [year] = history(*shots, days=[moved], people=[])
    self.assertEqual(told(year), ['25/12 00', ('🏡 Another house', []), '02/02 00', '01/01 00'])
    self.assertEqual(len(year.parts), 1)
    # Of two on one day the photos are with the one that was there first.
    later = moved._replace(text='🐕 A dog', created=datetime(2026, 5, 11))
    for days in ([moved, later], [later, moved]):
      [year] = history(shot(1991, 9, 14, 12), days=days, people=[])
      self.assertEqual(told(year), [('🐕 A dog', []), ('🏡 Another house', ['14/09 12'])])
      self.assertEqual(year.text, '🐕 A dog')

  def test_a_big_day_is_somebody_s(self):
    for whose, day, who in (
      ('hugo', (2020, 5, 19), 'Hugo, 43'),
      ('hugo', (2020, 5, 20), 'Hugo, 44'),
      ('mina', (2016, 12, 25), 'Mina'),
      ('hugo', (1970, 1, 1), 'Hugo'),
      ('olga', (2020, 5, 20), 'Olga'),
      ('gone', (2020, 5, 20), ''),
      (family_years.EVERYBODY, (2020, 5, 20), ''),
    ):
      years = history(days=[big(*day, whose=whose)])
      [found] = [row for year in years for row in year.rows]
      self.assertEqual(found.who, who, (whose, day))

  def test_the_emoji_in_front_is_the_sticker(self):
    for text, sticker, title in (
      ('🎓 Τα κατάφερε!', '🎓', 'Τα κατάφερε!'),
      ('❤️Μαζί', '❤️', 'Μαζί'),
      ('👩🏽‍🎓 Yes', '👩🏽‍🎓', 'Yes'),
      ('👨‍👩‍👧 All', '👨‍👩‍👧', 'All'),
      ('🇬🇷🏆 Euro', '🇬🇷', '🏆 Euro'),
      ('1️⃣ First', '1️⃣', 'First'),
      ('⭐', '⭐', ''),
      ('100 km', '⭐', '100 km'),
      ('Μια βόλτα 🚲', '⭐', 'Μια βόλτα 🚲'),
      ('«Ναι»', '⭐', '«Ναι»'),
    ):
      day = family_years.Day(big(2020, 1, 1, text=text), None, None, [])
      self.assertEqual((day.sticker, day.title), (sticker, title), text)
      self.assertEqual(day.text, ('%s %s' % (sticker, title)).strip())

  def test_the_film_says_each_big_day_and_each_year_once(self):
    def says(*shots, days=(), people=()):
      """Before each photo, in the order of the film."""
      found = []
      for year in history(*shots, days=days, people=people)[::-1]:
        for row in year.rows[::-1]:
          if isinstance(row, family_years.Day):
            found += [(row.text, row.also)] * len(row.photos)
          else:
            found.append((year.year, year.text) if row.names_year else None)
      return found

    june, day = shot(2022, 6, 18, 12), big(2022, 6, 18)
    before, after = shot(2022, 3, 1), shot(2022, 8, 1)
    # The year first, and it isn't said again after the big day.
    self.assertEqual(
      says(before, june, june, after, days=[day]),
      [(2022, ''), ('🎓 A diploma', ''), ('🎓 A diploma', ''), None],
    )
    # The date of the big day says the year too.
    self.assertEqual(says(june, after, days=[day]), [('🎓 A diploma', ''), None])
    # But somebody was born in it.
    one = One('Ivan', date(2022, 1, 5))
    text = '👶 Ivan'
    self.assertEqual(
      says(june, after, days=[day], people=[one]), [('🎓 A diploma', ''), (2022, text)]
    )
    self.assertEqual(
      says(before, june, after, days=[day], people=[one]),
      [(2022, text), ('🎓 A diploma', ''), None],
    )
    # With no other photo it is the big day that says that, the first of them.
    self.assertEqual(says(june, days=[day], people=[one]), [('🎓 A diploma', text)])
    later = big(2022, 9, 9, text='B')
    self.assertEqual(
      says(june, shot(2022, 9, 9), days=[day, later], people=[one]),
      [('🎓 A diploma', text), ('⭐ B', '')],
    )
    # One without photos is said with the year.
    self.assertEqual(says(before, days=[later]), [(2022, '⭐ B')])


if __name__ == '__main__':
  unittest.main()
