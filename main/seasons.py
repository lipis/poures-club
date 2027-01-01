"""The looks the site puts on by itself for a part of the year. Looks only:
nothing here ever touches a ranking, an Elo or money.

Whatever is about the holidays ends on January 7, on every page (Lipis, 2026-12-25):
HOLIDAYS_END. That is the snow that falls and the wishes for the new year.

The Christmas decorations come down sooner, with the year (asked for on 2027-01-01): the trees,
the lights and the Santa hats are up in December alone. christmas() is the one switch for all of
them, on every page, on Poures TV and in the pictures. With `return holidays(today)` in it they
stay until January 7 again, as they did in the first year.

The Poker pages wear them from December 1 (Lipis, 2026-12-22, issue 236). The houses of the poker
places have the season outside, the whole year round: season() (Lipis, 2026-12-30: "Seasons, of
course, are on their own"). So has the street of the Bulldogs (control/bulldog.py).

The tennis year follows the tour (Lipis, 2026-12-22, issue 235): clay, grass
and hard courts, and winter when the tour is off. Each Grand Slam ends the
season of its surface on the Sunday of its final; the hard courts go on to
the ATP Finals, and the winter ends with the holidays. tennis_season() has
the dates, and no page shows them for now: what the Tennis pages wear is for
when the next season starts (Lipis, 2026-12-28).
"""

import collections
from datetime import date
from datetime import timedelta

CHRISTMAS_DAY = (12, 25)  # month, day
HOLIDAYS_END = (1, 7)  # the last day of the snow and of the wishes

# Every page of the Poker club: its own page, the house rules and the nights.
POKER_PAGES = ('club_poker', 'rules_poker')
POKER_NIGHTS = 'poker_'


def is_poker(endpoint):
  endpoint = endpoint or ''
  return endpoint in POKER_PAGES or endpoint.startswith(POKER_NIGHTS)


def holidays(today):
  """From December 1 to January 7, wherever there is snow in the air."""
  return today.month == 12 or (today.month, today.day) <= HOLIDAYS_END


def christmas(today):
  """In December, wherever there is a tree, a light or a Santa hat to put on."""
  return today.month == 12


def poker_christmas(endpoint, today):
  """True on a Poker page in December; today is the day in Greece."""
  return christmas(today) and is_poker(endpoint)


def season(today):
  """winter, spring, summer or autumn, by the month: December is already the winter."""
  return ('winter', 'spring', 'summer', 'autumn')[today.month % 12 // 3]


def shelter(today):
  """How the lobby of the clubs is today (lobby/room.html): a shelter in the mountains, with the
  season outside its window, and a tree in it at Christmas."""
  return {'season': season(today), 'at_christmas': christmas(today)}


def new_year(today):
  """The year that everybody is wishing each other, from Christmas Day to the end of the
  holidays. None on every other day."""
  day = today.month, today.day
  if day >= CHRISTMAS_DAY:
    return today.year + 1
  return today.year if day <= HOLIDAYS_END else None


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
  (*HOLIDAYS_END, OFF),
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

# key: clay, grass, hard or off; name: what the tour calls it; until: its last
# day, a Sunday but for winter's.
TennisSeason = collections.namedtuple('TennisSeason', 'key name until')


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
  return '%s %d' % (SLAM_NAMES[season(day)], day.year + (day.month == 12))


# What a Slam looks like on Poures TV: the real one of its season (Lipis, 2026-12-30:
# "similar to other slams depending on the season"), by the city that has it.
LOOKS = {'winter': 'melbourne', 'spring': 'paris', 'summer': 'london', 'autumn': 'new-york'}
# And the Poures Finals: a dark arena with its lights, like the ATP Finals.
FINALS = 'finals'


def slam_look(day):
  """The look of a Slam that is drawn on that day."""
  return LOOKS[season(day)]


def name_of(look):
  """What the Slam of that look is called, without its year."""
  return next(SLAM_NAMES[when] for when, one in LOOKS.items() if one == look)


def look_on(look, surface):
  """The same on the surface that they play on, for the real ones have only one each: clay is
  always Paris (Lipis: "whenever it's like a clay court, of course, it's a Roland Garros
  thing") and grass is London. The hard courts have two, and it is the one that comes sooner:
  Melbourne from the winter on, New York from the summer on. The Finals stay as they are."""
  if look == FINALS:
    return look
  if surface == HARD:
    return 'melbourne' if look in ('melbourne', 'paris') else 'new-york'
  return {CLAY: 'paris', GRASS: 'london'}.get(surface, look)
