"""The seasonal looks, when and where they show, and the dates of the tennis year."""

import os
import sys
import unittest
from datetime import date
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import seasons  # noqa: E402


class SeasonsTest(unittest.TestCase):
  def test_christmas_comes_down_with_the_year(self):
    self.assertFalse(seasons.poker_christmas('club_poker', date(2026, 11, 30)))
    self.assertTrue(seasons.poker_christmas('club_poker', date(2026, 12, 1)))
    self.assertTrue(seasons.poker_christmas('club_poker', date(2026, 12, 31)))
    self.assertFalse(seasons.poker_christmas('club_poker', date(2027, 1, 1)))
    days = (date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 31), date(2027, 1, 1))
    self.assertEqual(list(map(seasons.christmas, days)), [False, True, True, False])

  def test_the_snow_stops_on_january_7(self):
    days = (date(2026, 11, 30), date(2026, 12, 1), date(2027, 1, 1), date(2027, 1, 7))
    self.assertEqual(list(map(seasons.holidays, days)), [False, True, True, True])
    self.assertFalse(seasons.holidays(date(2027, 1, 8)))

  def test_christmas_is_for_poker_pages(self):
    for endpoint in ('club_poker', 'rules_poker', 'poker_night', 'poker_new', 'poker_clock'):
      self.assertTrue(seasons.is_poker(endpoint), endpoint)
    for endpoint in ('welcome', 'clubs', 'club_chess', 'slam_view', 'rules', None):
      self.assertFalse(seasons.is_poker(endpoint), endpoint)

  def test_a_season_is_three_months(self):
    year = [seasons.season(date(2027, month, 1)) for month in range(1, 13)]
    self.assertEqual(
      year, ['winter'] * 2 + ['spring'] * 3 + ['summer'] * 3 + ['autumn'] * 3 + ['winter']
    )
    self.assertEqual(seasons.season(date(2027, 2, 28)), 'winter')
    self.assertEqual(seasons.season(date(2027, 11, 30)), 'autumn')

  def test_the_new_year_is_wished_from_christmas_day_to_january_7(self):
    for today, year in (
      (date(2026, 12, 24), None),
      (date(2026, 12, 25), 2027),
      (date(2026, 12, 31), 2027),
      (date(2027, 1, 1), 2027),
      (date(2027, 1, 7), 2027),
      (date(2027, 1, 8), None),
      (date(2027, 7, 1), None),
    ):
      self.assertEqual(seasons.new_year(today), year, today)

  def test_each_season_ends_on_the_sunday_of_its_final(self):
    # The real finals: Australian Open, Roland Garros, Wimbledon, ATP Finals.
    finals = {
      2023: ((1, 29), (6, 11), (7, 16), (11, 19)),
      2024: ((1, 28), (6, 9), (7, 14), (11, 17)),
      2025: ((1, 26), (6, 8), (7, 13), (11, 16)),
      2026: ((2, 1), (6, 7), (7, 12), (11, 22)),
      2027: ((1, 31), (6, 6), (7, 11), (11, 21)),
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
      (date(2026, 12, 22), 'off', date(2027, 1, 7)),
      (date(2027, 1, 7), 'off', date(2027, 1, 7)),
      (date(2027, 1, 8), 'hard', date(2027, 1, 31)),
      (date(2027, 2, 1), 'clay', date(2027, 6, 6)),
      (date(2027, 6, 7), 'grass', date(2027, 7, 11)),
      # The hard courts go through the US Open, to the ATP Finals.
      (date(2027, 7, 12), 'hard', date(2027, 11, 21)),
      (date(2027, 9, 13), 'hard', date(2027, 11, 21)),
      (date(2027, 11, 21), 'hard', date(2027, 11, 21)),
      # Then it is winter until the holidays are over.
      (date(2027, 11, 22), 'off', date(2028, 1, 7)),
      (date(2024, 12, 30), 'off', date(2025, 1, 7)),
    ]
    for today, key, until in year:
      season = seasons.tennis_season(today)
      self.assertEqual((season.key, season.until), (key, until), today)
    # Every day of a few years is in a season; all but winter end on a Sunday.
    day = date(2026, 1, 1)
    while day < date(2030, 1, 1):
      season = seasons.tennis_season(day)
      self.assertIn(season.key, seasons.TENNIS_NAMES, day)
      self.assertGreaterEqual(season.until, day)
      if season.key == 'off':
        self.assertEqual((season.until.month, season.until.day), (1, 7), day)
      else:
        self.assertEqual(season.until.weekday(), 6, day)
      day += timedelta(days=1)

  def test_the_next_time_a_season_comes(self):
    today = date(2027, 5, 1)
    for key, until in (
      ('clay', date(2027, 6, 6)),
      ('grass', date(2027, 7, 11)),
      ('hard', date(2027, 11, 21)),
      ('off', date(2028, 1, 7)),
    ):
      season = seasons.tennis_season(today, key)
      self.assertEqual((season.key, season.until), (key, until))

  def test_which_real_slam_a_slam_looks_like(self):
    winter, spring, summer, autumn = (date(2027, month, 10) for month in (12, 5, 7, 9))
    looks = [seasons.slam_look(day) for day in (winter, spring, summer, autumn)]
    self.assertEqual(looks, ['melbourne', 'paris', 'london', 'new-york'])
    # Clay is Roland Garros and grass is Wimbledon, whenever they play. The hard courts have
    # Melbourne in the first half of the year and New York in the second.
    for surface, real in (
      ('clay', ['paris'] * 4),
      ('grass', ['london'] * 4),
      ('hard', ['melbourne', 'melbourne', 'new-york', 'new-york']),
    ):
      self.assertEqual([seasons.look_on(look, surface) for look in looks], real)
      self.assertEqual(seasons.look_on(seasons.FINALS, surface), seasons.FINALS)


if __name__ == '__main__':
  unittest.main()
