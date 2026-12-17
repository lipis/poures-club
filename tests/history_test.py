# coding: utf-8

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import history


def match(day, p1, p2, s1, s2, elo1=1500, elo2=1500, d1=10, d2=-10):
  return (day, p1, p2, s1, s2, elo1, elo2, d1, d2)


class HistoryTest(unittest.TestCase):
  def setUp(self):
    self.rows = [
      match(date(2021, 3, 28), 'a', 'b', 2, 0),
      match(date(2021, 4, 1), 'c', 'a', 1, 0, 1500, 1510, 20, -20),
      match(date(2021, 4, 1), 'c', 'b', 3, 2, 1500, 1490, 10, -10),
      match(date(2021, 4, 1), 'a', 'b', 1, 0, 1510, 1490, 5, -5),
      match(date(2021, 4, 1), 'd', 'a', 1, 0, 1500, 1510, 15, -15),
      match(date(2022, 1, 5), 'b', 'c', 1, 0, 1475, 1530, 30, -30),
    ]
    self.story = history.history(self.rows, date(2022, 6, 1), 60)

  def test_totals(self):
    totals = self.story['totals']
    self.assertEqual(totals['matches'], 6)
    self.assertEqual(totals['sets'], 11)
    self.assertEqual(totals['days'], 3)
    self.assertEqual(totals['players'], 4)
    self.assertEqual(totals['tournaments'], 1)

  def test_years(self):
    y2022, y2021 = self.story['years']
    self.assertEqual(y2021['year'], 2021)
    self.assertFalse(y2021['current'])
    self.assertTrue(y2022['current'])
    self.assertEqual(y2021['podium'][0]['player'], 'c')
    self.assertEqual(y2021['longest']['score'], (3, 2))
    self.assertEqual(y2022['upset']['winner'], 'b')
    self.assertEqual(y2022['upset']['value'], 55)

  def test_events(self):
    events = self.story['years'][1]['events']
    kinds = [(e['kind'], e.get('player')) for e in events]
    self.assertEqual([k for k, _ in kinds[-3:]], ['first_day', 'first_match', 'new_no1'])  # day one last
    self.assertEqual(events[0]['date'], date(2021, 4, 1))
    self.assertIn(('first_match', None), kinds)
    self.assertIn(('debut', 'c'), kinds)
    self.assertIn(('debut', 'd'), kinds)
    self.assertIn(('tournament', None), kinds)
    self.assertIn(('new_no1', 'a'), kinds)
    self.assertIn(('new_no1', 'c'), kinds)

  def test_rivalry(self):
    rivalry = self.story['records']['rivalry']
    self.assertEqual(rivalry['players'], ['a', 'b'])
    self.assertEqual(rivalry['value'], 2)
    self.assertEqual(rivalry['wins'], [2, 0])

  def test_empty(self):
    story = history.history([], date(2022, 1, 1), 60)
    self.assertEqual(story['years'], [])
    self.assertEqual(story['totals']['matches'], 0)


if __name__ == '__main__':
  unittest.main()
