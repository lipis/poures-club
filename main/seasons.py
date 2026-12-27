"""The looks the site puts on by itself for a part of the year. Looks only:
nothing here ever touches a ranking, an Elo or money.

Whatever is about Christmas or the holidays ends on January 7, on every page
(Lipis, 2026-12-25): CHRISTMAS_ENDS.

The Poker pages wear Christmas trees and lights from December 1 to that day
(Lipis, 2026-12-22, issue 236).

The Tennis pages follow the tour (Lipis, 2026-12-22, issue 235): clay, grass
and hard courts, and winter when the tour is off. Each Grand Slam ends the
season of its surface on the Sunday of its final; the hard courts go on to
the ATP Finals, and the winter ends with the holidays.
"""

import collections
from datetime import date
from datetime import timedelta

CHRISTMAS_ENDS = (1, 7)  # month, day: the last day of anything Christmas

# Every page of the Poker club: its own page, the house rules and the nights.
POKER_PAGES = ('club_poker', 'rules_poker')
POKER_NIGHTS = 'poker_'


def is_poker(endpoint):
  endpoint = endpoint or ''
  return endpoint in POKER_PAGES or endpoint.startswith(POKER_NIGHTS)


def poker_christmas(endpoint, today):
  """True on a Poker page from December 1 to January 7; today is the day in
  Greece."""
  holidays = today.month == 12 or (today.month, today.day) <= CHRISTMAS_ENDS
  return holidays and is_poker(endpoint)


###############################################################################
# The tennis seasons
###############################################################################
CLAY = 'clay'
GRASS = 'grass'
HARD = 'hard'
OFF = 'off'

# (month, day, the season that ends), in the order of the year. The days are
# the usual ones of each final: a season ends on the Sunday nearest to its
# day, which is the Sunday the final is played (true for every year from 2023
# to 2027). Lipis, 2026-12-22: "have the general grand slams end dates and
# adjust them to our sunday as the end date", then, on a card, the hard
# courts carry on after the US Open until the ATP Finals, and the off season
# is winter, which is part of the holidays: it ends on their day, not a Sunday.
TENNIS_ENDS = (
  (*CHRISTMAS_ENDS, OFF),
  (1, 29, HARD),  # Australian Open
  (6, 8, CLAY),  # Roland Garros
  (7, 13, GRASS),  # Wimbledon
  (11, 19, HARD),  # ATP Finals; the US Open is played on the way
)

# In English in both languages, as the tour says them (Lipis: "keep the
# english terms").
TENNIS_NAMES = {
  CLAY: 'Clay season',
  GRASS: 'Grass season',
  HARD: 'Hard court season',
  OFF: 'Off season',
}

# The tennis pages: the ranking, the matches, the players, the Slams and the
# Race. The other clubs' pages stay as they are.
TENNIS_PAGES = (
  'welcome',
  'bets_page',
  'club_tennis',
  'match_view',
  'match_submit',
  'player_profile',
  'h2h',
  'h2h_pick',
  'live_home',
  'live_new',
  'progress',
  'records',
  'race',
  'rules',
  'year_review',
)
TENNIS_GROUPS = ('slam_',)

# key: clay, grass, hard or off; name: as the pages show it; until: its last
# day, a Sunday but for winter's.
TennisSeason = collections.namedtuple('TennisSeason', 'key name until')


def is_tennis(endpoint):
  endpoint = endpoint or ''
  return endpoint in TENNIS_PAGES or endpoint.startswith(TENNIS_GROUPS)


def nearest_sunday(day):
  """The Sunday closest to the day: up to three days back, or three ahead."""
  back = (day.weekday() + 1) % 7
  return day - timedelta(days=back) if back <= 3 else day + timedelta(days=7 - back)


def tennis_season(today, only=None):
  """The season the tour is in today; today is the day in Greece. With
  only, the next time that season comes (or the one it is in)."""
  for year in (today.year, today.year + 1, today.year + 2):
    for month, day, key in TENNIS_ENDS:
      until = date(year, month, day)
      if key != OFF:
        until = nearest_sunday(until)
      if today <= until and only in (None, key):
        return TennisSeason(key, TENNIS_NAMES[key], until)


# What a Slam is called by the month of its draw: a wink at the real four,
# one for each season of the year (Lipis picked them on a card, 2026-12-23).
# In English in both languages, like the names they play on.
SLAM_NAMES = {
  'winter': 'Pouralian Open',
  'spring': 'Poures Garros',
  'summer': 'Wimblemash',
  'autumn': 'Us Open',
}


def slam_name(day):
  """The name of a Slam drawn on that day, with its year: December already
  belongs to the winter, and the Slam, of the year after."""
  season = ('winter', 'spring', 'summer', 'autumn')[day.month % 12 // 3]
  return '%s %d' % (SLAM_NAMES[season], day.year + (day.month == 12))


def tennis_look(endpoint, today, preview=None):
  """The season a page wears, None when it isn't a tennis page. preview
  (?season=clay) shows another season's look, to see them all on any day."""
  if not is_tennis(endpoint):
    return None
  return tennis_season(today, preview if preview in TENNIS_NAMES else None)
