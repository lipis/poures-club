import os
import random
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
  def test_the_till_shuts_early_in_the_match(self):
    for until, sets, games, is_open in (
      *(('half', 0, 0, True), ('half', 0, 5, True), ('half', 0, 6, False), ('half', 1, 0, False)),
      *(('set', 0, 0, True), ('set', 0, 12, True), ('set', 1, 0, False), ('set', 2, 3, False)),
      *(('match', 0, 12, True), ('match', 1, 0, True), ('match', 2, 9, True)),
    ):
      self.assertEqual(stakes.is_in_time(until, sets, games), is_open, (until, sets, games))

  def test_when_it_is_as_good_as_over(self):
    self.assertEqual([n for n in range(101) if stakes.is_open(n)], list(range(5, 96)))

  def test_what_goes_in_on_the_other_side(self):
    # Lipis, 2026-12-29: 10 € on the underdog, 20 € on the favorite, and 30 € for the winner.
    self.assertEqual(stakes.against(10, 33), 20)
    self.assertEqual(stakes.against(20, 67), 10)
    self.assertEqual(stakes.against(10, 50), 10)
    self.assertEqual(stakes.against(1, 99), 1)  # a euro at least
    for percent in range(1, 100):
      for euros in range(1, stakes.most(percent) + 1):
        other = stakes.against(euros, percent)
        self.assertGreaterEqual(other, 1)
        if percent < 50:  # whoever is with the underdog never puts in more
          self.assertGreaterEqual(other, euros, (euros, percent))
        # Worth nothing to either of the two over time, but for the rounding to a euro.
        if other > 1:
          worth = (other * percent - euros * (100 - percent)) / 100
          self.assertLess(abs(worth), 0.51, (euros, percent))

  def test_nobody_puts_in_more_than_the_limit(self):
    self.assertEqual(stakes.LIMIT, 100)
    self.assertEqual((stakes.most(50), stakes.most(80)), (100, 100))
    self.assertEqual((stakes.most(33), stakes.most(1)), (49, 1))
    for percent in range(1, 100):
      most = stakes.most(percent)
      self.assertLessEqual(max(most, stakes.against(most, percent)), 100, percent)
      self.assertGreater(max(most + 1, stakes.against(most + 1, percent)), 100, percent)

  def test_what_the_two_put_in(self):
    self.assertEqual(stakes.both(10, 33), (10, 20))
    self.assertEqual(stakes.both(45, 20), (25, 100))  # fewer, for the other one
    for percent in range(5, 96):
      for euros in (1, 10, 50, 100):
        self.assertLessEqual(max(stakes.both(euros, percent)), 100)

  def test_who_is_the_underdog(self):
    self.assertTrue(stakes.is_underdog(44))
    self.assertFalse(stakes.is_underdog(45))
    self.assertFalse(stakes.is_underdog(56))

  def test_whoever_always_does_the_same_ends_up_even(self):
    """Ten thousand matches, with the winner by the chances of the slip."""
    dice = random.Random(2026)
    for percent in (20, 33, 50, 80):
      euros = 10
      other = stakes.against(euros, percent)
      up = sum(other if dice.random() * 100 < percent else -euros for _ in range(10_000))
      self.assertLess(abs(up / 10_000), 0.5, percent)


class TimeTest(unittest.TestCase):
  def decider(self, *matches):
    return stakes.decider(NOON, matches, datetime.date)

  def test_the_next_match_decides(self):
    before, same_day, later = played(0, hours=-1), played(0), played(3)
    self.assertEqual(self.decider(before, same_day, later), same_day)
    self.assertIsNone(self.decider(before))
    # Yesterday's match, logged today after the yes: everybody could know the score.
    late = played(-1, logged=2)
    self.assertEqual(late.date, date(2026, 12, 19))
    self.assertEqual(self.decider(late, later), later)

  def test_it_waits_for_two_weeks(self):
    last = date(2027, 1, 3)
    self.assertEqual(stakes.last_day(NOON, datetime.date), last)
    self.assertIsNone(self.decider(played(stakes.WAIT_DAYS + 1)))
    # What they played on the last day counts, whenever somebody logs it.
    on_time = played(stakes.WAIT_DAYS, logged=3)
    self.assertEqual(on_time.date, last)
    self.assertEqual(self.decider(on_time), on_time)

  def test_they_were_on_court_already(self):
    self.assertTrue(stakes.is_early(played(0, hours=0.25), NOON))
    self.assertFalse(stakes.is_early(played(0), NOON))


if __name__ == '__main__':
  unittest.main()
