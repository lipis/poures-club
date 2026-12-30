"""The T-shirts of the summits: each of them has its own, with where it was and when.

There are a few styles to pick from (STYLES). Two are for every summit: a mountain that rocks, and
the real mountains round the place, line by line (terrain.py). The others come with the clubs of
whoever goes, those that most of them are in first: a king of spades for poker, a poster for tennis.
The founding summit has one that is only its own, and no other.

What is the same on every shirt of a style was drawn once and is in og/summit_shirts/
(og/README.md says how). The rest is put on it here, so a new summit has its shirts as soon as it
has a name, and one that is still being voted for has them with whatever is ahead.

A sheet is what a print shop gets: 28 centimetres wide, with one byte a pixel, the number of an ink
(INKS) or 0 where the shirt shows. Its edges are hard, because ink is there or it isn't. As in
tour_shirt.py all is counted in tenths of a millimetre, and what is worn is worn in the file too.
file() is that sheet, photo() the shirt with it on, and close() the print from up close.

No App Engine in here, and nothing about who may see one: that is control/summit_shirts.py."""

import collections
import datetime
import functools
import io
import json
import math
import os
import random
import re

from PIL import Image, ImageChops, ImageDraw

import clubs
from greek import capitals
import og_image
from og_image import said
import tour_shirt
from tour_shirt import DOT, DPI, WIDE

HERE = os.path.join(og_image.ASSETS, 'summit_shirts')
VERSION = 1  # one more when a design changes, or phones keep the picture that they have

# The inks, by their number in the palette of every sheet. 0 is none.
NONE, BONE, ORANGE, RED, DARK, SUN, LEAF = range(7)
INKS = {
  BONE: (234, 223, 198),
  ORANGE: (226, 150, 74),
  RED: (201, 81, 48),
  DARK: (29, 74, 58),
  SUN: (237, 180, 65),
  LEAF: (79, 138, 91),
}
# The shirts that they go on, with their colour from up close.
Cloth = collections.namedtuple('Cloth', 'name colour')
CLOTHS = {
  'black': Cloth('Μαύρο', (38, 38, 42)),
  'green': Cloth('Κυπαρισσί', (28, 66, 52)),
  'cream': Cloth('Εκρού', (231, 219, 193)),
  'navy': Cloth('Σκούρο μπλε', (31, 43, 72)),
}

SIZES = ('S', 'M', 'L', 'XL', 'XXL', '3XL')
TO_PRINT = datetime.timedelta(weeks=3)  # from the last day to ask for one to the summit
MOST = 6  # styles to pick from
CLOSE = 1000, 1400  # pixels of the print from up close

# What a shirt says. when is the days or the season in English, and people how many were there.
Trip = collections.namedtuple('Trip', 'name when year lat lon people')
Style = collections.namedtuple('Style', 'name club cloth draw')


###############################################################################
# The sheet
###############################################################################
HARD = [255 * (level > 127) for level in range(256)]


@functools.cache
def _font(name):
  """The letters, and how tall a capital of them is."""
  font = og_image._font(name, 1000)
  return font, -font.getbbox('H', anchor='ls')[1]


def _wide(name, text, spread=0):
  """How wide it is, in capitals. spread: what is left between two letters, in capitals too."""
  font, tall = _font(name)
  if spread:
    return sum(map(font.getlength, text)) / tall + spread * (len(text) - 1)
  left, _, right, _ = font.getbbox(text, anchor='ls')
  return (right - left) / tall


def _dots(size, pitch, tone):
  """A mask with round dots in rows, that get bigger where tone() of how far down it is, both from
  0 to 1, says so."""
  mask = Image.new('L', size)
  draw = ImageDraw.Draw(mask)
  half = pitch / math.sqrt(2)
  for row in range(int(size[1] / half) + 2):
    y = row * half
    radius = pitch * 0.74 * math.sqrt(max(0, min(1, tone(y / size[1]))))
    if radius > 0.12 * pitch:
      for column in range(int(size[0] / half / 2) + 2):
        x = (2 * column + row % 2) * half
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)
  return mask


def _bent(mask, over, under, step=16):
  """The mask between two lines: over() and under() of how far across it is, from 0 to 1, say how
  many pixels down its top and its bottom go."""
  wide, tall = mask.size
  deep = math.ceil(max(under(part / 50) for part in range(51)))
  mesh = []
  for left in range(0, wide, step):
    right = min(wide, left + step)
    ends = []
    for x in (left, right):
      top, bottom = over(x / wide), under(x / wide)
      ends.append([(y - top) / (bottom - top) * tall for y in (0, deep)])
    (left_top, left_low), (right_top, right_low) = ends
    corners = left, left_top, left, left_low, right, right_low, right, right_top
    mesh.append(((left, 0, right, deep), corners))
  return mask.transform((wide, deep), Image.MESH, mesh, Image.BICUBIC)


def _climbing(mask, degrees):
  """The mask with its line going up to the right, and every letter still upright. Also how much
  further down the middle of it is."""
  slope = math.tan(math.radians(degrees))
  rise = slope * mask.width
  size = mask.width, mask.height + math.ceil(rise) + 4
  return mask.transform(size, Image.AFFINE, (1, 0, 0, slope, 1, -rise), Image.BICUBIC), rise / 2


def _split(text, most):
  """A name on one line, or on two that are as even as they can be when it has more letters."""
  words = text.split(' ')
  if len(text) <= most or len(words) == 1:
    return [text]
  halves = [(' '.join(words[:at]), ' '.join(words[at:])) for at in range(1, len(words))]
  return list(min(halves, key=lambda lines: max(map(len, lines))))


def _stacked(masks):
  """All of them on one mask, each in the middle and as far down as it says: [(mask, y)]."""
  wide = max(mask.width for mask, _ in masks)
  whole = Image.new('L', (wide, max(round(y) + mask.height for mask, y in masks)))
  for mask, y in masks:
    whole.paste(255, ((wide - mask.width) // 2, round(y)), mask)
  return whole


class Sheet:
  """dot: pixels to a tenth of a millimetre. Whatever is not a mask is in those."""

  def __init__(self, tall, dot, drawn=None):
    self.dot = dot
    self.image = Image.new('P', (round(WIDE * dot), round(tall * dot)))
    if drawn:
      self.image.paste(self.drawn(drawn))

  def drawn(self, name):
    """What is the same on every shirt of the style, as wide as the sheet."""
    image = Image.open(os.path.join(HERE, name + '.png'))
    wide = self.image.width
    if image.width == wide:
      return image
    return image.resize((wide, round(image.height * wide / image.width)), Image.NEAREST)

  def put(self, ink, mask, x, y):
    """x and y are in pixels, as the masks are."""
    self.image.paste(ink, (round(x), round(y)), mask.point(HARD))

  def bar(self, ink, left, top, right, bottom):
    box = [side * self.dot for side in (left, top, right, bottom)]
    ImageDraw.Draw(self.image).rectangle(box, fill=ink)

  def letters(self, font, text, size, spread=0, stroke=0, room=60):
    """A mask of them, and how far down it they stand, in pixels. size is how tall a capital is."""
    letters, tall = _font(font)
    letters = letters.font_variant(size=size / tall * 1000 * self.dot)
    left, top, right, bottom = letters.getbbox(text, anchor='ls')
    each = [(0, text)]
    if spread:
      each, x = [], 0
      for letter in text:
        each.append((x, letter))
        x += letters.getlength(letter) + spread * size * self.dot
      left, right = 0, x - spread * size * self.dot
    room = round(room * self.dot)
    mask = Image.new('L', (int(right - left) + 2 * room, int(bottom - top) + 2 * room))
    draw = ImageDraw.Draw(mask)
    line = room - top
    for x, letter in each:
      at = room - left + x, line
      draw.text(at, letter, fill=255, font=letters, anchor='ls', stroke_width=stroke * self.dot)
    return mask, line

  def line(self, ink, font, text, y, size, spread=0, wide=WIDE):
    """A line in the middle, that stands on y and is never wider than that. How wide it is."""
    size = min(size, wide / _wide(font, text, spread))
    mask, down = self.letters(font, text, size, spread)
    self.put(ink, mask, (self.image.width - mask.width) / 2, y * self.dot - down)
    return _wide(font, text, spread) * size

  def crack(self, seed, top, level, only=None):
    """Takes the ink off where an old print has cracked, from there down: not in the same places on
    two shirts. The higher the level, the fewer they are. only: a mask of where it may."""
    worn = tour_shirt._worn().point([255 * (one >= level) for one in range(256)], 'L')
    luck = random.Random(seed)
    if luck.random() < 0.5:
      worn = worn.transpose(Image.FLIP_LEFT_RIGHT)
    # It is as tall as a list of nights: the same again, upside down, for the rest.
    gone = Image.new('L', (worn.width, worn.height * 2))
    gone.paste(worn)
    gone.paste(worn.transpose(Image.FLIP_TOP_BOTTOM), (0, worn.height))
    gone = ImageChops.offset(gone, luck.randrange(gone.width), 0)
    wide, tall = self.image.size
    top = round(top * self.dot)
    gone = gone.resize((wide, round(gone.height * wide / gone.width)), Image.BOX)
    gone = gone.crop((0, top, wide, tall)).point(HARD)
    if only:
      gone = ImageChops.multiply(gone, only.crop((0, top, wide, tall)))
    self.image.paste(NONE, (0, top), gone)


###############################################################################
# The styles
###############################################################################
def _rock(trip, dot, rows=None):
  """A mountain that is a hand with the horns up, and the name as a band would have it."""
  sheet = Sheet(3990, dot, 'rock')
  lines = _split(said('rock', trip.name).upper(), 11)
  most = 560 if len(lines) == 1 else 292
  sizes = [min(most, 2560 / _wide('rock', line)) for line in lines]
  high = lambda across: 1 - (2 * across - 1) ** 2

  def name(stroke):
    """All of it, and how far down its last line stands. The letters in the middle of the first
    are taller, but not by so much in a long one."""
    masks, down = [], 0
    for index, (line, size) in enumerate(zip(lines, sizes)):
      mask, base = sheet.letters('rock', line, size, stroke=stroke)
      room = mask.height
      arch = 0.05 if index else 0.24 * min(1, 5.5 / max(3, len(line)) + 0.35)
      mask = _bent(
        mask,
        lambda at, room=room, arch=arch: room * arch * high(at),
        lambda at, room=room: room * (1 + 0.05 * high(at)),
      )
      if index:
        down += (size + 62) * dot
      masks.append((mask, down - base))
    top = min(y for _, y in masks)
    return _stacked([(mask, y - top) for mask, y in masks]), down - top

  (body, line), (edge, _), (black, _) = (name(stroke) for stroke in (0, 15, 58))
  x, y = (sheet.image.width - body.width) / 2, 3452 * dot - line
  for down in range(0, 46, 6):
    sheet.put(NONE, black, x + down * dot, y + down * 1.05 * dot)
  for down in range(1, 46):
    sheet.put(RED, body, x + down * dot, y + down * 1.05 * dot)
  sheet.put(NONE, edge, x, y)
  sheet.put(BONE, body, x, y)
  _, top, _, bottom = body.getbbox()
  fade = Image.new('L', body.size)
  fade.paste(_dots((body.width, bottom - top), 30 * dot, lambda at: (at - 0.3) / 0.62), (0, top))
  sheet.put(ORANGE, ImageChops.multiply(fade, body), x, y)
  sheet.line(ORANGE, 'news', 'NO SLEEP TILL SUNDAY', 3722, 104, 0.24)
  sheet.line(BONE, 'news', trip.when.upper(), 3956, 178, 0.08, 2400)
  # The picture is worn already, so only what was put on it here.
  new = Image.new('L', sheet.image.size)
  new.paste(255, (round(x), round(y)), black.point(HARD))
  new.paste(255, (0, round(3560 * dot), *new.size))
  sheet.crack(trip.name, 2900, 1, new)
  return sheet


def _lines(trip, dot, rows):
  """The mountains round the place, one line behind the other, with a flag on the highest. rows is
  what terrain.ridges() gives."""
  left, right, top, gap, tall = 200, 2600, 790, 37, 540
  sheet = Sheet(3800, dot)
  draw = ImageDraw.Draw(sheet.image)
  many = len(rows[0])
  xs = [(left + (right - left) * at / (many - 1)) * dot for at in range(many)]
  half = 4.3 * dot
  for index, row in enumerate(rows):
    y = top + index * gap
    points = [(x, (y - up * tall) * dot) for x, up in zip(xs, row)]
    low = (y + 8) * dot
    draw.polygon([*points, (xs[-1], low), (xs[0], low)], fill=NONE)  # hides what is behind it
    draw.line(points, fill=BONE, width=round(2 * half), joint='curve')
    for x, y in (points[0], points[-1]):
      draw.ellipse((x - half, y - half, x + half, y + half), fill=BONE)
  # Only one that nothing is in front of: the higher a line is on the sheet, the further back.
  _, index, at = max(
    (up * tall - index * gap, index, at)
    for index, row in enumerate(rows)
    for at, up in enumerate(row)
  )
  x, y = xs[at] / dot, top + index * gap - rows[index][at] * tall
  sheet.bar(BONE, x - 4, y - 118, x + 4, y)
  flag = (x + 4, y - 118), (x + 92, y - 92), (x + 4, y - 62)
  draw.polygon([(x * dot, y * dot) for x, y in flag], fill=ORANGE)
  text = said('peaks', trip.name).upper()
  spread = 0.42 if len(text) < 9 else 0.24
  size = min(330, 2400 / _wide('peaks', text, spread))
  y = top + (len(rows) - 1) * gap + 190 + size
  sheet.line(BONE, 'peaks', text, y, size, spread)
  y += 174
  sheet.line(BONE, 'peaks-small', 'UNKNOWN POTATOES   ' + trip.when.upper(), y, 74, 0.52, 2500)
  y += 118
  sheet.line(BONE, 'peaks-small', _where(trip), y, 52, 0.6)
  sheet.image = sheet.image.crop((0, 0, sheet.image.width, round((y + 40) * dot)))
  return sheet


def _where(trip):
  """41°09′ N   8°38′ W"""
  return '   '.join(
    '%d°%02d′ %s' % (*divmod(int(abs(at) * 60), 60), sides[at < 0])
    for at, sides in ((trip.lat, 'NS'), (trip.lon, 'EW'))
  )


def _poker(trip, dot, rows=None):
  """The king of spades, the same whichever way it is held."""
  left, right, middle, foot = 262, 2538, 1716, 3354
  sheet = Sheet(3960, dot)
  half = Sheet(middle, dot, 'poker')
  text = said('cards', trip.name).upper()
  size = min(138, (right - left - 390) / _wide('cards', text, 0.06))
  half.line(NONE, 'cards', text, 1603 + size / 2, size, 0.06)
  sheet.image.paste(half.image)
  sheet.image.paste(half.image.transpose(Image.ROTATE_180), (0, half.image.height))
  y = foot + 62
  for line, size, ink in (
    ('WHAT HAPPENS IN ' + text, 150, BONE),
    ('STAYS IN ' + text, 172, ORANGE),
  ):
    size = min(size, (right - left) / _wide('cards', line))
    y += size
    sheet.line(ink, 'cards', line, y, size)
    y += 48
  y += 90
  beside = sheet.line(BONE, 'news', trip.when.upper(), y, 84, 0.26, 1900) / 2 + 50
  for down in (60, 23):
    sheet.bar(RED, left, y - down, WIDE / 2 - beside, y - down + 7)
    sheet.bar(RED, WIDE / 2 + beside, y - down, right, y - down + 7)
  sheet.crack(trip.name, foot + 20, 2)
  return sheet


def _tennis(trip, dot, rows=None):
  """The poster of an open that never took place, where the ball is the sun."""
  sheet = Sheet(3960, dot, 'tennis')
  lines = _split(said('poster', trip.name), 13)
  most = 590 if len(lines) == 1 else 330
  size = min(most, *(2380 / _wide('poster', line) for line in lines))

  def name(stroke):
    """All of it going up a little, and how far down the middle of its last line stands."""
    masks = []
    for index, line in enumerate(lines):
      mask, base = sheet.letters('poster', line, size, stroke=stroke, room=90)
      masks.append((mask, index * size * 1.16 * dot))
    mask, lower = _climbing(_stacked(masks), 5)
    return mask, masks[-1][1] + base + lower

  (body, line), (edge, _), (room, _) = (name(stroke) for stroke in (0, 17, 46))
  x, y = (sheet.image.width - body.width) / 2 - 24 * dot, 3270 * dot - line
  deep = 84
  for down in range(0, deep + 1, 7):
    sheet.put(NONE, room, x + down * 0.62 * dot, y + down * dot)
  for down in range(deep, 0, -1):
    ink = (RED, ORANGE, SUN)[(down - 1) * 3 // deep]
    sheet.put(ink, edge, x + down * 0.62 * dot, y + down * dot)
  sheet.put(NONE, edge, x, y)
  sheet.put(DARK, body, x, y)
  y = 3672
  beside = sheet.line(DARK, 'news', 'OPEN ' + trip.year.upper(), y, 210, 0.34, 2000) / 2 + 64
  for index, ink in enumerate((SUN, ORANGE, RED)):
    top = y - 196 + index * 72
    sheet.bar(ink, 120, top, WIDE / 2 - beside, top + 40)
    sheet.bar(ink, WIDE / 2 + beside, top, 2680, top + 40)
  line = 'GAME · SET · LUNCH'
  if trip.when.lower() != trip.year.lower():
    line += '    ' + trip.when.upper()
  sheet.line(RED, 'news', line, 3880, 104, 0.22, 2560)
  sheet.crack(trip.name, 3020, 2)
  return sheet


NUMBERS = 'NOBODY ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE'.split()


def _first(trip, dot, rows=None):
  """The arms of the club, with the potato that planted the flag."""
  sheet = Sheet(3640, dot, 'first')
  text = capitals(said('news', trip.name))
  size = min(226, 1800 / _wide('news', text, 0.09))
  mask, line = sheet.letters('news', text, size, 0.09)
  # The ribbon hangs down towards its ends, by 96 at 1028 from the middle, and the letters with it.
  low = lambda at: 96 * ((at - 0.5) * mask.width / dot / 1028) ** 2 * dot
  bent = _bent(mask, low, lambda at: low(at) + mask.height)
  sheet.put(NONE, bent, (sheet.image.width - mask.width) / 2, (2590 + size / 2) * dot - line)
  sheet.line(BONE, 'news', 'EST. ' + re.search(r'\d{4}', trip.year)[0], 2914, 92, 0.12)
  sheet.line(SUN, 'news', 'WHERE IT ALL STARTED', 3460, 138, 0.2, 2300)
  words = [trip.when] if trip.when.lower() != trip.year.lower() else []
  if trip.people > 1:
    words.append('ONE OF ' + (NUMBERS + [str(trip.people)])[min(trip.people, len(NUMBERS))])
  if words:
    sheet.line(BONE, 'news', ' · '.join(words).upper(), 3604, 88, 0.2, 2300)
  sheet.crack(trip.name, 3290, 2)
  return sheet


STYLES = {
  'rock': Style('Ροκ', None, 'black', _rock),
  'lines': Style('Βουνά', None, 'black', _lines),
  'poker': Style('Πόκερ', clubs.POKER, 'green', _poker),
  'tennis': Style('Τένις', clubs.TENNIS, 'cream', _tennis),
  'first': Style('Οικόσημο', None, 'navy', _first),
}
ON_MAP = ('lines',)  # they need to know what is around the place
FIRST = 'first'  # nobody picks it: the founding summit has it, and no other does


def cloth_of(style):
  return CLOTHS[STYLES[style].cloth]


def styles_for(theirs, on_map=True, founding=False, unheard=()):
  """What there is to pick from. theirs: the clubs of each one who goes. on_map: whether we know
  where it is. unheard: clubs that whoever looks doesn't know much of."""
  if founding:
    return [FIRST]
  many = collections.Counter(club for keys in theirs for club in set(keys) - set(unheard))
  picked = [key for key in ('rock', 'lines') if on_map or key not in ON_MAP]
  of_clubs = [key for key, style in STYLES.items() if many[style.club]]
  of_clubs.sort(key=lambda key: -many[STYLES[key].club])
  return (picked + of_clubs)[:MOST]


###############################################################################
# When
###############################################################################
def last_day(first):
  """To ask for one, so that there is time to print it before a summit that starts then."""
  return first - TO_PRINT


###############################################################################
# The file and the pictures
###############################################################################
def _palette(under):
  return [*under, *(level for ink in sorted(INKS) for level in INKS[ink])]


def _jpeg(image, quality):
  file = io.BytesIO()
  image.save(file, 'JPEG', quality=quality, optimize=True, progressive=True)
  return file.getvalue()


def file(style, trip, rows=None):
  """What is printed, for a print shop: a PNG."""
  image = STYLES[style].draw(trip, DOT, rows).image
  image.putpalette(_palette((0, 0, 0)))
  data = io.BytesIO()
  image.save(data, 'PNG', transparency=0, dpi=(DPI, DPI), bits=4)
  return data.getvalue()


def close(style, trip, rows=None):
  """The print from up close, on the colour of its shirt: a JPEG, as tall as a poster."""
  image = STYLES[style].draw(trip, 0.8, rows).image
  cloth = cloth_of(style).colour
  image.putpalette(_palette(cloth))
  inside = 860
  image = image.convert('RGB').resize(
    (inside, round(image.height * inside / image.width)), Image.LANCZOS
  )
  sheet = Image.new('RGB', CLOSE, cloth)
  sheet.paste(image, ((CLOSE[0] - inside) // 2, (CLOSE[1] - image.height) // 2))
  return _jpeg(sheet, 84)


def _picture(name):
  return Image.open(os.path.join(HERE, name + '.webp')).convert('RGB')


def photo(style, trip, rows=None):
  """The shirt with it on: a JPEG. light.webp is how light a print is on each part of the chest, and
  shirt.json which part of the print goes there."""
  with open(os.path.join(HERE, 'shirt.json')) as where:
    where = json.load(where)
  shirt, light = _picture(STYLES[style].cloth), _picture('light')
  image = STYLES[style].draw(trip, 0.42, rows).image
  image.putpalette(_palette((0, 0, 0)))
  small = round(WIDE * where['dot'])
  small = small, round(image.height * small / image.width)
  mesh = [(tuple(box), [at * where['dot'] for at in corners]) for box, corners in where['mesh']]
  worn = lambda part: part.resize(small, Image.BOX).transform(
    light.size, Image.MESH, mesh, Image.BICUBIC
  )
  # Where there is no ink it is black, so what is half on the edge of one has half of its light.
  ink = ImageChops.multiply(worn(image.convert('RGB')), light)
  inked = worn(image.point([0] + [255] * 255, 'L'))
  left, top = where['at']
  box = left, top, left + light.width, top + light.height
  bare = Image.merge('RGB', [ImageChops.invert(inked)] * 3)
  shirt.paste(ImageChops.add(ink, ImageChops.multiply(shirt.crop(box), bare)), box)
  return _jpeg(shirt, 88)
