# coding: utf-8

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import review


def match(day, p1, p2, s1, s2, elo1=1500, elo2=1500, d1=10, d2=-10):
  return (day, p1, p2, s1, s2, elo1, elo2, d1, d2)


class ReviewTest(unittest.TestCase):
  def setUp(self):
    self.rows = [
      match(date(2025, 12, 1), 'a', 'b', 2, 0),
      match(date(2026, 1, 10), 'a', 'b', 2, 1, 1510, 1490, 10, -10),
      match(date(2026, 1, 10), 'c', 'a', 1, 0, 1500, 1520, 20, -20),
      match(date(2026, 1, 10), 'c', 'b', 3, 2, 1500, 1480, 10, -10),
      match(date(2026, 3, 2), 'b', 'c', 1, 0, 1470, 1530, 30, -30),
      match(date(2026, 3, 9), 'b', 'a', 2, 0, 1500, 1500, 12, -12),
      match(date(2026, 3, 9), 'b', 'c', 1, 1, 1512, 1500, 0, 0),
      match(date(2027, 1, 1), 'a', 'c', 2, 0),
    ]
    self.story = review.year_review(self.rows, 2026)

  def test_no_matches_no_review(self):
    self.assertIsNone(review.year_review(self.rows, 2024))

  def test_totals_and_months(self):
    totals = self.story['totals']
    self.assertEqual(totals['matches'], 6)
    self.assertEqual(totals['sets'], 14)
    self.assertEqual(totals['days'], 3)
    self.assertEqual(totals['players'], 3)
    self.assertEqual(totals['new_players'], 1)  # only c is new
    self.assertEqual(totals['tournaments'], 2)
    self.assertEqual(self.story['months'][:3], [3, 0, 3])

  def test_players(self):
    players = {st['player']: st for st in self.story['players']}
    a, b, c = players['a'], players['b'], players['c']
    self.assertEqual((a['matches'], a['wins'], a['losses']), (3, 1, 2))
    self.assertEqual((b['wins'], b['losses'], b['draws']), (2, 2, 1))
    self.assertEqual(b['start_elo'], 1490)
    self.assertEqual(b['end_elo'], 1512)
    self.assertEqual(b['change'], 22)
    self.assertTrue(c['debut'])
    self.assertFalse(a['debut'])
    self.assertEqual(b['best_win']['opponent'], 'c')
    self.assertEqual(b['best_win']['elo'], 1530)
    self.assertEqual(b['best_streak'], 2)
    self.assertEqual(c['rival']['player'], 'b')
    self.assertEqual(c['rival']['matches'], 3)
    # Ordered by Elo at the end of the year.
    self.assertEqual([st['player'] for st in self.story['players']], ['b', 'c', 'a'])

  def test_awards(self):
    awards = self.story['awards']
    self.assertEqual(awards['champion']['player'], 'b')
    self.assertEqual(awards['climber']['player'], 'b')
    self.assertEqual(awards['upset']['winner'], 'b')
    self.assertEqual(awards['upset']['value'], 60)
    self.assertEqual(awards['longest']['value'], 5)
    self.assertEqual(awards['streak']['player'], 'b')
    self.assertEqual(awards['busiest_day']['value'], 3)

  def test_rivalries(self):
    top = self.story['rivalries'][0]
    self.assertEqual(top['players'], ['b', 'c'])
    self.assertEqual(top['matches'], 3)
    self.assertEqual(top['wins'], [1, 1])


if __name__ == '__main__':
  unittest.main()
