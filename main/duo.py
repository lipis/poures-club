"""The two big days of one member, on a hidden page (secret_pages.py): their marathon on foot and
their longest ride, and then what everything adds up to. Whoever has the address may
look, as on the others, so its words never say "you".

It needs no file to start: the records of their Garmin (garmin_club.py) have both
days and the total. A file with their runs and rides, kept in the datastore like the
ones of the others and never in the code, brings the rest: the map of
everything, the years, and the road of the two days, part by part. In it the run and
the ride of those days have their `track`: [seconds from the start, metres, height,
lat, lon] every few metres. clean() has what else is in it, and hide_doors() takes out of
it where somebody lives (doors.py). A new file takes the place of the old one.

The file may tell a story too, how the marathon came to be: its few words, a figure
that changes from what it was on the first day to what it is on the last, and a
number that changes with it. They are personal, so they are in the file and not here;
way_to() works out the rest from the runs. site/duo.ts plays it, day by day.

And it may have something to say about them that has no kilometres in it: a short talk
with the one who made the page, the steps that led there, and an empty canvas that
anybody can paint on (site/duo.ts). Nothing of the painting is kept. And a motto, to
go under their name. All of those are only in the file too.
"""

import math
import re

import doors
import garmin_club
import i18n
import my_runs
import road

RIDER = 'topless'  # whose they are

RUN_PART = 5000  # metres: how the marathon is cut
RIDE_PART = 20000  # and the ride
SAME = 0.99  # of a record: the watch and Garmin's records differ a little
ROAD_POINTS = 600  # of a road from the side
EDGE = 40  # around the map of a day, where that is 1000 wide
APART = 60  # days without a run: what comes after them is a new beginning
WORDS = ('kicker', 'title', 'text', 'before', 'after', 'dial', 'end')
MOTTO = ('kicker', 'text')  # under their name
# The words of what has no kilometres: somebody says before, word and after in one go,
# and in the answer that word isn't enough and is crossed out.
OTHER = ('kicker', 'before', 'word', 'after', 'reply', 'text', 'empty')
KINDS = (
  'skin',
  'shirt',
  'shorts',
  'limb',
  'shoe',
  'line',
  'band',
  'medal',
  'glass',
  'drink',
  'foam',
)
NUMBER = re.compile(r'-?\d+(?:\.\d+)?')
BESTS = ('1k', 'mile', '5k', '10k', 'half', '40k')


def can_add(user_db):
  """Only the one who made it."""
  return my_runs.is_owner(user_db)


###############################################################################
# The file
###############################################################################
def clean_track(rows):
  track = []
  for second, meters, height, lat, lon in rows:
    row = [float(value) for value in (second, meters, height, lat, lon)]
    if not all(map(math.isfinite, row)) or abs(row[3]) > 90 or abs(row[4]) > 180:
      raise ValueError('Not a track')
    track.append(row)
  if any(one[0] > two[0] or one[1] > two[1] for one, two in zip(track, track[1:])):
    raise ValueError('A track that goes back')
  if len(track) < 2 or track[0][1] == track[-1][1]:
    raise ValueError('Not a track')
  return track


def second_at(track, meters):
  """When they got that far, in seconds from the start, stops included."""
  return between([(row[1], row[0]) for row in track], meters)


def meters_at(track, second):
  """How far they were by then."""
  return between([(row[0], row[1]) for row in track], second)


def between(rows, at):
  if at <= rows[0][0]:
    return rows[0][1]
  for (last, before), (now, value) in zip(rows, rows[1:]):
    if at <= now:
      return before + (value - before) * ((at - last) / (now - last) if now > last else 1)
  return rows[-1][1]


def stage(track, size, width=1000):
  """What the page draws of a day: its map cut in parts of so many metres, the road
  from the side and how long each part took. What is left at the end is a part of
  its own, or goes with the last one when it is a short one."""
  start, length = track[0][1], track[-1][1]
  ends = [start + size * n for n in range(1, int((length - start) // size) + 1)]
  if not ends or length - ends[-1] > size / 5:
    ends.append(length)
  ends[-1] = length
  parts, pieces, before = [], [], start
  for end in ends:
    parts.append(
      {
        'from': before - start,
        'to': end - start,
        'length': end - before,
        's': second_at(track, end) - second_at(track, before),
      }
    )
    # From the last spot before it, so that the line has no gaps.
    first = max((n for n, row in enumerate(track) if row[1] <= before), default=0)
    last = next(n for n, row in enumerate(track) if row[1] >= end)
    pieces.append([(row[3], row[4]) for row in track[first : max(last, first + 1) + 1]])
    before = end
  route = [(row[3], row[4]) for row in track]
  lats, lons = [lat for lat, _ in route], [lon for _, lon in route]
  wide = (max(lons) - min(lons)) * math.cos(math.radians(sum(lats) / len(lats)))
  tall = (max(lats) - min(lats)) / (wide or 1e-9)
  height = round(min(max(width * tall, 0.42 * width), 0.8 * width))
  whole, *lines = my_runs.drawing([route, *pieces], width, height, EDGE)
  heights = [[row[1], row[2]] for row in my_runs.thin(track, ROAD_POINTS)]
  high, low = road.top_of(heights), road.low_of(heights)
  # From the sea up, but a road that is all high up would be a flat wall.
  low = min(0, low) if low < high / 2 else low - (high - low) / 2
  return {
    'width': width,
    'height': height,
    'whole': whole,
    'lines': lines,
    'parts': parts,
    'high': high,
    'shape': road.ridge(heights, low, high),
    'elapsed': track[-1][0] - track[0][0],
  }


def clean_words(said, keys):
  """{language: {key: text}}. Greek and English are always there, and said_in() has
  English for the ones that aren't."""
  return {
    lang: {key: str(said[lang][key])[:400] for key in keys}
    for lang in i18n.LANGUAGES
    if lang in ('el', 'en') or lang in said
  }


def said_in(said, lang):
  return said.get(lang) or said['en']


def clean_other(other):
  """{language: {the words of OTHER, steps}}, with steps [[name, text]]."""
  words = clean_words(other, OTHER)
  for lang in words:
    steps = [[str(text)[:200] for text in step] for step in other[lang]['steps']]
    if not steps or any(len(step) != 2 for step in steps):
      raise ValueError('Not steps')
    words[lang]['steps'] = steps
  return words


def clean_story(story):
  """{shapes, dial, words}: shapes is [[kind, path, path]], how each part of the
  figure is on the first and on the last day, inside 240 × 320, dial the number on
  those two days, in %, and words those of WORDS in each language."""
  shapes = []
  for kind, first, last in story['shapes']:
    bones = [NUMBER.sub('0', path) for path in (first, last)]
    # The numbers of one become those of the other, so the rest is the same.
    if kind not in KINDS or bones[0] != bones[1] or not re.fullmatch('[MLCQZ0 ]+', bones[0]):
      raise ValueError('Not a shape')
    shapes.append([kind, first, last])
  first, last = map(float, story['dial'])
  if not math.isfinite(first + last):
    raise ValueError('Not a number')
  return {'shapes': shapes, 'dial': [first, last], 'words': clean_words(story, WORDS)}


def way_to(runs, stages):
  """How the marathon came to be, or None: the runs since they last went APART days
  without one, and what is worth saying about them and about the day itself."""
  goal = longest(runs)
  if not goal or goal['m'] < my_runs.MARATHON:
    return None
  day = my_runs.day_of
  at = runs.index(goal)
  start = at
  while start and (day(runs[start]) - day(runs[start - 1])).days < APART:
    start -= 1
  if start == at:
    return None
  some, first = runs[start : at + 1], runs[start]
  time = my_runs.marathon_time(goal)
  after = runs[at + 1] if at + 1 < len(runs) else None
  way = {
    'runs': [{'day': (day(run) - day(first)).days, 'm': run['m']} for run in some],
    'days': (day(goal) - day(first)).days,
    'km': road.km(some[:-1]),
    'earlier': start,
    'first': first,
    'pace': [first['s'] / first['m'] * 1000, time / my_runs.MARATHON * 1000],
    'after': after and {'days': (day(after) - day(goal)).days, 'm': after['m'], 's': after['s']},
    'fastest': None,
    'stops': None,
  }
  stage_of = stages.get(str(goal['id']))
  if stage_of:
    whole = [part for part in stage_of['parts'] if part['length'] >= RUN_PART]
    way['fastest'] = min(whole, key=lambda part: part['s'] / part['length'])
    way['stops'] = max(0, stage_of['elapsed'] - goal['s'])
  return way


def longest(rows):
  return max(rows, key=lambda row: row['m'], default=None)


def clean(data):
  """An uploaded file as (runs, rides, rest), or ValueError. It is {until, runs,
  rides}, with the runs of my_runs.clean() and the rides of road.clean_ride(), and
  maybe a story, the other thing to say and a motto."""
  try:
    found = my_runs.clean(data)
    rides = [road.clean_ride(row) for row in data['rides']]
    tracks = {
      int(row['id']): clean_track(row['track'])
      for row in [*data['runs'], *data['rides']]
      if row.get('track')
    }
    story = clean_story(data['story']) if data.get('story') else None
    motto = clean_words(data['motto'], MOTTO) if data.get('motto') else None
    other = clean_other(data['other']) if data.get('other') else None
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of runs and rides') from error
  by_time = lambda row: (row['at'], row['id'])
  runs = sorted(found['runs'], key=by_time)
  rides = sorted((ride for ride in rides if ride['s'] > 0), key=by_time)
  run, ride = longest(runs), longest(rides)
  rest = {'until': found['until'], 'box': my_runs.map_box(runs), 'stages': {}, 'met': None}
  rest['story'] = story
  rest['other'] = other
  rest['motto'] = motto
  for row, size in ((run, RUN_PART), (ride, RIDE_PART)):
    if row and row['id'] in tracks:
      rest['stages'][str(row['id'])] = stage(tracks[row['id']], size)
  if ride and ride['id'] in tracks and run['m'] >= my_runs.MARATHON:
    # Where the bike was when as much time had gone by as the marathon took.
    track = tracks[ride['id']]
    time = my_runs.marathon_time(run)
    if time < track[-1][0] - track[0][0]:
      rest['met'] = meters_at(track, track[0][0] + time) - track[0][1]
  return runs, rides, rest


def hide_doors(runs, rides, rest, secret):
  """doors.hide() for all of a file, which keeps the squares: the maps of the two days have
  the same roads in them. As with a route, what loses something stays in `exact` as it was."""
  circles = doors.hide(runs, rides, secret, rest.get('squares', ()))
  rest['squares'] = list(circles)
  for row in runs + rides:
    drawn = rest['stages'].get(str(row['id']))
    if drawn:
      drawn.update(drawn.pop('exact', {}))
    if drawn and 'exact' in row:
      route = my_runs.exact(row)
      drawn['exact'] = {key: drawn[key] for key in ('whole', 'lines')}
      drawn.update(without_doors(drawn, route, doors.own(route, circles)))


def without_doors(drawn, route, middles):
  """The lines of the map of a day, as it was drawn around that route, with nothing in the
  circles with these middles."""
  _, point = my_runs.frame(route, drawn['width'], drawn['height'], EDGE)
  hidden = lambda spot: doors.is_in(point(spot), middles)
  return {
    'whole': doors.without(drawn['whole'], hidden),
    'lines': [doors.without(line, hidden) for line in drawn['lines']],
  }


###############################################################################
# The two days
###############################################################################
def records_of(whose, data=None):
  """(their records {key: record}, how many metres in all): those of a Garmin id, or of
  whoever brought a file (watches.whose()) that is in data."""
  data = garmin_club.load() if data is None else data
  person = (whose or '').lower()
  records = (data.get('people') or {}).get(person) or {}
  keys = {
    (club, key): records.get(str(type_id))
    for club, rows in garmin_club.RECORDS.items()
    for type_id, key, _, _ in rows
  }
  total = ((data.get('totals') or {}).get(person) or {}).get('lifetime') or 0
  return {key: record for key, record in keys.items() if record}, total


def day_of(records, rows, stages, club, least=0):
  """One of the two days: {day, m, s, up, name, id, stage}, with None for what
  nobody knows. It comes from the file, unless Garmin has a longer one among the
  records: then that one isn't public, and there is only what the record says."""
  record = records.get((club, 'farthest'))
  row = longest(rows)
  if row and row['m'] >= max(least, SAME * record['value'] if record else 0):
    stage_of = stages.get(str(row['id']))
    return dict(
      {key: row[key] for key in ('id', 'm', 's', 'up', 'name', 'at')},
      exact=row.get('exact'),
      day=my_runs.day_of(row),
      stage=stage_of,
    )
  if not record or record['value'] < least:
    return None
  climb = records.get((club, 'climb'))
  return {
    'id': record.get('activity'),
    'm': record['value'],
    's': record.get('duration'),
    'up': climb['value'] if climb and climb['date'] == record['date'] else None,
    'name': record.get('name') or '',
    'at': None,
    'day': garmin_club.parse_date(record.get('date')),
    'stage': None,
  }


def two_days(records, runs=(), rides=(), stages=None):
  """(the marathon, the ride), None for the one that isn't there. The marathon has
  its time over 42.195 metres too."""
  stages = stages or {}
  run = day_of(records, runs, stages, garmin_club.MARATHON, my_runs.MARATHON)
  ride = day_of(records, rides, stages, garmin_club.CYCLING)
  if run:
    best = records.get((garmin_club.MARATHON, 'marathon'))
    if best and garmin_club.parse_date(best.get('date')) == run['day']:
      run['time'] = best['value']
    else:
      row = longest(runs)
      same = row and row['id'] == run['id']
      run['time'] = my_runs.marathon_time(row) if same else run['s']
  return run, ride


def bests(records):
  """[(name, time, day)] of the fastest on foot and on the bike."""
  return [
    (name, record['value'], garmin_club.parse_date(record.get('date')))
    for club, rows in garmin_club.RECORDS.items()
    for _, key, name, _ in rows
    if key in BESTS and (record := records.get((club, key)))
  ]


def replay(runs, rides, box):
  """What the big map plays: as road.replay(), with a good look at the ride."""
  ride = longest(rides)
  return road.replay(runs, rides, [ride] if ride else [], box)
