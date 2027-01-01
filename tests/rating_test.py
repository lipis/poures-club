"""Tests for the pure Elo maths. Runs on Python 2.7 and 3 without App Engine:

python tests/rating_test.py
"""

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import rating  # noqa: E402


class RatingTest(unittest.TestCase):
  def test_equal_players_one_set(self):
    self.assertEqual(rating.match_diff(1500, 1500, 1, 0, 30), (15.0, -15.0))

  def test_diff_is_per_set(self):
    one = rating.match_diff(1600, 1500, 1, 0, 30)
    three = rating.match_diff(1600, 1500, 3, 0, 30)
    self.assertAlmostEqual(three[0], one[0] * 3)

  def test_zero_sum(self):
    diff1, diff2 = rating.match_diff(1839.3, 1390.0, 2, 1, 30)
    self.assertAlmostEqual(diff1 + diff2, 0)

  def test_day_uses_start_of_day_ratings(self):
    # Two matches on the same day are both rated from the start-of-day Elo.
    results, day_elos = rating.rate_day(
      {'a': 1500.0, 'b': 1500.0}, [('a', 'b', 1, 0), ('a', 'b', 1, 0)], 30, 1500
    )
    self.assertEqual(results[0], results[1])
    self.assertEqual(day_elos['a'], (1500.0, 30.0))

  def test_new_player_gets_default_elo(self):
    results, day_elos = rating.rate_day({}, [('a', 'b', 0, 1)], 30, 1500)
    self.assertEqual(results[0][:2], (1500.0, 1500.0))
    self.assertEqual(day_elos['b'], (1500.0, 15.0))

  def test_replay_matches_live_history(self):
    # The first days of the real ladder, with the values shown on poures.club.
    matches = [
      dict(date='2021-03-28', player1='m', player2='l', sets1=1, sets2=0),
      dict(date='2021-03-28', player1='m', player2='b', sets1=1, sets2=0),
      dict(date='2021-03-30', player1='g', player2='l', sets1=2, sets2=0),
    ]
    rated, elos = rating.replay(matches, 30, 1500)
    self.assertEqual(rated[0], (1500.0, 1500.0, 15.0, -15.0))
    self.assertEqual(rated[2][:2], (1500.0, 1485.0))
    self.assertAlmostEqual(rated[2][2], 28.7, places=1)
    self.assertAlmostEqual(elos['l'], 1485 - 28.7, places=1)
    self.assertEqual(elos['m'], 1530.0)

  def test_a_place_on_the_ranking_takes_a_win(self):
    since, before, after = date(2027, 1, 1), date(2026, 12, 31), date(2027, 1, 2)
    rows = [
      (before, 'old', 'older', 0, 0),  # a draw, and both were there before the rule
      (since, 'ann', 'new', 2, 1),
      (after, 'new', 'draw', 1, 1),
      (after, 'old', 'older', 1, 1),
    ]
    self.assertEqual(rating.winless(rows, since), {'new', 'draw'})
    # The one who won is the second player here: the order of the two says nothing.
    self.assertEqual(rating.winless(rows + [(after, 'ann', 'new', 0, 1)], since), {'draw'})


if __name__ == '__main__':
  unittest.main()
