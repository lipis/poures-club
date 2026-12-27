import os
import sys
import unittest
from collections import namedtuple
from datetime import date
from datetime import datetime
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import rating
import stakes

Match = namedtuple('Match', 'date created')
NOON = datetime(2026, 12, 20, 12)


def played(days, hours=1, logged=0):
  """A match so many days after NOON, logged so many days after that."""
  at = NOON + timedelta(days, hours * 3600)
  return Match(at.date(), at + timedelta(logged))


class StakesTest(unittest.TestCase):
  def test_the_favorite_costs_more(self):
    self.assertEqual(stakes.price(1500, 1500), 50)
    self.assertEqual((stakes.price(1600, 1500), stakes.price(1500, 1600)), (67, 33))
    self.assertGreater(stakes.price(1700, 1500), stakes.price(1600, 1500))
    # Nobody plays for nothing.
    self.assertEqual((stakes.price(3000, 1000), stakes.price(1000, 3000)), (99, 1))

  def test_the_two_put_in_a_dinner(self):
    self.assertEqual(stakes.POT, 100)
    for gap in range(-900, 901, 7):
      self.assertEqual(stakes.price(1500 + gap, 1500) + stakes.price(1500, 1500 + gap), 100, gap)

  def test_the_chance_of_a_match_is_between_a_set_and_the_best_of_three(self):
    for gap in (20, 100, 300):
      one_set = rating.probability(1500, 1500 + gap)
      self.assertGreater(stakes.chance(1500 + gap, 1500), one_set)
      self.assertLess(stakes.chance(1500 + gap, 1500), one_set**2 * (3 - 2 * one_set))

  def test_a_comeback_is_never_against_whoever_is_behind(self):
    for owed in range(1, 100):
      for cost in range(1, 100):
        less, more = stakes.comeback(owed, cost)
        self.assertTrue(1 <= less <= owed, (owed, cost))
        self.assertTrue(1 <= more <= 100 - owed, (owed, cost))
        # What it's worth to them over time, but for the rounding to a euro.
        worth = (less * cost - more * (100 - cost)) / 100
        self.assertGreater(worth, -1, (owed, cost))
        if owed + cost <= 100:  # there is room to lose
          self.assertLess(worth, 1, (owed, cost))
    # A favorite that lost and tries again: 12 € at most.
    for cost in range(50, 100):
      less, more = stakes.comeback(cost, cost)
      self.assertLess((less * cost - more * (100 - cost)) / 100, 13, cost)

  def test_what_a_comeback_does(self):
    self.assertEqual(stakes.comeback(32, 32), (32, 15))  # even, or 47 €
    self.assertEqual(stakes.comeback(50, 50), (50, 50))
    # After a favorite that lost: with the same one again it's what the others put in, and
    # with the other one all or nothing.
    self.assertEqual(stakes.comeback(80, 80), (20, 20))
    self.assertEqual(stakes.comeback(80, 20), (80, 20))
    self.assertEqual(stakes.comeback(99, 99), (1, 1))
    # They owe the whole dinner: time to have it.
    self.assertIsNone(stakes.comeback(100, 50))


class DecidersTest(unittest.TestCase):
  def decide(self, matches, *starts):
    return stakes.deciders(starts or [NOON], matches, datetime.date)

  def test_the_next_match_decides(self):
    before, same_day, later = played(-1), played(0), played(3)
    self.assertEqual(self.decide([before, same_day, later]), [same_day])
    self.assertEqual(self.decide([before]), [None])

  def test_what_was_played_before_the_yes_never_counts(self):
    # Yesterday's match, logged today after the yes: everybody could know the score.
    late = played(-1, logged=2)
    self.assertEqual(late.date, date(2026, 12, 19))
    self.assertEqual(self.decide([late]), [None])
    self.assertEqual(self.decide([late, played(4)]), [played(4)])
    # The same day, but logged before it, or so soon after it that they were playing already.
    self.assertEqual(self.decide([played(0, hours=-1)]), [None])
    self.assertEqual(self.decide([played(0, hours=0.25)]), [None])

  def test_a_match_that_never_comes(self):
    self.assertEqual(self.decide([played(stakes.WAIT_DAYS + 1)]), [None])
    self.assertEqual(len(self.decide([played(stakes.WAIT_DAYS - 1)])), 1)

  def test_every_comeback_has_a_match_of_its_own(self):
    first, second = played(1), played(5)
    again = NOON + timedelta(2)
    self.assertEqual(self.decide([first, second], NOON, again), [first, second])
    self.assertEqual(self.decide([first], NOON, again), [first, None])
    # The first match was a slip of the hand and it's gone: the next one takes its place.
    self.assertEqual(self.decide([second], NOON, again), [second, None])
    # A comeback that never came to be played, and then one more.
    late = NOON + timedelta(100)
    third = played(101)
    self.assertEqual(self.decide([first, third], NOON, again, late), [first, None, third])


if __name__ == '__main__':
  unittest.main()
