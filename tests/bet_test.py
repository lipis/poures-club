import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import bet

GOALS = (10, 5)


def rows(*sets):
  return [(date(2026, 1, n + 1), *one) for n, one in enumerate(sets)]


class BetTest(unittest.TestCase):
  def test_nobody_yet(self):
    now = bet.standing(rows((3, 1), (3, 0)), GOALS)
    self.assertEqual((now['sets'], now['left'], now['winner']), ([6, 1], [4, 4], None))
    self.assertFalse(now['one_match'])
    self.assertTrue(bet.standing(rows((3, 1), (3, 1)), GOALS)['one_match'])
    self.assertEqual(bet.standing([], GOALS)['sets'], [0, 0])
    self.assertEqual(bet.standing([], (350, 100))['pieces'], [bet.MOST_PIECES] * 2)

  def test_the_first_one_there_wins_for_good(self):
    now = bet.standing(rows((1, 3), (2, 3), (3, 0), (3, 0), (3, 0)), GOALS)
    self.assertEqual((now['winner'], now['day']), (1, date(2026, 1, 2)))
    self.assertEqual((now['sets'], now['left']), ([12, 6], [0, 0]))
    self.assertFalse(now['one_match'])

  def test_both_in_the_same_match(self):
    # 7-3, then 3-2: the last set of the match was the tenth, the other had five.
    self.assertEqual(bet.settled(rows((3, 0), (3, 0), (1, 3), (3, 2)), GOALS)[0], 1)
    # 8-3, then 3-2: the winner had one to spare.
    self.assertEqual(bet.settled(rows((3, 0), (3, 0), (2, 3), (3, 2)), GOALS)[0], 0)

  def test_the_climb(self):
    first, second = bet.standing(rows((3, 1), (3, 1)), GOALS)['spots']
    self.assertLess(first[1], 242)  # off the foot of the mountain
    self.assertGreater(second[0], 300)
    self.assertGreater(first[0], bet.climb(0, 9, False)[0])  # closer to the top
    won = bet.standing(rows((1, 3), (2, 3), (3, 0), (3, 0), (3, 0)), GOALS)['spots']
    self.assertEqual(won[1], (300, 150))  # at the door, and the other isn't
    self.assertNotEqual(won[0], won[1])

  def test_the_bill(self):
    self.assertEqual(bet.bill(), 98)


if __name__ == '__main__':
  unittest.main()
