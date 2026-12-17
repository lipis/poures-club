# coding: utf-8

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import achievements


def match(day, p1, p2, s1, s2, elo1=1500, elo2=1500, d1=10, d2=-10):
  return (day, p1, p2, s1, s2, elo1, elo2, d1, d2)


class AchievementsTest(unittest.TestCase):
  def test_streaks_records_and_year_end(self):
    rows = [
      match(date(2024, 1, 1), 'a', 'b', 2, 0),
      match(date(2024, 1, 2), 'a', 'b', 2, 0, 1510, 1490),
      match(date(2024, 1, 3), 'a', 'c', 2, 0, 1520, 1500),
      match(date(2024, 1, 4), 'c', 'b', 2, 0, 1490, 1480),
      match(date(2025, 1, 1), 'b', 'a', 2, 0, 1470, 1530, 20, -20),
    ]
    badges, stats = achievements.achievements(rows, 2025)
    self.assertEqual(stats['a']['best_win_streak'], 3)
    self.assertEqual(stats['b']['worst_loss_streak'], 3)
    self.assertEqual(stats['b']['biggest_upset'], 60)
    kinds = lambda p: {(x['kind'], x.get('place')) for x in badges.get(p, [])}
    self.assertIn(('year', 1), kinds('a'))  # 2024 only: 2025 is not over yet
    self.assertNotIn(2025, {x.get('year') for x in badges['b']})
    self.assertIn(('win_streak', None), kinds('a'))
    self.assertIn(('loss_streak', None), kinds('b'))
    self.assertIn(('most_losses', None), kinds('b'))
    self.assertIn(('upset', None), kinds('b'))

  def test_days_at_no1(self):
    rows = [
      match(date(2024, 1, 1), 'a', 'b', 1, 0),                         # a leads
      match(date(2024, 1, 11), 'b', 'a', 2, 0, 1490, 1510, 40, -40),   # b leads
    ]
    badges, stats = achievements.achievements(
      rows, 2024, today=date(2024, 1, 21), active_days=60, current_no1='b')
    self.assertEqual(stats['a']['days_at_no1'], 10)
    self.assertEqual(stats['b']['days_at_no1'], 10)
    self.assertEqual(badges['a'][0]['kind'] if badges['a'][0]['kind'] == 'former_no1' else
                     [x['kind'] for x in badges['a'] if x['kind'] == 'former_no1'][0], 'former_no1')
    self.assertIn('no1_now', [x['kind'] for x in badges['b']])

  def test_milestones(self):
    rows = [match(date(2024, 1, d), 'a', 'b', 1, 0) for d in range(1, 11)]
    badges, _ = achievements.achievements(rows, 2030)
    self.assertIn(('matches', 10), {(x['kind'], x.get('value')) for x in badges['a']})


if __name__ == '__main__':
  unittest.main()
