"""Trails: whoever goes up a mountain, running or on foot. It has its own club, with the
hikes in it (Lipis, 2026-12-30).

Its records come from the same watches as those of Marathon and Cycling (garmin_club.py,
watches.py), but no watch keeps a list of these: Garmin has no record for a hike, or for the
highest point of anything. So they are worked out here from the outings themselves, and only
the best of each is kept.

An outing is what the watch calls a trail run or a hike. Many a watch has no word for one of
them, and then it is saved as any other run or walk, so what goes up a mountain counts too:
is_steep(). It is

    {at, sport, m, s, up, top, race}

at is when, on the clocks of the place, sport one of the two, m the metres, s the seconds,
up the metres of climb and top how high the highest point of it is. It has no name: what
people call an outing is the name of the mountain they live under.

skyline() draws the picture on top of the page: everybody is a mountain, as high as they have
been, and the next one to climb is behind them.
"""

from datetime import date
import re

import garmin_club
from garmin_club import CLIMB
from garmin_club import DISTANCE
import i18n

TRAILS = 'trails'

RUN, HIKE = 'run', 'hike'
SPORTS = {RUN: 'Trail', HIKE: 'Πεζοπορία'}

# By club, as in garmin_club.py: (key, Greek name, kind, which of the two sports or None for
# both, what of an outing is the most).
RECORDS = {
  TRAILS: [
    ('climb', 'Τα πιο πολλά υψομετρικά', CLIMB, None, 'up'),
    ('top', 'Το πιο ψηλό σημείο', CLIMB, None, 'top'),
    ('run', 'Το πιο μεγάλο trail', DISTANCE, RUN, 'm'),
    ('hike', 'Η πιο μεγάλη πεζοπορία', DISTANCE, HIKE, 'm'),
  ],
}
TOTAL = 'total'

# What Garmin calls them. The rest of what is done on foot counts when it is steep.
GARMIN_TYPES = {'trail_running': RUN, 'hiking': HIKE, 'mountaineering': HIKE}
GARMIN_STEEP = {
  'running': RUN,
  'ultra_run': RUN,
  'obstacle_run': RUN,
  'walking': HIKE,
  'casual_walking': HIKE,
  'speed_walking': HIKE,
  'rucking': HIKE,
}

# A mountain, whatever the watch says: metres of climb, in all and for every kilometre. A
# road that goes up so much is a street with stairs (static/src/script/watch/track.ts).
STEEP, STEEP_KM = 150, 30
# And it takes its time: a metre up is as hard as ten on the flat, and nobody does each
# kilometre of that in fewer seconds than these. Then it was the watch that went up, by
# itself: it goes by the pressure of the air, and that changes with the weather.
UP = 10
QUICK = {RUN: 250, HIKE: 300}

# More than this and it is a lift, a bus or a satellite that lost them.
HIGHEST = 8849  # metres: there is nothing over it
FASTEST_UP = 2500  # metres of climb in an hour
FASTEST = 25000  # metres in an hour


###############################################################################
# From the outings to the records
###############################################################################
def is_steep(sport, metres, seconds, climb):
  """Whether a run or a walk was up a mountain, though the watch doesn't say so."""
  return (
    climb >= STEEP
    and climb * 1000 >= STEEP_KM * metres
    and seconds * 1000 >= QUICK[sport] * (metres + UP * climb)
  )


def is_real(outing):
  hours = outing['s'] / 3600
  return bool(
    outing['m'] > 0
    and hours > 0
    and outing['m'] <= FASTEST * hours
    and outing['up'] <= FASTEST_UP * hours
    and outing['top'] <= HIGHEST
  )


def best_of(outings):
  """The records of one person, by key, and with them the climb of all their outings and how
  many those are. The first of two equal ones, as nobody broke it since."""
  kept = sorted(filter(is_real, outings), key=lambda outing: outing['at'])
  found = {}
  for key, _, _, sport, what in RECORDS[TRAILS]:
    some = [one for one in kept if one[what] > 0 and sport in (None, one['sport'])]
    if some:
      best = max(some, key=lambda one: one[what])
      found[key] = {
        'value': best[what],
        'date': best['at'][:10],
        'sport': best['sport'],
        'distance': best['m'],
        'duration': best['s'],
        'climb': best['up'],
        'race': bool(best.get('race')),
      }
  climb = sum(one['up'] for one in kept)
  if climb > 0:
    found[TOTAL] = {'value': climb, 'outings': len(kept)}
  return found


def of_file(log):
  """The records in the file of an Apple Watch or of Strava (watches.clean()). What was on a
  treadmill or typed in by hand is none."""
  runs = [
    row | {'sport': RUN}
    for row in log['runs']
    if row.get('trail') or is_steep(RUN, row['m'], row['s'], row['up'])
  ]
  hikes = [row | {'sport': HIKE} for row in log['hikes']]
  return best_of({'top': 0} | row for row in runs + hikes if not row.get('off'))


def of_garmin(activities):
  """The records in the activities of somebody on Garmin: only what everybody can see
  there."""
  return best_of(filter(None, map(garmin_outing, activities or [])))


def garmin_outing(activity):
  """One of Garmin's activities as an outing, or None when it isn't one for us."""

  def number(key):
    return max(0, round(float(activity.get(key) or 0)))

  def word(key):
    return (activity.get(key) or {}).get('typeKey') or ''

  at = re.match(r'\d{4}-\d\d-\d\d.\d\d:\d\d', activity.get('startTimeLocal') or '')
  if word('privacy') != 'public' or not at:
    return None
  metres, seconds, climb = map(number, ('distance', 'duration', 'elevationGain'))
  kind = word('activityType')
  sport = GARMIN_TYPES.get(kind)
  if not sport and kind in GARMIN_STEEP:
    if is_steep(GARMIN_STEEP[kind], metres, seconds, climb):
      sport = GARMIN_STEEP[kind]
  return sport and {
    'at': at[0].replace('T', ' '),
    'sport': sport,
    'm': metres,
    's': seconds,
    'up': climb,
    'top': number('maxElevation'),
    'race': word('eventType') == 'race',
  }


def snapshot(raw):
  """The trails part of garmin/records.json (bin/garmin_snapshot.py). raw is {garmin id:
  [activities]}. Whoever has nothing for everybody to see is there with nothing."""
  return {key.lower(): of_garmin(activities) for key, activities in sorted((raw or {}).items())}


###############################################################################
# The rankings. From here on it has what garmin_club.py has, and they are asked for in the
# same way (control/watch.py): members are [(whose, member)], data what comes with them.
###############################################################################
def people(data=None):
  return (garmin_club.load() if data is None else data).get('trails') or {}


def records_of(whose, data=None):
  """What everybody may see of somebody, by the keys of RECORDS and TOTAL. {} for nothing."""
  return people(data).get((whose or '').lower()) or {}


def format_value(value, kind=CLIMB):
  """In the numbers of the language, unlike the other two clubs: next to a height of 2.140
  metres, 14.2 km would be fourteen thousand of them."""
  return i18n.format_number(value) if kind == CLIMB else i18n.format_number(value / 1000, 2)


def stats(key, record):
  """What else that outing was: [(icon, text)]."""
  metres, seconds, climb = record['distance'], record['duration'], record['climb']
  sport = ('tree', i18n.gettext(SPORTS[record['sport']]))
  far = ('signpost-2', '%s km' % i18n.format_number(metres / 1000, 1))
  up = ('graph-up-arrow', '+%s m' % format_value(climb))
  long = ('stopwatch', garmin_club.format_time(seconds))
  steep = ('triangle', '%d m/km' % round(climb * 1000 / metres))
  pace = ('stopwatch', garmin_club.format_pace(seconds * 1000 / metres))
  return {
    'climb': [sport, far, long, steep],
    'top': [sport, up, far, long],
    'run': [up, pace],
    'hike': [up, long],
  }[key]


def rankings(club, members, data=None):
  """One ranking for each record. Ties go to whoever was there first."""
  boards = []
  for key, name, kind, _, _ in RECORDS[club]:
    rows = []
    for whose, member in members:
      record = records_of(whose, data).get(key)
      if record:
        rows.append(
          {
            'member': member,
            'value': record['value'],
            'shown': format_value(record['value'], kind),
            'unit': garmin_club.UNITS[kind],
            'date': garmin_club.parse_date(record['date']),
            'race': record['race'],
            'stats': stats(key, record),
          }
        )
    rows.sort(key=lambda row: (-row['value'], row['date'] or date.max))
    boards.append({'key': key, 'name': name, 'kind': kind, 'rows': rows})
  return boards


def total_board(members, data=None):
  """The members by all the climbing we can see, with how many times up Everest that is."""
  rows = []
  for whose, member in members:
    total = records_of(whose, data).get(TOTAL)
    if total:
      rows.append(
        {
          'member': member,
          'value': total['value'],
          'shown': format_value(total['value']),
          'unit': 'm',
          'everest': i18n.format_number(total['value'] / HIGHEST, 1),
        }
      )
  rows.sort(key=lambda row: -row['value'])
  return {
    'key': TOTAL,
    'name': 'Υψομετρικά συνολικά',
    'note': 'Από όσες εξόδους βλέπουμε',
    'kind': garmin_club.TOTAL,
    'rows': rows,
  }


def hidden(club, members, data=None):
  """Whoever was asked for and has nothing of this club to show."""
  keys = {key for key, _, _, _, _ in RECORDS[club]}
  return [
    member
    for whose, member in members
    if whose.lower() in people(data) and not keys & set(records_of(whose, data))
  ]


def pending(members, data=None):
  """Whose Garmin nobody has asked yet about its mountains."""
  return [member for whose, member in members if whose.lower() not in people(data)]


def missing(garmin_id, data=None):
  """What keeps this member's Garmin off the page, for the notice that only they see: 'pull'
  (nobody has asked yet), 'outings' (none of them is for everybody to see) or ''."""
  if not garmin_id:
    return ''
  if garmin_id.lower() not in people(data):
    return 'pull'
  return '' if records_of(garmin_id, data) else 'outings'


###############################################################################
# The picture on top of the page
###############################################################################
# What to measure ourselves with: (metres, Greek name). The club starts under Olympus.
PEAKS = [
  (1201, 'Χορτιάτης'),
  (2033, 'Άθως'),
  (2918, 'Όλυμπος'),
  (4807, 'Mont Blanc'),
  (5895, 'Κιλιμάντζαρο'),
  (8849, 'Όρος Έβερεστ'),
]
START = 2918
NEAR = 25  # metres that a watch is wrong by, so with these missing they were up there
MOST = 12  # mountains with a face on them: more don't fit on a phone
SNOW = 2000  # metres: from here up there is some left in May
SKY = 1.08  # how much higher than the next one the picture goes
TONES = 6  # from the one at the back to the one in front

SIZE = 1000  # the picture is so many units wide and as many high, and stretches
# How far down the slope each corner of it is, how far out, and out of line.
SLOPE = ((0.12, 0.07), (0.2, 0.15), (0.38, 0.29), (0.6, 0.53), (0.8, 0.76), (1, 1))
CROOKED = (0.02, -0.035, 0.03, -0.02, 0.04, -0.03, 0.015)
CAP = 2  # corners of the slope that are under the snow
WIDEST = 520  # from the middle to the foot, so that one on its own is still a mountain


def goal_of(highest):
  """The next one to climb: (metres, name), or None from the top of the world."""
  return next((peak for peak in PEAKS if peak[0] >= START and highest < peak[0] - NEAR), None)


def skyline(rows):
  """rows of the ranking for the highest point as mountains: {goal, marks, peaks}, with
  every place in it in hundredths of the picture. The highest one stands in the middle, at
  the back. While nobody has been up, it is the mountains themselves that wait for us."""
  rows = rows[:MOST]
  highest = rows[0]['value'] if rows else 0
  goal = goal_of(highest)
  top = max(highest, goal[0] if goal else 0) * SKY
  marks = [
    {
      'name': name,
      'value': metres,
      'shown': format_value(metres),
      'y': 100 * metres / top,
      'goal': (metres, name) == goal,
    }
    for metres, name in reversed(PEAKS)
    if metres <= top
  ]
  peaks = rows or marks
  return {
    'goal': goal and {'name': goal[1], 'left': goal[0] - highest},
    'marks': marks if rows else [],
    'peaks': [
      row
      | {'x': 100 * (place_of(i, len(peaks)) + 0.5) / len(peaks), 'y': 100 * row['value'] / top}
      | drawn(i, len(peaks), row['value'], top)
      for i, row in enumerate(peaks)
    ],
  }


def place_of(i, many):
  """Where the i-th highest stands: the first in the middle, the next ones on its right and
  on its left in turns."""
  middle = (many - 1) // 2
  return middle + (i + 1) // 2 * (1 if i % 2 else -1)


def drawn(i, many, metres, top):
  """The i-th highest mountain: its outline, the side in the shade and its snow, as paths."""
  middle = SIZE * (place_of(i, many) + 0.5) / many
  high = SIZE * metres / top
  wide = max(min(SIZE / many * 1.1, WIDEST), high * 0.55)

  def corner(side, n):
    down, out = SLOPE[n]
    bend = CROOKED[(i * 3 + n * 2 + (side > 0)) % len(CROOKED)] if out < 1 else 0
    return middle + side * wide * (out + bend), SIZE - high * (1 - down)

  def path(points):
    return 'M%sz' % 'L'.join('%d %d' % point for point in points)

  peak = middle, SIZE - high
  left, right = [[corner(side, n) for n in range(len(SLOPE))] for side in (-1, 1)]
  # The ridge comes down the front of it, not quite straight.
  ridge = [
    (middle + wide * out, SIZE - high * (1 - down))
    for down, out in ((1, 0.06), (0.6, 0.12), (0.34, -0.02), (0.14, 0.02))
  ]
  hem = [
    (middle + wide * out, SIZE - high * (1 - down))
    for down, out in ((0.27, 0.07), (0.17, 0.01), (0.29, -0.07))
  ]
  return {
    'path': path([*reversed(left), peak, *right]),
    'shade': path([peak, *right, *ridge]),
    'snow': path([*reversed(left[:CAP]), peak, *right[:CAP], *hem]) if metres >= SNOW else '',
    'tone': round(i * (TONES - 1) / max(many - 1, 1)),
  }
