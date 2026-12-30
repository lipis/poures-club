"""The story picture of the hidden page /42195/ (my_runs.py): tall, 1080x1920 (9:16), the
size of an Instagram story, like the one of a match (match_story.py).

runs_story() is all of it: every route on one map, whose they are, what they add up
to, and at the bottom a race that they are proud of, with its route in gold. The ones of
the page of road.py are in road_story.py.

Nothing here knows whose they are: control/my_runs.py hands in the words, already in the
reader's language. As on the other story, everything that says something stays between
SAFE_TOP and SAFE_BOTTOM. They are JPEGs, as so many thin lines make a PNG too big to
keep.
"""

import io

from PIL import Image
from PIL import ImageDraw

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
SHARP = 2  # drawn at twice the size, for smooth lines (road_story.py)

# Where the box of the map goes: left, top, width, height.
MAP = 50, 380, WIDTH - 100, 540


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


def _lights(ground, layers, box, place, stops):
  """A picture with every route on that ground, as light: layers and box as
  og_image.routes_card() has them. place: where the box of the map goes (left, top, width,
  height). stops: as _shade() has them, for the lines to step back behind the words."""
  glow = Image.radial_gradient('L').resize((2200, 2600), Image.BICUBIC)
  glow = glow.crop((1100 - WIDTH // 2, 1300 - 640, 1100 + WIDTH // 2, 1300 - 640 + HEIGHT))
  img = Image.composite(
    Image.new('RGB', glow.size, NIGHT), Image.new('RGB', glow.size, ground), glow
  )
  size = WIDTH, stops[-1][0] + 200
  light = og_image.routes_light(layers, box, size, place)
  light = Image.composite(light, Image.new('RGB', size), _shade(size, stops))
  img.paste(og_image.shine(img.crop((0, 0, *size)), light), (0, 0))
  return img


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
  race=None,
  brand='',
  link='',
):
  """JPEG bytes. layers and box: as og_image.routes_card() has them, and so are the
  words. race: {route, time, name, label}."""
  # With nothing to show off with the rest goes down there.
  down = 0 if race else 250
  end = 1010 + down
  left, top, wide, tall = MAP
  # The words are on the top and on the bottom of the map.
  stops = [(200, 255), (260, 70), (330, 70), (390, 255), (end - 190, 255), (end, 0)]
  img = _lights(og_image.EMBER, layers, box, (left, top, wide, tall + down), stops)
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
  img.alpha_composite(over)
  return _jpeg(img)
