# coding: utf-8

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import h2h_stats


def row(day, s1, s2, elo1=1500, elo2=1500, d1=10, surface='hard'):
  return (day, s1, s2, elo1, elo2, d1, surface)


class H2HStatsTest(unittest.TestCase):
  def test_streaks_and_records(self):
    rows = [
      row(date(2024, 5, 1), 2, 0, d1=20, surface='clay'),
      row(date(2024, 6, 1), 2, 1, d1=8),
      row(date(2024, 7, 1), 3, 0, d1=25),
      row(date(2025, 1, 1), 1, 1, d1=0),
      row(date(2025, 2, 1), 0, 2, 1600, 1480, d1=-30),
      row(date(2025, 3, 1), 1, 2, 1590, 1490, d1=-12),
    ]
    stats = h2h_stats.h2h_stats(list(reversed(rows)))
    self.assertEqual(stats['matches'], 6)
    self.assertEqual(stats['draws'], 1)
    self.assertEqual((stats['p1']['wins'], stats['p2']['wins']), (3, 2))
    self.assertEqual((stats['p1']['sets'], stats['p2']['sets']), (9, 6))
    self.assertEqual(stats['p1']['best_streak'], 3)
    self.assertEqual(stats['p1']['streak_date'], date(2024, 7, 1))
    self.assertEqual(stats['p2']['best_streak'], 2)
    self.assertEqual((stats['streak_player'], stats['streak']), (2, 2))
    self.assertEqual(stats['p1']['biggest']['sets'], 3)
    self.assertEqual(stats['p2']['biggest']['date'], date(2025, 2, 1))
    self.assertEqual(stats['p2']['upset']['gap'], 120)
    self.assertIsNone(stats['p1']['upset'])
    self.assertAlmostEqual(stats['p1']['elo'], 11)
    self.assertAlmostEqual(stats['p2']['elo'], -11)
    self.assertEqual(stats['first']['date'], date(2024, 5, 1))
    self.assertEqual(stats['last']['winner'], 2)
    self.assertEqual([y['year'] for y in stats['years']], [2025, 2024])
    self.assertIsNone(stats['busiest'])  # 3 and 3
    self.assertEqual(stats['years'][0]['sets1'], 2)

  def test_draw_breaks_the_streak(self):
    stats = h2h_stats.h2h_stats([row(date(2024, 1, 1), 2, 0), row(date(2024, 1, 2), 1, 1)])
    self.assertEqual((stats['streak_player'], stats['streak']), (0, 0))
    self.assertEqual(stats['form'][-1]['winner'], 0)

  def test_empty(self):
    stats = h2h_stats.h2h_stats([])
    self.assertEqual(stats['matches'], 0)
    self.assertIsNone(stats['first'])


if __name__ == '__main__':
  unittest.main()
