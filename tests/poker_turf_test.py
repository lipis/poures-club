"""Tests for main/poker_turf.py: where the poker places are in New York, and whose turf it is."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import i18n  # noqa: E402
import poker_turf  # noqa: E402


class PokerTurfTest(unittest.TestCase):
  def test_no_two_gangs_have_the_same_name_or_the_same_word_of_the_table(self):
    self.assertEqual(set(poker_turf.GANGS), set(poker_turf.KEYS))
    names = [name for area in poker_turf.KEYS for name in poker_turf.GANGS[area]]
    self.assertEqual(len(set(names)), len(names))
    self.assertEqual(len({name.split()[-1] for name in names}), len(names))
    self.assertLessEqual(max(map(len, names)), 24)  # it has to fit under a house
    self.assertEqual([area.like for area in poker_turf.AREAS if area.like not in i18n.EN], [])

  def test_a_place_is_where_it_says_or_where_its_luck_puts_it(self):
    by_luck = [poker_turf.area_of(n) for n in range(60)]
    self.assertEqual(set(by_luck), set(poker_turf.KEYS))
    self.assertEqual(by_luck, [poker_turf.area_of(n, None) for n in range(60)])
    self.assertEqual(poker_turf.area_of(1, 'brooklyn'), 'brooklyn')
    self.assertEqual(poker_turf.area_of(1, 'chicago'), by_luck[1])

  def test_each_has_a_turf_of_its_own_and_keeps_it(self):
    full = dict.fromkeys(range(12), 'brooklyn')
    found = poker_turf.gangs(full)
    self.assertEqual(set(found.values()), set(poker_turf.GANGS['brooklyn']))
    # Whoever comes next takes nobody's: when there is no room they share one.
    more = poker_turf.gangs({**full, 99: 'brooklyn', 98: 'jersey'})
    self.assertEqual({n: more[n] for n in full}, found)
    self.assertIn(more[99], poker_turf.GANGS['brooklyn'])
    self.assertIn(more[98], poker_turf.GANGS['jersey'])
    # Whoever moves gets one there, and the rest stay where they are.
    moved = poker_turf.gangs({**full, 11: 'manhattan'})
    self.assertIn(moved[11], poker_turf.GANGS['manhattan'])
    self.assertEqual({n: moved[n] for n in range(11)}, {n: found[n] for n in range(11)})


if __name__ == '__main__':
  unittest.main()
