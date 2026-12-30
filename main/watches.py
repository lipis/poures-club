"""Where a member's records come from: Garmin, an Apple Watch or Strava. One of
them each, never two (User.watch), and Garmin when they never picked
(Lipis, 2026-12-27).

Garmin is garmin_club.py: their id, and every so often what is public there.

The other two are a file. Apple has no page with somebody's workouts, and Strava lets
a site show the numbers of its people only to themselves, so neither can fill a
ranking. But everybody can download all of their own, whenever they like, and what
they do with it is up to them. So they pick that file on their profile or on the page
of the club, and it stays where it is: their own device reads it
(static/src/script/watch) and sends us a line for each run, each ride and each hike.

    {source, total, runs: [{at, m, s, up, best, laps, trail, top, off}, ...],
     rides: [...], hikes: [...]}

at is when, on the clocks of the place, m the metres, s the seconds, up the metres
of climb and best the fewest seconds over each distance of the records, wherever in
it they were. A marathon has its laps too, [metres, seconds] for every kilometre. A run
that the watch calls a trail says so, and what was on a mountain has top, how high its
highest point is (trails.py). off is for what counts in the total but not for a record:
indoors, with a motor, or typed in by hand. total is of all their sports, like the one of
Garmin.

Such a file always goes back to the beginning, so a new one takes the place of the
last (model/watch.py). Then they are in the rankings like everybody else: mix()
puts their records next to those of Garmin, in the same shape. And if they have a
page of their own, fresh() adds the days since to what it knows already.
"""

import re

from datetime import datetime
from datetime import timedelta

import garmin_club
import my_runs
import trails

GARMIN = 'garmin'
APPLE = 'apple'
STRAVA = 'strava'
# (key, icon, name), as they are offered.
SOURCES = (
  (GARMIN, 'smartwatch', 'Garmin'),
  (APPLE, 'apple', 'Apple Watch'),
  (STRAVA, 'strava', 'Strava'),
)
NAMES = {key: name for key, _, name in SOURCES}
FILES = (APPLE, STRAVA)  # those that come in a file

LISTS = ('runs', 'rides', 'hikes')
MOST = 12000  # runs, rides or hikes in one
MOST_LAPS = 1000
MOST_BYTES = 8 * 1024 * 1024  # for all of them

# The fewest seconds over each distance, a little under the best in the world.
# Anything faster is a car, or a bike that was saved as a run.
FASTEST = {1000: 130, 1609: 220, 5000: 750, 10000: 1560, 21098: 3380, 42195: 7100, 40000: 2400}
# The most of the rest in one go: metres, seconds, metres of climb.
LIMITS = {'m': 2000000, 's': 30 * 86400, 'up': 100000}

# The records without a clock: (type of garmin_club.RECORDS, what is the most).
MOST_OF = ((7, 'runs', 'm'), (8, 'rides', 'm'), (9, 'rides', 'up'))


###############################################################################
# What the device sends
###############################################################################
def clean(data, today):
  """The runs, rides and hikes of a file, oldest first, or ValueError."""
  latest = today + timedelta(days=1)  # it can be tomorrow there
  try:
    if data['source'] not in FILES:
      raise ValueError('Not from there')
    log = {'source': data['source'], 'total': max(0, int(data['total']))}
    for sport in LISTS:
      # A page that was open before the hikes came doesn't send any.
      rows = data.get(sport, []) if sport == 'hikes' else data[sport]
      if len(rows) > MOST:
        raise ValueError('Too many')
      log[sport] = sorted(clean_rows(rows, latest), key=lambda row: row['at'])
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not what a watch says') from error
  rows = [row for sport in LISTS for row in log[sport]]
  if not rows:
    raise ValueError('Nothing in it')
  # What is not in the total can't be either.
  log['total'] = max(log['total'], sum(row['m'] for row in rows))
  return log


def clean_rows(rows, latest):
  found = {}
  for row in rows:
    at = datetime.strptime(row['at'], '%Y-%m-%d %H:%M')
    outing = {key: int(row[key]) for key in LIMITS}
    best = {int(metres): int(seconds) for metres, seconds in (row.get('best') or {}).items()}
    laps = [(int(metres), int(seconds)) for metres, seconds in row.get('laps') or []]
    top = int(row.get('top') or 0)
    if at.year < 1980 or at.date() > latest or min(outing['m'], outing['s']) <= 0:
      continue
    if any(not 0 <= outing[key] <= most for key, most in LIMITS.items()):
      continue
    outing['at'] = at.strftime('%Y-%m-%d %H:%M')
    if row.get('trail'):
      outing['trail'] = True
    if 0 < top <= trails.HIGHEST:
      outing['top'] = top
    if row.get('off'):
      outing['off'] = True
      best = {}
    outing['best'] = {
      str(metres): seconds
      for metres, seconds in sorted(best.items())
      if metres in FASTEST and seconds >= FASTEST[metres]
    }
    if outing['best'].get('42195') and laps and min(map(min, laps)) > 0:
      outing['laps'] = laps[:MOST_LAPS]
    # Nobody starts two in the same minute: it is the same one, twice.
    found[outing['at']] = outing
  return found.values()


###############################################################################
# The rankings
###############################################################################
def records(log):
  """Their records, as garmin/records.json has them. The first of two equal ones,
  as nobody broke it since."""
  found = {}

  def put(type_id, value, row):
    found[str(type_id)] = {
      'value': value,
      'date': row['at'][:10],
      'activity': None,
      'name': '',
      'race': False,
      'distance': row['m'],
      'duration': row['s'],
    }

  for type_id, length in garmin_club.LENGTHS.items():
    sport = 'runs' if garmin_club.SPORT[type_id] == garmin_club.MARATHON else 'rides'
    key = str(int(length + 0.5))
    timed = [row for row in log[sport] if key in row['best']]
    if timed:
      row = min(timed, key=lambda row: row['best'][key])
      put(type_id, row['best'][key], row)
  for type_id, sport, what in MOST_OF:
    counted = [row for row in log[sport] if row[what] and not row.get('off')]
    if counted:
      row = max(counted, key=lambda row: row[what])
      put(type_id, row[what], row)
  return found


def whose(member_id):
  """Their key next to the Garmin ids, where none can have a colon."""
  return 'file:%s' % member_id


def mix(members, files, data=None):
  """([(whose, member)] of everybody with something to show, the data of
  garmin_club.py and trails.py with the files in it). members are [(member id, their Garmin id or '',
  member)], files {member id: model.Watch}. Whoever has a file is in with that alone."""
  data = garmin_club.load() if data is None else data
  linked = []
  people = dict(data.get('people') or {})
  totals = dict(data.get('totals') or {})
  mountains = dict(data.get('trails') or {})
  for member_id, garmin_id, member in members:
    file_db = files.get(member_id)
    if file_db:
      key = whose(member_id)
      people[key] = file_db.records
      totals[key] = {'lifetime': file_db.total}
      mountains[key] = file_db.trails or {}
      linked.append((key, member))
    elif garmin_id:
      linked.append((garmin_id, member))
  return linked, data | {'people': people, 'totals': totals, 'trails': mountains}


###############################################################################
# The pages made for one member
###############################################################################
def as_run(row):
  """A run or a ride like those that such a page has (my_runs.clean(),
  road.clean_ride()), with nothing for what a file doesn't say. The id is when it
  started, below zero: it isn't on Garmin, so nothing links to it (macro/activity.html)."""
  laps = [[metres, seconds, seconds, 0, 0, 0] for metres, seconds in row.get('laps') or []]
  if not laps and row['m'] >= my_runs.MARATHON:
    laps = [[row['m'], row['s'], row['s'], 0, 0, 0]]
  return {
    'id': -int(re.sub(r'\D', '', row['at'])),
    'laps': laps,
    'off': bool(row.get('off')),
    **{key: row[key] for key in ('at', 'm', 's', 'up', 'best')},
    **dict.fromkeys(('name', 'place', 'path', 'said'), ''),
    **dict.fromkeys(('hr', 'kcal', 'steps'), 0),
  }


def ended(row):
  end = datetime.strptime(row['at'], '%Y-%m-%d %H:%M') + timedelta(seconds=row['s'])
  return end.strftime('%Y-%m-%d %H:%M')


def fresh(data, log, brought):
  """What such a page has, {until, runs, rides, ...}, with what the file says about the
  days since, up to the one they brought it. What the page has from before stays as it
  is, as there is more in it: routes, names and heart rates. `more` changes with what
  came in, for the versions of its pictures."""
  runs, rides = data['runs'], data.get('rides') or []
  start = max([data['until'], *map(ended, runs + rides)])
  new_runs, new_rides = (
    [as_run(row) for row in log[sport] if row['at'] > start] for sport in ('runs', 'rides')
  )
  until = max(data['until'], brought.isoformat())
  return data | {
    'until': until,
    'runs': runs + new_runs,
    'rides': rides + new_rides,
    'more': '-%s-%d' % (until, len(new_runs + new_rides)) if new_runs or new_rides else '',
  }
