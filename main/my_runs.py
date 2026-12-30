"""Every run of one member, on the hidden page /42195/. An easter egg leads there
(eggs.py): their own face at their sub-3 on the page of the Marathon club. Who
finds it looks around, only its owner adds to it.

The runs come from Garmin Connect and only the ones that are public there. The
repository is public as well and a route starts at somebody's door, so they are
never in the code: every pull brings the new ones straight to the datastore
(control/garmin_pull.py, model/run_log.py). The maps don't say which door it is
either (doors.py).

A distance counts by what is in the legs: a marathon is also two halves, and a
run of 100 km is two marathons and four halves. The chart, the calendar and the
wall show runs, so there it is one.

A file can also bring a film of the photos from all those runs, as fast as they
go but for the medals, where it stands still: clean_film() has what the page
needs to know about it. The film itself is an mp4 next to that file, and lives in
the datastore too, in pieces (model/run_film.py).
"""

import base64
from datetime import date
from datetime import datetime
from datetime import timedelta
import math
import re

OWNER = 'lipis'

HALF = 21097.5
THIRTY = 30000
MARATHON = 42195
ULTRA = 50000
THREE_HOURS = 10800

EARTH = 40075  # kilometres around the equator
EVEREST = 8849  # metres
POTATO = 161  # kcal in a medium one, baked

# What the splits inside every run can tell: metres.
DISTANCES = (1000, 5000, 10000, 21098, 42195)
NOT_HUMAN = 130  # seconds a kilometre: anything faster is the GPS jumping

# The moments of the story (story()): marathons under so many seconds, and
# every so many kilometres in all.
UNDER = (14400, 12600, THREE_HOURS)
EVERY_KM = 5000

# The steps of the calendar: (metres from, key). Darker is longer.
STEPS = (
  (0, 'short'),
  (10000, 'ten'),
  (HALF, 'half'),
  (THIRTY, 'thirty'),
  (MARATHON, 'marathon'),
  (ULTRA, 'ultra'),
)

# What the light is like on the road by the hour, for the colours of the longest
# run: my-runs.css has what each of them looks like.
LIGHT = (
  (0, 'night'),
  (5.5, 'night'),
  (6.25, 'twilight'),
  (7, 'dawn'),
  (7.75, 'early'),
  (8.5, 'day'),
  (18, 'day'),
  (18.75, 'early'),
  (19.5, 'dawn'),
  (20.25, 'twilight'),
  (21, 'night'),
  (24, 'night'),
)

NEAR = 0.6  # degrees around the usual start: what the big map may show
EDGE = 0.05  # of the points there on each side that may stay out of it
HOOD = 0.06  # degrees: the runs of a place that fit in one small map

# What a file may add by hand to a run, as Garmin can't: the seconds it took by
# the race itself, how many metres after the end of the run its finish was, and
# its video on YouTube.
EXTRAS = ('official', 'extra', 'video')

# A photo is from the run it was taken in, else from the nearest one, if it is
# no further away than this.
NEARBY = timedelta(hours=5)
# The pictures that come with the film: its cover, and all the medals in a row.
PICTURES = ('cover', 'medals')


def is_owner(user_db):
  return bool(user_db and user_db.active and user_db.admin and user_db.username == OWNER)


def egg(boards):
  """The sub-3 of the owner in the rankings of the Marathon club
  (garmin_club.rankings()), or None: the face there is the easter egg."""
  rows = [row for board in boards if board['key'] == 'marathon' for row in board['rows']]
  return next((row for row in rows if is_owner(row['member']) and row['value'] < THREE_HOURS), None)


###############################################################################
# The log
###############################################################################
def clean_runs(rows):
  """The runs of clean(), which knows what it means when this can't read one."""
  runs = []
  for row in rows:
    run = {
      'id': int(row['id']),
      'at': datetime.strptime(row['at'], '%Y-%m-%d %H:%M').strftime('%Y-%m-%d %H:%M'),
      'm': int(row['m']),
      's': int(row['s']),
      'name': str(row.get('name') or '')[:120],
      'place': str(row.get('place') or '')[:60],
      'path': str(row.get('path') or ''),
      'best': {str(int(m)): int(s) for m, s in (row.get('best') or {}).items() if s},
      'laps': [[float(value) for value in lap] for lap in row.get('laps') or []],
    }
    for key in ('up', 'hr', 'kcal', 'steps'):
      run[key] = int(row.get(key) or 0)
    for key in EXTRAS:
      if row.get(key):
        run[key] = str(row[key]) if key == 'video' else int(row[key])
    if not re.fullmatch(r'[\w-]{11}', run.get('video', '-' * 11), re.ASCII):
      raise ValueError('Not a video')
    decode(run['path'])
    for lap in run['laps']:
      if len(lap) != 6 or not all(map(math.isfinite, lap)) or min(lap[:2]) <= 0:
        raise ValueError('Not a lap')
    if run['m'] > 0 and run['s'] > 0:
      runs.append(run)
  return runs


def clean(data):
  """The runs of an uploaded file, or ValueError. A run is {id, at, m, s} and
  whatever else Garmin knew: up, hr, kcal, steps, place, name, best {metres:
  seconds} and path, its route as an encoded polyline. A marathon or longer has
  its laps too: [metres, seconds, seconds with the stops, heart rate, metres up,
  metres down]. And see EXTRAS."""
  try:
    runs = clean_runs(data['runs'])
    until = date.fromisoformat(data['until']).isoformat()
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of runs') from error
  if not runs:
    raise ValueError('No runs in it')
  return {'until': until, 'runs': runs}


def mix(old, new, since=None, keep=()):
  """The rows of a file on top of those that are there, oldest first. A run that
  comes again straight from Garmin keeps its EXTRAS. A pull from there has
  everything `since` a day: what is not in it from then on isn't there any more,
  or not for everybody, so it goes, unless its id is one to keep."""
  gone = lambda row: since is not None and row['at'][:10] >= since and row['id'] not in keep
  rows = {row['id']: row for row in old}
  extras = {id: {key: row[key] for key in EXTRAS if key in row} for id, row in rows.items()}
  rows = {id: row for id, row in rows.items() if not gone(row)}
  rows.update((row['id'], extras.get(row['id'], {}) | row) for row in new)
  return sorted(rows.values(), key=lambda row: (row['at'], row['id']))


def merge(old, new, since=None):
  """The new file on top of what is already there: mix()."""
  old = old or {'until': '', 'runs': []}
  runs = mix(old['runs'], new['runs'], since)
  return old | {'until': max(new['until'], old['until'], runs[-1]['at'][:10]), 'runs': runs}


def day_of(run):
  return date.fromisoformat(run['at'][:10])


###############################################################################
# Counting
###############################################################################
def halves(meters):
  return int(meters // HALF)


def marathons(meters):
  return int(meters // MARATHON)


def step_of(meters):
  return [key for low, key in STEPS if meters >= low][-1]


def count(runs):
  return {
    'runs': len(runs),
    'km': sum(run['m'] for run in runs) / 1000,
    'hours': sum(run['s'] for run in runs) / 3600,
    'halves': sum(halves(run['m']) for run in runs),
    'thirties': sum(int(run['m'] // THIRTY) for run in runs),
    'marathons': sum(marathons(run['m']) for run in runs),
    'ultras': sum(run['m'] >= ULTRA for run in runs),
  }


def rates(row, days):
  """The same row with its averages over so many days."""
  row.update(
    day=row['km'] / days,
    week=row['km'] / days * 7,
    # A half every so many days.
    every=days / row['halves'] if row['halves'] else None,
  )
  return row


def next_round(value, step):
  """The next round number and how many are missing."""
  goal = (value // step + 1) * step
  return {'goal': goal, 'left': goal - value}


def years(runs, until):
  """A row per year, the latest first. The year that is still running counts
  only its days so far, and is there from its first run on."""
  rows = []
  for year in range(day_of(runs[0]).year, day_of(runs[-1]).year + 1):
    last = min(date(year, 12, 31), until)
    days = (last - date(year, 1, 1)).days + 1
    row = count([run for run in runs if run['at'].startswith('%d-' % year)])
    whole = (date(year, 12, 31) - date(year, 1, 1)).days + 1
    row.update(year=year, running=days < whole, heading=row['km'] / days * whole)
    rows.append(rates(row, days))
  return rows[::-1]


def total(runs, until):
  return rates(count(runs), (until - day_of(runs[0])).days + 1)


def by_day(runs):
  days = {}
  for run in runs:
    days.setdefault(day_of(run), []).append(run)
  return days


def calendar(runs, until):
  """Every day of every year: [{year, months: [column of the 1st], cells:
  [{day, column, row, step, km, name}]}], the latest first. Weeks start on
  Monday."""
  days = by_day(runs)
  found = []
  for year in range(until.year, day_of(runs[0]).year - 1, -1):
    first = date(year, 1, 1)
    cells = []
    day = first
    while day.year == year and day <= until:
      at = (day - first).days + first.weekday()
      ran = days.get(day, [])
      longest = max(ran, key=lambda run: run['m'], default=None)
      cells.append(
        {
          'day': day,
          'column': at // 7,
          'row': at % 7,
          'step': step_of(longest['m']) if longest else '',
          'km': sum(run['m'] for run in ran) / 1000,
          'name': longest['name'] if longest else '',
        }
      )
      day += timedelta(days=1)
    months = [
      ((date(year, month, 1) - first).days + first.weekday()) // 7 for month in range(1, 13)
    ]
    found.append({'year': year, 'months': months, 'cells': cells})
  return found


def race_of_years(runs, until):
  """The kilometres of each year as they add up: [{year, km: [by day of the
  year]}], the oldest first."""
  days = by_day(runs)
  lines = []
  for year in range(day_of(runs[0]).year, until.year + 1):
    total, km, day = 0, [], date(year, 1, 1)
    while day.year == year and day <= until:
      total += sum(run['m'] for run in days.get(day, [])) / 1000
      km.append(round(total))
      day += timedelta(days=1)
    lines.append({'year': year, 'km': km})
  return lines


def end_labels(lines, gap=6):
  """Where the name of each year goes next to the end of its line, in % from
  the top, pushed apart so that no two sit on each other."""
  top = max(line['km'][-1] for line in lines) or 1
  spots = []
  for line in sorted(lines, key=lambda line: -line['km'][-1]):
    y = 100 - 100 * line['km'][-1] / top
    if spots:
      y = max(y, spots[-1][1] + gap)
    spots.append((line['year'], y))
  return dict(spots)


###############################################################################
# The best of
###############################################################################
def best_of(run, meters):
  """The fastest that distance went inside the run, in seconds, or None."""
  seconds = run['best'].get(str(meters))
  return seconds if seconds and seconds / meters * 1000 > NOT_HUMAN else None


def marathon_time(run):
  """How long the marathon in it took. The runs from before Garmin kept the
  splits have it from their pace."""
  return best_of(run, MARATHON) or run['s'] * MARATHON / run['m']


def bests(runs):
  """The fastest of each distance inside any run: [(metres, seconds, run)]."""
  found = []
  for meters in DISTANCES:
    timed = [(best_of(run, meters), run) for run in runs if best_of(run, meters)]
    if timed:
      found.append((meters, *min(timed, key=lambda one: one[0])))
  return found


def story(runs):
  """The moments that count, in order: [{what, value, run, day}]. What is one of
  first, the steps from ten up (the first run that long), under (the first
  marathon in less than `value` seconds), km (`value` in all) and longest. Day
  counts from the first run. A run is in it once, for the first of its reasons
  here."""
  moments = {}
  add = lambda run, what, value=0: (
    run and moments.setdefault(run['id'], {'what': what, 'value': value, 'run': run})
  )
  add(runs[0], 'first')
  for low, key in reversed(STEPS[1:]):
    add(next((run for run in runs if run['m'] >= low), None), key)
  long = [run for run in runs if run['m'] >= MARATHON]
  for limit in sorted(UNDER):
    add(next((run for run in long if marathon_time(run) < limit), None), 'under', limit)
  add(max(runs, key=lambda run: run['m']), 'longest')
  so_far = 0
  for run in runs:
    before, so_far = so_far, so_far + run['m'] / 1000
    if so_far // EVERY_KM > before // EVERY_KM:
      add(run, 'km', int(so_far // EVERY_KM * EVERY_KM))
  start = day_of(runs[0])
  found = sorted(moments.values(), key=lambda moment: moment['run']['at'])
  return [dict(moment, day=(day_of(moment['run']) - start).days + 1) for moment in found]


def best_days(runs, length, value):
  """The `length` days in a row with the most of value(run): (how much, first
  day, last day). The earliest one on a tie."""
  days = {day: sum(value(run) for run in ran) for day, ran in by_day(runs).items()}
  best = (0, None, None)
  for last in sorted(days):
    total = sum(days.get(last - timedelta(days=back), 0) for back in range(length))
    if total > best[0]:
      best = (total, last - timedelta(days=length - 1), last)
  return best


def streak(runs, least=0):
  """The most days in a row with a run of at least that long: (days, first,
  last)."""
  days = sorted({day_of(run) for run in runs if run['m'] >= least})
  best, start = (0, None, None), None
  for index, day in enumerate(days):
    if not index or days[index - 1] != day - timedelta(days=1):
      start = day
    length = (day - start).days + 1
    if length > best[0]:
      best = (length, start, day)
  return best


def on_this_day(runs, today):
  """The runs on this day in the years before, the longest of each year."""
  found = {}
  for run in runs:
    day = day_of(run)
    if (day.month, day.day) == (today.month, today.day) and day.year < today.year:
      if day.year not in found or found[day.year]['m'] < run['m']:
        found[day.year] = run
  return [found[year] for year in sorted(found, reverse=True)]


def pace(run):
  return run['s'] / run['m'] * 1000


def paces(runs):
  """The halves and everything longer for the chart, each with its place in it
  in %: the days go to the right, the faster ones are on top. It is even in
  speed, so a slow run on a mountain doesn't squeeze all the others together."""
  long = [run for run in runs if run['m'] >= HALF]
  if not long:
    return {'marks': [], 'lines': [], 'years': []}
  # Whole half minutes, and nobody on the edge.
  top = math.floor((min(pace(run) for run in long) - 5) / 30) * 30
  bottom = math.ceil((max(pace(run) for run in long) + 5) / 30) * 30
  first = date(day_of(long[0]).year, 1, 1)
  end = date(day_of(long[-1]).year + 1, 1, 1)
  across = lambda day: 100 * (day - first).days / (end - first).days
  down = lambda seconds: 100 * (1 / top - 1 / seconds) / (1 / top - 1 / bottom)
  return {
    'marks': [
      {'run': run, 'x': across(day_of(run)), 'y': down(pace(run)), 'step': step_of(run['m'])}
      for run in long
    ],
    'lines': [(seconds, down(seconds)) for seconds in range(top, bottom + 1, 30)],
    'years': [
      (year, across(date(year, 1, 1)), across(date(year, 7, 1)))
      for year in range(first.year, end.year)
    ],
  }


###############################################################################
# The two that have a stage of their own
###############################################################################
def passed(laps, meters, stops=False):
  """The seconds it took to get that far, with the stops in them or not."""
  so_far = time = 0
  for lap in laps:
    if so_far + lap[0] >= meters:
      # Whoever stopped in a lap did it at its end: Garmin doesn't say where.
      return time + lap[1] * (meters - so_far) / lap[0]
    so_far += lap[0]
    time += lap[2 if stops else 1]
  return time


def clock(run, seconds):
  """The time of the day so long after the start: 07:17."""
  start = datetime.strptime(run['at'], '%Y-%m-%d %H:%M')
  return (start + timedelta(seconds=seconds)).strftime('%H:%M')


def light(run, seconds):
  """The colour of that moment, between two of LIGHT."""
  start = datetime.strptime(run['at'], '%Y-%m-%d %H:%M')
  now = start + timedelta(seconds=seconds)
  hour = now.hour + now.minute / 60
  for (low, one), (high, two) in zip(LIGHT, LIGHT[1:]):
    if low <= hour < high:
      share = 100 * (hour - low) / (high - low)
      return 'color-mix(in srgb, var(--%s) %d%%, var(--%s))' % (two, share, one)


def lap_ends(laps):
  """[(lap, metres so far, seconds so far, with the stops)] at the end of
  each."""
  meters = seconds = total = 0
  ends = []
  for lap in laps:
    meters += lap[0]
    seconds += lap[1]
    total += lap[2]
    ends.append((lap, meters, seconds, total))
  return ends


def stage_map(run, width=300):
  """The route in a picture of its own shape, whole and cut in its laps
  (pieces)."""
  route = route_of(run)
  squeeze = math.cos(math.radians(route[0][0]))
  steps = [math.hypot(b[0] - a[0], (b[1] - a[1]) * squeeze) for a, b in zip(route, route[1:])]
  whole, length = sum(steps) or 1, sum(lap[0] for lap in run['laps'])
  pieces, piece, so_far = [], [route[0]], 0
  ends = [end[1] / length for end in lap_ends(run['laps'])]
  for point, step in zip(route[1:], steps):
    piece.append(point)
    so_far += step / whole
    if so_far >= ends[len(pieces)] - 1e-9 and len(pieces) < len(ends) - 1:
      pieces.append(piece)
      piece = [point]
  pieces.append(piece)
  lats, lons = [lat for lat, _ in route], [lon for _, lon in route]
  tall = (max(lats) - min(lats)) / ((max(lons) - min(lons)) * squeeze or 1)
  height = min(max(round(width * tall), width // 3), width)
  path, *cut = drawing([route] + [piece for piece in pieces if len(piece) > 1], width, height, 14)
  spots = [spot.split(',') for spot in path[1:].split(' ')]
  return {
    'path': path,
    'width': width,
    'height': height,
    'pieces': cut,
    # Where it starts and where it ends, in %.
    'ends': [(100 * float(x) / width, 100 * float(y) / height) for x, y in (spots[0], spots[-1])],
  }


def under_three(runs):
  """The fastest marathon under three hours, against() them. None while there is
  none."""
  fast = [run for run in runs if run['m'] >= MARATHON and run['s'] < THREE_HOURS and run['laps']]
  return against(min(fast, key=lambda run: run['s']), THREE_HOURS) if fast else None


def against(run, limit):
  """A run next to somebody who takes exactly `limit` seconds for it: how many
  seconds ahead it was all along.

  That is by the watch. The finish may have been a little further (EXTRAS), and
  past the limit: then the chart goes on to there."""
  ends = lap_ends(run['laps'])
  length, time = ends[-1][1], ends[-1][2]
  points = [
    {'km': meters / 1000, 'ahead': limit * meters / length - seconds, 'lap': lap}
    for lap, meters, seconds, _ in ends
  ]
  most = max(points, key=lambda point: point['ahead'])
  least = min(points, key=lambda point: point['ahead'])
  more = None
  if run.get('extra') and run.get('official', 0) > limit:
    more = {
      'meters': run['extra'],
      'seconds': run['official'] - time,
      'ahead': limit - run['official'],
    }
  top = most['ahead'] + 12
  bottom = min(least['ahead'], more['ahead'] if more else 0, 0) - 12
  down = lambda ahead: 100 * (top - ahead) / (top - bottom)
  whole = length + (more['meters'] if more else 0)
  for point in points:
    point.update(x=100 * point['km'] * 1000 / whole, y=down(point['ahead']))
  if more:
    more['y'] = down(more['ahead'])
  half = passed(run['laps'], length / 2)
  return {
    'run': run,
    'more': more,
    'length': length,
    'spare': limit - time,
    # How far behind the other one was at the end of it, in metres.
    'behind': length * (limit - time) / limit,
    'halves': (half, time - half),
    'points': points,
    # What the page plays: metres, seconds, seconds with the stops, and how low
    # the line is before the first lap and after each.
    'laps': [[lap[0], lap[1], lap[1]] for lap in run['laps']]
    + ([[more['meters'], more['seconds'], more['seconds']]] if more else []),
    'ys': [down(0)] + [point['y'] for point in points] + ([more['y']] if more else []),
    'zero': down(0),
    'most': most,
    'least': least,
    'map': stage_map(run),
  }


def longest(runs):
  """The longest run, half by half: when it passed each, how high the road was
  and what the light was like. None when Garmin gave no laps for it."""
  run = max(runs, key=lambda run: run['m'])
  if not run['laps']:
    return None
  ends = lap_ends(run['laps'])
  length, time, total = ends[-1][1:]
  # Whole seconds, so that the difference of two is what the page says.
  parts = lambda size: [
    round(passed(run['laps'], size * (n + 1)) - passed(run['laps'], size * n))
    for n in range(int(length // size))
  ]
  height, points = 0, [{'x': 0, 'height': 0}]
  for lap, meters, _, so_far in ends:
    height += lap[4] - lap[5]
    points.append(
      {'x': 100 * meters / length, 'height': height, 'lap': lap, 'km': meters / 1000, 'at': so_far}
    )
  low, high = min(p['height'] for p in points), max(p['height'] for p in points)
  for point in points:
    # The ground takes the lower half of the picture, the hills up to 4/5.
    point['y'] = 50 - 30 * (point['height'] - low) / ((high - low) or 1)
  picture = stage_map(run)
  picture['pieces'] = list(zip(picture['pieces'], [light(run, end[3]) for end in ends]))
  return {
    'run': run,
    'halves': [
      {'seconds': seconds, 'clock': clock(run, passed(run['laps'], HALF * n, stops=True))}
      for n, seconds in enumerate(parts(HALF), 1)
    ],
    'marathons': parts(MARATHON),
    'stops': total - time,
    'start': clock(run, 0),
    'finish': clock(run, total),
    'points': points,
    'laps': [lap[:3] for lap in run['laps']],
    'ys': [point['y'] for point in points],
    'sky': [(light(run, point.get('at', 0)), point['x']) for point in points[::2]],
    'map': picture,
  }


###############################################################################
# The film of the photos
###############################################################################
def clean_film(data):
  """The film of an uploaded file, as (film, pictures), or ValueError. A film is
  {frames, seconds, width, height, photos, stops}. Photos has when each was taken
  and its first frame, [[at, frame]]. Stops are the ones it stands still on,
  [{photo, frame, frames, name, medal}]: the photo's index, the name to show if
  Garmin's is a poor one, and which of the medals it is, if there is one. The
  pictures are JPEGs (PICTURES)."""
  try:
    film = {key: int(data[key]) for key in ('frames', 'width', 'height')}
    film['seconds'] = float(data['seconds'])
    film['photos'] = [
      [datetime.strptime(at, '%Y-%m-%d %H:%M').strftime('%Y-%m-%d %H:%M'), int(frame)]
      for at, frame in data['photos']
    ]
    film['stops'] = [
      {
        'photo': int(stop['photo']),
        'frame': int(stop['frame']),
        'frames': int(stop['frames']),
        'name': str(stop.get('name') or '')[:120],
        'medal': None if stop.get('medal') is None else int(stop['medal']),
      }
      for stop in data['stops']
    ]
    pictures = {name: base64.b64decode(data[name], validate=True) for name in PICTURES}
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a film') from error
  starts = [frame for _, frame in film['photos']]
  if (
    min(film['frames'], film['width'], film['height'], film['seconds']) <= 0
    or not math.isfinite(film['seconds'])
    or not starts
    or starts[0] != 0
    or starts != sorted(set(starts))
    or starts[-1] >= film['frames']
    or any(
      not 0 <= stop['photo'] < len(starts)
      or not 0 <= stop['frame'] < stop['frame'] + stop['frames'] <= film['frames']
      or (stop['medal'] or 0) < 0
      for stop in film['stops']
    )
    or any(not picture.startswith(b'\xff\xd8\xff') for picture in pictures.values())
  ):
    raise ValueError('Not a film')
  return film, pictures


def is_film(head):
  """Whether a file that starts like this is an mp4."""
  return head[4:8] == b'ftyp'


def run_of(at, runs):
  """The run that a photo is from, or None."""
  moment = datetime.fromisoformat(at)

  def away(run):
    start = datetime.fromisoformat(run['at'])
    return max(start - moment, moment - start - timedelta(seconds=run['s']), timedelta())

  nearest = min(runs, key=away, default=None)
  return nearest if nearest and away(nearest) <= NEARBY else None


def timelapse(film, runs):
  """What the page plays: every photo as [its first frame, its month, the
  kilometres so far], and the stops with their run and its place on the shelf.
  That has one stop for each run."""
  photos, so_far, index = [], 0, 0
  for at, frame in film['photos']:
    while index < len(runs) and runs[index]['at'] <= at:
      so_far += runs[index]['m'] / 1000
      index += 1
    photos.append([frame, at[:7], round(so_far)])
  stops, shelf = [], []
  for stop in film['stops']:
    run = run_of(film['photos'][stop['photo']][0], runs)
    if run:
      # Two photos with the same medal are one on the shelf.
      if not shelf or shelf[-1]['run'] is not run:
        shelf.append(dict(stop, run=run))
      stops.append(dict(stop, run=run, place=len(shelf) - 1))
  return {
    'photos': photos,
    'stops': stops,
    'shelf': shelf,
    'medals': 1 + max((stop['medal'] or 0 for stop in stops), default=0),
  }


###############################################################################
# Routes
###############################################################################
def decode(path):
  """[(lat, lon)] of an encoded polyline (Google's, five decimals)."""
  points, at, spot = [], 0, [0, 0]
  while at < len(path):
    for axis in (0, 1):
      value, shift = 0, 0
      while True:
        bits = ord(path[at]) - 63
        at += 1
        if not 0 <= bits < 64:
          raise ValueError('Not a route')
        value |= (bits & 31) << shift
        shift += 5
        if bits < 32:
          break
      spot[axis] += ~(value >> 1) if value & 1 else value >> 1
    points.append((spot[0] / 1e5, spot[1] / 1e5))
  return points


def encode(points):
  """The other way around."""
  letters, last = [], (0, 0)
  for lat, lon in points:
    spot = round(lat * 1e5), round(lon * 1e5)
    for now, before in zip(spot, last):
      value = (now - before) * 2 if now >= before else (before - now) * 2 - 1
      while value >= 32:
        letters.append(chr((value & 31) + 32 + 63))
        value >>= 5
      letters.append(chr(value + 63))
    last = spot
  return ''.join(letters)


def pieces(run):
  """Its route for a map, in as many lines as doors.py has left of it."""
  return [decode(piece) for piece in run['path'].split()]


def line(run):
  """The same in one line, for where a gap is too small to see."""
  return [point for piece in pieces(run) for point in piece]


def exact(run):
  """All of its route: only for counting, never for a map."""
  return decode(run.get('exact', run['path']))


def track(straight=84.4, radius=36.5, steps=50):
  """A lap of a running track from the finish line on, the way everybody runs it, as
  points next to the equator: there a degree is as long both ways."""
  turn = [math.pi * (step / steps - 0.5) for step in range(steps + 1)]
  half = [(radius * math.sin(at), straight / 2 + radius * math.cos(at)) for at in turn]
  half += [(radius, straight * (0.5 - step / steps)) for step in range(1, steps)]
  lap = half + [(-up, -across) for up, across in half] + half[:1]
  return [(up / 1e5, across / 1e5) for up, across in lap]


def route_of(run):
  """Where it went, for a drawing of it alone. One that doesn't say, on a treadmill or
  from a watch that isn't a Garmin (watches.py), gets a lap of a track."""
  route = line(run)
  return route if len(route) > 1 else track()


def frame(points, width=100, height=100, edge=6):
  """How a box of that size shows all those points, with north up: (spot, point), where
  spot turns (lat, lon) into (x, y) and point turns it back."""
  lats, lons = [lat for lat, _ in points], [lon for _, lon in points]
  north, west = max(lats), min(lons)
  squeeze = math.cos(math.radians(sum(lats) / len(lats)))
  wide, tall = (max(lons) - west) * squeeze, north - min(lats)
  scale = min((width - 2 * edge) / (wide or 1e-9), (height - 2 * edge) / (tall or 1e-9))
  left, top = (width - wide * scale) / 2, (height - tall * scale) / 2
  spot = lambda point: (
    left + (point[1] - west) * squeeze * scale,
    top + (north - point[0]) * scale,
  )
  point = lambda spot: (
    north - (spot[1] - top) / scale,
    west + (spot[0] - left) / squeeze / scale,
  )
  return spot, point


def drawing(routes, width=100, height=100, edge=6):
  """The routes, lists of points, as one SVG path each, in a box of that size,
  all at the same scale and with north up."""
  routes = [route for route in routes if len(route) > 1]
  if not routes:
    return []
  spot, _ = frame([point for route in routes for point in route], width, height, edge)
  return ['M' + ' '.join('%.1f,%.1f' % spot(point) for point in route) for route in routes]


def thin(route, most):
  """The same route with no more than about so many points."""
  return route[:: len(route) // most + 1] + route[-1:]


def wall(runs):
  """Every marathon and longer, the latest first, with its route, how long the
  marathon in it took and its place among them, for the race of them all."""
  found = []
  for run in runs:
    if run['m'] < MARATHON:
      continue
    # Round and round by a door it would be a tangle in one line.
    laps = pieces(run)
    routes = drawing([thin(one, 200) for one in (laps if len(laps) > 3 else [route_of(run)])])
    found.append({'run': run, 'marathon': marathon_time(run), 'route': ' '.join(routes)})
  for place, row in enumerate(sorted(found, key=lambda row: row['marathon']), 1):
    row['place'] = place
  return found[::-1]


def neighbours(routes):
  """The routes that start near each other, the most there are: a place may be
  a whole municipality, and two ends of it in one small map are two dots. Each is
  the pieces() of a run."""
  near = lambda one: [
    other for other in routes if all(abs(a - b) < HOOD for a, b in zip(one[0][0], other[0][0]))
  ]
  return max((near(route) for route in routes), key=len, default=[])


def places(runs):
  """Where the runs were, the most visited first: [{name, runs, km, routes}]."""
  found = {}
  for run in runs:
    if run['place']:
      found.setdefault(run['place'], []).append(run)
  rows = []
  for name, ran in found.items():
    # The latest are enough: the usual place has hundreds, and the big map.
    most = 40 if len(ran) > 5 else 150
    routes = [[thin(piece, most) for piece in pieces(run)] for run in ran[-30:] if run['path']]
    near = [piece for route in neighbours(routes) for piece in route]
    rows.append(
      {
        'name': name,
        'runs': len(ran),
        'km': sum(run['m'] for run in ran) / 1000,
        'routes': drawing(near or [track()]),  # as in route_of()
      }
    )
  return sorted(rows, key=lambda row: (-row['runs'], row['name']))


def map_box(runs):
  """What the big map shows (south, west, north, east): where most of the
  running near the usual start is. None if no run has a route."""
  routes = [line(run) for run in runs]
  starts = [route[0] for route in routes if route]
  if not starts:
    return None
  middle = lambda values: sorted(values)[len(values) // 2]
  lat, lon = middle([lat for lat, _ in starts]), middle([lon for _, lon in starts])
  near = [
    point
    for route in routes
    for point in route[::4]
    if abs(point[0] - lat) < NEAR and abs(point[1] - lon) < NEAR
  ]
  # The few that went far away would leave the rest a dot.
  out = int(len(near) * EDGE)
  ends = lambda values: (sorted(values)[out], sorted(values)[-1 - out])
  south, north = ends([lat for lat, _ in near])
  west, east = ends([lon for _, lon in near])
  return [south, west, north, east]


def counted(runs, known=()):
  """How many metres each run adds to the kilometres of the big map. One that lost something
  to doors.py adds what there is to see of it, and all of those a little more, so that every
  year is as long as it was. known: the ids of the few that the page tells everything about,
  with their real metres."""
  years, counts = {}, {}
  for run in runs:
    if run.get('seen') and run['id'] not in known:
      years.setdefault(run['at'][:4], []).append(run)
  for some in years.values():
    more = sum(run['m'] for run in some) / sum(run['seen'] for run in some)
    counts.update({run['id']: round(run['seen'] * more) for run in some})
  return [counts.get(run['id'], run['m']) for run in runs]


def replay(runs):
  """What the big map plays, for site/my-runs.ts: its box and every run in
  order. Only the ones that it says something about have a name and a time."""
  fastest = under_three(runs)
  special = {max(runs, key=lambda run: run['m'])['id'], fastest and fastest['run']['id']}
  known = special | {run['id'] for run in runs if marathons(run['m'])}
  return {
    'box': map_box(runs),
    'runs': [
      {
        'day': run['at'][:10],
        'km': meters / 1000,
        'seconds': run['s'] if run['id'] in known else 0,
        'halves': halves(run['m']),
        'marathons': marathons(run['m']),
        'ultra': run['m'] >= ULTRA,
        'special': run['id'] in special,
        'name': run['name'] if run['id'] in known else '',
        'path': run['path'],
      }
      for run, meters in zip(runs, counted(runs, known))
    ],
  }
