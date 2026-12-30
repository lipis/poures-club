"""The story pictures of what the page of road.py says in words (road_life.py), next to the
special ones of its parts (road_story.py) and as big as them:

- toast_story(): the toast of the holidays.
- line_story(): the line of any other day, so there is a new one every day.
- steps_story(): how it all began and what came of it, on a road that comes closer.
- news_story(): what the papers wrote, as the front page of the club's own newspaper.

The drawings and the photos on them come with the file of the page too, as bytes, and the
words already in the reader's language. What has to be seen stays between SAFE_TOP and
SAFE_BOTTOM.
"""

import io
import math

from PIL import Image
from PIL import ImageChops
from PIL import ImageDraw
from PIL import ImageFilter
from PIL import ImageOps

import og_image

from match_story import EDGE
from match_story import HEIGHT
from match_story import INSIDE
from match_story import PAD
from match_story import PAPER
from match_story import WIDTH
from match_story import _masthead
from og_scenes import mix
from road_story import BLACK
from road_story import BLUE_8
from road_story import BLUE_9
from road_story import GRAY_7
from road_story import GRAY_9
from road_story import GREEN_9
from road_story import LIME_4
from road_story import ORANGE_5
from road_story import ORANGE_9
from road_story import SIZE
from road_story import TEAL_9
from road_story import VIOLET_9
from road_story import WHITE
from road_story import YELLOW_3
from road_story import YELLOW_5
from road_story import _by_hand
from road_story import _cloth
from road_story import _grain
from road_story import _hand
from road_story import _lay
from road_story import _rays
from road_story import _rounded
from road_story import _sky
from road_story import _title
from road_story import _top
from run_story import SHARP
from run_story import _jpeg

RED_9 = (201, 42, 42)  # oc-red-9
GRAPE_9 = (134, 46, 156)  # oc-grape-9
GRAY_8 = (52, 58, 64)  # oc-gray-8
SKIN = (255, 169, 77)  # oc-orange-4
WINE = mix(ORANGE_9, RED_9, 0.22), mix(RED_9, BLACK, 0.42), mix(RED_9, BLACK, 0.72)
# The grounds of the lines, in turns: next to its drawing, further away and at the ends.
GROUNDS = [
  tuple(mix(ink, BLACK, part) for part in (0.06, 0.5, 0.74))
  for ink in (TEAL_9, VIOLET_9, ORANGE_9, BLUE_9, GRAPE_9, GREEN_9)
]


###############################################################################
# What they are made of
###############################################################################
def _drawing(data, wide=None, high=None):
  """One that came with the file, that wide or that high."""
  img = Image.open(io.BytesIO(data)).convert('RGBA')
  scale = wide / img.width if wide else high / img.height
  return img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)


def _stand(img, figure, x, y):
  """A drawing on the picture, with a soft shadow behind it."""
  room = 40
  shape = Image.new('L', (figure.width + room * 2, figure.height + room * 2))
  shape.paste(figure.getchannel('A'), (room, room))
  shade = shape.reduce(2).filter(ImageFilter.GaussianBlur(7)).resize(shape.size)
  img.paste(BLACK, (x - room, y - room + 12), shade.point(lambda v: v * 120 // 255))
  img.paste(figure, (x, y), figure)


def _glow(spot, stops):
  """From one colour to the next around a spot: [(how far from it, colour)]."""
  far = stops[-1][0]
  rings = Image.radial_gradient('L').resize((far * 2, far * 2), Image.BICUBIC)
  ground = Image.new('L', SIZE, 255)
  ground.paste(rings, (spot[0] - far, spot[1] - far))

  def shade(channel):
    values = []
    for step in range(256):
      at, before = step * far / 255, stops[0]
      for after in stops[1:]:
        if at <= after[0]:
          part = (at - before[0]) / (after[0] - before[0])
          values.append(round(before[1][channel] + (after[1][channel] - before[1][channel]) * part))
          break
        before = after
    return values

  img = Image.merge('RGB', [ground.point(shade(channel)) for channel in range(3)])
  return ImageChops.add(img, _grain(SIZE), offset=-2)


def _heading(draw, lines, top, end):
  """A title as big as it fits from there to there. Returns where it ends."""
  size, nowhere = 190, ImageDraw.Draw(Image.new('RGB', (1, 1)))
  while _title(nowhere, lines, top, size, WIDTH - PAD * 2) > end:
    size -= 4
  return _title(draw, lines, top, size, WIDTH - PAD * 2)


def _label(img, text, y, room, fill=YELLOW_5, ink=GRAY_9, size=32):
  """What it is about, on a plate of its own. Returns where that ends."""
  draw, text = ImageDraw.Draw(img), og_image._caps(text)
  text, font = og_image._fit(draw, text, 'bold', size, room - 36, 20)
  wide, high = round(draw.textlength(text, font=font)) + 36, 60
  img.paste(fill, (PAD, y), _rounded((wide, high), 14))
  draw.text((PAD + 18, y + high / 2 + 1), text, ink, font, 'lm')
  return PAD + wide


def _in_lines(draw, text, font, room):
  """In as few lines as that takes, and those as even as they can be."""
  lines = og_image._wrap(draw, text, font, room)
  for less in range(room - 20, room // 3, -20):
    even = og_image._wrap(draw, text, font, less)
    if len(even) > len(lines) or max(draw.textlength(line, font=font) for line in even) > less:
      break
    lines = even
  return lines


def _said(img, text, box, tail, size, side=False):
  """What somebody says, by hand, as big as it fits in that box, in a bubble that is only as
  big as that. tail: where they are, under it, or next to it on that side."""
  left, top, right, bottom = box
  draw, text, edge = ImageDraw.Draw(img), _hand(text), 44
  for big in range(size, 28, -2):
    font = og_image._font('hand', big)
    lines = _in_lines(draw, text, font, right - left - edge * 2)
    wide, high = max(draw.textlength(line, font=font) for line in lines), len(lines) * big * 1.2
    if wide <= right - left - edge * 2 and high <= bottom - top - edge * 1.7:
      break
  right, bottom = round(left + wide + edge * 2), round(top + high + edge * 1.7)
  shape = Image.new('L', (WIDTH * SHARP, HEIGHT * SHARP))
  pen = ImageDraw.Draw(shape)
  pen.rounded_rectangle([value * SHARP for value in (left, top, right, bottom)], 38 * SHARP, 255)
  if side:
    start = min(max(tail[1] - 60, top + 40), bottom - 110)
    foot = (right - 20, start), (right - 20, start + 64)
  else:
    start = min(max(tail[0] - 40, left + 60), right - 130)
    foot = (start, bottom - 20), (start + 74, bottom - 20)
  pen.polygon([(x * SHARP, y * SHARP) for x, y in (*foot, tail)], 255)
  img.paste(WHITE, (0, 0), shape.reduce(SHARP))
  for index, line in enumerate(lines):
    y = top + edge * 0.85 + (index + 0.5) * big * 1.2
    draw.text((left + edge, y), line, GRAY_9, font, 'lm')


def _signed(img, name, line, y, room):
  """Whose words they are, and what they do."""
  draw = ImageDraw.Draw(img)
  text, font = og_image._fit(draw, name, 'bold', 46, room)
  draw.text((PAD, y), text, WHITE, font, 'ls')
  if line:
    font = og_image._font('medium', 31)
    for index, text in enumerate(_in_lines(draw, line, font, room)):
      draw.text((PAD, y + 48 + index * 40), text, LIME_4, font, 'ls')


###############################################################################
# The toast, and the line of any other day
###############################################################################
def toast_story(figure, label, title, says, year, cheers, name, line, brand, link):
  """JPEG bytes. figure: whoever raises the glass, that is up on the right of the drawing.
  title: up to three lines, the last one is the point of it. says: the rest of it in a few
  words. year: the one that it is for. cheers: the word that they all shout. name and line:
  whose toast it is, and what they do."""
  figure = _drawing(figure, high=880)
  left, top = WIDTH - 36 - figure.width, 970
  glass = left + round(figure.width * 0.74), top + round(figure.height * 0.17)
  img = _glow(glass, [(0, WINE[0]), (760, WINE[1]), (1700, WINE[2])])
  draw = ImageDraw.Draw(img)
  _top(img, brand, link)
  _label(img, label, 366, WIDTH - PAD * 2)
  y = _heading(draw, title, 462, 800)
  _rays(img, glass, 190, 286, (YELLOW_3, ORANGE_5))
  _stand(img, figure, left, top)
  size = int(100 * 500 / og_image._font('news', 100).getlength(str(year)))
  draw.text((PAD - 8, y + 44), str(year), YELLOW_3, og_image._font('news', size), 'lt')
  mouth = left + round(figure.width * 0.17), top + round(figure.height * 0.56)
  _said(img, says, (PAD, y + 340, left + 70, y + 690), mouth, 50, side=True)
  _by_hand(img, cheers, PAD, 1590, 100, left - PAD + 20, WHITE, 5)
  _signed(img, name, line, 1706, left - PAD)
  return _jpeg(img)


def line_story(figure, label, day, text, turn, name, line, brand, link):
  """JPEG bytes. figure: the drawing that goes with it. day: when it is said. text: the line.
  turn: whose turn it is among the GROUNDS. name and line: whose it is, and what they do."""
  figure = _drawing(figure, high=640)
  if figure.width > 760:
    figure = figure.resize((760, round(figure.height * 760 / figure.width)), Image.LANCZOS)
  left, top = WIDTH - 50 - figure.width, 1770 - figure.height
  near, away, end = GROUNDS[turn % len(GROUNDS)]
  middle = left + figure.width // 2, top + figure.height // 2
  img = _glow(middle, [(0, near), (760, away), (1700, end)])
  draw = ImageDraw.Draw(img)
  _top(img, brand, link)
  _label(img, label, 366, WIDTH - PAD * 2)
  draw.text((PAD, 482), day, WHITE, og_image._font('medium', 34), 'ls')
  _stand(img, figure, left, top)
  _said(img, text, (PAD, 530, WIDTH - PAD, top - 40), (middle[0], top + 30), 118)
  _signed(img, name, line, 1640, left - PAD)
  return _jpeg(img)


###############################################################################
# From the first one to the last
###############################################################################
# The road: how far down the picture, where its middle is there and how wide it is.
WAY = [
  (742, 640, 34),
  (850, 462, 46),
  (965, 610, 60),
  (1095, 470, 82),
  (1225, 640, 112),
  (1410, 462, 150),
  (1600, 540, 205),
  (1790, 700, 262),
  (1990, 780, 330),
]
# Whoever is on it, the first one first: where they stand and how high they are. The last
# place is for the one that all of it came to.
PLACES = [
  (256, 905, 150),
  (800, 1025, 205),
  (250, 1165, 235),
  (868, 1300, 250),
  (236, 1500, 300),
  (790, 1850, 590),
]
EVENING = [
  (0, mix(ORANGE_9, BLACK, 0.7)),
  (620, mix(ORANGE_9, BLACK, 0.62)),
  (1000, mix(VIOLET_9, BLACK, 0.6)),
  (1400, mix(BLUE_9, BLACK, 0.42)),
  (1700, mix(TEAL_9, BLACK, 0.25)),
  (1920, GREEN_9),
]
ASPHALT = mix(GRAY_9, BLACK, 0.2)


def _bend(at):
  """(the middle of the road, how wide it is) that far down, between two of its spots."""
  after = next((n for n, (y, *_) in enumerate(WAY) if y > at), len(WAY) - 1)
  rows = [WAY[min(max(n, 0), len(WAY) - 1)] for n in range(after - 2, after + 2)]
  part = (at - rows[1][0]) / (rows[2][0] - rows[1][0])
  part = min(max(part, 0), 1)

  def between(place):
    # A smooth line through all of them (Catmull and Rom).
    a, b, c, d = (row[place] for row in rows)
    return b + part / 2 * (
      c - a + part * (2 * a - 5 * b + 4 * c - d + part * (3 * (b - c) + d - a))
    )

  return between(1), between(2)


def _way(img):
  """The road, wider as it comes closer, with the line in its middle."""
  mask, lines = (Image.new('L', (WIDTH * SHARP, HEIGHT * SHARP)) for _ in range(2))
  sides = [(at, *_bend(at)) for at in range(WAY[0][0], WAY[-1][0], 4)]
  edge = lambda way, rows, part: [
    ((x + way * wide * part) * SHARP, at * SHARP) for at, x, wide in rows
  ]
  ImageDraw.Draw(mask).polygon(edge(-1, sides, 0.5) + edge(1, sides, 0.5)[::-1], 255)
  pen, at = ImageDraw.Draw(lines), 0
  while at < len(sides) - 1:
    long = round(sides[at][2] * 0.16) + 1
    dash = sides[at : at + long]
    if len(dash) > 1:
      pen.polygon(edge(-1, dash, 0.028) + edge(1, dash, 0.028)[::-1], 255)
    at += long * 2
  fade = Image.new('L', SIZE, 255)
  fade.paste(Image.linear_gradient('L').resize((WIDTH, 90)), (0, WAY[0][0]))
  img.paste(ASPHALT, (0, 0), ImageChops.multiply(mask.reduce(SHARP), fade))
  img.paste(mix(WHITE, ASPHALT, 0.2), (0, 0), ImageChops.multiply(lines.reduce(SHARP), fade))


def _sign(img, text, x, y, size):
  """A green sign of the road, with its middle there."""
  font = og_image._font('bold', size)
  draw = ImageDraw.Draw(img)
  wide, high = round(draw.textlength(text, font=font) + size * 0.9), round(size * 1.6)
  spot = round(x - wide / 2), round(y - high / 2)
  _lay(img, WHITE, _rounded((wide, high), round(size * 0.32)), spot, 90, 6)
  rim = max(2, round(size * 0.09))
  inner = wide - rim * 2, high - rim * 2
  img.paste(GREEN_9, (spot[0] + rim, spot[1] + rim), _rounded(inner, round(size * 0.24)))
  draw.text((x, y + 1), text, WHITE, font, 'mm')


def steps_story(figures, signs, title, line, says, brand, link):
  """JPEG bytes. figures: from the first one to the last, as many as there are PLACES or
  fewer. signs: what the sign next to each of them has on it. title: up to three lines, the
  last one is the point of it. line: the same in a few words. says: what the last one has to
  say about it."""
  img = _sky(EVENING)
  draw = ImageDraw.Draw(img)
  _top(img, brand, link)
  y = _heading(draw, title, 372, 645)
  font = og_image._font('medium', 34)
  for text in _in_lines(draw, line, font, WIDTH - PAD * 2):
    y += 48
    draw.text((PAD, y), text, og_image.ASH, font, 'ls')
  _way(img)
  places = [*PLACES[: len(figures) - 1], PLACES[-1]]
  for index, (data, sign, (x, feet, high)) in enumerate(zip(figures, signs, places, strict=True)):
    figure = _drawing(data, high=high)
    _stand(img, figure, round(x - figure.width / 2), feet - high)
    if sign:
      last = index == len(figures) - 1
      at = feet - (50 if last else round(high * 0.3))
      middle, wide = _bend(at)
      _sign(img, sign, PAD + 420 if last else middle, at, round(24 + wide * 0.13))
  if says:
    x, feet, high = PLACES[-1]
    mouth = x - 110, feet - round(high * 0.56)
    _said(img, says, (PAD, 1500, 570, 1720), mouth, 50, side=True)
  return _jpeg(img)


###############################################################################
# What the papers wrote
###############################################################################
SHEET = 988, 1420  # the page, as wide as that of a match
CELL = 7  # from one dot of a photo to the next
SMALL = 150  # how high the photos under the big one are


def _printed(photo, size):
  """A photo as a newspaper prints it: black ink in dots, big ones where it is dark."""
  photo = ImageOps.fit(ImageOps.grayscale(photo), size, Image.LANCZOS, centering=(0.5, 0.35))
  photo = ImageOps.autocontrast(photo, (1, 1))
  sharp = 3
  side = CELL * sharp
  # How dark it has to be for each spot of the paper to take ink, the same in every cell.
  dots = [
    128 + 62 * (math.cos(2 * math.pi * (x + y) / side) + math.cos(2 * math.pi * (x - y) / side))
    for y in range(side)
    for x in range(side)
  ]
  cell = Image.new('L', (side, side))
  cell.putdata([round(min(max(value, 6), 250)) for value in dots])
  screen = Image.new('L', (size[0] * sharp, size[1] * sharp))
  for x in range(0, screen.width, side):
    screen.paste(cell, (x, 0))
  row = screen.crop((0, 0, screen.width, side))
  for y in range(side, screen.height, side):
    screen.paste(row, (0, y))
  big = photo.resize(screen.size, Image.BICUBIC)
  ink = ImageChops.subtract(screen, big, 0.12, 60).reduce(sharp)
  page = Image.new('RGB', size, PAPER)
  page.paste(GRAY_9, (0, 0), ink)
  return page


def _hands(img, y):
  """Of whoever holds the page, on both sides of it: a potato has them of its own colour."""
  wide, high, rim = 74, 104, 10
  hand = Image.new('RGB', (wide, high), GRAY_8)
  hand.paste(SKIN, (rim, rim), _rounded((wide - rim * 2, high - rim * 2), 24))
  shape = _rounded((wide, high), 34)
  for x, turn in ((6, 8), (WIDTH - 6 - wide, -8)):
    turned = [one.rotate(turn, Image.BICUBIC, True, fillcolor=0) for one in (hand, shape)]
    _lay(img, *turned, (x, y), 90, 8)


def news_story(name, motto, strip, lead, others, face, link):
  """JPEG bytes. name: that of the newspaper. motto and strip: the small lines around it. lead
  and others: (the photo or None, the headline, who wrote it and when). face: whoever reads
  it, or None."""
  img = _cloth(BLUE_8)
  if face:  # over the top edge
    face = _drawing(face, wide=430)
    _stand(img, face, (WIDTH - face.width) // 2, 368 - round(face.height * 0.79))
  page = Image.new('RGB', SHEET, PAPER)
  draw = ImageDraw.Draw(page)
  right = EDGE + INSIDE
  y = _masthead(page, name, motto, link, strip, None) + 10

  photo, title, source = lead
  for size in range(150, 70, -4):
    font = og_image._font('news', size)
    lines = _in_lines(draw, og_image._caps(title), font, INSIDE)
    if len(lines) <= 3 and all(draw.textlength(line, font=font) <= INSIDE for line in lines):
      break
  for line in lines:
    y += round(size * 0.84)
    draw.text((EDGE - 2, y), line, GRAY_9, font, 'ls')
  y += 26
  small = SMALL + 170 if others else 0  # what the rest takes
  high = SHEET[1] - y - small - 100
  if photo:
    page.paste(_printed(Image.open(io.BytesIO(photo)), (INSIDE, high)), (EDGE, y))
  y += high + 34
  draw.text((EDGE, y), source, GRAY_7, og_image._font('medium', 26), 'lm')
  y += 30
  if others:
    draw.rectangle([EDGE, y, right, y + 2], fill=GRAY_9)
    gap, y = 28, y + 22
    wide = (INSIDE - gap * (len(others) - 1)) // len(others)
    # All of their headlines are as big.
    for size in range(44, 20, -1):
      font = og_image._font('news', size)
      headlines = [
        _in_lines(draw, og_image._caps(title), font, wide) for _photo, title, _source in others
      ]
      if max(map(len, headlines)) * size * 0.92 < 112:
        break
    for index, (photo, _title_, source) in enumerate(others):
      x, at = EDGE + index * (wide + gap), y
      if index:
        draw.line([x - gap // 2, y, x - gap // 2, SHEET[1] - 36], GRAY_7, 1)
      if photo:
        page.paste(_printed(Image.open(io.BytesIO(photo)), (wide, SMALL)), (x, at))
        at += SMALL + 8
      for line in headlines[index]:
        at += round(size * 0.92)
        draw.text((x, at), line, GRAY_9, font, 'ls')
      text, small_font = og_image._fit(draw, source, 'medium', 22, wide, 16)
      draw.text((x, SHEET[1] - 42), text, GRAY_7, small_font, 'lm')

  mask = Image.new('L', SHEET, 255)
  turned = lambda one, fill: one.rotate(-1.4, Image.BICUBIC, True, fillcolor=fill)
  page, mask = turned(page, PAPER), turned(mask, 0)
  _lay(img, page, mask, ((WIDTH - mask.width) // 2, 350), 150)
  if face:
    _hands(img, 1010)
  return _jpeg(img)
