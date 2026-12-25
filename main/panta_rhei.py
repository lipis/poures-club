"""Panta Rhei, /panta-rhei/: a member's life running, in seconds, minutes,
hours, days, weeks, months and years at once. The clock is that of Lipis's
Time Flies (github.com/lipis/time-flies); timers for anything but a birthday
stay over there (Lipis, 2026-12-23). What the clubs make of it is in worlds.py.

It counts from the birthday on the member's profile, and from the hour they
were born if they give it on the page (User.birth_time); until then, from noon.
A page shows its own member's life; somebody else's opens once they let the
others in (User.world_open), and to the admins, who have the birthdays anyway.
None of it is for Prospects.

Moments are naive UTC, as in the datastore, and days are Greek days. No App
Engine imports here; tests in tests/panta_rhei_test.py.
"""

from collections import namedtuple
from datetime import UTC
from datetime import datetime
from datetime import time
from datetime import timedelta
from zoneinfo import ZoneInfo

import i18n

ATHENS = ZoneInfo('Europe/Athens')
NOON = time(12)
DAY = 24 * 60 * 60
YEAR = 365.25 * DAY  # on average, and so is a month: for the counter only

# decimals: the slower the unit the more it has, so that every row keeps
# moving.
Unit = namedtuple('Unit', 'key seconds decimals one many')
UNITS = (
  Unit('seconds', 1, 2, 'δευτερόλεπτο', 'δευτερόλεπτα'),
  Unit('minutes', 60, 3, 'λεπτό', 'λεπτά'),
  Unit('hours', 60 * 60, 4, 'ώρα', 'ώρες'),
  Unit('days', DAY, 5, 'μέρα', 'μέρες'),
  Unit('weeks', 7 * DAY, 6, 'εβδομάδα', 'εβδομάδες'),
  Unit('months', YEAR / 12, 7, 'μήνας', 'μήνες'),
  Unit('years', YEAR, 8, 'χρόνος', 'χρόνια'),
)
BY_KEY = {unit.key: unit for unit in UNITS}


###############################################################################
# Who sees what
###############################################################################
def can_see(user_db):
  """Members who are no longer Prospects, and the admins."""
  return bool(
    user_db and user_db.key and user_db.active and (user_db.admin or not user_db.prospect)
  )


def has_world(user_db):
  """Whether there is anything to show of this member."""
  return can_see(user_db) and bool(user_db.birthday)


def can_visit(viewer_db, user_db):
  """Whether a member may open somebody's life: their own always, another's
  if its member let the others in. The admins open everyone's."""
  if not can_see(viewer_db) or not has_world(user_db):
    return False
  return viewer_db.key == user_db.key or bool(user_db.world_open or viewer_db.admin)


###############################################################################
# Moments
###############################################################################
def to_local(at):
  """Naive UTC -> Greek time."""
  return at.replace(tzinfo=UTC).astimezone(ATHENS)


def to_utc(local):
  """Naive Greek time -> naive UTC."""
  return local.replace(tzinfo=ATHENS).astimezone(UTC).replace(tzinfo=None)


def midnight(day):
  """The moment a Greek day begins."""
  return to_utc(datetime.combine(day, time()))


def born(user_db):
  """When a member was born, in Greek time, or None. Without the hour it is
  noon, so that nothing is more than half a day off."""
  if not user_db.birthday:
    return None
  hour = NOON if user_db.birth_time is None else user_db.birth_time
  return datetime.combine(user_db.birthday, hour)


def anniversary(day, years):
  """That birthday; 29 Feb -> 1 Mar."""
  try:
    return day.replace(year=day.year + years)
  except ValueError:
    return day.replace(year=day.year + years, month=3, day=1)


def stamp(at):
  """Milliseconds since 1970, for the browser."""
  return int((at - datetime(1970, 1, 1)) / timedelta(milliseconds=1))


def hour(at):
  """'03:00' in Greece, or '01:37:04' for what comes on a second."""
  local = to_local(at)
  return local.strftime('%H:%M:%S' if local.second else '%H:%M')


def moment(at):
  """'23 Φεβρουαρίου 2025, 03:00', in the language of the moment."""
  return '%s, %s' % (i18n.format_date(to_local(at)), hour(at))


def countdown(left):
  """'06:55:12', without the whole days in it. The browser takes over from
  there (site/panta-rhei.ts)."""
  minutes, seconds = divmod(left.seconds, 60)
  return '%02d:%02d:%02d' % (*divmod(minutes, 60), seconds)


###############################################################################
# The clock
###############################################################################
def amount(number, key):
  """'16.384 μέρες', in the language of the moment."""
  unit = BY_KEY[key]
  return '%s %s' % (i18n.format_number(number), i18n.plural(number, unit.one, unit.many))


def reading(start, now):
  """The counter at this moment, a row for each unit: (unit, whole, decimals,
  how full it is). The browser takes over from there (site/panta-rhei.ts).
  Decimals are cut, never rounded: .999 is not the next one yet."""
  seconds = max((now - start).total_seconds(), 0)
  rows = []
  for unit in UNITS:
    value = seconds / unit.seconds
    whole = int(value)
    part = value - whole
    digits = str(int(part * 10**unit.decimals)).zfill(unit.decimals)
    rows.append((unit, whole, digits, part))
  return rows
