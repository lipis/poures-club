"""The flow, /clubs/flow/: what everybody with a watch has done in the last twelve months, as one
river that everybody is a stream of. Marathon, Cycling and Trails all lead to it.

"It's just a flow of people that what's happening in the last 12 months. We don't care about the
past. We don't care about the future. What's the status?" (Lipis, 2026-12-31)

- It is always the last twelve months, up to the day that Garmin told us last. No calendar
  year, no goal, and nothing to compare with.
- One number for all the sports, as nobody can add a run to a ride: the hours on the move.
- No ranking, "because everybody are a winner anyway". How much somebody does still shows: the
  wider the stream, the more hours, and in words it is about so many. Never the number itself. They
  flow next to each other in another order every day, so nobody is the first one.
- The kilometres are only for all of us together: how far around the world we got (trip()).

A month is {'2026-05': [seconds, metres]} of all their sports. Whose come from Garmin have the
last thirteen of them, as their own profile shows them to everybody, and they never go through
the repository (control/garmin_pull.py). Whoever brings a file has them in there: of_log(). It
has no other sports than runs, rides and hikes.

No App Engine in here; tests in tests/flow_test.py.
"""

import bisect
import calendar
import collections
from datetime import date
from datetime import timedelta
import itertools
import math
import random
import re

MONTHS = 12
HOUR = 3600
DAY = 24

# A month has no more seconds than these, and nobody goes further in one: whatever says so is
# a watch that was forgotten in a car.
MOST_SECONDS = 31 * 24 * HOUR
MOST_METRES = 10_000_000
_month_re = re.compile(r'^\d{4}-(0[1-9]|1[0-2])$')


###############################################################################
# The months of somebody
###############################################################################
def clean(file):
  """What a pull from Garmin brings (bin/garmin_pages.js): {until, people: {garmin id: months}},
  where whoever keeps them for themselves has none. ValueError for anything else."""
  try:
    until = date.fromisoformat(file['until']).isoformat()
    people = {
      str(garmin_id).lower(): {
        month: pair_of(*pair) for month, pair in sorted(months.items()) if _month_re.match(month)
      }
      for garmin_id, months in sorted(file['people'].items())
    }
  except (ArithmeticError, AttributeError, LookupError, TypeError) as error:
    raise ValueError('Not what Garmin says') from error
  return {'until': until, 'people': people}


def pair_of(seconds, metres):
  return [min(max(0, round(seconds)), MOST_SECONDS), min(max(0, round(metres)), MOST_METRES)]


def of_log(log):
  """The months in the file of an Apple Watch or of Strava (watches.clean()), with what counts
  for no record too: a treadmill is as hard."""
  months = {}
  for rows in log.values():
    for row in rows:
      pair = months.setdefault(row['at'][:7], [0, 0])
      pair[0] += row['s']
      pair[1] += row['m']
  return months


def key_of(day, back=0):
  """'2026-05' for a day of May, or for one that many months before."""
  year, month = divmod(day.year * 12 + day.month - 1 - back, 12)
  return '%d-%02d' % (year, month + 1)


def lately(months, now, until=None):
  """The twelve months that end on that day, the oldest first: [(seconds, metres)]. On the 10th
  they go from the 10th to the 10th, with as much of each month in the calendar as is in them.
  None for those after `until`, the last day that we know of: that isn't the same as nothing."""
  gone = now.day / calendar.monthrange(now.year, now.month)[1]
  known = key_of(until or now)
  found = []
  for back in range(MONTHS, 0, -1):
    old, new = key_of(now, back), key_of(now, back - 1)
    if new > known:
      found.append(None)
      continue
    # Of this one there is only what has gone by already.
    share = 1 if back == 1 else gone
    pairs = months.get(old, (0, 0)), months.get(new, (0, 0))
    found.append(tuple(a * (1 - gone) + b * share for a, b in zip(*pairs, strict=True)))
  return found


def spans(now):
  """[(first day, last day)] of each of those twelve, for whoever wants to know."""
  gone = now.day / calendar.monthrange(now.year, now.month)[1]
  ends = []
  for back in range(MONTHS, -1, -1):
    year, month = map(int, key_of(now, back).split('-'))
    ends.append(date(year, month, max(1, round(gone * calendar.monthrange(year, month)[1]))))
  return [(start + timedelta(days=1), end) for start, end in zip(ends, ends[1:], strict=False)]


def about(number, digits=None):
  """16.234 is about 16.000, 2.345 about 2.000 and 547 about 500: one digit, and two after a 1,
  because from 1 to 2 is a long way."""
  whole = str(int(number))
  digits = digits or (2 if whole[0] == '1' else 1)
  return int(round(number, min(digits - len(whole), 0))) if number >= 1 else 0


###############################################################################
# Everybody together
###############################################################################
# lately: as above. until: the last day that we know of, when it isn't the one of the others.
Person = collections.namedtuple('Person', 'member lately until')


def seconds_of(person):
  return sum(pair[0] for pair in person.lately if pair)


def metres_of(person):
  return sum(pair[1] for pair in person.lately if pair)


def shuffled(people, key, today):
  """In another order every day, the same one for everybody who looks."""
  people = sorted(people, key=key)
  random.Random('flow %s' % today.isoformat()).shuffle(people)
  return people


def together(people):
  """What all of us did, never who did how much of it."""
  seconds, metres = sum(map(seconds_of, people)), sum(map(metres_of, people))
  by_month = [sum(one.lately[n][0] for one in people if one.lately[n]) for n in range(MONTHS)]
  hours = about(seconds / HOUR, 2)
  return {
    'hours': hours,
    'days': round(hours / DAY),  # as whoever does the sum with what they read
    'km': about(metres / 1000, 2),
    'metres': metres,
    # Whoever did something in the last of them.
    'moving': sum(bool(one.lately[-1] and one.lately[-1][0]) for one in people),
    'most': by_month.index(max(by_month)) if seconds else None,
  }


###############################################################################
# The river. It is drawn from the left to the right, and on a phone from the top to the
# bottom (flow.css turns it), so there are no x and y here: a place is so far along, from a year
# ago to now, and so far across.
###############################################################################
SIZE = 1000  # units along and across, and then it stretches to the window
NOW = 860  # where today is: from there on every stream goes to whoever it belongs to
WIDEST = 900  # across, where it is at its widest
ALONE, EACH = 260, 130  # how wide one of us makes it, and everybody more
THREAD = 14  # of a stream that rests: it goes on under the ground
GENTLE = 0.6  # 30 times the hours are 8 times the width, or nobody would see the smallest ones
MOUTH = 0.55  # of the room that each has at the end
MOUTH_MOST = 90
BENDS = 1.35  # it isn't straight: how many bends there are in it
SWAY = 0.72  # and how much of the room on its two sides they take
TONES = 6  # of water. Two streams of the same one are never next to each other
TREES = 11  # on each side, if there is room
SHADE, TRUNK = 46, 32  # half of what each takes, across and along, where that is most
BANK = 10  # and between it and the water


def steepness(along, across):
  """How steep a line through these is at each of them, so that it never goes further than they do
  on the way (Fritsch and Carlson). Then two banks never cross."""
  steps = [
    (b - a) / (end - start)
    for start, end, a, b in zip(along, along[1:], across, across[1:], strict=False)
  ]
  turns = [2 * a * b / (a + b) if a * b > 0 else 0 for a, b in zip(steps, steps[1:], strict=False)]
  return [steps[0], *turns, steps[-1]]


class Bank:
  """One side of a stream: where it is at each place along, and how steep."""

  def __init__(self, along, across, steep=None):
    self.along, self.across = along, across
    self.steep = steep or steepness(along, across)

  def __add__(self, other):
    return Bank(
      self.along,
      [a + b for a, b in zip(self.across, other.across, strict=True)],
      [a + b for a, b in zip(self.steep, other.steep, strict=True)],
    )

  def half(self):
    return Bank(self.along, [a / 2 for a in self.across], [a / 2 for a in self.steep])

  def then(self, along, across):
    """With one more place at the end, where it runs level."""
    return Bank([*self.along, along], [*self.across, across], [*self.steep, 0])

  def curve(self, back=False):
    """The Bézier curves of it, without the first point."""
    places = [*zip(self.along, self.across, self.steep, strict=True)]
    if back:
      places.reverse()
    text = ''
    for (t0, s0, m0), (t1, s1, m1) in itertools.pairwise(places):
      third = (t1 - t0) / 3
      spots = t0 + third, s0 + m0 * third, t1 - third, s1 - m1 * third, t1, s1
      text += 'C%d %d %d %d %d %d' % spots
    return text

  def at(self, t):
    """Where it is there: the same curve."""
    n = min(bisect.bisect_right(self.along, t), len(self.along) - 1) - 1
    long = self.along[n + 1] - self.along[n]
    u = (t - self.along[n]) / long
    (s0, s1), (m0, m1) = self.across[n : n + 2], self.steep[n : n + 2]
    return (
      s0 * (1 + 2 * u) * (1 - u) ** 2
      + s1 * u * u * (3 - 2 * u)
      + long * u * (1 - u) * (m0 * (1 - u) - m1 * u)
    )


def widths(people, along):
  """How wide each of the streams is at every place along."""
  hours = [[(pair[0] / HOUR if pair else 0) ** GENTLE for pair in one.lately] for one in people]
  most = max(map(sum, zip(*hours, strict=True)))
  room = min(WIDEST, ALONE + EACH * (len(people) - 1)) - THREAD * len(people)
  found = []
  for row in hours:
    row = [THREAD + (room * value / most if most else 0) for value in row]
    found.append(Bank(along, [row[0], *row, row[-1]]))
  return found


def beds(people):
  """[(its near bank, its far bank)] of a stream for each of them, in this order."""
  if not people:
    return []
  along = [0, *(NOW * (n + 0.5) / MONTHS for n in range(MONTHS)), NOW]
  wide = widths(people, along)
  whole = [sum(row) for row in zip(*(one.across for one in wide), strict=True)]
  bank = Bank(
    along,
    [
      (SIZE - all_of_it) / 2 * (1 + SWAY * math.sin((BENDS * t / NOW + 0.12) * 2 * math.pi))
      for t, all_of_it in zip(along, whole, strict=True)
    ],
  )
  slot = SIZE / len(people)
  mouths = min(1, min(MOUTH * slot, MOUTH_MOST) / max(one.across[-1] for one in wide))
  found = []
  for n, one in enumerate(wide):
    other, end = bank + one, slot * (n + 0.5)
    mouth = max(THREAD, one.across[-1] * mouths)
    found.append((bank.then(SIZE, end - mouth / 2), other.then(SIZE, end + mouth / 2)))
    bank = other
  return found


def river(people):
  """The streams for a page: [{path, middle, at, tone}]. path is the water, middle the line down
  the middle of it, and at where it ends, in hundredths across."""
  streams = []
  for n, (near, far) in enumerate(beds(people)):
    middle = (near + far).half()
    streams.append(
      {
        'path': 'M0 %d%sL%d %d%sz'
        % (near.across[0], near.curve(), SIZE, far.across[-1], far.curve(back=True)),
        'middle': 'M0 %d%s' % (middle.across[0], middle.curve()),
        'at': 100 * middle.across[-1] / SIZE,
        'tone': n % TONES,
      }
    )
  return streams


def outlines(people, parts=150):
  """The same streams for a picture: [(tone, [(along, across)] all around it)]."""
  along = [SIZE * n / parts for n in range(parts + 1)]
  return [
    (n % TONES, [*((t, near.at(t)) for t in along), *((t, far.at(t)) for t in reversed(along))])
    for n, (near, far) in enumerate(beds(people))
  ]


def trees(people):
  """What grows where there is room for it on the two sides: [(which of the two kinds, how big, how
  far along, how far across)], the last two in hundredths. The same ones every day."""
  found, river_beds, dice = [], beds(people), random.Random('trees')
  if not river_beds:
    return found
  first, last = river_beds[0][0], river_beds[-1][1]
  for n in range(TREES):
    t = TRUNK + (n + dice.uniform(0.15, 0.85)) * (NOW - 2 * TRUNK) / TREES
    for near in (True, False):
      kind, size, where = dice.randrange(2), dice.uniform(0.8, 1.2), dice.random()
      # The water doesn't touch it from one end of it to the other.
      about_it = [t + step * TRUNK * size for step in (-1, -0.5, 0, 0.5, 1)]
      start = 0 if near else max(map(last.at, about_it)) + BANK
      end = min(map(first.at, about_it)) - BANK if near else SIZE
      room = end - start - 2 * SHADE * size
      if room > 0:
        across = start + SHADE * size + where * room
        found.append((kind, size, 100 * t / SIZE, 100 * across / SIZE))
  # Whatever is further down stands in front.
  return sorted(found, key=lambda tree: tree[3])


def month_marks(now):
  """[(which month, how far along the middle of it is, in hundredths)] of the ones that the
  river goes through. The first and the last of them are the same one, a year apart: whichever has
  hardly any days in it has no room for its name."""
  start = date(now.year - 1, now.month, min(now.day, 28))
  days = (now - start).days
  found = []
  for back in range(MONTHS, -1, -1):
    year, month = map(int, key_of(now, back).split('-'))
    first = date(year, month, 1)
    last = date(year, month, calendar.monthrange(year, month)[1])
    begins, ends = max(first, start), min(last, now)
    if (ends - begins).days >= 12:
      middle = ((begins - start).days + (ends - start).days) / 2
      found.append((month, NOW / SIZE * 100 * middle / days))
  return found


###############################################################################
# The way around the world, for the kilometres of all of us
###############################################################################
# The edges of static/img/flow/world.svg, in degrees, and how much further apart they are to the
# north than to the east. It is the world unrolled from our home to the east and back home, so the
# way goes from the left to the right like the river (bin/world_map.mjs).
WEST, EAST, NORTH, SOUTH, STRETCH = 14, 392, 74, -50, 1.2
WIDE, HIGH = 1512, 595  # its size, which has to be the one that the script says

# (Greek name, degrees north, degrees east, on which side of it its name goes: flow.css). The way
# goes through the four cities of the Grand Slams.
Stop = collections.namedtuple('Stop', 'name lat lon side')
STOPS = [
  Stop('Θεσσαλονίκη', 40.64, 22.94, 'start'),
  Stop('Σαμαρκάνδη', 39.65, 66.96, 'top'),
  Stop('Κατμαντού', 27.71, 85.32, 'right'),
  Stop('Μπανγκόκ', 13.75, 100.5, 'right'),
  Stop('Σιγκαπούρη', 1.35, 103.82, 'right'),
  Stop('Μελβούρνη', -37.81, 144.96, 'bottom'),
  Stop('Ώκλαντ', -36.85, 174.76, 'right'),
  Stop('Χονολουλού', 21.31, 202.14, 'right'),
  Stop('Σαν Φρανσίσκο', 37.77, 237.58, 'left'),
  Stop('Νέα Υόρκη', 40.71, 285.99, 'right'),
  Stop('Ρέικιαβικ', 64.15, 338.06, 'left'),
  Stop('Λονδίνο', 51.51, 359.87, 'over'),
  Stop('Παρίσι', 48.86, 362.35, 'left'),
  Stop('Ρώμη', 41.9, 372.5, 'bottom'),
  Stop('Θεσσαλονίκη', 40.64, 382.94, 'end'),
]
SLAMS = {'Μελβούρνη', 'Παρίσι', 'Λονδίνο', 'Νέα Υόρκη'}
RADIUS = 6371  # of the Earth, in kilometres
STEP = 250  # kilometres between two points of the line


def globe(lat, lon):
  lat, lon = math.radians(lat), math.radians(lon)
  return math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)


def leg(start, end):
  """The shortest way from one stop to the next, over the globe: (its length, [(lat, lon)] with
  both of them)."""
  a, b = globe(start.lat, start.lon), globe(end.lat, end.lon)
  angle = math.acos(sum(p * q for p, q in zip(a, b, strict=True)))
  pieces = max(1, round(angle * RADIUS / STEP))
  spots = []
  for n in range(pieces + 1):
    near, far = (math.sin(angle * part) for part in (1 - n / pieces, n / pieces))
    x, y, z = ((near * p + far * q) / math.sin(angle) for p, q in zip(a, b, strict=True))
    lon = math.degrees(math.atan2(y, x)) % 360
    # We only ever go to the east.
    spots.append((math.degrees(math.asin(z)), lon + (360 if lon < start.lon - 1 else 0)))
  return angle * RADIUS, spots


def on_map(lat, lon):
  return (lon - WEST) / (EAST - WEST) * WIDE, (NORTH - lat) / (NORTH - SOUTH) * HIGH


def the_way():
  """([(kilometres from home, x, y)] all along it, how far from home each stop is)."""
  line, stops, gone = [], [0], 0
  for start, end in zip(STOPS, STOPS[1:], strict=False):
    length, spots = leg(start, end)
    for n, spot in enumerate(spots[bool(line) :], bool(line)):
      line.append((gone + length * n / (len(spots) - 1), *on_map(*spot)))
    gone += length
    stops.append(gone)
  return line, stops


LINE, AT = the_way()
AROUND = AT[-1]  # kilometres


def path_of(spots):
  return 'M%s' % 'L'.join('%.1f %.1f' % spot for spot in spots)


def trip(metres):
  """How far around the world all of us got together, with every place on the map in hundredths
  of it: {laps, done, ahead, x, y, last, next, left, stops}. Once around, it starts again. done and
  ahead are the lines, and left the kilometres to the next stop."""
  laps, km = divmod(metres / 1000, AROUND)
  after = next(n for n, (gone, _x, _y) in enumerate(LINE) if gone > km)
  (from_km, x0, y0), (to_km, x1, y1) = LINE[after - 1], LINE[after]
  share = (km - from_km) / (to_km - from_km)
  here = x0 + (x1 - x0) * share, y0 + (y1 - y0) * share
  passed = max(n for n, gone in enumerate(AT) if gone <= km)
  return {
    'laps': int(laps),
    'done': path_of([*((x, y) for _km, x, y in LINE[:after]), here]),
    'ahead': path_of([here, *((x, y) for _km, x, y in LINE[after:])]),
    'x': 100 * here[0] / WIDE,
    'y': 100 * here[1] / HIGH,
    'last': STOPS[passed].name,
    'next': STOPS[passed + 1].name,
    'left': about(AT[passed + 1] - km),
    'stops': [
      {
        'name': stop.name,
        'side': stop.side,
        'x': 100 * x / WIDE,
        'y': 100 * y / HIGH,
        'done': bool(laps) or n <= passed,
        'slam': stop.name in SLAMS,
        'home': stop.name == STOPS[0].name,
      }
      for n, (stop, (x, y)) in enumerate((stop, on_map(stop.lat, stop.lon)) for stop in STOPS)
    ],
  }
