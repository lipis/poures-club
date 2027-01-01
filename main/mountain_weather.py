"""The weather on a mountain of Snow (mountains.py): now and for a week, at the top of its lifts and
at the bottom.

It comes from Open-Meteo (open-meteo.com, CC BY 4.0), which is free for a site with no ads and no
money, and asks for its name next to the numbers. We ask, and not the browser, so nobody over there
hears who is looking. Nothing goes with the question but where the mountain is.

No page waits for it. What we know is kept for everybody: for an hour it is fresh, and after that
the page shows it and asks for a new one once it is there (control/mountain.py, site/mountain.ts).
When nobody answers, the old one stays for half a day, and we leave them alone for some minutes."""

import collections
from datetime import date
from datetime import timedelta
import logging

from google.appengine.api import memcache
import requests

URL = 'https://api.open-meteo.com/v1/forecast'
TIMEOUT = 5  # seconds
DAYS = 7
FRESH = timedelta(hours=1)
KEPT = 12 * 3600  # seconds
LEFT_ALONE = 5 * 60  # seconds
WINDY = 60  # km/h: with gusts like that a chairlift may not run

NOW = 'temperature_2m', 'apparent_temperature', 'weather_code', 'wind_speed_10m', 'wind_gusts_10m'
DAILY = (
  'weather_code',
  'temperature_2m_max',
  'temperature_2m_min',
  'snowfall_sum',
  'wind_gusts_10m_max',
)

# What the numbers of the World Meteorological Organization mean: (up to which, icon, name).
SKY = (
  (0, 'sun', 'Ήλιος'),
  (2, 'cloud-sun', 'Λίγα σύννεφα'),
  (3, 'clouds', 'Συννεφιά'),
  (48, 'cloud-fog2', 'Ομίχλη'),
  (57, 'cloud-drizzle', 'Ψιχάλα'),
  (67, 'cloud-rain', 'Βροχή'),
  (77, 'cloud-snow', 'Χιόνι'),
  (82, 'cloud-rain', 'Βροχή'),
  (86, 'cloud-snow', 'Χιόνι'),
  (99, 'cloud-lightning', 'Καταιγίδα'),
)

# temp, feels: °C. wind, gusts: km/h.
Here = collections.namedtuple('Here', 'icon sky temp feels wind gusts')
# high, low: °C at the top. base: the highest at the bottom. snow: new centimetres at the top.
Day = collections.namedtuple('Day', 'day icon sky high low base snow gusts is_windy')
Weather = collections.namedtuple('Weather', 'top base days at is_fresh')


def sky(code):
  return next((icon, name) for last, icon, name in SKY if code <= last)


def _here(answer):
  temp, feels, code, wind, gusts = (answer['current'][name] for name in NOW)
  return tuple(Here(*sky(code), *map(round, (temp, feels, wind, gusts))))


def read(answer):
  """What we keep of an answer: plain lists, as memcache has them. Raises when it isn't one."""
  top, base = answer
  days = []
  for at, day in enumerate(top['daily']['time']):
    code, high, low, snow, gusts = (top['daily'][name][at] for name in DAILY)
    below = base['daily']['temperature_2m_max'][at]
    if None in (code, high, low, below):
      continue  # the last day may not be there yet
    snow, gusts = round(snow or 0), round(gusts or 0)
    days.append((day, *sky(code), round(high), round(low), round(below), snow, gusts))
  return {'top': _here(top), 'base': _here(base), 'days': days}


def ask(mountain):
  params = {
    'latitude': '%s,%s' % (mountain.lat, mountain.lat),
    'longitude': '%s,%s' % (mountain.lon, mountain.lon),
    'elevation': '%d,%d' % (mountain.high, mountain.low),
    'current': ','.join(NOW),
    'daily': ','.join(DAILY),
    'timezone': 'Europe/Athens',
    'forecast_days': DAYS,
  }
  answer = requests.get(URL, params=params, timeout=TIMEOUT)
  answer.raise_for_status()
  return read(answer.json())


def _key(mountain):
  return 'mountain-weather-%s' % mountain.key


def known(mountain, now, today):
  """The last that we heard, or None."""
  kept = memcache.get(_key(mountain))
  if not kept:
    return None
  days = [
    Day(date.fromisoformat(day), *rest, is_windy=rest[-1] >= WINDY) for day, *rest in kept['days']
  ]
  return Weather(
    Here(*kept['top']),
    Here(*kept['base']),
    [one for one in days if one.day >= today],
    kept['at'],
    now - kept['at'] < FRESH,
  )


def fresh(mountain, now, today):
  """The same, after asking for a new one when it is time."""
  weather = known(mountain, now, today)
  if weather and weather.is_fresh:
    return weather
  # One of us asks at a time, and after a no nobody does for a while.
  if memcache.add(_key(mountain) + '-asked', True, time=LEFT_ALONE):
    try:
      memcache.set(_key(mountain), {**ask(mountain), 'at': now}, time=KEPT)
      memcache.delete(_key(mountain) + '-asked')
    except requests.RequestException, ValueError, KeyError, TypeError, StopIteration, IndexError:
      logging.warning('No weather for %s', mountain.key, exc_info=True)
  return known(mountain, now, today)


def asks_again(weather):
  return not (weather and weather.is_fresh)
