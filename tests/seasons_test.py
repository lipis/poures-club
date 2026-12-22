"""The seasonal looks: when and where they show."""

import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import seasons  # noqa: E402


class SeasonsTest(unittest.TestCase):
  def test_christmas_is_all_december(self):
    self.assertFalse(seasons.poker_christmas('club_poker', date(2026, 11, 30)))
    self.assertTrue(seasons.poker_christmas('club_poker', date(2026, 12, 1)))
    self.assertTrue(seasons.poker_christmas('club_poker', date(2027, 12, 31)))
    self.assertFalse(seasons.poker_christmas('club_poker', date(2027, 1, 1)))

  def test_christmas_is_for_poker_pages(self):
    for endpoint in ('club_poker', 'rules_poker', 'poker_night', 'poker_new', 'poker_clock'):
      self.assertTrue(seasons.is_poker(endpoint), endpoint)
    for endpoint in ('welcome', 'clubs', 'club_chess', 'slam_view', 'rules', None):
      self.assertFalse(seasons.is_poker(endpoint), endpoint)


if __name__ == '__main__':
  unittest.main()
