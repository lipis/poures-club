# coding: utf-8
"""Tests for the last-match recency meter in the ranking."""

import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import recency  # noqa: E402

TODAY = date(2026, 12, 19)


def ago(days):
  return TODAY - timedelta(days)


class RecencyTest(unittest.TestCase):
  def test_no_match(self):
    self.assertEqual(recency.level(None, TODAY), 0)
    self.assertIsNone(recency.days_since(None, TODAY))

  def test_steps(self):
    self.assertEqual(recency.level(ago(0), TODAY), 4)
    self.assertEqual(recency.level(ago(7), TODAY), 4)
    self.assertEqual(recency.level(ago(8), TODAY), 3)
    self.assertEqual(recency.level(ago(14), TODAY), 3)
    self.assertEqual(recency.level(ago(15), TODAY), 2)
    self.assertEqual(recency.level(ago(30), TODAY), 2)
    self.assertEqual(recency.level(ago(31), TODAY), 1)
    self.assertEqual(recency.level(ago(400), TODAY), 1)

  def test_future_date_counts_as_today(self):
    self.assertEqual(recency.days_since(TODAY + timedelta(2), TODAY), 0)
    self.assertEqual(recency.level(TODAY + timedelta(2), TODAY), 4)


if __name__ == '__main__':
  unittest.main()
