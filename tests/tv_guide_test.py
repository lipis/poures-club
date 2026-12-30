"""The channels of Poures TV and their day (tv_guide.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import tv_guide

DAYS = range(7)
EVE = tv_guide.NEW_YEARS_EVE


def names(channel):
  return {name for zone in channel.zones for name in zone.shows}


class TvGuideTest(unittest.TestCase):
  def test_a_day_has_no_holes(self):
    for channel in tv_guide.CHANNELS:
      for day in DAYS:
        for date in (None, EVE):
          zones = tv_guide.zones_of(channel, day, date)
          starts = [zone.start for zone in zones]
          self.assertEqual(starts[0], 0, channel.key)
          self.assertEqual(starts, sorted(set(starts)), channel.key)
          self.assertLess(starts[-1], 24)
          self.assertIs(tv_guide.zone_at(channel, day, 23, date), zones[-1])

  def test_after_midnight_there_are_only_ads_and_the_week(self):
    tennis = tv_guide.BY_KEY[tv_guide.TENNIS]
    for day in DAYS:
      for hour in range(6):
        zone = tv_guide.zone_at(tennis, day, hour)
        self.assertEqual(zone.shows, ('week',))
        self.assertGreater(zone.ads, 5)

  def test_the_weekend_has_its_own_nights(self):
    tennis = tv_guide.BY_KEY[tv_guide.TENNIS]
    thursday, friday = tv_guide.zone_at(tennis, 3, 23), tv_guide.zone_at(tennis, 4, 23)
    self.assertNotEqual(thursday.title, friday.title)
    self.assertEqual(friday, tv_guide.zone_at(tennis, 5, 23))
    self.assertEqual(thursday, tv_guide.zone_at(tennis, 6, 23))

  def test_the_kids_have_no_ads_and_nothing_of_the_grown_ups(self):
    kids = tv_guide.BY_KEY[tv_guide.KIDS]
    self.assertEqual({zone.ads for zone in kids.zones}, {0})
    others = [channel for channel in tv_guide.CHANNELS if channel is not kids]
    shared = names(kids) & set().union(*map(names, others))
    self.assertEqual(shared, {'cats'})
    # They are in bed at nine, but not on the last night of the year.
    for day in DAYS:
      self.assertEqual(tv_guide.zone_at(kids, day, 21).shows, ('bed',))
      self.assertIn('midnight', tv_guide.zone_at(kids, day, 21, EVE).shows)
      self.assertEqual(tv_guide.zone_at(kids, day, 3, EVE).shows, ('bed',))

  def test_the_addresses(self):
    self.assertEqual(tv_guide.BY_ADDRESS[''].key, tv_guide.TENNIS)
    self.assertEqual(len(tv_guide.BY_ADDRESS), len(tv_guide.CHANNELS))
    # The rest of what is under /tv/.
    self.assertFalse({'now', 'spots', 'programme', 'room'} & set(tv_guide.BY_ADDRESS))
    self.assertEqual([tv_guide.number_of(one) for one in tv_guide.CHANNELS], [1, 2, 3, 4, 5, 6])

  def test_what_the_browser_gets(self):
    on = {'news', 'bed', 'midnight'}.__contains__
    pages = tv_guide.for_page(tv_guide.CHANNELS, on, str.upper, lambda channel: '/' + channel.key)
    self.assertEqual([page['key'] for page in pages], list(tv_guide.BY_KEY))
    tennis, kids = pages[0], pages[2]
    self.assertEqual(tennis['name'], 'POURES TV')
    self.assertEqual(tennis['href'], '/tennis')
    # What isn't on is left out, and the zone stays with its ads.
    self.assertEqual(tennis['zones'][0]['shows'], [])
    self.assertEqual(tennis['zones'][1]['shows'], ['news'])
    # Friday and Saturday, as the browser counts them.
    self.assertEqual([zone['days'] for zone in tennis['zones'] if zone['days']], [[5, 6]])
    self.assertEqual({zone['date'] for zone in kids['zones']}, {None, '12-31'})


if __name__ == '__main__':
  unittest.main()
