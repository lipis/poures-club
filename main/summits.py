"""The summits of the Poures (/summits/, issue 234): the trips of the crew,
never called trips (Lipis: "use the word summit everywhere").

Everyone sees where and in which year, and the one photo a founder made the
cover. The month, who was there, the story and the other photos are for
signed-in members (control/summit.py).

Plain module: no App Engine imports. Greek source text with English in
i18n.EN.
"""

import collections
import math

# What we knew when the page opened, as Lipis told it. They become
# model.Summit once (migrate.py); from then on founders and admins change
# them on the site, and nothing here is read again.
Seed = collections.namedtuple(
  'Seed', 'id name country lat lon year period place year_end ongoing founding'
)


def _seed(id, name, country, lat, lon, year, period='', **more):
  rest = {'place': '', 'year_end': None, 'ongoing': False, 'founding': False, **more}
  return Seed(id, name, country, lat, lon, year, period, **rest)


SEEDS = [
  _seed('paros', 'Πάρος', 'gr', 37.085, 25.150, 2001),
  _seed('arachova', 'Αράχωβα', 'gr', 38.481, 22.585, 2002, 'winter', founding=True),
  _seed('mykonos', 'Μύκονος', 'gr', 37.446, 25.329, 2003, 'summer'),
  _seed('sofia', 'Σόφια', 'bg', 42.698, 23.322, 2005),
  _seed('copenhagen', 'Κοπεγχάγη', 'dk', 55.676, 12.568, 2006, ongoing=True),
  _seed(
    'support-greece-2012',
    'Support Greece',
    'gr',
    40.152,
    23.913,
    2012,
    '7',
    place='Κάμπινγκ Αρμενιστής, Χαλκιδική',
  ),
  _seed('amsterdam', 'Άμστερνταμ', 'nl', 52.373, 4.892, 2013),
  _seed(
    'google-io',
    'Google I/O',
    'us',
    37.427,
    -122.081,
    2014,
    place='San Francisco και Mountain View',
    year_end=2017,
  ),
  _seed('budapest', 'Βουδαπέστη', 'hu', 47.498, 19.040, 2017),
  _seed('belgrade', 'Βελιγράδι', 'rs', 44.787, 20.457, 2018),
  _seed('bratislava', 'Μπρατισλάβα', 'sk', 48.149, 17.107, 2024),
  _seed('prague', 'Πράγα', 'cz', 50.076, 14.438, 2025),
  _seed('berlin', 'Βερολίνο', 'de', 52.520, 13.405, 2026),
]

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
  return summit.year, _ORDER.get(summit.period, 6.5), summit.name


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


def when(summit, _):
  """The same for members, with the month or the season."""
  text = years(summit, _)
  spans = summit.ongoing or (summit.year_end and summit.year_end > summit.year)
  if summit.period in _NAMES and not spans:
    return '%s %s' % (_(_NAMES[summit.period]), text)
  return text


###############################################################################
# Where: the flag next to the name. ISO codes of flag-icons, with the
# country's name in its own language (as in countries.py).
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
]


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
