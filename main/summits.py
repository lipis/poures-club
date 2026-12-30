"""The summits of the Poures (/summits/, issue 234): the trips of the crew,
never called trips (Lipis: "use the word summit everywhere").

Who sees them is in summit_crew.py.

Plain module: no App Engine imports. Greek source text with English in
i18n.EN.
"""

import itertools
import math
from datetime import date, timedelta

###############################################################################
# When: a year, and maybe its month or its season
###############################################################################
MONTHS = [
  'Ιανουάριος',
  'Φεβρουάριος',
  'Μάρτιος',
  'Απρίλιος',
  'Μάιος',
  'Ιούνιος',
  'Ιούλιος',
  'Αύγουστος',
  'Σεπτέμβριος',
  'Οκτώβριος',
  'Νοέμβριος',
  'Δεκέμβριος',
]
# The winter of a year is the one that starts in it: 2002 is 2002–03.
SEASONS = [
  ('spring', 'Άνοιξη', 4),
  ('summer', 'Καλοκαίρι', 7),
  ('autumn', 'Φθινόπωρο', 10),
  ('winter', 'Χειμώνας', 12.5),
]
PERIODS = [(str(i + 1), name) for i, name in enumerate(MONTHS)] + [
  (key, name) for key, name, _ in SEASONS
]
_NAMES = dict(PERIODS)
_ORDER = {str(i + 1): i + 1 for i in range(12)}
_ORDER.update({key: at for key, _, at in SEASONS})


def sort_key(summit):
  """Oldest first; one with only its year goes to the middle of it."""
  day = summit.starts.day / 100 if summit.starts else 0
  return summit.year, _ORDER.get(summit.period, 6.5) + day, summit.name


def numbers(summits):
  """{key: which one it is}. The founding one is No. 1, whatever else was in the same year."""
  in_order = sorted(summits, key=lambda summit: (not summit.founding, *sort_key(summit)))
  return {summit.key.id(): at for at, summit in enumerate(in_order, 1)}


def years(summit, _):
  """What everyone sees of when it was: '2025', '2002–03' for a winter,
  '2014–2017', 'Από το 2006'. `_` is i18n.gettext."""
  if summit.ongoing:
    return _('Από το {year}', year=summit.year)
  if summit.year_end and summit.year_end > summit.year:
    return '%d–%d' % (summit.year, summit.year_end)
  if summit.period == 'winter':
    return '%d–%02d' % (summit.year, (summit.year + 1) % 100)
  return str(summit.year)


def goes_on(summit):
  """One entry for many times over the years: "since 2006", "2014–2017"."""
  return bool(summit.ongoing or (summit.year_end and summit.year_end > summit.year))


def when(summit, _):
  """The same for members, with the month or the season."""
  text = years(summit, _)
  if summit.period in _NAMES and not goes_on(summit):
    return '%s %s' % (_(_NAMES[summit.period]), text)
  return text


def is_ahead(summit, today):
  """One that is coming, until its last day is over. Only of one that has its days."""
  return bool(summit.ends and summit.ends >= today)


def has_begun(summit, today):
  """From its first day on there are photos of it."""
  return not summit.starts or summit.starts <= today


###############################################################################
# The story: the photos of a summit in the order they were taken
###############################################################################
# With up to so many days from the first photo to the last they are shown day by
# day, and otherwise in one stream (Lipis, 2026-12-26). Only the photos say, so
# a summit that goes on over the years can be either.
FEW_DAYS = 10


def belongs(summit, day, today):
  """A photo's day can be right for this summit. A camera with the wrong date,
  or a scan of an old print, says a year that has nothing to do with it."""
  last = today.year if summit.ongoing else max(summit.year_end or 0, summit.year)
  # Into the next year: a winter ends in March, a New Year's Eve the day after.
  end = date(last + 1, 3, 31) if summit.period == 'winter' else date(last + 1, 1, 15)
  return date(summit.year, 1, 1) <= day <= min(end, today + timedelta(days=1))


# A photo goes to the day of `days` it was taken on, or this close to: they get
# there before and leave after. Two can be only a week apart.
AROUND_DAYS = 3


def _nearest(held, day):
  near = min(held, key=lambda row: abs(row['day'] - day))
  return near if abs(near['day'] - day) <= timedelta(days=AROUND_DAYS) else None


def story(summit, photos, today, held=()):
  """[{'day', 'number', 'photos'}], first day first, or one of them with no day
  for a stream. `number` counts from the first day, unless it is the only one.
  When it was `held` many times (`days`), one for each time with photos instead,
  with that as `held`, and one for the rest of the photos.
  The photos that don't say when they were taken, or can't be right, come last.
  `photos` are pairs: the photo, and when it was taken or None."""
  dated, rest = [], []
  for photo in sorted(photos, key=lambda photo: photo.created):
    right = photo.taken and belongs(summit, photo.taken.date(), today)
    (dated if right else rest).append(photo)
  # One with only its day goes after those of that day with their hour.
  dated.sort(key=lambda photo: (photo.taken.date(), not photo.taken_hour, photo.taken))
  shots = [(photo, photo.taken) for photo in dated]
  rest = [(photo, None) for photo in rest]
  if held:
    chapters = [{'day': None, 'number': None, 'held': row, 'photos': []} for row in held]
    others = {'day': None, 'number': None, 'held': None, 'photos': []}
    for photo, taken in shots:
      row = _nearest(held, taken.date())
      chapter = chapters[held.index(row)] if row else others
      chapter['photos'].append((photo, taken))
    others['photos'] += rest
    return [chapter for chapter in chapters + [others] if chapter['photos']]
  if not shots:
    return [{'day': None, 'number': None, 'photos': rest}] if rest else []
  first, last = shots[0][1].date(), shots[-1][1].date()
  if (last - first).days >= FEW_DAYS:
    return [{'day': None, 'number': None, 'photos': shots + rest}]
  days = [
    {
      'day': day,
      'number': (day - first).days + 1 if last > first else None,
      'photos': list(group),
    }
    for day, group in itertools.groupby(shots, key=lambda shot: shot[1].date())
  ]
  return days + ([{'day': None, 'number': None, 'photos': rest}] if rest else [])


def in_a_row(count, most):
  """How many faces go in a row of the film's credits, as even as they can be:
  six are three and three, not five and one."""
  return math.ceil(count / math.ceil(count / most)) if count else 0


###############################################################################
# Where: the flag next to the name. ISO codes of flag-icons, with the
# country's name in its own language (as in countries.py). One that is in no
# single country can have the Olympic flag instead.
###############################################################################
COUNTRIES = [
  ('gr', 'Ελλάδα'),
  ('cy', 'Κύπρος'),
  ('al', 'Shqipëria'),
  ('at', 'Österreich'),
  ('be', 'België / Belgique'),
  ('ba', 'Bosna i Hercegovina'),
  ('bg', 'България'),
  ('ca', 'Canada'),
  ('cz', 'Česko'),
  ('dk', 'Danmark'),
  ('de', 'Deutschland'),
  ('ee', 'Eesti'),
  ('es', 'España'),
  ('fr', 'France'),
  ('hr', 'Hrvatska'),
  ('ie', 'Ireland'),
  ('is', 'Ísland'),
  ('it', 'Italia'),
  ('lv', 'Latvija'),
  ('lt', 'Lietuva'),
  ('hu', 'Magyarország'),
  ('mt', 'Malta'),
  ('me', 'Crna Gora'),
  ('nl', 'Nederland'),
  ('jp', '日本'),
  ('no', 'Norge'),
  ('pl', 'Polska'),
  ('pt', 'Portugal'),
  ('ro', 'România'),
  ('ch', 'Schweiz'),
  ('mk', 'Северна Македонија'),
  ('si', 'Slovenija'),
  ('sk', 'Slovensko'),
  ('rs', 'Србија'),
  ('fi', 'Suomi'),
  ('se', 'Sverige'),
  ('tr', 'Türkiye'),
  ('gb', 'United Kingdom'),
  ('us', 'United States'),
  ('olympic', 'Olympic flag'),
]


###############################################################################
# The days: one that goes on over the years can say each time it was held, a line
# for each: the date, maybe a country, and a name. "2021-10-17 it Rome".
###############################################################################
def days(lines):
  """[{'day', 'country', 'name'}], first day first. ValueError with the line
  that isn't right."""
  rows = []
  for line in lines:
    day, _, name = line.strip().partition(' ')
    country, _, rest = name.strip().partition(' ')
    if country not in dict(COUNTRIES):
      country, rest = '', name
    try:
      rows.append({'day': date.fromisoformat(day), 'country': country, 'name': rest.strip()})
    except ValueError:
      raise ValueError(line.strip()) from None
    if not rest.strip():
      raise ValueError(line.strip())
  return sorted(rows, key=lambda row: row['day'])


###############################################################################
# The map: static/img/summits/europe.svg, cropped to where the pins are.
###############################################################################
# The edges of the drawing, in degrees. bin/summits_map.mjs draws it with the
# same ones.
WEST, EAST, SOUTH, NORTH = -25, 45, 33, 71
# The crop keeps its shape between these (width / height), so it sits well
# beside the cards and on a phone, and is never closer than SPAN degrees.
NARROWEST, WIDEST = 0.75, 1.1
SPAN = 14.0
# Room around the outermost pins, for their names: left, top, right, bottom.
ROOM = (3.0, 2.0, 4.5, 2.0)


def _mercator(lat):
  return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


WIDTH = EAST - WEST
HEIGHT = _mercator(NORTH) - _mercator(SOUTH)


def on_map(summit):
  return (
    summit.lat is not None
    and summit.lon is not None
    and WEST <= summit.lon <= EAST
    and SOUTH <= summit.lat <= NORTH
  )


def _stretch(low, high, size, limit):
  """low..high grown to `size` around its middle, inside 0..limit."""
  size = min(max(size, high - low), limit)
  low = (low + high - size) / 2
  low = min(max(0, low), limit - size)
  return low, low + size


def crop(spots):
  """(left, top, width, height) of the part of the drawing that holds every
  spot (x, y), in degrees of longitude from its top left corner."""
  xs, ys = [x for x, _ in spots], [y for _, y in spots]
  left, right = max(0, min(xs) - ROOM[0]), min(WIDTH, max(xs) + ROOM[2])
  top, bottom = max(0, min(ys) - ROOM[1]), min(HEIGHT, max(ys) + ROOM[3])
  left, right = _stretch(left, right, SPAN, WIDTH)
  top, bottom = _stretch(top, bottom, SPAN, HEIGHT)
  left, right = _stretch(left, right, (bottom - top) * NARROWEST, WIDTH)
  top, bottom = _stretch(top, bottom, (right - left) / WIDEST, HEIGHT)
  return left, top, right - left, bottom - top


# Names are placed for a map this wide, in pixels; on a phone they hide.
DRAWN = 520
LETTER, LINE, PIN = 7.4, 18, 9


def _box(side, x, y, wide):
  if side == 'right':
    return x + PIN, y - LINE / 2, x + PIN + wide, y + LINE / 2
  if side == 'left':
    return x - PIN - wide, y - LINE / 2, x - PIN, y + LINE / 2
  if side == 'top':
    return x - wide / 2, y - PIN - LINE, x + wide / 2, y - PIN
  return x - wide / 2, y + PIN, x + wide / 2, y + PIN + LINE


def _overlap(a, b):
  wide = min(a[2], b[2]) - max(a[0], b[0])
  tall = min(a[3], b[3]) - max(a[1], b[1])
  return max(0, wide) * max(0, tall)


def _sides(spots, names, high):
  """Which side of its pin every name goes to: the first where it covers no
  pin, no other name and stays on the map, else where it covers least."""
  pins = [(x - PIN / 2, y - PIN / 2, x + PIN / 2, y + PIN / 2) for x, y in spots]
  taken, sides = [], []
  for i, ((x, y), name) in enumerate(zip(spots, names)):
    wide = len(name) * LETTER + 8
    best = None
    for side in ('right', 'left', 'top', 'bottom'):
      box = _box(side, x, y, wide)
      inside = _overlap(box, (0, 0, DRAWN, high))
      cost = (box[2] - box[0]) * (box[3] - box[1]) - inside
      cost += sum(_overlap(box, other) for other in taken)
      cost += sum(_overlap(box, pin) for j, pin in enumerate(pins) if j != i)
      if best is None or cost < best[0] - 0.01:
        best = (cost, side, box)
    sides.append(best[1])
    taken.append(best[2])
  return sides


def chart(summits, names):
  """The map: how the drawing is cropped, in % of the frame, the pins on it,
  and the summits that are too far for it. None with nothing to pin.
  `names`: what each summit is called on it."""
  here = [(summit, name) for summit, name in zip(summits, names) if on_map(summit)]
  far = [
    summit
    for summit in summits
    if summit.lat is not None and summit.lon is not None and not on_map(summit)
  ]
  if not here:
    return None
  spots = [(s.lon - WEST, _mercator(NORTH) - _mercator(s.lat)) for s, _ in here]
  left, top, width, height = crop(spots)
  scale = DRAWN / width
  drawn = [((x - left) * scale, (y - top) * scale) for x, y in spots]
  sides = _sides(drawn, [name for _, name in here], height * scale)
  return {
    'ratio': round(width / height, 4),
    'width': round(100 * WIDTH / width, 3),
    'left': round(-100 * left / width, 3),
    'top': round(-100 * top / height, 3),
    'pins': [
      {
        'summit': summit,
        'name': name,
        'x': round(100 * (x - left) / width, 2),
        'y': round(100 * (y - top) / height, 2),
        'side': side,
      }
      for (summit, name), (x, y), side in zip(here, spots, sides)
    ],
    'far': far,
  }
