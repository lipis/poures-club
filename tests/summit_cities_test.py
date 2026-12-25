"""The cities of the founders' vote (main/summit_cities.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import i18n
import summit_cities
import summits


class SummitCitiesTest(unittest.TestCase):
  def test_every_city_has_a_flag_a_pin_and_its_english(self):
    countries = {code for code, _ in summits.COUNTRIES}
    for city in summit_cities.CITIES:
      self.assertIn(city.country, countries)
      self.assertTrue(summits.on_map(city))
      self.assertIn(city.blurb, i18n.EN)

  def test_known(self):
    keys = [city.key for city in summit_cities.known(['zagreb', 'x', 'vienna', 'zagreb'])]
    self.assertEqual(keys, ['zagreb', 'vienna'])

  def test_distance(self):
    self.assertAlmostEqual(summit_cities.distance(summit_cities.BY_KEY['vienna']), 990, delta=30)

  def test_leaders(self):
    self.assertEqual(summit_cities.leaders({}), [])
    self.assertEqual(summit_cities.leaders({'a': 0, 'b': 0}), [])
    self.assertEqual(summit_cities.leaders({'a': 2, 'b': 1, 'c': 2}), ['a', 'c'])


if __name__ == '__main__':
  unittest.main()
