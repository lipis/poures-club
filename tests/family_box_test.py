"""The box of a Sunday, for the ideas of the small ones of a family (main/family_box.py)."""

from datetime import date, datetime, timedelta
import os
import sys
import unittest

import flask

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_box  # noqa: E402
import i18n  # noqa: E402

SUNDAY = date(2027, 1, 3)
OPENS, CLOSES = datetime(2027, 1, 2, 22), datetime(2027, 1, 3, 22)  # in Greece it is midnight
MOMENT = timedelta(seconds=1)
WEEK = timedelta(days=7)


class FamilyBoxTest(unittest.TestCase):
  def test_it_is_open_all_of_a_sunday_in_greece(self):
    for now, day in (
      (OPENS - MOMENT, None),
      (OPENS, SUNDAY),
      (CLOSES - MOMENT, SUNDAY),
      (CLOSES, None),
      # In the summer it is another hour later there.
      (datetime(2027, 7, 3, 21), date(2027, 7, 4)),
      (datetime(2027, 7, 4, 21), None),
    ):
      self.assertEqual(family_box.sunday(now), day, now)

  def test_what_was_still_on_the_paper_at_midnight_goes_in(self):
    late = family_box.LATE
    self.assertEqual(family_box.sunday(OPENS, late), SUNDAY)
    self.assertIsNone(family_box.sunday(OPENS - MOMENT, late))
    self.assertEqual(family_box.sunday(CLOSES + late - MOMENT, late), SUNDAY)
    self.assertIsNone(family_box.sunday(CLOSES + late, late))

  def test_the_next_one(self):
    for now, day in (
      (OPENS, SUNDAY),
      (CLOSES - MOMENT, SUNDAY),
      (CLOSES, SUNDAY + WEEK),
      (datetime(2026, 12, 30, 7), SUNDAY),
    ):
      self.assertEqual(family_box.next_sunday(now), day, now)

  def test_every_paper_asks_something_else(self):
    asked, before = set(), None
    for number in range(53):
      keys = [spark.key for spark in family_box.sparks(SUNDAY + number * WEEK)]
      self.assertEqual(len(set(keys)), family_box.PAPERS, number)
      # And no Sunday starts like the one before it.
      self.assertNotEqual(keys[0], before, number)
      asked, before = asked | set(keys), keys[0]
    self.assertEqual(asked, set(family_box.BY_KEY))
    # The first one of a year asks about it, and only that one.
    firsts = [
      day
      for day in (SUNDAY + number * WEEK for number in range(-3, 60))
      if family_box.YEAR in family_box.sparks(day)
    ]
    self.assertEqual(firsts, [SUNDAY, date(2028, 1, 2)])
    self.assertEqual(family_box.asks('year', SUNDAY), 'Τι να κάνουμε όλοι μαζί το 2027;')

  def test_what_it_asks_is_short_in_every_language(self):
    with flask.Flask('family_box_test').test_request_context():
      for lang in i18n.LANGUAGES:
        with i18n.speaking(lang):
          said = {family_box.asks(key, SUNDAY) for key in family_box.BY_KEY}
        self.assertEqual(len(said), len(family_box.BY_KEY), lang)
        for asks in said:
          self.assertNotRegex(asks, '[{}]', lang)
          self.assertLess(len(asks), 50, lang)
          self.assertTrue(asks.endswith(';' if lang == 'el' else '?'), asks)

  def test_what_they_write_is_short(self):
    self.assertEqual(family_box.read('  να πάμε\n\n στη   θάλασσα \t'), 'να πάμε στη θάλασσα')
    self.assertEqual(family_box.read('α' * 300), 'α' * family_box.LONGEST)
    for nothing in ('', ' \n ', None, 5, ['α'], {'α': 1}):
      self.assertEqual(family_box.read(nothing), '', nothing)


if __name__ == '__main__':
  unittest.main()
