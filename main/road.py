"""The runs and the rides of one member, on a hidden page (secret_pages.py), next to those of
the one who has /42195/ (my_runs.py). As over there, whoever has the address may
look, so its words are about the one who rides and never say "you". On top they are for
the fans, who get ready for the year that comes: season().

As over there, nothing of it is in the code. All of it comes in one file that the
page takes and keeps in the datastore (control/road.py): the runs, the rides, the
trips of many days, the photos and all there is to say about them (road_life.py).
clean() has what is in it and does the slow drawings, once and for all, and hide_doors()
takes out of them where somebody lives (doors.py).

A new file takes the place of the old one: it always has everything. Every pull from
Garmin brings the days since: add().
"""

import base64
from datetime import date
from datetime import datetime
from datetime import timedelta
import math
import re

import doors
import greek
import my_runs
import road_life

RIDER = 'lypis'  # whose they are

LONG_RIDE = 200000  # metres: a ride that gets a card of its own
# metres: whoever does all of them in one year is a Super Randonneur, as the club that wrote
# the rules of those rides calls them (https://en.wikipedia.org/wiki/Randonneuring).
SERIES = 200000, 300000, 400000, 600000
PHOTO_BYTES = 1000 * 1000  # the most of a photo, as an entity holds 1 MB
STEEP = 1000  # metres up in a day that make it a day on a mountain
REST_DAYS = 1  # between two trips that are one journey
RIDGES = 40  # mountains in the picture of them all
JUMP = 150  # metres up at once that are a mistake
EVERY_DAY = 366  # of the calendar, with the one of the leap years
ROUND = 1000  # km: from one round number to the next
SPACE_FROM = 100  # km: where space begins, for most of those who ask
STATION = 420  # km: how high the space station flies, a little more or less every month
# What only tells the days of an event apart in the names of its runs.
COUNTS = re.compile(r'(day|μέρα|ημέρα|[#(]?\d+\S{0,3})', re.IGNORECASE)
# The highest mountains of Greece, in metres. A watch is always a few of them off up there,
# and whoever climbs knows how high each of them is.
MOUNTAINS = {
  'Όλυμπος': 2918,
  'Σμόλικας': 2637,
  'Βόρας': 2524,
  'Γράμμος': 2520,
  'Γκιώνα': 2510,
  'Τύμφη': 2497,
  'Βαρδούσια': 2495,
  'Παρνασσός': 2457,
  'Ψηλορείτης': 2456,
  'Λευκά Όρη': 2453,
  'Τζουμέρκα': 2429,
}
WATCH_OFF = 25  # metres: with more than that between them it was not the top

# The names on the map of a trip: how wide a letter is, how tall a line and how
# far from its spot, on a map that is 1000 wide.
LETTER, LINE, GAP = 12, 24, 14
SIDES = {'top': (0, -1), 'right': (1, 0), 'left': (-1, 0), 'bottom': (0, 1)}

# Two runs from the same start: this far apart at most, in degrees.
SAME_START = 0.02
# A city moves the start of its race around. For the same race, years later.
SAME_RACE = 0.06
SAME_TIME = timedelta(minutes=5)
# Side by side: no more than this apart at the end, in seconds.
SIDE_BY_SIDE = 60
SAME_LENGTH = 0.03

# The fans, as they are next to each other in img/road/fans.svg.
FANS = 'sign', 'bell', 'scarf', 'phone', 'horn', 'flag', 'heart', 'arms'


###############################################################################
# The file
###############################################################################
def minute(text):
  return datetime.strptime(text, '%Y-%m-%d %H:%M').strftime('%Y-%m-%d %H:%M')


def clean_heights(rows):
  """[[metres from the start, height]], as they go."""
  heights = [[int(at), int(height)] for at, height in rows]
  if len(heights) < 2 or heights != sorted(heights, key=lambda row: row[0]):
    raise ValueError('Not a road')
  if heights[0][0] == heights[-1][0]:
    raise ValueError('Not a road')
  return heights


def clean_route(path):
  my_runs.decode(path)
  return path


def clean_ride(row):
  """One on the spot, indoors, has no metres."""
  ride = {key: int(row.get(key) or 0) for key in ('id', 'm', 's', 'up', 'kcal')}
  ride.update(
    at=minute(row['at']),
    name=str(row.get('name') or '')[:120],
    path=clean_route(str(row.get('path') or '')),
  )
  return ride


def clean_heights_of(rows):
  """Those of the runs on a mountain, {id: heights}."""
  return {str(int(row['id'])): clean_heights(row['heights']) for row in rows if row.get('heights')}


def clean_rides(rows):
  return [ride for ride in map(clean_ride, rows) if ride['s'] > 0]


def clean_trip(row):
  days = [
    {
      'at': minute(day['at']),
      'end': minute(day['end']),
      'm': int(day['m']),
      'path': clean_route(day['path']),
    }
    for day in row['days']
  ]
  names = [[str(name)[:40] for name in pair] for pair in row['names']]
  if not days or len(names) != len(days) + 1 or any(len(pair) != 2 for pair in names):
    raise ValueError('Not a trip')
  if any(day['m'] <= 0 or len(my_runs.decode(day['path'])) < 2 for day in days):
    raise ValueError('Not a trip')
  return {
    'id': int(row['id']),
    'days': [{key: day[key] for key in day if key != 'path'} for day in days],
    'names': names,
    'heights': clean_heights(row['heights']),
    'map': trip_map([day['path'] for day in days], row.get('land') or [], names),
  }


def clean_photo(row):
  photo = {key: int(row[key]) for key in ('width', 'height')}
  jpeg = base64.b64decode(row['jpeg'], validate=True)
  if not jpeg.startswith(b'\xff\xd8\xff') or len(jpeg) > PHOTO_BYTES or min(photo.values()) <= 0:
    raise ValueError('Not a photo')
  return dict(photo, at=minute(row['at'])), jpeg


def clean(data):
  """An uploaded file as (runs, rides, rest, all the photos and then the pictures), or
  ValueError.

  Runs are those of my_runs.clean(). The ones on a mountain come with their
  `heights`, that go in the rest: {id: heights}. A trip is a ride of many days:
  each day with its part of the road, names (Greek, English) of where each began
  and of where the last one ended, and land, the coast around it. What `life` and
  `pictures` are is in road_life.py."""
  try:
    found = my_runs.clean(data)
    heights = clean_heights_of(data['runs'])
    rides = clean_rides(data['rides'])
    trips = [clean_trip(row) for row in data.get('trips') or []]
    photos = [clean_photo(row) for row in data.get('photos') or []]
    pictures = {
      str(name): road_life.clean_picture(row) for name, row in (data.get('pictures') or {}).items()
    }
    life = road_life.clean(data.get('life'), pictures, found['runs'] + rides)
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of runs and rides') from error
  if {trip['id'] for trip in trips} - {ride['id'] for ride in rides}:
    raise ValueError('A trip that is not a ride')
  by_time = lambda row: (row['at'], row['id'])
  start = lambda trip: trip['days'][0]['at']
  runs, rides = sorted(found['runs'], key=by_time), sorted(rides, key=by_time)
  rest = {
    'until': found['until'],
    # The latest year first, but the way there before the way back.
    'trips': sorted(trips, key=lambda trip: (-int(start(trip)[:4]), start(trip))),
    'long': long_rides(rides, trips),
    'photos': [photo for photo, _ in photos],
    # They are kept behind the photos: index is where.
    'pictures': {
      name: dict(one, index=index)
      for index, (name, (one, _)) in enumerate(pictures.items(), len(photos))
    },
    'life': life,
    'heights': heights,
    'box': my_runs.map_box(runs),
  }
  return runs, rides, rest, [one for _, one in photos + list(pictures.values())]


def add(data, new):
  """The file of the page with a pull from Garmin in it (control/garmin_pull.py), as (runs,
  rides, rest), or ValueError: my_runs.mix(). The words, the photos and the trips stay as
  they are, and so do the rides of those."""
  try:
    since, until = new['since'], date.fromisoformat(new['until']).isoformat()
    runs, rides = my_runs.clean_runs(new['runs']), clean_rides(new['rides'])
    heights = clean_heights_of(new['runs'])
  except (ArithmeticError, AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a pull') from error
  doors.whole(data['runs'] + data['rides'])
  runs = my_runs.mix(data['runs'], runs, since)
  rides = my_runs.mix(data['rides'], rides, since, {trip['id'] for trip in data['trips']})
  known = {str(run['id']) for run in runs}
  rest = {key: value for key, value in data.items() if key not in ('runs', 'rides')} | {
    'until': max(until, data['until']),
    'heights': {id: road for id, road in (data['heights'] | heights).items() if id in known},
    'box': my_runs.map_box(runs),
  }
  return runs, rides, rest


def renew(data, file):
  """A new file for a page that has one, as clean() has it. The runs of the page stay if they
  go on after the last day of the file: the pulls from Garmin know more than it does."""
  runs, rides, rest, jpegs = clean(file)
  if data and data['until'] > rest['until']:
    doors.whole(data['runs'] + data['rides'])
    trips = {trip['id'] for trip in rest['trips']}
    runs = data['runs']
    rides = my_runs.mix(data['rides'], [ride for ride in rides if ride['id'] in trips])
    rest |= {key: data[key] for key in ('until', 'heights', 'box')}
  return runs, rides, rest, jpegs


###############################################################################
# Feet and wheels
###############################################################################
def km(rows):
  return sum(row['m'] for row in rows) / 1000


def hours(rows):
  return sum(row['s'] for row in rows) / 3600


def season(today):
  """The year that the fans get ready for: this one until the summer, and then the next."""
  return today.year + (today.month > 6)


def years(runs, rides):
  """The kilometres of each year on foot and on wheels and the metres up on foot, the latest
  first, with how much of the most each is, in %. A new year is there from its first run or
  ride on."""
  days = [my_runs.day_of(row) for rows in (runs, rides) for row in rows[:1] + rows[-1:]]
  rows = []
  for year in range(max(days).year, min(days).year - 1, -1):
    mine = lambda ran, year=year: [row for row in ran if row['at'].startswith('%d-' % year)]
    up = sum(run['up'] for run in mine(runs))
    rows.append({'year': year, 'run': km(mine(runs)), 'ride': km(mine(rides)), 'up': up})
  most = max(row['run'] + row['ride'] for row in rows) or 1
  highest = max(row['up'] for row in rows) or 1
  for row in rows:
    row.update(run_wide=100 * row['run'] / most, ride_wide=100 * row['ride'] / most)
    row.update(up_wide=100 * row['up'] / highest)
  return rows


def replay(runs, rides, trips, box):
  """What the big map plays, for site/my-runs.ts: as my_runs.replay(), with the
  rides in between."""
  names = {trip['id'] for trip in trips}
  known = names | {run['id'] for run in runs if my_runs.marathons(run['m'])}
  rows = [
    {
      'day': row['at'][:10],
      'km': meters / 1000,
      'seconds': row['s'] if row['id'] in known else 0,
      'halves': 0,
      'marathons': my_runs.marathons(row['m']) if on_foot else 0,
      'ultra': False,
      'special': row['id'] in names,
      'ride': not on_foot,
      'name': row['name'] if row['id'] in known else '',
      'path': row['path'],
      'at': row['at'],
    }
    for ran, on_foot in ((runs, True), (rides, False))
    for row, meters in zip(ran, my_runs.counted(ran, known))
  ]
  return {'box': box, 'runs': sorted(rows, key=lambda row: row.pop('at'))}


###############################################################################
# Mountains
###############################################################################
def ridge(heights, low, high):
  """The road of a run from the side, as an SVG path in a box of 100 x 100. It
  closes outside of the box, so that a line around it is only seen on top."""
  start, end = heights[0][0], heights[-1][0]
  spots = [
    (100 * (at - start) / (end - start), 100 * (high - up) / ((high - low) or 1))
    for at, up in heights
  ]
  spots = [(-5, 110), (-5, spots[0][1]), *spots, (105, spots[-1][1]), (105, 110)]
  return 'M%sZ' % ' '.join('%.1f,%.1f' % spot for spot in spots)


def is_real(road):
  """Whether nobody climbed a wall: the height of a watch may jump."""
  return all(
    abs(up - before) < max(JUMP, at - last) for (last, before), (at, up) in zip(road, road[1:])
  )


def top_of(road):
  return max(height for _, height in road)


def low_of(road):
  return min(height for _, height in road)


def mountains(runs, heights):
  """The runs with the most metres up, the oldest first, each with its shape: one
  behind the other they are a range. All at the same scale, each from its lowest."""
  steep = [run for run in runs if is_real(heights.get(str(run['id'])) or [[0, 0], [0, JUMP]])]
  steep = sorted(steep, key=lambda run: -run['up'])[:RIDGES]
  if not steep:
    return []
  road = lambda run: heights[str(run['id'])]
  tall = max(top_of(road(run)) - low_of(road(run)) for run in steep)
  return [
    {'run': run, 'shape': ridge(road(run), low_of(road(run)), low_of(road(run)) + tall)}
    for run in sorted(steep, key=lambda run: run['at'])
  ]


def split_names(names):
  """(what all the names begin with, what else there is in each): 'Big Race North day 1'
  and 'Big Race South day 2' are the 'Big Race', 'North' and 'South'. Without both of them
  ('', the names as they are)."""
  rows = [name.split() for name in names]
  same = 0
  while all(len(row) > same for row in rows) and len({row[same].lower() for row in rows}) == 1:
    same += 1
  words = lambda some: ' '.join(word for word in some if not COUNTS.fullmatch(word))
  event, rest = words(rows[0][:same]), [words(row[same:]) for row in rows]
  return (event, rest) if event and all(rest) else ('', names)


def height_of(name, top):
  """How high the mountain of that name is, for a watch that says about the same."""
  words = greek.sounds(name)
  known = [high for mountain, high in MOUNTAINS.items() if greek.sounds(mountain) <= words]
  return next((high for high in known if abs(high - top) <= WATCH_OFF), top)


def mountain_days(runs, heights):
  """The most days in a row with a mountain in each, and what was run on them:
  [{run, top, shape, peak, event, name}], or nothing for less than two. On a tie the one
  with the most metres up. peak: where the top is in the box of the shape."""
  days = {}
  for run in runs:
    if run['up'] >= STEEP and str(run['id']) in heights:
      day = my_runs.day_of(run)
      if day not in days or days[day]['up'] < run['up']:
        days[day] = run
  best, row = [], []
  for day in sorted(days):
    if row and my_runs.day_of(row[-1]) != day - timedelta(days=1):
      row = []
    row = row + [days[day]]
    worth = lambda some: (len(some), sum(run['up'] for run in some))
    best = max(best, row, key=worth)
  if len(best) < 2:
    return []
  # From the sea, so that the higher mountain is the higher one.
  roads = [heights[str(run['id'])] for run in best]
  high = max(top_of(road) for road in roads)
  peak = lambda road: next(
    (100 * (at - road[0][0]) / (road[-1][0] - road[0][0]), 100 * (high - up) / high)
    for at, up in road
    if up == top_of(road)
  )
  event, names = split_names([run['name'] for run in best])
  return [
    {
      'run': run,
      'top': height_of(name, top_of(road)),
      'shape': ridge(road, 0, high),
      'peak': peak(road),
      'event': event,
      'name': name,
    }
    for run, road, name in zip(best, roads, names)
  ]


###############################################################################
# Trips
###############################################################################
def name_sides(spots, names, road, width, height):
  """On which side of its spot each name goes, so that it stays on the map and off
  the other names, and covers as little of the road as it can. The two ends pick
  first."""
  sides, taken = [''] * len(names), []
  for index in sorted(range(len(names)), key=lambda index: 0 < index < len(names) - 1):
    (x, y), wide = spots[index], LETTER * len(names[index])
    boxes = {}
    for side, (right, down) in SIDES.items():
      left = x + right * (wide / 2 + GAP) - wide / 2
      top = y + down * (LINE / 2 + GAP) - LINE / 2
      boxes[side] = (left, top, left + wide, top + LINE)

    def cost(side, boxes=boxes):
      left, top, right, bottom = boxes[side]
      return (
        left < 0 or top < 0 or right > width or bottom > height,
        sum(left < box[2] and box[0] < right and top < box[3] and box[1] < bottom for box in taken),
        sum(left < at < right and top < down < bottom for at, down in road),
      )

    sides[index] = min(SIDES, key=cost)
    taken.append(boxes[sides[index]])
  return sides


def trip_frame(points, width=1000):
  """How the map of a trip is drawn: (its height, spot, point), where spot turns
  (lat, lon) into (x, y) and point turns it back."""
  lats, lons = [lat for lat, _ in points], [lon for _, lon in points]
  south, north, west, east = min(lats), max(lats), min(lons), max(lons)
  squeeze = math.cos(math.radians((south + north) / 2))
  wide = (east - west) * squeeze or 1e-9
  tall = north - south or 1e-9
  # Room for the names, and never a thin strip nor a tower.
  edge = 90
  height = (width - 2 * edge) * tall / wide + 2 * edge
  height = round(min(max(height, 0.42 * width), 0.8 * width))
  scale = min((width - 2 * edge) / wide, (height - 2 * edge) / tall)
  left, top = (width - wide * scale) / 2, (height - tall * scale) / 2
  spot = lambda point: (
    left + (point[1] - west) * squeeze * scale,
    top + (north - point[0]) * scale,
  )
  point = lambda spot: (
    north - (spot[1] - top) / scale,
    west + (spot[0] - left) / squeeze / scale,
  )
  return height, spot, point


def trip_map(paths, land, names, width=1000):
  """The road of a trip with the land around it: {width, height, land, days,
  whole, stops: [(x, y) in %], sides: those of the names, Greek and English}."""
  routes = [my_runs.decode(path) for path in paths]
  points = [point for route in routes for point in route]
  height, spot, _ = trip_frame(points, width)
  draw = lambda route: 'M' + ' '.join('%.1f,%.1f' % spot(point) for point in route)

  def coast(ring):
    # It is only the background, so whole pixels will do.
    spots = ['%.0f,%.0f' % spot(point) for point in ring]
    return 'M%sZ' % ' '.join(one for one, last in zip(spots, [None, *spots]) if one != last)

  stops = [spot(route[0]) for route in routes] + [spot(routes[-1][-1])]
  return {
    'width': width,
    'height': height,
    'land': ' '.join(coast(my_runs.decode(ring)) for ring in land),
    'days': [draw(route) for route in routes],
    'whole': draw(points),
    'stops': [(100 * x / width, 100 * y / height) for x, y in stops],
    'sides': [
      name_sides(stops, some, [spot(point) for point in points], width, height)
      for some in zip(*names, strict=True)
    ],
  }


def tell_trip(trip, rides, lang):
  """What the page needs of a trip: its ride, map, days and the road from the
  side."""
  ride = next(ride for ride in rides if ride['id'] == trip['id'])
  english = lang != 'el'  # the file has Greek and English names only
  names = [pair[english] for pair in trip['names']]
  length = sum(day['m'] for day in trip['days'])
  so_far, days = 0, []
  for n, day in enumerate(trip['days']):
    days.append(
      dict(
        day,
        start=names[n],
        stop=names[n + 1],
        x=100 * so_far / length,
        wide=100 * day['m'] / length,
      )
    )
    so_far += day['m']
  high, low = top_of(trip['heights']), min(0, low_of(trip['heights']))
  return {
    'ride': ride,
    'first': my_runs.day_of(trip['days'][0]),
    'names': names,
    'days': days,
    'high': high,
    'map': trip['map'],
    'sides': trip['map']['sides'][english],
    'shape': ridge(trip['heights'], low, high),
    'best': max(days, key=lambda day: day['m']),
  }


def journeys(trips, rides):
  """The trips as they were lived, the latest first: one that starts where another
  has just ended goes on from it. Each is a list of trips. Only the ones whose ride
  has a route, for on_earth()."""
  found = []
  out = {trip['id'] for trip in trips}
  routes = {ride['id'] for ride in rides if ride['id'] in out and len(my_runs.line(ride)) > 1}
  trips = [trip for trip in trips if trip['id'] in routes]
  for trip in sorted(trips, key=lambda trip: trip['days'][0]['at']):
    last = found[-1][-1] if found else None
    if (
      last
      and last['names'][-1] == trip['names'][0]
      and days_from(last, my_runs.day_of(trip['days'][0])) <= REST_DAYS + 1
    ):
      found[-1].append(trip)
    else:
      found.append([trip])
  return found[::-1]


def day_after(trip, trips, rides):
  """The ride up a mountain on the day after a trip, from where it had ended, or None: not
  everybody rests."""
  day = my_runs.day_of({'at': trip['days'][-1]['end']}) + timedelta(days=1)
  known = {one['id'] for one in trips}
  steep = [
    ride
    for ride in rides
    if ride['at'][:10] == day.isoformat() and ride['up'] >= STEEP and ride['id'] not in known
  ]
  if not steep:
    return None
  end = next(my_runs.exact(ride)[-1:] for ride in rides if ride['id'] == trip['id'])
  return next((ride for ride in steep if end and near(start_of(ride), end[0], SAME_START)), None)


def journey_id(journey):
  return journey[0]['days'][0]['at'][:10]


def lines(path):
  """The spots of a drawing, the pen lifted after each line: 'M1,2 3,4M5,6 7,8Z' is
  [[(1, 2), (3, 4)], [(5, 6), (7, 8)]]."""
  return [
    [tuple(map(float, spot.split(','))) for spot in line.strip(' Z').split()]
    for line in path.split('M')[1:]
  ]


def on_earth(trip, rides):
  """(the route of each day, the land around) of a trip as (lat, lon) again, both in lines.
  Only its map is kept, so they come back from there: it was drawn around the ride."""
  ride = next(ride for ride in rides if ride['id'] == trip['id'])
  _, _, point = trip_frame(my_runs.exact(ride), trip['map']['width'])
  there = lambda path: [[point(spot) for spot in line] for line in lines(path)]
  return [there(day) for day in trip['map']['days']], there(trip['map']['land'])


def turning_day(days):
  """Of a journey that ends where it began: after how many of its days it was furthest from
  there. days: their routes, as on_earth() has them."""
  spots = [spot for day in days for line in day for spot in line]
  (lat, lon), squeeze = spots[0], math.cos(math.radians(spots[0][0]))
  far = lambda day: math.hypot(day[-1][-1][0] - lat, (day[-1][-1][1] - lon) * squeeze)
  return 1 + max(range(len(days) - 1), key=lambda n: far(days[n]) if days[n] else 0)


def day_roads(trip):
  """The road of each day of a trip from the side, [[metres of that day,
  height]]."""
  roads, start = [], 0
  for day in trip['days']:
    end = start + day['m']
    roads.append([[at - start, height] for at, height in trip['heights'] if start <= at <= end])
    start = end
  return roads


def long_rides(rides, trips):
  """The rides of a day, or a day and a night, that were 200 km or more, the
  latest first, each with its drawing: [[id, route]]."""
  out = {trip['id'] for trip in trips}
  return [
    [ride['id'], *my_runs.drawing([my_runs.route_of(ride)])]
    for ride in reversed(rides)
    # A watch says 199.6 for 200.
    if ride['m'] >= LONG_RIDE * 0.99 and ride['id'] not in out
  ]


def series(rides):
  """The first year with a ride for each distance of the SERIES: the ones that did it, the
  first one first, or nothing."""
  by_year = {}
  for ride in rides:
    by_year.setdefault(ride['at'][:4], []).append(ride)
  for year in sorted(by_year):
    left, found = sorted(by_year[year], key=lambda ride: ride['m']), []
    for far in reversed(SERIES):  # what is long enough for the longest is not for less
      # A watch may miss some of it.
      ride = next((ride for ride in left if ride['m'] >= far * 0.97), None)
      if not ride:
        break
      left.remove(ride)
      found.append(ride)
    else:
      return sorted(found, key=lambda ride: ride['at'])
  return []


def hide_doors(runs, rides, rest, secret):
  """doors.hide() for all of a file, which keeps the squares. The maps of the trips and the
  drawings of the long rides have the same roads in them. As with a route, a map that loses
  something stays in `exact` as it was."""
  circles = doors.hide(runs, rides, secret, rest.get('squares', ()))
  rest['squares'] = list(circles)
  cut = {ride['id']: ride for ride in rides if 'exact' in ride}
  for trip in rest['trips']:
    trip['map'] = trip.pop('exact', trip['map'])
    if trip['id'] in cut:
      road = my_runs.exact(cut[trip['id']])
      trip['exact'] = trip['map']
      trip['map'] = without_doors(trip['map'], road, doors.own(road, circles))
  rest['long'] = long_rides(rides, rest['trips'])


def without_doors(drawn, road, middles):
  """The map of a trip, as it was drawn around that road, with nothing in the circles with
  these middles. The names go to where the lines begin and end now."""
  width, height = drawn['width'], drawn['height']
  _, _, point = trip_frame(road, width)
  hidden = lambda spot: doors.is_in(point(spot), middles)
  whole, *days = [doors.without(line, hidden) for line in (drawn['whole'], *drawn['days'])]
  roads = [
    [tuple(map(float, spot.split(','))) for spot in (day or whole)[1:].split()] for day in days
  ]
  stops = [some[0] for some in roads if some] + [some[-1] for some in roads[-1:] if some]
  stops = [(100 * x / width, 100 * y / height) for x, y in stops]
  return drawn | {'whole': whole, 'days': days, 'stops': stops}


###############################################################################
# The two of them
###############################################################################
def start_of(run):
  """Where it started, or None. Only the first point is decoded: it ends at the
  second letter that has nothing more after it."""
  path = run.get('exact', run['path'])
  ends = [at for at, letter in enumerate(path[:20], 1) if ord(letter) - 63 < 32]
  return my_runs.decode(path[: ends[1]])[0] if len(ends) > 1 else None


def near(one, two, far):
  return bool(one and two and max(abs(one[0] - two[0]), abs(one[1] - two[1])) < far)


def moment(run):
  return datetime.fromisoformat(run['at'])


def indoors(rides):
  """The ones that went nowhere: a watch that isn't a Garmin says so (watches.py), and those
  of the file have no route."""
  return [ride for ride in rides if ride.get('off', not ride.get('exact', ride['path']))]


def best_week(rows):
  """The seven days in a row with the most kilometres: (how many, first day, last day)."""
  return my_runs.best_days(rows, 7, lambda row: row['m'] / 1000)


def calendar(rows):
  """On how many days of the calendar there was something, whichever year: EVERY_DAY at
  most."""
  return len({row['at'][5:10] for row in rows})


def together(runs, others):
  """The runs that both started at the same time and place, the latest first:
  [{run, other, first}]. First is who finished well before the other: 'run',
  'other', or None when it was side by side or one of them ran further."""
  days = my_runs.by_day(others)
  found = []
  for run in reversed(runs):
    for other in days.get(my_runs.day_of(run), []):
      if abs(moment(run) - moment(other)) > SAME_TIME:
        continue
      if not near(start_of(run), start_of(other), SAME_START):
        continue
      first = None
      ahead = other['s'] - run['s']
      if abs(run['m'] - other['m']) <= SAME_LENGTH * run['m'] and abs(ahead) > SIDE_BY_SIDE:
        first = 'run' if ahead > 0 else 'other'
      found.append({'run': run, 'other': other, 'first': first})
      break
  return found


def same_races(runs, others):
  """The marathons that the other has run from the same start some year later, the
  earliest first, each with the fastest of those: [{run, other, years,
  routes}]."""
  long = lambda ran: [run for run in ran if run['m'] >= my_runs.MARATHON]
  found = []
  for run in long(runs):
    there = [
      other
      for other in long(others)
      if other['at'][:4] > run['at'][:4] and near(start_of(run), start_of(other), SAME_RACE)
    ]
    if there:
      other = min(there, key=lambda one: one['s'])
      found.append(
        {
          'run': run,
          'other': other,
          'years': int(other['at'][:4]) - int(run['at'][:4]),
          'routes': my_runs.drawing([my_runs.line(one) for one in (run, other)]),
        }
      )
  return found


def days_from(trip, day):
  """How many days before a trip or after it, 0 for a day of it."""
  first, last = trip['days'][0]['at'], trip['days'][-1]['end']
  return max(
    (date.fromisoformat(first[:10]) - day).days, (day - date.fromisoformat(last[:10])).days, 0
  )


def album(photos, shown, trips, rows, parts=()):
  """A place for each photo that isn't one of the indexes in shown: with its trip, also on
  the day before it or after it, or with the first of the parts [(name, its first day, its
  last day)] that has its day, {trip id or name: [(index, None)]}, or else in the album,
  [(index, the run or ride of that day or None)]. All as they were taken, and then those that
  nobody knows the day of ('' for `at`)."""
  of_parts, others = {}, []
  by_time = lambda index: (not photos[index]['at'], photos[index]['at'])
  for index in sorted(set(range(len(photos))) - set(shown), key=by_time):
    if not photos[index]['at']:
      others.append((index, None))
      continue
    day = my_runs.day_of(photos[index])
    trip = min(trips, key=lambda trip: days_from(trip, day), default=None)
    if trip and days_from(trip, day) <= 1:
      part = trip['id']
    else:
      part = next((name for name, first, last in parts if first <= day <= last), None)
    if part:
      of_parts.setdefault(part, []).append((index, None))
      continue
    of_day = [row for row in rows if my_runs.day_of(row) == day]
    longest = max(of_day, key=lambda row: row['s'], default=None)
    others.append((index, my_runs.run_of(photos[index]['at'], of_day) or longest))
  return of_parts, others


def photo_of(album, run):
  """The index of the first photo in the album that is from that run, or None."""
  return next((index for index, row in album if row and row['id'] == run['id']), None)
