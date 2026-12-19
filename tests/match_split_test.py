# coding: utf-8
"""Tests for splitting matches longer than best of five:

  python tests/match_split_test.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import match_split  # noqa: E402


def fits_all(split):
  return all(match_split.fits(a, b) for a, b in split)


class MatchSplitTest(unittest.TestCase):
  def test_best_of_five_scores_fit(self):
    for score in [(1, 0), (2, 1), (3, 0), (3, 2), (2, 2), (0, 3)]:
      self.assertFalse(match_split.too_long(*score), score)
      self.assertEqual(match_split.options(*score), [])

  def test_more_than_three_sets_or_three_all_is_too_long(self):
    for score in [(4, 0), (5, 3), (0, 4), (3, 3), (6, 6)]:
      self.assertTrue(match_split.too_long(*score), score)
    self.assertFalse(match_split.too_long(0, 0))
    self.assertFalse(match_split.too_long(None, None))

  def test_fewest_matches(self):
    self.assertEqual(match_split.min_parts(4, 0), 2)
    self.assertEqual(match_split.min_parts(6, 4), 2)
    self.assertEqual(match_split.min_parts(7, 2), 3)
    self.assertEqual(match_split.min_parts(10, 3), 4)

  def test_suggestions(self):
    self.assertEqual(match_split.suggest(4, 0), [(3, 0), (1, 0)])
    self.assertEqual(match_split.suggest(5, 3), [(3, 2), (2, 1)])
    self.assertEqual(match_split.suggest(6, 4), [(3, 2), (3, 2)])
    self.assertEqual(match_split.suggest(6, 2), [(3, 1), (3, 1)])
    self.assertEqual(match_split.suggest(4, 4), [(2, 2), (2, 2)])
    self.assertEqual(match_split.suggest(2, 4), [(2, 3), (0, 1)])

  def test_every_option_adds_up_and_fits(self):
    for sets1 in range(0, 11):
      for sets2 in range(0, 11):
        found = match_split.options(sets1, sets2)
        if not match_split.too_long(sets1, sets2):
          continue
        self.assertTrue(found, (sets1, sets2))
        parts = match_split.min_parts(sets1, sets2)
        seen = set()
        for split in found:
          self.assertEqual(len(split), parts)
          self.assertTrue(fits_all(split), split)
          self.assertEqual(sum(a for a, _ in split), sets1)
          self.assertEqual(sum(b for _, b in split), sets2)
          seen.add(tuple(split))
        self.assertEqual(len(seen), len(found))

  def test_label_and_parse(self):
    split = [(3, 2), (2, 1)]
    self.assertEqual(match_split.label(split), '3-2 + 2-1')
    self.assertEqual(match_split.parse('3-2 + 2-1'), split)
    self.assertIsNone(match_split.parse('nope'))
    self.assertIsNone(match_split.parse(None))


if __name__ == '__main__':
  unittest.main()
