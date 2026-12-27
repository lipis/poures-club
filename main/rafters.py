"""The marathons of one member, on the hidden page /3/, and everything they ran
before and after. The page hangs the distance from the ceiling, like the number of a
player nobody will wear again, and counts the days since the last one.

Unlike /1/ and /2/ only two see it: the one it is about and the one who made it
(can_see()). The only routes in it are those of the marathons.

As over there, nothing of it is in the code. All of it comes in one file that the
page takes and keeps in the datastore (control/rafters.py): clean() has what is in
it. A new file takes the place of the old one: it always has everything. If there is
one more marathon in it, the days start again by themselves.
"""

from datetime import timedelta

import my_runs
import road

RIDER = 'samanat'  # whose they are

BUILD = 112  # days: the training for a marathon
DUEL = (1000, 5000, 10000)  # metres
OVER = 1.03  # a run a little longer than a distance still has a time for it
WORDS = ('kicker', 'title', 'text', 'promise', 'after', 'end')
# The other sports, by what Garmin calls them: the rest are 'other'.
KINDS = {
  'cycling': 'ride',
  'mountain_biking': 'ride',
  'walking': 'walk',
  'paddelball': 'padel',
  'tennis_v2': 'tennis',
  'open_water_swimming': 'swim',
  'lap_swimming': 'swim',
  'rowing_v2': 'row',
  'indoor_rowing': 'row',
}
SPORTS = ('ride', 'walk', 'padel', 'swim', 'row', 'tennis', 'other')


def can_add(user_db):
  """Only the one who made it."""
  return my_runs.is_owner(user_db)


def can_see(user_db):
  return can_add(user_db) or bool(user_db and user_db.active and user_db.username == RIDER)


###############################################################################
# The file
###############################################################################
def clean(data):
  """An uploaded file, or ValueError. It is {until, goal, runs, others, words}: the
  runs of my_runs.clean(), where `said` is what they wrote about one that day, the
  goal of the marathons in seconds, the other sports as {at, kind, m, s} and the
  words as {language: {WORDS}}. It may have a photo too: control/rafters.py."""
  try:
    found = my_runs.clean(data)
    said = {int(row['id']): str(row['said'])[:120] for row in data['runs'] if row.get('said')}
    others = [
      {
        'at': road.minute(row['at']),
        'kind': KINDS.get(row['kind'], 'other'),
        'm': int(row['m']),
        's': int(row['s']),
      }
      for row in data.get('others') or []
    ]
    words = {
      lang: {key: str(data['words'][lang][key])[:400] for key in WORDS} for lang in ('el', 'en')
    }
    goal = int(data['goal'])
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of runs') from error
  runs = sorted(found['runs'], key=lambda run: (run['at'], run['id']))
  if goal <= 0 or not marathons(runs) or not all(run['laps'] for run in marathons(runs)):
    raise ValueError('No marathons in it')
  for run in runs:
    run['said'] = said.get(run['id'], '')
  return {'until': found['until'], 'goal': goal, 'runs': runs, 'others': others, 'words': words}


###############################################################################
# The marathons
###############################################################################
def marathons(runs):
  return [run for run in runs if run['m'] >= my_runs.MARATHON]


def part_at(run, seconds):
  """How much of the road was behind them by then, from 0 to 1. The watch measures
  each race a little differently, but the finish is the same for all."""
  before = meters = 0
  for lap in run['laps']:
    if seconds < before + lap[1]:
      meters += lap[0] * (seconds - before) / lap[1]
      break
    before += lap[1]
    meters += lap[0]
  return meters / sum(lap[0] for lap in run['laps'])


def lanes(runs):
  """Every marathon from the same start, the oldest first: {run, place, gain, left,
  km, runs, ends}. Gain is the seconds since the one before, left the metres it still
  had to go when the fastest was there, km and runs the training, and ends where each
  lap ended, [seconds, part of the road]."""
  long = marathons(runs)
  order = sorted(long, key=lambda run: run['s'])
  rows = []
  for before, run in zip([None, *long], long):
    day = my_runs.day_of(run)
    some = [one for one in runs if timedelta() < day - my_runs.day_of(one) <= timedelta(BUILD)]
    length = sum(lap[0] for lap in run['laps'])
    ends = [[round(end[2], 1), round(end[1] / length, 5)] for end in my_runs.lap_ends(run['laps'])]
    rows.append(
      {
        'run': run,
        'place': order.index(run) + 1,
        'gain': before['s'] - run['s'] if before else 0,
        'left': my_runs.MARATHON * (1 - part_at(run, order[0]['s'])),
        'km': road.km(some),
        'runs': len(some),
        'ends': ends,
      }
    )
  return rows


def turn(goal):
  """The kilometre from which they stayed ahead of the goal (my_runs.against()), or
  None if they were never behind it."""
  points = goal['points']
  behind = [n for n, point in enumerate(points) if point['ahead'] < 0]
  return points[behind[-1] + 1]['km'] if behind and behind[-1] + 1 < len(points) else None


###############################################################################
# Every run
###############################################################################
def timeline(runs):
  """A row for every year with a run, the first one first, and one for the years in
  between without any: {year, last, km, tall, runs: [{run, x, tall}]}, in % of the
  year and of the longest run of that year, which is `tall` of the longest of all."""
  top = max(run['m'] for run in runs)
  years = {}
  for run in runs:
    years.setdefault(my_runs.day_of(run).year, []).append(run)
  rows, before = [], None
  for year, ran in sorted(years.items()):
    if before and year - before > 1:
      rows.append({'year': before + 1, 'last': year - 1, 'km': 0, 'tall': 0, 'runs': []})
    most = max(run['m'] for run in ran)
    marks = [
      {
        'run': run,
        'x': 100 * (my_runs.day_of(run).timetuple().tm_yday - 0.5) / 366,
        'tall': 100 * run['m'] / most,
      }
      for run in ran
    ]
    rows.append({'year': year, 'last': year, 'km': road.km(ran), 'tall': most / top, 'runs': marks})
    before = year
  return rows


def time_of(run, meters):
  """The seconds that distance took in the run, or None: the splits of the watch, or
  its pace when the run was about as long."""
  best = my_runs.best_of(run, meters)
  if best:
    return best
  return run['s'] * meters / run['m'] if meters <= run['m'] <= meters * OVER else None


def duel(runs):
  """Who they were before their longest break against who they are since: [(metres,
  (seconds, run), (seconds, run))]."""
  pairs = list(zip(runs, runs[1:]))
  if not pairs:
    return []
  gap = lambda pair: my_runs.day_of(pair[1]) - my_runs.day_of(pair[0])
  cut = pairs.index(max(pairs, key=gap)) + 1
  rows = []
  for meters in DUEL:
    best = []
    for some in (runs[:cut], runs[cut:]):
      timed = [(round(time), run) for run in some if (time := time_of(run, meters))]
      best.append(min(timed, key=lambda one: one[0], default=None))
    if all(best):
      rows.append((meters, *best))
  return rows


def score(rows):
  """The distances that each of the two has, without the ties."""
  then = sum(one[0] < two[0] for _, one, two in rows)
  return then, sum(two[0] < one[0] for _, one, two in rows)


def since(rows, day):
  return [row for row in rows if my_runs.day_of(row) > day]


def sports(others):
  """[(sport, how many times, km)], those that there are."""
  rows = [(kind, [row for row in others if row['kind'] == kind]) for kind in SPORTS]
  return [(kind, len(some), road.km(some)) for kind, some in rows if some]
