"""The coin in the pie of the new year (pie.py), run without the App Engine SDK:

python tests/pie_test.py"""

import collections
import os
import random
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
sys.path.insert(0, MAIN)

import pie  # noqa: E402

TABLE = [{'id': 'u1', 'user': 1}, {'id': 'u2', 'user': 2}, {'id': 'g3', 'user': None}]


class PieTest(unittest.TestCase):
  def test_one_of_them_always_finds_it_and_all_have_the_same_chance(self):
    luck = random.Random(27)
    found = collections.Counter()
    for _new_year in range(3000):
      slices = {}
      for player in TABLE:
        slices = pie.bite(slices, player['id'], TABLE, luck.random)
      self.assertEqual(sum(slices.values()), 1)
      found[pie.lucky(slices)] += 1
    for player in TABLE:
      self.assertAlmostEqual(found[player['id']] / 3000, 1 / 3, delta=0.04)

  def test_nobody_bites_twice_or_for_a_coin_that_is_found(self):
    nothing, coin = (lambda: 0.99), (lambda: 0)
    slices = pie.bite(None, 'u1', TABLE, nothing)
    self.assertEqual(slices, {'u1': False})
    self.assertEqual(pie.bite(slices, 'u1', TABLE, coin), slices)
    self.assertEqual(pie.bite(slices, 'somebody', TABLE, coin), slices)
    self.assertIsNone(pie.lucky(slices))
    slices = pie.bite(slices, 'g3', TABLE, coin)
    self.assertEqual((slices, pie.lucky(slices)), ({'u1': False, 'g3': True}, 'g3'))
    self.assertEqual(pie.bite(slices, 'u2', TABLE, coin), slices)
    # The last one has it, whatever the luck is.
    self.assertEqual(pie.bite({'u1': False, 'g3': False}, 'u2', TABLE, nothing)['u2'], True)

  def test_whose_slice_waits(self):
    waits = lambda slices, me, is_host: pie.next_slice(slices, TABLE, me, is_host)  # noqa: E731
    self.assertEqual(waits(None, 'u2', False), 'u2')
    self.assertIsNone(waits({'u2': False}, 'u2', False))
    self.assertIsNone(waits(None, 'u9', False))
    # Whoever runs the night has the guests too, after their own one, and nobody else's.
    self.assertEqual(waits(None, 'u2', True), 'u2')
    self.assertEqual(waits({'u2': False}, 'u2', True), 'g3')
    self.assertEqual(waits(None, 'u9', True), 'g3')
    self.assertIsNone(waits({'u2': False, 'g3': False}, 'u2', True))
    self.assertIsNone(waits({'u1': True}, 'u2', True))


if __name__ == '__main__':
  unittest.main()
