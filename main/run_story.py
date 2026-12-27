"""The story pictures of the two hidden pages, /42195/ and the one of road.py (my_runs.py and
road.py): tall, 1080x1920 (9:16), the size of an Instagram story, like the one of a
match (match_story.py).

runs_story() is all of it: every route on one map, whose they are, what they add up
to, and at the bottom what they are proud of. That is a race, with its route in gold,
or the mountains, one behind the other.

trip_story() is one journey by bike: the map with the land around it, and under it
every day from the side, all at the same scale.

Nothing here knows whose they are: control/my_runs.py and control/road.py hand in the
words, already in the reader's language. As on the other story, everything that says
something stays between SAFE_TOP and SAFE_BOTTOM. They are JPEGs, as so many thin
lines make a PNG too big to keep.
"""

import io
import math

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFilter

import og_image

from match_story import HEIGHT
from match_story import PAD
from match_story import SAFE_BOTTOM
from match_story import SAFE_TOP
from match_story import WIDTH

WHITE = og_image.WHITE
ASH = og_image.ASH
NIGHT = og_image.NIGHT
GOLD = (255, 212, 59)  # oc-yellow-4
SHARP = 2  # drawn at twice the size, for smooth lines

# The colours of a trip, those of the page (road.css).
SEA = (17, 72, 119)  # oc-blue-9 with some black
LAND = (45, 60, 78)  # oc-gray-8 with some oc-blue-9
DEEP = (10, 42, 72)  # oc-blue-9 with more black, under the days
DAYS = (59, 201, 219), (255, 212, 59)  # oc-cyan-4 and oc-yellow-4, in turns

# Where the box of the map goes: left, top, width, height.
MAP = 50, 380, WIDTH - 100, 540
TRIP_MAP = 100, 780, WIDTH - 200
TRIP_TALL = 150, 400  # how tall the road of a trip may be on it


def _shade(size, stops):
  """A mask that goes from one value to the next down the picture: stops are
  [(y, value)]."""
  column = Image.new('L', (1, size[1]))
  values = []
  for y in range(size[1]):
    after = next((i for i, (at, _) in enumerate(stops) if at > y), len(stops))
    if after in (0, len(stops)):
      values.append(stops[min(after, len(stops) - 1)][1])
      continue
    (y1, one), (y2, two) = stops[after - 1], stops[after]
    values.append(round(one + (two - one) * (y - y1) / (y2 - y1)))
  column.putdata(values)
  return column.resize(size)


def _jpeg(img):
  out = io.BytesIO()
  img.convert('RGB').save(out, 'JPEG', quality=90, subsampling=0, optimize=True)
  return out.getvalue()


def _top(img, draw, brand, link):
  """The logo and the name on the left, the address on the right."""
  img.alpha_composite(og_image._logo(72), (PAD, SAFE_TOP))
  middle = SAFE_TOP + 36
  draw.text((PAD + 90, middle), brand, font=og_image._font('bold', 38), fill=WHITE, anchor='lm')
  draw.text((WIDTH - PAD, middle), link, font=og_image._font('bold', 34), fill=WHITE, anchor='rm')


def _number(draw, y, big, unit, size=200):
  """The number of it all, standing on y."""
  small = og_image._font('medium', size // 3)
  room = WIDTH - PAD * 2 - draw.textlength(unit, font=small) - 18
  text, font = og_image._fit(draw, big, 'bold', size, room)
  draw.text((PAD - 8, y), text, font=font, fill=WHITE, anchor='ls')
  x = PAD - 8 + draw.textlength(text, font=font) + 18
  draw.text((x, y), unit, font=small, fill=WHITE, anchor='ls')


def _stats(draw, y, stats):
  """Up to three numbers next to each other, each with its word under it."""
  wide = (WIDTH - PAD * 2) / len(stats)
  for index, (label, value) in enumerate(stats):
    x = PAD + index * wide
    text, font = og_image._fit(draw, value, 'bold', 60, wide - 24)
    draw.text((x, y), text, font=font, fill=WHITE, anchor='lt')
    text, font = og_image._fit(draw, label, 'medium', 30, wide - 24, min_size=22)
    draw.text((x, y + 60), text, font=font, fill=ASH, anchor='lt')


def _race(img, draw, top, race):
  """One race: its route in gold, how long it took and which one it was."""
  size = SAFE_BOTTOM - top
  lats, lons = [lat for lat, _ in race['route']], [lon for _, lon in race['route']]
  box = min(lats), min(lons), max(lats), max(lons)
  edge = 16
  route = og_image.routes_light(
    [([race['route']], GOLD, 1)], box, (size, size), (edge, edge, size - 2 * edge, size - 2 * edge)
  )
  place = WIDTH - PAD - size, top
  part = img.crop((*place, place[0] + size, place[1] + size)).convert('RGB')
  img.paste(og_image.shine(part, route), place)
  room = WIDTH - PAD * 2 - size - 30
  middle = top + size // 2
  text, font = og_image._fit(draw, race['label'], 'bold', 34, room, min_size=24)
  draw.text((PAD, middle - 62), text, font=font, fill=WHITE, anchor='ls')
  text, font = og_image._fit(draw, race['time'], 'bold', 130, room)
  draw.text((PAD - 4, middle + 50), text, font=font, fill=GOLD, anchor='ls')
  text, font = og_image._fit(draw, race['name'], 'medium', 34, room, min_size=24)
  draw.text((PAD, middle + 76), text, font=font, fill=ASH, anchor='lt')


def _ridge(pen, road, scale, place, fill, line, width, close=None):
  """One road from the side, standing on the bottom of its place (left, top,
  width, height): road is [[metres, height]], scale (the lowest, pixels a
  metre)."""
  left, top, wide, tall = place
  low, up = scale
  start, end = road[0][0], road[-1][0]
  spots = [
    (left + wide * (at - start) / ((end - start) or 1), top + tall - (height - low) * up)
    for at, height in road
  ]
  floor = close or top + tall
  pen.polygon([(left, floor), *spots, (left + wide, floor)], fill=fill)
  pen.line(spots, fill=line, width=width, joint='curve')


def _hills(img, top, hills, ground, line):
  """The mountains from the side, one behind the other down to the very end of the
  picture, the first ones at the back. Each stands on its lowest spot."""
  sharp = SHARP
  size = WIDTH, HEIGHT - top
  layer = Image.new('RGBA', (size[0] * sharp, size[1] * sharp), (0, 0, 0, 0))
  pen = ImageDraw.Draw(layer)
  most = max(max(up for _, up in road) - min(up for _, up in road) for road in hills) or 1
  tall = 190
  step = (size[1] - tall) / max(len(hills) - 1, 1)
  mix = lambda share: tuple(round(a + (b - a) * share) for a, b in zip(ground, line))
  for index, road in enumerate(hills):
    # Nearer is brighter.
    near = index / max(len(hills) - 1, 1)
    place = [-4 * sharp, step * index * sharp, (WIDTH + 8) * sharp, tall * sharp]
    scale = min(up for _, up in road), tall * sharp / most
    _ridge(pen, road, scale, place, ground, mix(0.35 + 0.65 * near), 2 * sharp + 1, layer.height)
  img.alpha_composite(layer.reduce(sharp), (0, top))


def runs_story(
  layers,
  box,
  name,
  big,
  unit,
  line,
  stats,
  photo=None,
  founder=False,
  ground=og_image.EMBER,
  race=None,
  hills=None,
  hills_line='',
  brand='',
  link='',
):
  """JPEG bytes. layers and box: as og_image.routes_card() has them, and so are the
  words. race: {route, time, name, label}. hills: roads, lists of [metres, height],
  the first at the back, with a line of words over them."""
  # With nothing to show off with the rest goes down there.
  down = 0 if race or hills else 250
  end = 1010 + down
  glow = Image.radial_gradient('L').resize((2200, 2600), Image.BICUBIC)
  glow = glow.crop((1100 - WIDTH // 2, 1300 - 640, 1100 + WIDTH // 2, 1300 - 640 + HEIGHT))
  img = Image.composite(
    Image.new('RGB', glow.size, NIGHT), Image.new('RGB', glow.size, ground), glow
  )
  left, top, wide, tall = MAP
  size = WIDTH, end + 200
  light = og_image.routes_light(layers, box, size, (left, top, wide, tall + down))
  # The lines step back behind the words, on the top and on the bottom.
  shade = _shade(size, [(200, 255), (260, 70), (330, 70), (390, 255), (end - 190, 255), (end, 0)])
  light = Image.composite(light, Image.new('RGB', size), shade)
  img.paste(og_image.shine(img.crop((0, 0, *size)), light), (0, 0))
  img = img.convert('RGBA')

  over = Image.new('RGBA', img.size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(over)
  _top(img, draw, brand, link)
  face, y = 104, end - 110
  img.alpha_composite(og_image.avatar(face, photo, name), (PAD, y))
  if founder:
    og_image._founder_mark(img, 34, PAD + 5, y + 5)
  text, font = og_image._fit(draw, name, 'bold', 56, WIDTH - PAD * 2 - face - 26)
  draw.text((PAD + face + 26, y + face // 2), text, font=font, fill=WHITE, anchor='lm')
  _number(draw, end + 168, big, unit)
  text, font = og_image._fit(draw, line, 'medium', 38, WIDTH - PAD * 2, min_size=26)
  draw.text((PAD, end + 212), text, font=font, fill=ASH, anchor='lt')
  _stats(draw, end + 290, stats)
  if race:
    _race(img, draw, 1430, race)
  if hills:
    _hills(img, 1470, hills, tuple(round(c * 0.55) for c in ground), (56, 217, 169))
    text, font = og_image._fit(draw, hills_line, 'bold', 34, WIDTH - PAD * 2, min_size=24)
    draw.text((PAD, 1440), text, font=font, fill=WHITE, anchor='lt')
  img.alpha_composite(over)
  return _jpeg(img)


def _trip_map(routes, land):
  """The road of a journey on the land it went through, with a dot where each day
  ended: (the picture, where the road ends in it, down)."""
  sharp = SHARP
  points = [point for route in routes for point in route]
  lats, lons = [lat for lat, _ in points], [lon for _, lon in points]
  south, north, west, east = min(lats), max(lats), min(lons), max(lons)
  squeeze = math.cos(math.radians((south + north) / 2))
  left, top, wide = TRIP_MAP
  zoom = wide / ((east - west) * squeeze or 1e-9)
  tall = min(max((north - south) * zoom, TRIP_TALL[0]), TRIP_TALL[1])
  zoom = min(zoom, tall / (north - south or 1e-9))
  size = WIDTH, round(top + tall + 140)
  x0 = left + wide / 2 - (west + east) / 2 * squeeze * zoom
  y0 = top + tall / 2 + (south + north) / 2 * zoom
  spot = lambda point: (
    (x0 + point[1] * squeeze * zoom) * sharp,
    (y0 - point[0] * zoom) * sharp,
  )
  img = Image.new('RGB', (size[0] * sharp, size[1] * sharp), SEA)
  pen = ImageDraw.Draw(img)
  for ring in land:
    if len(ring) > 2:
      pen.polygon([spot(point) for point in ring], fill=LAND)
  glow = Image.new('L', img.size)
  shine = ImageDraw.Draw(glow)
  for route in routes:
    shine.line([spot(point) for point in route], fill=120, width=22 * sharp, joint='curve')
  # A blur this wide shows no pixels, so it is done on a small one.
  glow = glow.reduce(4).filter(ImageFilter.GaussianBlur(5)).resize(img.size, Image.BICUBIC)
  img.paste(Image.new('RGB', img.size, (0, 0, 0)), (0, 0), glow)
  for index, route in enumerate(routes):
    pen.line([spot(point) for point in route], fill=DAYS[index % 2], width=6 * sharp, joint='curve')
  for x, y in [spot(routes[0][0])] + [spot(route[-1]) for route in routes]:
    side = 9 * sharp
    pen.rounded_rectangle([x - side, y - side, x + side, y + side], 6 * sharp, fill=WHITE)
  return img.reduce(sharp), round(top + tall)


def _days(img, draw, top, legs, unit):
  """Every day from the side with where it ended: down one column, or next to each
  other for the way there and the way back."""
  roads = [day['road'] for leg in legs for day in leg if len(day['road']) > 1]
  high = max((up for road in roads for _, up in road), default=1)
  gap = 44
  columns = legs if len(legs) == 2 else [[day for leg in legs for day in leg]]
  wide = (WIDTH - PAD * 2 - gap * (len(columns) - 1)) / len(columns)
  row = min((SAFE_BOTTOM - top) / max(len(leg) for leg in columns), 110)
  tall = row * 1.25  # a mountain may stand in front of the day before
  sharp = SHARP
  layer = Image.new('RGBA', (WIDTH * sharp, HEIGHT * sharp), (0, 0, 0, 0))
  pen = ImageDraw.Draw(layer)
  number = 0
  for column, leg in enumerate(columns):
    x = PAD + column * (wide + gap)
    for index, day in enumerate(leg):
      floor = top + row * (index + 1)
      colour = DAYS[number % 2]
      number += 1
      if len(day['road']) > 1:
        place = [value * sharp for value in (x, floor - tall, wide, tall)]
        fill = tuple(round(a + (b - a) * 0.3) for a, b in zip(DEEP, colour))
        _ridge(pen, day['road'], (0, tall * sharp / high), place, fill, colour, 5)
      # Off the mountain behind them.
      edge = {'stroke_width': 5, 'stroke_fill': DEEP}
      size = 34 if len(columns) == 1 else 30
      small = og_image._font('medium', size)
      km = '%s %s' % (day['km'], unit)
      y = floor - 14
      draw.text((x + wide - 6, y), km, font=small, fill=WHITE, anchor='rs', **edge)
      room = wide - draw.textlength(km, font=small) - 70
      count = og_image._font('bold', size)
      draw.text((x + 6, y), str(number), font=count, fill=colour, anchor='ls', **edge)
      text, font = og_image._fit(draw, day['stop'], 'bold', size, room, min_size=22)
      draw.text((x + 56, y), text, font=font, fill=WHITE, anchor='ls', **edge)
  img.alpha_composite(layer.reduce(sharp))


def trip_story(
  routes,
  land,
  legs,
  title,
  big,
  unit,
  lines,
  name,
  photo=None,
  founder=False,
  brand='',
  link='',
):
  """JPEG bytes of a journey by bike. routes: the road of each day, lists of (lat,
  lon). land: the coasts, the same. legs: the days, {stop, km, road}, in the parts of
  the journey. title: from where to where. lines: two, how it was and when."""
  img = Image.new('RGB', (WIDTH, HEIGHT), DEEP)
  picture, end = _trip_map(routes, land)
  # The map comes out of the dark under the words and goes back into it.
  size = picture.size
  img.paste(
    picture, (0, 0), _shade(size, [(640, 0), (780, 255), (end + 30, 255), (size[1] - 10, 0)])
  )
  img = img.convert('RGBA')
  over = Image.new('RGBA', img.size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(over)
  _top(img, draw, brand, link)
  text, font = og_image._fit(draw, title, 'bold', 64, WIDTH - PAD * 2, min_size=32)
  draw.text((PAD, 430), text, font=font, fill=WHITE, anchor='ls')
  _number(draw, 595, big, unit, 190)
  # Who it was, on the right.
  face = 130
  x, y = WIDTH - PAD - face, 466
  img.alpha_composite(og_image.avatar(face, photo, name), (x, y))
  if founder:
    og_image._founder_mark(img, 40, x + 6, y + 6)
  text, font = og_image._fit(draw, name, 'bold', 34, 300, min_size=24)
  draw.text((WIDTH - PAD, 640), text, font=font, fill=WHITE, anchor='rt')
  room = WIDTH - PAD * 2 - draw.textlength(text, font=font) - 30
  for index, line in enumerate(lines):
    text, font = og_image._fit(draw, line, 'medium', 34, room, min_size=24)
    draw.text((PAD, 640 + 46 * index), text, font=font, fill=WHITE, anchor='lt')
  _days(img, draw, end + 90, legs, unit)
  img.alpha_composite(over)
  return _jpeg(img)
