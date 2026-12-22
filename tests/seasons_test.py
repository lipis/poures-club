"""The seasonal looks: when and where they show."""

import os
import sys
import unittest
from datetime import date
from datetime import timedelta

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

  def test_each_grand_slam_ends_its_season_on_the_sunday_of_its_final(self):
    # The real finals: Australian Open, Roland Garros, Wimbledon, US Open.
    finals = {
      2023: ((1, 29), (6, 11), (7, 16), (9, 10)),
      2024: ((1, 28), (6, 9), (7, 14), (9, 8)),
      2025: ((1, 26), (6, 8), (7, 13), (9, 7)),
      2026: ((2, 1), (6, 7), (7, 12), (9, 13)),
      2027: ((1, 31), (6, 6), (7, 11), (9, 12)),
    }
    for year, days in finals.items():
      for (month, day), key in zip(days, ('hard', 'clay', 'grass', 'hard')):
        final = date(year, month, day)
        self.assertEqual(final.weekday(), 6, final)
        season = seasons.tennis_season(final)
        self.assertEqual((season.key, season.until), (key, final), final)
        # The next season starts on the Monday.
        self.assertNotEqual(seasons.tennis_season(final + timedelta(days=1)).until, final)

  def test_the_tennis_year(self):
    year = [
      (date(2026, 12, 22), 'off', date(2027, 1, 3), None),
      (date(2027, 1, 3), 'off', date(2027, 1, 3), None),
      (date(2027, 1, 4), 'hard', date(2027, 1, 31), 'Australian Open'),
      (date(2027, 2, 1), 'clay', date(2027, 6, 6), 'Roland Garros'),
      (date(2027, 6, 7), 'grass', date(2027, 7, 11), 'Wimbledon'),
      (date(2027, 7, 12), 'hard', date(2027, 9, 12), 'US Open'),
      (date(2027, 9, 13), 'off', date(2028, 1, 2), None),
      # New Year's Sunday can fall in December: the new season starts then.
      (date(2024, 12, 29), 'off', date(2024, 12, 29), None),
      (date(2024, 12, 30), 'hard', date(2025, 1, 26), 'Australian Open'),
    ]
    for today, key, until, slam in year:
      season = seasons.tennis_season(today)
      self.assertEqual((season.key, season.until, season.slam), (key, until, slam), today)
      self.assertEqual(season.until.weekday(), 6, today)
    # Every day of a few years is in a season that ends on a Sunday.
    day = date(2026, 1, 1)
    while day < date(2030, 1, 1):
      season = seasons.tennis_season(day)
      self.assertIn(season.key, seasons.TENNIS_NAMES, day)
      self.assertGreaterEqual(season.until, day)
      self.assertEqual(season.until.weekday(), 6, day)
      day += timedelta(days=1)

  def test_tennis_look_is_for_tennis_pages(self):
    today = date(2027, 5, 1)
    for endpoint in ('welcome', 'match_list', 'player_profile', 'h2h', 'slam_view', 'race'):
      self.assertEqual(seasons.tennis_look(endpoint, today).key, 'clay', endpoint)
    for endpoint in ('clubs', 'club_chess', 'club_poker', 'poker_night', 'profile', None):
      self.assertIsNone(seasons.tennis_look(endpoint, today), endpoint)
    # ?season= shows any of the looks, with the dates of the next time it comes.
    look = seasons.tennis_look('welcome', today, 'grass')
    self.assertEqual((look.key, look.until, look.slam), ('grass', date(2027, 7, 11), 'Wimbledon'))
    look = seasons.tennis_look('welcome', today, 'off')
    self.assertEqual((look.key, look.until), ('off', date(2028, 1, 2)))
    self.assertEqual(seasons.tennis_look('welcome', today, 'carpet').key, 'clay')
    self.assertIsNone(seasons.tennis_look('clubs', today, 'grass'))


if __name__ == '__main__':
  unittest.main()
