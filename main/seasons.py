"""The looks the site puts on by itself for a part of the year. Looks only:
nothing here ever touches a ranking, an Elo or money.

The Poker pages wear Christmas trees and lights for the whole of December
(Lipis, 2026-12-22, issue 236).

The Tennis pages follow the tour (Lipis, 2026-12-22, issue 235): clay, grass
and hard courts, and a locker room when the season is over. Each Grand Slam
ends the season of its surface, on the Sunday of its final.
"""

import collections
from datetime import date
from datetime import timedelta

# Every page of the Poker club: its own page, the house rules and the nights.
POKER_PAGES = ('club_poker', 'rules_poker')
POKER_NIGHTS = 'poker_'


def is_poker(endpoint):
  endpoint = endpoint or ''
  return endpoint in POKER_PAGES or endpoint.startswith(POKER_NIGHTS)


def poker_christmas(endpoint, today):
  """True on a Poker page in December; today is the day in Greece."""
  return today.month == 12 and is_poker(endpoint)


###############################################################################
# The tennis seasons
###############################################################################
CLAY = 'clay'
GRASS = 'grass'
HARD = 'hard'
OFF = 'off'

# (month, day, the season that ends, the Grand Slam whose final ends it), in
# the order of the year. The days are the usual ones: each season ends on the
# Sunday nearest to its day, which is the Sunday of the final (true for every
# year from 2023 to 2027). After the US Open the players are in the locker
# room until the first Sunday of the new year.
TENNIS_ENDS = (
  (1, 1, OFF, None),
  (1, 29, HARD, 'Australian Open'),
  (6, 8, CLAY, 'Roland Garros'),
  (7, 13, GRASS, 'Wimbledon'),
  (9, 10, HARD, 'US Open'),
)

# The names, in Greek: i18n.py has the English.
TENNIS_NAMES = {
  CLAY: 'Σεζόν χώματος',
  GRASS: 'Σεζόν γρασιδιού',
  HARD: 'Σεζόν σκληρού',
  OFF: 'Εκτός σεζόν',
}

# The tennis pages: the ranking, the matches, the players, the Slams and the
# Race. The other clubs' pages stay as they are.
TENNIS_PAGES = (
  'welcome',
  'match_list',
  'match_view',
  'match_submit',
  'player_profile',
  'h2h',
  'h2h_pick',
  'progress',
  'records',
  'race',
  'rules',
  'year_review',
)
TENNIS_GROUPS = ('slam_', 'challenge_')

# key: clay, grass, hard or off; name: Greek, for _(); until: its last day,
# a Sunday; slam: the Grand Slam that ends it, None for the off season.
TennisSeason = collections.namedtuple('TennisSeason', 'key name until slam')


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
    for month, day, key, slam in TENNIS_ENDS:
      until = nearest_sunday(date(year, month, day))
      if today <= until and only in (None, key):
        return TennisSeason(key, TENNIS_NAMES[key], until, slam)


def tennis_look(endpoint, today, preview=None):
  """The season a page wears, None when it isn't a tennis page. preview
  (?season=clay) shows another season's look, to see them all on any day."""
  if not is_tennis(endpoint):
    return None
  return tennis_season(today, preview if preview in TENNIS_NAMES else None)
