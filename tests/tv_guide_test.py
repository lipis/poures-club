"""The channels of Poures TV and their day (tv_guide.py)."""

from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import tv_guide

DAYS, DAY = range(7), timedelta(days=1)
EVE = tv_guide.NEW_YEARS_EVE


def names(channel):
  return {name for zone in channel.zones for name in zone.shows}


def zones_of(channel, day, date=None, is_on=lambda name: True):
  """The zones of a day in their order. day: as Python counts them. date: (month, day), and
  every one of them falls on that day in some year. is_on: whether a show has something to
  tell."""
  monday = datetime(2026, 6, 1)
  days = [datetime(year, *date) for year in range(2026, 2040)] if date else [monday + day * DAY]
  return tv_guide.zones_on(channel, next(one for one in days if one.weekday() == day), is_on)


def zone_at(channel, day, hour, *more):
  return [zone for zone in zones_of(channel, day, *more) if zone.start <= hour][-1]


class TvGuideTest(unittest.TestCase):
  def test_a_day_has_no_holes(self):
    for channel in tv_guide.CHANNELS:
      for day in DAYS:
        for date in (None, EVE):
          for has_all in (True, False):
            zones = zones_of(channel, day, date, lambda name, is_on=has_all: is_on)
            starts = [zone.start for zone in zones]
            self.assertEqual(starts[0], 0, channel.key)
            self.assertEqual(starts, sorted(set(starts)), channel.key)
            self.assertLess(starts[-1], 24)

  def test_after_midnight_there_is_the_week_and_the_most_ads(self):
    tennis = tv_guide.BY_KEY[tv_guide.TENNIS]
    night = zone_at(tennis, 0, 0)
    for day in DAYS:
      self.assertEqual({zone_at(tennis, day, hour) for hour in range(6)}, {night})
    self.assertEqual(night.shows[0], 'week')
    self.assertGreater(night.ads, max(zone.ads for zone in tennis.zones if zone is not night))

  def test_everything_that_isnt_tennis_is_in_one_place(self):
    rest = tv_guide.BY_KEY[tv_guide.CLUBS]
    self.assertLessEqual({'running', 'riding', 'chess', 'never', 'event', 'sale'}, names(rest))
    # A TV that nobody touches is on it for hours, and nothing comes back before the others.
    for zone in rest.zones:
      self.assertEqual(len(zone.shows), len(set(zone.shows)), zone.title)
      self.assertGreaterEqual(len(zone.shows), 5, zone.title)

  def test_the_weekend_has_its_own_nights(self):
    tennis = tv_guide.BY_KEY[tv_guide.TENNIS]
    thursday, friday = zone_at(tennis, 3, 23), zone_at(tennis, 4, 23)
    self.assertNotEqual(thursday.title, friday.title)
    self.assertEqual(friday, zone_at(tennis, 5, 23))
    self.assertEqual(thursday, zone_at(tennis, 6, 23))

  def test_what_comes_back_comes_at_the_same_time(self):
    tennis = tv_guide.BY_KEY[tv_guide.TENNIS]
    for day in DAYS:
      for hour, first in ((16, 'replay'), (19, 'decider'), (20, 'news'), (22, 'classics')):
        zone = zone_at(tennis, day, hour)
        self.assertEqual((zone.start, zone.shows[0]), (hour, first), day)
      self.assertEqual(zone_at(tennis, day, 21).shows[0], 'week' if day == 6 else 'finals')

  def test_without_a_replay_the_show_before_goes_on(self):
    tennis = tv_guide.BY_KEY[tv_guide.TENNIS]
    needed = {'replay', 'classics', 'virtual'}
    self.assertEqual({zone.needs for zone in tennis.zones} - {None}, needed)
    for day in DAYS:
      zones = zones_of(tennis, day, None, lambda name: name not in needed)
      self.assertFalse(needed & {name for zone in zones for name in zone.shows})
      self.assertEqual([zone.start for zone in zones], [0, 6, 9, 11, 13, 15, 17, 19, 20, 21, 23])

  def test_the_match_under_construction_waits_for_a_real_one(self):
    tennis = tv_guide.BY_KEY[tv_guide.TENNIS]
    for day in DAYS:
      self.assertEqual(zone_at(tennis, day, 16).shows[0], 'replay')
      zones = zones_of(tennis, day, None, lambda name: name != 'replay')
      self.assertEqual([zone.shows[0] for zone in zones if zone.start == 16], ['virtual'])

  def test_the_header_has_only_what_it_says(self):
    """The names of a day, for the TV in the header (control/tv_header.py)."""
    tennis, monday = tv_guide.BY_KEY[tv_guide.TENNIS], datetime(2026, 6, 1, 16, 59)
    no_replay = lambda name: name not in ('replay', 'virtual')  # noqa: E731
    at = lambda on: tv_guide.zone_at(tennis, monday, on).title  # noqa: E731
    self.assertEqual((at(bool), at(no_replay)), ('Ξανά, από την αρχή', 'Απόγευμα με παπαράτσι'))
    hours = tv_guide.hours(tennis, no_replay, str.upper)
    self.assertEqual({name for hour in hours for name in hour}, {'start', 'title', 'days', 'date'})
    self.assertEqual(len(hours), len(tennis.zones) - 2)
    self.assertIn({'start': 20, 'title': 'ΤΟ ΔΕΛΤΊΟ ΤΩΝ ΟΚΤΏ', 'days': None, 'date': None}, hours)
    self.assertIn({'start': 21, 'title': 'ΠΑΤΑΤΙΚΉ ΚΥΡΙΑΚΉ', 'days': [0], 'date': None}, hours)
    # The last hours before a night have a name of their own, by the moment and not by the hour.
    eve = ('2026-12-26T16:00:00Z', '2026-12-26T19:00:00Z')
    (*before, last) = tv_guide.hours(tennis, no_replay, str, eve)
    self.assertEqual(len(before), len(hours))
    self.assertEqual((last['title'], last['from'], last['until']), (tv_guide.BUILD_UP[0], *eve))

  def test_a_paper_goes_round_with_the_others(self):
    """Of the old city, after every second show (control/tv_old_city.py)."""
    tennis, kids, mtv = (tv_guide.BY_KEY[key] for key in ('tennis', 'kids', 'mtv'))
    shows = ('morning', 'news', 'stars', 'archive', 'wild')
    mix = lambda channel, on: tv_guide.with_the_paper(channel, shows, on)  # noqa: E731
    self.assertEqual(
      mix(tennis, bool), ['gazette', 'morning', 'stars', 'gaslight', 'archive', 'wild']
    )
    self.assertEqual(mix(kids, bool), [*shows])
    self.assertEqual(mix(mtv, bool), [*shows])
    # On every other day nobody knows that there was one.
    self.assertEqual(mix(tennis, lambda name: name not in tv_guide.PAPER), [*shows])
    self.assertFalse({*tv_guide.PAPER} & {name for one in tv_guide.CHANNELS for name in names(one)})
    eve = ('2026-12-26T16:00:00Z', '2026-12-26T19:00:00Z')
    [page] = tv_guide.for_page([tennis], bool, str, lambda _channel: '', eve)
    self.assertEqual(page['zones'][-1]['shows'][:4], ['gazette', 'buildup', 'classics', 'gaslight'])

  def test_poker_is_for_us_alone(self):
    ours, theirs = tv_guide.channels_for(True), tv_guide.channels_for(False)
    self.assertEqual(ours, list(tv_guide.CHANNELS))
    # Nobody misses a number.
    self.assertEqual(theirs, ours[:-1])
    self.assertEqual(ours[-1].key, tv_guide.NEW_YORK)
    self.assertEqual(tv_guide.away_from_tennis(True).key, tv_guide.NEW_YORK)
    self.assertEqual(tv_guide.away_from_tennis(False).key, tv_guide.CLUBS)

  def test_the_kids_have_no_ads_and_nothing_of_the_grown_ups(self):
    kids = tv_guide.BY_KEY[tv_guide.KIDS]
    self.assertEqual({zone.ads for zone in kids.zones}, {0})
    others = [channel for channel in tv_guide.CHANNELS if channel is not kids]
    shared = names(kids) & set().union(*map(names, others))
    self.assertEqual(shared, {'cats'})
    # They are in bed at nine, but not on the last night of the year.
    for day in DAYS:
      self.assertEqual(zone_at(kids, day, 21).shows, ('bed',))
      self.assertIn('midnight', zone_at(kids, day, 21, EVE).shows)
      self.assertEqual(zone_at(kids, day, 3, EVE).shows, ('bed',))

  def test_what_has_an_hour_of_its_own_has_a_bell(self):
    bells = tv_guide.bells()
    self.assertEqual({zone.start for _channel, zone in bells.values()}, {7, 16, 19, 20, 21, 22, 23})
    for name, (channel, zone) in bells.items():
      # It is about the show that begins then, and there is one bell for each.
      self.assertIn(name, zone.shows)
      self.assertIn(channel.key, (tv_guide.TENNIS, tv_guide.CLUBS))
      others = [one for each in tv_guide.CHANNELS for one in each.zones if one.bell == name]
      self.assertEqual(others, [zone])
      self.assertIsNone(zone.date)
      # Nothing else takes its place on the days that it rings.
      for day in zone.days or DAYS:
        self.assertEqual(zone_at(channel, day, zone.start), zone)
    for channel in tv_guide.CHANNELS:
      self.assertLessEqual({*channel.best}, {tv_guide.LIVE, *bells})
      own = [name for name, (one, _zone) in bells.items() if one is channel]
      self.assertEqual({*tv_guide.bells_of(channel)}, {*channel.best, *own})
      self.assertEqual(bool(channel.best), bool(own), channel.key)
    self.assertNotIn(tv_guide.LIVE, bells)

  def test_when_the_bells_ring(self):
    # 2026-12-28 is a Monday.
    rings = lambda day, hour: tv_guide.ringing(datetime(2026, 12, 28 + day, hour, 30))
    self.assertEqual(rings(0, 20), ['news'])
    self.assertEqual(rings(0, 5), [])
    self.assertEqual(rings(0, 21), ['chess'])
    self.assertEqual(rings(3, 23), [])
    self.assertEqual(rings(-2, 20), ['news', 'event'])
    self.assertEqual(rings(-1, 21), ['week', 'chess'])
    self.assertEqual(rings(-1, 7), ['riding'])
    self.assertEqual(rings(-2, 23), ['music'])

  def test_the_last_hours_before_a_night_of_poker(self):
    on = lambda name: name not in ('vhs', *tv_guide.PAPER)  # noqa: E731
    page = lambda eve: {  # noqa: E731
      one['key']: one['zones']
      for one in tv_guide.for_page(tv_guide.CHANNELS, on, str.upper, lambda channel: '/', eve)
    }
    plain, there = page(None), page(('2026-12-31T20:00:00Z', '2026-12-31T23:00:00Z'))
    title, shows = tv_guide.BUILD_UP
    for channel in tv_guide.CHANNELS:
      more = there[channel.key][len(plain[channel.key]) :]
      self.assertEqual(there[channel.key][: len(plain[channel.key])], plain[channel.key])
      if channel.key not in shows:
        self.assertEqual(more, [])
        continue
      (zone,) = more
      self.assertEqual(zone['title'], title.upper())
      self.assertEqual(
        (zone['from'], zone['until']), ('2026-12-31T20:00:00Z', '2026-12-31T23:00:00Z')
      )
      self.assertEqual(zone['shows'], [name for name in shows[channel.key] if on(name)])
      # It has what every other one has, so the browser knows what to do with it.
      self.assertEqual({*zone} - {'from', 'until'}, {*plain[channel.key][0]})
    # The kids are in bed, or wait for midnight. The show with a bell at that hour stays there.
    self.assertNotIn(tv_guide.KIDS, shows)
    late = {name for name, (channel, zone) in tv_guide.bells().items() if zone.start == 22}
    self.assertLessEqual(late, set(shows[tv_guide.TENNIS]))

  def test_the_addresses(self):
    self.assertEqual(tv_guide.BY_ADDRESS[''].key, tv_guide.TENNIS)
    self.assertEqual(len(tv_guide.BY_ADDRESS), len(tv_guide.CHANNELS))
    # The rest of what is under /tv/.
    rest = {'now', 'spots', 'programme', 'room', 'replay', 'watching', 'window', 'follow'}
    self.assertFalse(rest & {*tv_guide.BY_ADDRESS, *tv_guide.MOVED})
    self.assertFalse({*tv_guide.BY_ADDRESS} & {*tv_guide.MOVED})
    self.assertLessEqual({*tv_guide.MOVED.values()}, {*tv_guide.BY_KEY})
    self.assertEqual([tv_guide.number_of(one) for one in tv_guide.CHANNELS], [1, 2, 3, 4, 5, 6])

  def test_the_channel_with_the_music_has_one_thing_on(self):
    channel = tv_guide.BY_KEY[tv_guide.MTV]
    (zone,) = channel.zones
    self.assertEqual((zone.start, zone.ads, zone.bell), (0, 0, None))
    for day in range(7):
      for hour in range(24):
        self.assertEqual(zone_at(channel, day, hour), zone)
    self.assertIn(channel, tv_guide.channels_for(False))

  def test_one_channel_has_only_trailers_and_ads(self):
    """At every hour, for everybody, and with more ads than any other."""
    channel = tv_guide.BY_KEY[tv_guide.TRAILERS]
    (zone,) = channel.zones
    self.assertEqual((zone.start, zone.bell, zone.days, zone.needs), (0, None, None, None))
    self.assertEqual(zone.ads, max(one.ads for each in tv_guide.CHANNELS for one in each.zones))
    self.assertEqual(len(zone.shows), len(set(zone.shows)))
    self.assertIn(channel, tv_guide.channels_for(False))
    # Nothing takes their place, neither the last hours before a night nor the old city.
    self.assertNotIn(channel.key, tv_guide.BUILD_UP[1])
    self.assertNotIn(channel.key, tv_guide.PAPER_ON)

  def test_what_the_browser_gets(self):
    on = {'news', 'bed', 'midnight', 'classics'}.__contains__
    pages = tv_guide.for_page(tv_guide.CHANNELS, on, str.upper, lambda channel: '/' + channel.key)
    self.assertEqual([page['key'] for page in pages], list(tv_guide.BY_KEY))
    tennis, kids = pages[0], pages[2]
    self.assertEqual(tennis['name'], 'POURES LIVE')
    self.assertEqual(tennis['href'], '/tennis')
    # What isn't on is left out, and the zone stays with its ads.
    self.assertEqual(tennis['zones'][0]['shows'], [])
    self.assertEqual(tennis['zones'][1]['shows'], ['news'])
    # Sunday, and then Friday and Saturday, as the browser counts them.
    self.assertEqual([zone['days'] for zone in tennis['zones'] if zone['days']], [[0], [5, 6]])
    # Of the two hours of the replays the one with something to play.
    starts = [zone['start'] for zone in tennis['zones']]
    self.assertNotIn(16, starts)
    self.assertIn(22, starts)
    self.assertEqual({zone['date'] for zone in kids['zones']}, {None, '12-31'})
    self.assertEqual((tennis['best'], kids['best']), (('live', 'week'), ()))
    self.assertEqual([zone['bell'] for zone in tennis['zones'] if zone['start'] == 20], ['news'])
    self.assertEqual((kids['bells'], {zone['bell'] for zone in kids['zones']}), ([], {None}))


if __name__ == '__main__':
  unittest.main()
