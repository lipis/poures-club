# coding: utf-8

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import records


def match(day, p1, p2, s1, s2, elo1=1500, elo2=1500, d1=10, d2=-10):
  return (day, p1, p2, s1, s2, elo1, elo2, d1, d2)


class RecordsTest(unittest.TestCase):
  def setUp(self):
    self.rows = [
      match(date(2021, 3, 28), 'a', 'b', 2, 0),
      match(date(2021, 4, 1), 'c', 'a', 1, 0, 1500, 1510, 20, -20),
      match(date(2021, 4, 1), 'c', 'b', 3, 2, 1500, 1490, 10, -10),
      match(date(2021, 4, 1), 'a', 'b', 1, 0, 1510, 1490, 5, -5),
      match(date(2021, 4, 1), 'd', 'a', 1, 0, 1500, 1510, 15, -15),
      match(date(2022, 1, 5), 'b', 'c', 1, 0, 1475, 1530, 30, -30),
    ]
    story = records.records(self.rows, date(2022, 6, 1), 60)
    self.groups = dict(story['groups'])
    self.totals = story['totals']
    self.by_key = {r['key']: r for group in self.groups.values() for r in group}

  def top(self, key):
    return self.by_key[key]['top']

  def test_removed_players_hold_no_records(self):
    story = records.records(self.rows, date(2022, 6, 1), 60, exclude={'a'})
    by_key = {r['key']: r for _, group in story['groups'] for r in group}
    for record in by_key.values():
      for entry in record['top']:
        self.assertNotIn('a', entry.get('players', []), record['key'])
    # Their matches still count for the club.
    self.assertEqual(story['totals']['matches'], 6)
    self.assertEqual(by_key['busiest_day']['top'][0]['value'], 4)

  def test_groups(self):
    self.assertEqual(list(self.groups), ['players', 'matches', 'rivalries', 'club', 'fun'])
    for record in self.by_key.values():
      self.assertLessEqual(len(record['top']), records.PODIUM)

  def test_totals(self):
    self.assertEqual(self.totals['matches'], 6)
    self.assertEqual(self.totals['sets'], 11)
    self.assertEqual(self.totals['days'], 3)
    self.assertEqual(self.totals['players'], 4)
    self.assertEqual(self.totals['first_date'], date(2021, 3, 28))

  def test_player_records(self):
    matches = self.top('matches')
    self.assertEqual((matches[0]['players'], matches[0]['value']), (['a'], 4))
    self.assertEqual([e['players'][0] for e in self.top('wins')], ['a', 'c', 'b'])  # a and c both 2
    self.assertEqual(self.top('sets')[0]['value'], 4)  # c: 1 + 3
    self.assertEqual(self.top('win_streak')[0]['value'], 2)
    self.assertEqual(self.top('day_matches')[0]['value'], 3)  # a on 1 Apr
    self.assertEqual(self.top('opponents')[0]['value'], 3)
    self.assertNotIn('win_rate', self.by_key)  # nobody has MIN_MATCHES

  def test_best_day_one_place_per_player(self):
    players = [e['players'][0] for e in self.top('best_day')]
    self.assertEqual(len(players), len(set(players)))
    self.assertEqual(players, ['c', 'b', 'd'])  # c and b both +30: the earlier day first

  def test_match_records(self):
    upset = self.top('upset')[0]
    self.assertEqual((upset['players'], upset['value'], upset['match']), (['b', 'c'], 55, 5))
    longest = self.top('longest')[0]
    self.assertEqual((longest['score'], longest['value']), ((3, 2), 5))
    self.assertEqual(self.top('whitewash')[0]['score'], (2, 0))

  def test_rivalries(self):
    rivalry = self.top('rivalry')[0]
    self.assertEqual(rivalry['players'], ['a', 'b'])
    self.assertEqual(rivalry['value'], 2)
    self.assertEqual(rivalry['wins'], [2, 0])
    self.assertNotIn('closest', self.by_key)  # no pair has MIN_RIVALRY

  def test_club(self):
    busiest = self.top('busiest_day')[0]
    self.assertEqual((busiest['date'], busiest['value'], busiest['players_count']), (date(2021, 4, 1), 4, 4))
    self.assertEqual(self.top('busiest_year')[0]['year'], 2021)
    gap = self.top('break')[0]
    self.assertEqual((gap['date'], gap['until'], gap['value']), (date(2021, 4, 1), date(2022, 1, 5), 279))

  def test_no1(self):
    self.assertEqual(sum(e['value'] for e in self.top('no1_days')), sum(
      records.achievements.days_at_no1(*records.achievements.player_stats(self.rows)[1:], date(2022, 6, 1), 60).values()))
    reigns = [(e['players'], e['value'], e['until']) for e in self.top('no1_reign')]
    self.assertEqual(reigns[0], (['c'], 279, date(2022, 1, 5)))
    self.assertEqual(reigns[1], (['b'], 147, date(2022, 6, 1)))  # still No. 1 today

  def test_empty(self):
    story = records.records([], date(2022, 1, 1), 60)
    self.assertEqual(story['groups'], [])
    self.assertEqual(story['totals']['matches'], 0)


if __name__ == '__main__':
  unittest.main()
