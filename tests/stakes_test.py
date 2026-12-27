import os
import sys
import unittest
from collections import namedtuple
from datetime import date
from datetime import datetime
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import stakes

Match = namedtuple('Match', 'date created')
NOON = datetime(2026, 12, 20, 12)


def played(days, hours=1, logged=0):
  """A match so many days after NOON, logged so many days after that."""
  at = NOON + timedelta(days, hours * 3600)
  return Match(at.date(), at + timedelta(logged))


class StakesTest(unittest.TestCase):
  def test_the_favorite_costs_more(self):
    self.assertEqual(stakes.prices(0.5), [50, 50])
    self.assertEqual((stakes.prices(0.68), stakes.prices(0.32)), ([68, 32], [32, 68]))
    # Nobody plays for nothing.
    self.assertEqual((stakes.prices(1), stakes.prices(0)), ([99, 1], [1, 99]))

  def test_the_two_put_in_a_dinner(self):
    self.assertEqual(stakes.POT, 100)
    for n in range(1001):
      self.assertEqual(sum(stakes.prices(n / 1000)), 100, n)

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


class TimeTest(unittest.TestCase):
  def started(self, match_db):
    return stakes.had_started(match_db, NOON, datetime.date)

  def test_what_they_had_started_before_the_yes(self):
    # Yesterday's match, logged today after the yes: everybody could know the score.
    late = played(-1, logged=2)
    self.assertEqual(late.date, date(2026, 12, 19))
    self.assertTrue(self.started(late))
    # The same day, but so soon after it that they were playing already.
    self.assertTrue(self.started(played(0, hours=0.25)))
    self.assertFalse(self.started(played(0)))
    self.assertFalse(self.started(played(3)))
    # What was logged before the yes is in the price.
    self.assertFalse(self.started(played(0, hours=-1)))
    self.assertFalse(self.started(played(-1)))

  def test_the_next_match(self):
    def found(*matches):
      return stakes.next_match(NOON, matches, datetime.date)

    before, same_day, later = played(-1), played(0), played(3)
    self.assertEqual(found(before, same_day, later), same_day)
    self.assertIsNone(found(before))
    self.assertEqual(found(played(-1, logged=2), later), later)
    # It never comes.
    self.assertIsNone(found(played(stakes.WAIT_DAYS + 1)))
    self.assertIsNotNone(found(played(stakes.WAIT_DAYS - 1)))


if __name__ == '__main__':
  unittest.main()
