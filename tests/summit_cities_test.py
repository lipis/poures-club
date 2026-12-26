"""The cities of the founders' vote (main/summit_cities.py)."""

import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import countries
import i18n
import summit_cities
import summits
from summit_samples import SAMPLES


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

  def test_every_casino_is_in_a_city_of_the_list(self):
    self.assertLessEqual(set(summit_cities.CASINOS), set(summit_cities.BY_KEY))
    for casino in summit_cities.CASINOS.values():
      self.assertTrue(casino.url.startswith('https://'), casino.name)

  def test_every_country_of_a_member_has_a_home(self):
    self.assertEqual(set(summit_cities.HOMES), set(countries.COUNTRIES))

  def test_trips(self):
    vienna = summit_cities.BY_KEY['vienna']
    trips = summit_cities.trips(vienna, {'cy', 'gr'})
    self.assertEqual([home for home, _ in trips], ['gr', 'cy'])
    self.assertAlmostEqual(trips[0][1], 1000, delta=30)

  def test_flights(self):
    self.assertEqual(set(summit_cities.AIRPORTS), set(summit_cities.BY_KEY))
    vienna = summit_cities.BY_KEY['vienna']
    # Thursday to Sunday, whichever of those days the first hand is on.
    for day in (28, 29, 30, 31):
      self.assertEqual(
        summit_cities.flights('gr', vienna, datetime.date(2030, 3, day)),
        'https://www.kayak.com/flights/SKG-VIE/2030-03-28/2030-03-31?sort=bestflight_a',
      )
    # A first hand sooner in the week isn't missed.
    self.assertIn(
      '/2030-03-26/2030-03-31', summit_cities.flights('gr', vienna, datetime.date(2030, 3, 26))
    )

  def test_weekends(self):
    easter = summit_cities.orthodox_easter
    self.assertEqual(easter(2024), datetime.date(2024, 5, 5))
    self.assertEqual(easter(2025), datetime.date(2025, 4, 20))
    self.assertEqual(easter(2026), datetime.date(2026, 4, 12))
    self.assertEqual(easter(2027), datetime.date(2027, 5, 2))
    days = summit_cities.weekends(datetime.date(2027, 1, 31))
    self.assertEqual((str(days[0]), str(days[-1])), ('2027-05-06', '2027-06-10'))
    self.assertEqual({day.weekday() for day in days}, {3})
    # Past this year's Easter, the next one.
    self.assertEqual(summit_cities.weekends(datetime.date(2026, 12, 1)), days)

  def test_the_middle_comes_first(self):
    cities = summit_cities.known(['istanbul', 'gdansk', 'vienna'])
    first = [city.key for city in summit_cities.middle_first(cities, {'gr', 'de'})]
    self.assertEqual(first[0], 'vienna')
    self.assertEqual(len(summit_cities.middle_first(cities, set())), 3)

  def test_been(self):
    at = {sample.id: sample for sample in SAMPLES}
    vienna, zagreb = summit_cities.known(['vienna', 'zagreb'])
    self.assertEqual(summit_cities.been(vienna, SAMPLES), [at['vienna'].year])
    self.assertEqual(summit_cities.been(zagreb, SAMPLES), [])

  def test_leaders(self):
    self.assertEqual(summit_cities.leaders({}), [])
    self.assertEqual(summit_cities.leaders({'a': 0, 'b': 0}), [])
    self.assertEqual(summit_cities.leaders({'a': 2, 'b': 1, 'c': 2}), ['a', 'c'])


if __name__ == '__main__':
  unittest.main()
