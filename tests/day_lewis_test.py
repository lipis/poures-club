"""The years, the cast and the take of main/day_lewis.py."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import day_lewis  # noqa: E402

ROMAN = {'M': 1000, 'D': 500, 'C': 100, 'L': 50, 'X': 10, 'V': 5, 'I': 1}


class DayLewisTest(unittest.TestCase):
  def test_every_film_is_shot_long_after_its_story_and_then_it_comes_out(self):
    for film in day_lewis.FILMS:
      self.assertLess(film.there + 30, film.here, film.key)
      self.assertLessEqual(film.here, film.out, film.key)

  def test_every_lure_can_be_read_before_the_next(self):
    turns_up = [lure[0] for lure in day_lewis.TEMPTATIONS]
    # The first second doesn't count (GRACE_MS in site/in-character.ts).
    self.assertGreater(turns_up[0], 1)
    gone = [*turns_up[1:], day_lewis.TAKE]
    self.assertGreaterEqual(min(after - at for at, after in zip(turns_up, gone)), 5)

  def test_he_was_all_of_them_and_never_there(self):
    *parts, _goat, last = day_lewis.CAST
    self.assertEqual(parts, [(film.who, day_lewis.HIMSELF) for film in day_lewis.FILMS])
    self.assertEqual(last[0], day_lewis.NAME)
    self.assertNotEqual(last[1], day_lewis.HIMSELF)

  def test_the_credits_are_still_in_the_year_of_the_butcher(self):
    numbers = [ROMAN[letter] for letter in day_lewis.COPYRIGHT]
    year = sum(-one if one < after else one for one, after in zip(numbers, [*numbers[1:], 0]))
    self.assertEqual(year, next(film.there for film in day_lewis.FILMS if film.key == 'gangs'))


if __name__ == '__main__':
  unittest.main()
