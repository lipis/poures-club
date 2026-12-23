"""Panta Rhei, /panta-rhei/: a member's own life running, in seconds, minutes,
hours, days, weeks, months and years at once, with the round numbers it comes
to next. The counter is that of Lipis's Time Flies
(github.com/lipis/time-flies); timers for anything else stay over there.

It counts from the birthday on the member's profile, so it is theirs alone:
the page shows nobody else's, and the reminders (push.milestones) go to
themselves only (Lipis, 2026-12-23). Not for Prospects.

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
DAY = 24 * 60 * 60
YEAR = 365.25 * DAY  # on average, and so is a month: for the counter only
AHEAD = 7  # days before a round number that the first reminder goes out

# decimals: the slower the unit the more it has, so that every row keeps
# moving. step: what a round number of it is. Together they come to two or
# three a year. A month and a year have no fixed length, so no step.
Unit = namedtuple('Unit', 'key seconds decimals step one many')
UNITS = (
  Unit('seconds', 1, 2, 100_000_000, 'δευτερόλεπτο', 'δευτερόλεπτα'),
  Unit('minutes', 60, 3, 1_000_000, 'λεπτό', 'λεπτά'),
  Unit('hours', 60 * 60, 4, 10_000, 'ώρα', 'ώρες'),
  Unit('days', DAY, 5, 1000, 'μέρα', 'μέρες'),
  Unit('weeks', 7 * DAY, 6, 100, 'εβδομάδα', 'εβδομάδες'),
  Unit('months', YEAR / 12, 7, None, 'μήνας', 'μήνες'),
  Unit('years', YEAR, 8, None, 'χρόνος', 'χρόνια'),
)
BY_KEY = {unit.key: unit for unit in UNITS}
Milestone = namedtuple('Milestone', 'number unit at')


def can_see(user_db):
  """Members who are no longer Prospects, and the admins."""
  return bool(
    user_db and user_db.key and user_db.active and (user_db.admin or not user_db.prospect)
  )


def to_local(at):
  """Naive UTC -> Greek time."""
  return at.replace(tzinfo=UTC).astimezone(ATHENS)


def to_utc(local):
  """Naive Greek time -> naive UTC."""
  return local.replace(tzinfo=ATHENS).astimezone(UTC).replace(tzinfo=None)


def born(birthday):
  """The profile has no hour, so it is noon. That way a round number of days
  falls on its own day in winter and in summer time."""
  return to_utc(datetime.combine(birthday, time(12)))


def stamp(at):
  """Milliseconds since 1970, for the browser."""
  return int((at - datetime(1970, 1, 1)) / timedelta(milliseconds=1))


def amount(number, key):
  """'17.000 μέρες', in the language of the moment."""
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


def next_birthday(birthday, now):
  """The next one still to come, its age complete; 29 Feb -> 1 Mar."""
  for years in range(max(now.year - birthday.year, 1), now.year - birthday.year + 3):
    try:
      day = birthday.replace(year=birthday.year + years)
    except ValueError:
      day = birthday.replace(year=birthday.year + years, month=3, day=1)
    if born(day) > now:
      return Milestone(years, 'years', born(day))


def milestones(birthday, now):
  """The next round number of each unit and the next birthday, soonest first:
  16,239 days have 17,000 next."""
  start = born(birthday)
  found = [next_birthday(birthday, now)]
  for unit in UNITS:
    if unit.step:
      size = unit.step * unit.seconds
      number = int((now - start).total_seconds() // size) + 1
      found.append(
        Milestone(number * unit.step, unit.key, start + timedelta(seconds=number * size))
      )
  return sorted(found, key=lambda m: m.at)


def due(birthday, today):
  """[(milestone, days left)] to remind the member of on this Greek day: the
  ones of today, and the round numbers of a week from now. A birthday is no
  news a week before."""
  found = []
  for left in (0, AHEAD):
    day = today + timedelta(days=left)
    eve = to_utc(datetime.combine(day, time())) - timedelta(seconds=1)
    found += [
      (m, left)
      for m in milestones(birthday, eve)
      if to_local(m.at).date() == day and not (left and m.unit == 'years')
    ]
  return found
