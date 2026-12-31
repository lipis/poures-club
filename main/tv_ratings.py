"""How much Poures TV is watched (Lipis, 2026-12-30: "start collecting traffic for the TV"). How
many watch it right now is in audience.py, and here is what stays of a day: how many they were,
for how long, at what hour, and in front of which channel, show and ad.

1. It is how many and never who. A day is a handful of numbers (model.TvDay).
2. A viewer is somebody who has watched for five seconds or more, once a day: of the day itself, and
   of each channel, show and ad. So the viewers of a week are the ones of its days together, and
   whoever sees the news every evening is seven of them.
3. A screen says what was on it once a minute, with the seconds (site/tv-tally.ts). The browser
   itself knows what it has had on today. Somebody with an account can have two of them, so for
   these the server knows it too: until the next day, in memcache only, and as a code that says
   neither who nor what.
4. A match that is played live is a show like the others, on the first channel, and an ad next to
   it counts like one between the shows.

What is written on the page is in control/tv_ratings.py."""

from collections import namedtuple
from datetime import datetime
from datetime import timedelta
import hmac
import itertools

from google.appengine.api import memcache
from google.appengine.ext import ndb

import config
import model
import slam_store

# What a screen calls the things that it had on: 'tv' is all of it, whatever it was, and the rest
# have one of these and a colon before their name.
ALL, CHANNEL, SHOW, SPOT = 'tv', 'channel', 'show', 'spot'
LIVE = 'live'  # the name of the show that is a live match
LONGEST = 15 * 60  # seconds in one go: a screen that had no signal for a while
HAD = 'tv:had:%s'  # that somebody has had it on today
KEPT = 25 * 60 * 60  # seconds in memcache: until the day is over, whenever it began
WEEK = 7  # days, and today is one of them

Row = namedtuple('Row', 'name people seconds opened skipped', defaults=(0, 0, 0, 0))


def day_key(date):
  return ndb.Key(model.TvDay, date.isoformat())


def plus(old, more):
  """Two lines of numbers together. Either can be the longer one."""
  return [one + two for one, two in itertools.zip_longest(old, more, fillvalue=0)]


###############################################################################
# What a screen tells
###############################################################################
def sign_of(viewer, name, date):
  """Somebody in front of something on one day, as a code."""
  text = '|'.join((date.isoformat(), viewer, name))
  return HAD % hmac.new(config.SECRET_KEY, text.encode(), 'sha256').hexdigest()[:24]


def add(seconds, fresh=(), taps=None, viewer=None, at_once=0, now=None):
  """Puts what a screen had on to the numbers of the day. seconds: {name: how many}. fresh: the
  names among them that their browser has on for the first time today. taps: {ad: (opened,
  skipped)}. viewer: their account, as in audience.who_asks(). at_once: how many watch now."""
  now = now or datetime.utcnow()
  local = slam_store.to_local(now)
  signs = {sign_of(viewer, name, local.date()): name for name in fresh} if viewer else {}
  fresh = set(fresh) - {signs[sign] for sign in memcache.get_multi(list(signs))}
  key = day_key(local.date())

  @ndb.transactional(retries=5)
  def save():
    day_db = key.get() or model.TvDay(key=key)
    rows = {kind: dict(day_db.rows.get(kind, {})) for kind in (CHANNEL, SHOW, SPOT)}
    for name, count in seconds.items():
      kind, _colon, what = name.partition(':')
      line = [int(name in fresh), count]
      if kind == ALL:
        day_db.people, day_db.seconds = plus([day_db.people, day_db.seconds], line)
        hour = str(local.hour)
        day_db.hours = {**day_db.hours, hour: day_db.hours.get(hour, 0) + count}
      else:
        rows[kind][what] = plus(rows[kind].get(what, []), line)
    for what, tapped in (taps or {}).items():
      rows[SPOT][what] = plus(rows[SPOT].get(what, []), [0, 0, *tapped])
    day_db.rows = rows
    if at_once > day_db.peak:
      day_db.peak, day_db.peak_at = at_once, now
    day_db.put()

  save()
  # Only now: if that went wrong, the screen comes again with the same.
  memcache.set_multi(dict.fromkeys(signs, 1), time=KEPT)


###############################################################################
# What the numbers say
###############################################################################
def days(count, today=None):
  """The last so many days, today the last one: [(date, its TvDay)], and an empty one for a day
  that nobody has watched."""
  today = today or slam_store.today()
  dates = [today - timedelta(days=ago) for ago in reversed(range(count))]
  keys = [day_key(date) for date in dates]
  return [
    (date, day_db or model.TvDay(key=key))
    for date, key, day_db in zip(dates, keys, ndb.get_multi(keys))
  ]


def rows(day_dbs, kind):
  """The channels, the shows or the ads of all these days together, whatever had the most viewers
  first: [Row]."""
  found = {}
  for day_db in day_dbs:
    for name, numbers in day_db.rows.get(kind, {}).items():
      found[name] = plus(found.get(name, []), numbers)
  lines = [Row(name, *numbers) for name, numbers in found.items()]
  return sorted(lines, key=lambda row: (-row.people, -row.seconds, row.name))


def hours(day_dbs):
  """The seconds of each hour of the day, all of these days together: 24 of them."""
  return [sum(day_db.hours.get(str(hour), 0) for day_db in day_dbs) for hour in range(24)]


def record():
  """The day with the most people in front of it at the same time, or None."""
  return model.TvDay.query(model.TvDay.peak > 0).order(-model.TvDay.peak).get()


def seen(today=None):
  """The viewers of each show and of each ad in the last week, for whoever decides what goes in:
  {('show', name): how many, ('spot', name): how many}, by the names of the desk (tv_desk.py). What
  nobody has watched isn't in it. The week before comes along, for the numbers of the same page
  (control/tv_ratings.py)."""
  day_dbs = [day_db for _date, day_db in days(2 * WEEK, today)[-WEEK:]]
  return {
    (kind, row.name): row.people
    for kind in (SHOW, SPOT)
    for row in rows(day_dbs, kind)
    if row.people
  }
