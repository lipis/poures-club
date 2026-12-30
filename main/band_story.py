"""The stories of a band for its own Instagram: tall, 1080x1920, one for each thing that it has
on Poures TV (gigs.py, tracks.py, flyers.py), drawn as it is there.

The name of the band on Instagram is part of each drawing, in the place where a band would have
it: on the front of the bar, on the cloth that the crowd holds up, in chalk, and on the strips of
a flyer that somebody takes with them. So whoever sees the story knows whom to follow, also when
nobody has put a tag on it.

What matters is between SAFE_TOP and SAFE_BOTTOM, as in live_story.py. Nothing here knows about
the band: control/band_story.py hands in the words and the pictures, in the language of whoever
shares it. What doesn't change was drawn once, in og/band/, and og/README.md says how."""

import io
import os
import random
import re

from PIL import Image
from PIL import ImageChops
from PIL import ImageDraw
from PIL import ImageEnhance
from PIL import ImageFilter
from PIL import ImageOps

from live_story import HEIGHT
from live_story import SAFE_BOTTOM
from live_story import SAFE_TOP
from live_story import WIDTH
import og_image
from og_image import _caps
from og_image import _fit
from og_image import _font
from og_image import _plain
from og_image import _wrap
from og_live import PINK_5
from og_live import plate
from og_live import put
from og_scenes import BLUE_1
from og_scenes import BLUE_7
from og_scenes import GRAY_8
from og_scenes import GRAY_9
from og_scenes import LIME_4
from og_scenes import RED_7
from og_scenes import WHITE
from og_scenes import YELLOW_3
from og_scenes import YELLOW_4
from og_scenes import mix
import tour_shirt

HERE = os.path.join(og_image.ASSETS, 'band')
MIDDLE = WIDTH / 2
PAD = 64
ROOM = WIDTH - 2 * PAD
EDGE = 3  # drawn so many times bigger, and made smaller for a smooth edge

BLACK = (0, 0, 0)
CREAM = (255, 246, 228)  # the paint of an old wall
GRAY_1 = (241, 243, 245)  # oc-gray-1
PINK_3 = (250, 162, 193)  # oc-pink-3
PINK_6 = (230, 73, 128)  # oc-pink-6
PINK_9 = (166, 30, 77)  # oc-pink-9
VIOLET_8 = (103, 65, 217)  # oc-violet-8
VIOLET_9 = (95, 61, 196)  # oc-violet-9
YELLOW_1 = (255, 243, 191)  # oc-yellow-1
YELLOW_2 = (255, 236, 153)  # oc-yellow-2

# Of each stage: the ink of what is written on it, the ink of the name of the band and the light
# around it, and where its name on Instagram is: the middle of it, how wide at most and the ink.
STAGES = {
  'pub': (WHITE, YELLOW_3, None, (1570, 860, YELLOW_1)),
  'festival': (GRAY_9, GRAY_9, None, (1579, 740, GRAY_9)),
  'stadium': (WHITE, WHITE, PINK_6, (1579, 740, GRAY_9)),
}
CLOTH = STAGES['stadium'][-1]
PAPER = {'record': (YELLOW_3, 1.1), 'story': (GRAY_1, -0.8), 'own': (PINK_3, 0.7)}
STRIPS, TORN, STRIP = 3, 1, 158  # how many, which one is gone, and how long they are
SLEEVE = 580  # of a record


###############################################################################
# What is on them
###############################################################################
def _drawing(name):
  return Image.open(os.path.join(HERE, name + '.webp')).convert('RGB')


def _outline(path):
  """The points of the outline of a name (band.py), one list for each closed line, or None for
  one that has curves."""
  if not re.fullmatch(r'[MLZz\d ,.-]+', path):
    return None
  found = []
  for line in filter(None, (part.strip() for part in path.split('M'))):
    numbers = [float(one) for one in re.findall(r'-?\d*\.?\d+', line)]
    found.append(list(zip(numbers[::2], numbers[1::2])))
  return [line for line in found if len(line) > 2] or None


def _name(band, wide):
  """The name of the band as they paint it, or else as a headline: a mask that is so wide."""
  painted, text = band['lettering'], _caps(_plain(band['band']))
  lines = _outline(painted['path'])
  if not lines:
    text, font = _fit(ImageDraw.Draw(Image.new('L', (1, 1))), text, 'news', 190, wide)
    left, top, right, bottom = font.getbbox(text)
    mask = Image.new('L', (right - left, bottom - top), 0)
    ImageDraw.Draw(mask).text((-left, -top), text, 255, font)
    return mask
  k = EDGE * wide / painted['width']
  size = EDGE * wide, round(painted['height'] * k)
  mask = Image.new('1', size, 0)
  for line in lines:  # what is inside of two of them is a hole
    one = Image.new('1', size, 0)
    ImageDraw.Draw(one).polygon([(x * k, y * k) for x, y in line], 1)
    mask = ImageChops.logical_xor(mask, one)
  return mask.convert('L').resize((wide, size[1] // EDGE), Image.LANCZOS)


def _ink(img, mask, x, y, ink, light=None):
  """What the mask shows, in that ink, and with a light around it."""
  x, y = round(x), round(y)
  if light:
    for blur, most in ((26, 1.5), (5, 1)):
      room = 2 * blur
      glow = Image.new('L', (mask.width + 2 * room, mask.height + 2 * room), 0)
      glow.paste(mask, (room, room))
      glow = glow.filter(ImageFilter.GaussianBlur(blur))
      glow = glow.point([min(255, int(v * most)) for v in range(256)])
      img.paste(light, (x - room, y - room), glow)
  img.paste(ink, (x, y), mask)


def _broken(draw, text, font, wide):
  """The words in lines that are about as long as each other, or None when one of them is wider
  than that."""
  lines = _wrap(draw, text, font, wide)
  if any(draw.textlength(line, font) > wide for line in lines):
    return None
  for narrow in range(round(wide) - 12, 0, -12):
    found = _wrap(draw, text, font, narrow)
    if len(found) > len(lines) or any(draw.textlength(line, font) > narrow for line in found):
      break
    lines = found
  return lines


def _set(draw, text, weight, sizes, wide, most):
  """(the font, the lines) of some words in not more than so many lines: as big as they can be,
  from the first of the sizes to the last. A little smaller, when a word would be left alone."""
  best = None
  for size in range(sizes[0], sizes[1] - 1, -2):
    if best and size < 0.8 * best[0].size:
      break
    font = _font(weight, size)
    lines = _broken(draw, text, font, wide)
    if lines is None or len(lines) > most:
      continue
    best = best or (font, lines)
    long = [draw.textlength(line, font) for line in lines]
    if min(long) > 0.45 * max(long):
      return font, lines
  if best:
    return best
  font = _font(weight, sizes[1])
  lines = _wrap(draw, text, font, wide)
  lines = [*lines[: most - 1], ' '.join(lines[most - 1 :])]
  return font, [_fit(draw, line, weight, sizes[1], wide, sizes[1])[0] for line in lines]


def _lines(img, text, weight, sizes, y, ink, wide=ROOM, most=2, x=MIDDLE, anchor='m', air=1.12):
  """Some words from there down, and where they end. There may be none: a name can be nothing but
  what no font of ours has."""
  if not text.strip():
    return y
  draw = ImageDraw.Draw(img)
  font, lines = _set(draw, text, weight, sizes, wide, most)
  for line in lines:
    draw.text((x, y), line, ink, font, anchor + 'a')
    y += font.size * air
  return y


def _sign(img, words, y, fill=RED_7, ink=WHITE, turn=0, high=62):
  """What it is, on a plate at the top. Without a fill it is a frame."""
  font = _font('bold', round(high * 0.55))
  words = _caps(_plain(words))
  size = round(font.getlength(words)) + round(high * 0.9), high
  if fill:
    sign = plate(size, high // 5, fill)
  else:
    sign = Image.new('RGBA', size, (*ink, 0))
    ImageDraw.Draw(sign).rounded_rectangle([2, 2, size[0] - 3, high - 3], high // 5, None, ink, 5)
  ImageDraw.Draw(sign).text((size[0] / 2, high / 2), words, ink, font, 'mm')
  if turn:
    sign = sign.rotate(turn, Image.BICUBIC, expand=True)
  x, y = round(MIDDLE - sign.width / 2), round(y + high / 2 - sign.height / 2)
  img.paste(sign, (x, y), sign)


def _ticket(img, words, y, size=50):
  """When it is: a ticket, with the edges that a machine cuts."""
  words, font = _fit(ImageDraw.Draw(img), _plain(words), 'bold', size, ROOM - 120, 30)
  wide, high, cut = round(font.getlength(words)) + 90, round(size * 1.7), 11
  mask = Image.new('L', (wide * EDGE, high * EDGE), 255)
  draw = ImageDraw.Draw(mask)
  for n in range(high // cut + 1):
    for x in (0, wide):
      at = (n + 0.5) * cut
      draw.polygon(
        [(a * EDGE, b * EDGE) for a, b in ((x, at - 5.5), (x, at + 5.5), (abs(x - 9), at))], 0
      )
  ticket = Image.new('RGBA', (wide, high), (*YELLOW_4, 0))
  ticket.putalpha(mask.resize((wide, high), Image.LANCZOS))
  ImageDraw.Draw(ticket).text((wide / 2, high / 2), words, GRAY_9, font, 'mm')
  ticket = ticket.rotate(1.6, Image.BICUBIC, expand=True)
  put(img, ticket, MIDDLE - ticket.width / 2, y, shade=70, drop=8, blur=12)


def _at(img, name, where, weight='hand'):
  """The name on Instagram, where the drawing has room for it."""
  y, wide, ink = where
  draw = ImageDraw.Draw(img)
  name, font = _fit(draw, '@' + name, weight, 88, wide, 34)
  draw.text((MIDDLE, y), name, ink, font, 'mm')


def _picture(data, size):
  """A picture that fills the size. Faces are in the upper half of one that stands."""
  img = Image.open(io.BytesIO(data)).convert('RGB')
  return ImageOps.fit(img, size, Image.LANCZOS, centering=(0.5, 0.36))


###############################################################################
# The stories
###############################################################################
def concert(band, stage, where, top, day, note):
  """The poster of a concert, or, without a day, the plan of one in another universe. band: its
  {'band', 'lettering', 'at': its name on Instagram}."""
  img = _drawing(stage if day else stage + '-plan')
  ink, colour, light, at = STAGES[stage]
  name = _name(band, 900)
  y = SAFE_TOP + 88
  if day:
    _sign(img, top, SAFE_TOP + 4)
    _ink(img, name, MIDDLE - 450, y, colour, light)
    y = _lines(img, _caps(_plain(where)), 'news', (136, 66), y + name.height + 26, ink, most=1)
    _ticket(img, day, y + 14)
  else:
    _sign(img, top, SAFE_TOP + 4, None, BLUE_1, turn=2)
    around = name.filter(ImageFilter.MaxFilter(9))
    _ink(img, around, MIDDLE - 450, y, BLUE_1)
    _ink(img, name, MIDDLE - 450, y, BLUE_7)
    y = _lines(img, _plain(where), 'hand', (84, 46), y + name.height + 24, BLUE_1)
    _lines(img, _plain(note), 'hand', (40, 34), y + 14, BLUE_1, wide=820)
    at = (*at[:2], BLUE_1)
  _at(img, band['at'], at)
  return og_image.jpeg(img)


def song(band, title, top, note, bars, cover):
  """A song, in the light of the cover of its record. bars: how loud it is, from 0 to 1."""
  if cover:
    img = _picture(cover, (WIDTH // 8, HEIGHT // 8)).filter(ImageFilter.GaussianBlur(7))
    img = ImageEnhance.Brightness(ImageEnhance.Color(img).enhance(1.5)).enhance(0.42)
    img = img.resize((WIDTH, HEIGHT), Image.BICUBIC)
  else:
    img = Image.linear_gradient('L').resize((WIDTH, HEIGHT))
    img = ImageOps.colorize(img, VIOLET_9, PINK_9)
  _sign(img, top, SAFE_TOP + 4, LIME_4, GRAY_9)
  record = Image.open(os.path.join(HERE, 'record.webp')).convert('RGBA')
  put(img, record, 340, 422, shade=120, drop=16, blur=24)
  sleeve = plate((SLEEVE, SLEEVE), 18, PINK_6)
  if cover:
    shape = sleeve.getchannel('A')
    sleeve.paste(_picture(cover, sleeve.size), (0, 0))
    sleeve.putalpha(shape)
  else:
    name = _name(band, SLEEVE - 120)
    sleeve.paste(WHITE, (60, (SLEEVE - name.height) // 2), name)
  put(img, sleeve, 140, 386, shade=130, drop=22, blur=34)
  y = _lines(img, _caps(_plain(title)), 'news', (140, 84), 386 + SLEEVE + 28, WHITE)
  name = _name(band, 480)
  _ink(img, name, MIDDLE - 240, y + 16, WHITE)
  y, last = y + name.height + 38, SAFE_BOTTOM - 124
  high, step = min(150, last - y), ROOM / len(bars)
  draw = ImageDraw.Draw(img)
  for n, loud in enumerate(bars):
    x, half = PAD + step * (n + 0.2), max(4, high * loud / 2)
    box = [x, y + high / 2 - half, x + step * 0.6, y + high / 2 + half]
    draw.rounded_rectangle(box, 4, LIME_4)
  _at(img, band['at'], (SAFE_BOTTOM - 76, 760, WHITE), 'bold')
  _lines(img, _plain(note), 'medium', (32, 26), SAFE_BOTTOM - 38, mix(WHITE, GRAY_9, 0.2), most=1)
  return og_image.jpeg(img)


def show(band, title, top, note):
  """The show at half-time."""
  img = _drawing('halftime')
  _sign(img, top, SAFE_TOP + 4)
  name = _name(band, 900)
  _ink(img, name, MIDDLE - 450, SAFE_TOP + 88, WHITE, PINK_5)
  y = SAFE_TOP + 88 + name.height + 26
  y = _lines(img, '“%s”' % _caps(_plain(title)), 'news', (104, 66), y, WHITE, most=1)
  _lines(img, _plain(note), 'bold', (34, 26), y + 2, YELLOW_2, most=1)
  _at(img, band['at'], CLOTH)
  return og_image.jpeg(img)


def board(band, text, who):
  """What the blackboard says, in chalk."""
  img = _drawing('board')
  words = Image.new('L', img.size, 0)
  y = _lines(words, _plain(text), 'hand', (124, 62), 356, 255, wide=800, most=6, x=140, anchor='l')
  _lines(words, _plain(who), 'hand', (56, 28), max(y + 30, 1010), 200, 400, 1, 140, 'l')
  _lines(words, '@' + band['at'], 'hand', (48, 26), max(y + 100, 1080), 200, 400, 1, 140, 'l')
  # Chalk doesn't reach into every hole of a board.
  half = WIDTH // 2, HEIGHT // 2
  dots = Image.frombytes('L', half, random.Random(1).randbytes(half[0] * half[1]))
  dots = dots.resize(img.size, Image.BICUBIC).point(lambda v: 255 if v > 88 else 150)
  words = ImageChops.multiply(words, dots)
  img.paste(mix(WHITE, YELLOW_2, 0.12), (0, 0), words)
  return og_image.jpeg(img)


def flyer(band, kind, top, head, line, note, picture):
  """A flyer on a wall that has had many, with strips to tear off."""
  colour, turn = PAPER[kind]
  paper = Image.new('RGB', (916, 1396), colour)
  strips = paper.height - STRIP
  name = _name(band, 600 if picture else 800)
  paper.paste(GRAY_9, ((paper.width - name.width) // 2, 60), name)
  start = 60 + name.height + 30
  words = lambda on, y, size: _says(on, y, size, top, head, line, note, colour, bool(picture))
  for size in (1, 0.92, 0.84, 0.76, 0.68):  # smaller, until there is room for all of it
    free = strips - 26 - start - words(Image.new('L', (paper.width, 1)), 0, size)
    if free >= (400 if picture else 0):
      break
  if picture:
    words(paper, _stuck(paper, kind, picture, start, min(free - 28, 640)) + 28, size)
  else:
    words(paper, start + free * 0.45, size)
  mask = Image.new('L', paper.size, 255)
  _tear(paper, mask, colour, '@' + band['at'], strips)
  sheet = paper.convert('RGBA')
  sheet.putalpha(mask)
  sheet = sheet.rotate(turn, Image.BICUBIC, expand=True)
  img, edge = _wall(), (SAFE_TOP + SAFE_BOTTOM - sheet.height) / 2
  put(img, sheet, MIDDLE - sheet.width / 2, edge, shade=150, drop=18, blur=30)
  _tape(img, 210, edge + (24 if turn > 0 else 10), 5)
  _tape(img, 866, edge + (10 if turn > 0 else 24), -4)
  return og_image.jpeg(img)


def _says(paper, y, size, top, head, line, note, colour, small):
  """The words of a flyer from there on, and where they end."""
  middle, wide = paper.width / 2, paper.width - 110
  ink = GRAY_9 if paper.mode == 'RGB' else 255
  if top:
    font = _font('bold', 40)
    half = font.getlength(top) / 2 + 20
    draw = ImageDraw.Draw(paper)
    draw.rectangle([middle - half, y, middle + half, y + 56], ink)
    draw.text((middle, y + 28), top, colour if paper.mode == 'RGB' else 0, font, 'mm')
    y += 70
  most, least = (124, 60) if small else (230, 96)
  sizes = round(most * size), round(least * size)
  y = _lines(paper, _caps(_plain(head)), 'news', sizes, y, ink, wide, 3, middle, air=0.98) + 12
  if line:
    sizes = round(42 * size), 26
    y = _lines(paper, _plain(line), 'bold', sizes, y, ink, wide, 9, middle, air=1.26) + 6
  if note:
    y = _lines(paper, _plain(note), 'medium', (28, 22), y, ink, wide, 1, middle, air=1.3)
  return y


def _stuck(paper, kind, picture, y, high):
  """The picture of a flyer, so high, and where it ends. The cover of a record is stuck on it as
  it is, the rest is a photocopy."""
  y, high = round(y), round(high)
  if kind == 'record':
    side = round(high / 1.04)
    cover = _picture(picture, (side, side)).convert('RGBA').rotate(2.4, Image.BICUBIC, expand=True)
    put(paper, cover, (paper.width - cover.width) / 2, y, shade=110, drop=8, blur=14)
    return y + cover.height
  copy = _picture(picture, (paper.width - 110, high)).convert('L')
  copy = ImageEnhance.Contrast(copy.point(lambda v: min(255, int(v * 1.6)))).enhance(1.25)
  box = 55, y, paper.width - 55, y + high
  paper.paste(ImageChops.multiply(paper.crop(box), copy.convert('RGB')), box[:2])
  return y + high


def _tear(paper, mask, colour, name, top):
  """The strips at the foot of a flyer, with the name on each. Somebody has taken one."""
  draw, step = ImageDraw.Draw(paper), paper.width / STRIPS
  line = mix(colour, GRAY_9, 0.55)
  for x in range(0, paper.width, 26):
    draw.line([(x, top), (x + 14, top)], line, 3)
  name, font = _fit(draw, name, 'news', 64, step - 32, 20)
  for n in range(STRIPS):
    x = n * step
    for y in range(top + 6, paper.height, 26) if n else ():
      draw.line([(x, y), (x, y + 14)], line, 3)
    if n == TORN:
      rough = random.Random(5)
      edge = [(x + step * k / 14, top + 4 + rough.randrange(16)) for k in range(15)]
      ImageDraw.Draw(mask).polygon([*edge, (x + step, paper.height), (x, paper.height)], 0)
    else:
      draw.text((x + step / 2, top + STRIP / 2), name, GRAY_9, font, 'mm')


def shirt(band, name, nights):
  """The T-shirt of its tour (tour_shirt.py), for whoever was there. The band is painted on the
  wall over it."""
  img = tour_shirt.tall(name, nights, (WIDTH, HEIGHT))
  painted = _name(band, 760)
  _painted(img, painted, MIDDLE - painted.width / 2, SAFE_TOP + 12)
  if band['at']:
    x, y, wide = 880, 528, 356
    words = Image.new('L', (wide + 40, 120), 0)
    at, font = _fit(ImageDraw.Draw(words), '@' + band['at'], 'hand', 60, wide, 22)
    middle = words.width / 2, words.height / 2
    ImageDraw.Draw(words).text(middle, at, 255, font, 'mm')
    words = words.rotate(2.5, Image.BICUBIC)
    _painted(img, words, x - middle[0], y - middle[1])
  return og_image.jpeg(img)


def _painted(img, mask, x, y):
  """What the mask shows, with a brush on bricks: they are still there under it."""
  x, y = round(x), round(y)
  bricks = img.crop((x, y, x + mask.width, y + mask.height)).convert('L')
  bricks = bricks.point([min(255, 130 + round(v * 1.5)) for v in range(256)]).convert('RGB')
  paint = ImageChops.multiply(bricks, Image.new('RGB', mask.size, CREAM))
  img.paste(paint, (x, y), mask.point([round(v * 0.94) for v in range(256)]))


def _wall():
  """Dark, with what others have left on it."""
  shade = Image.radial_gradient('L').resize((WIDTH, HEIGHT))
  img = ImageOps.colorize(shade, mix(GRAY_8, WHITE, 0.16), GRAY_9)
  left = Image.new('RGBA', img.size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(left)
  for points, colour in (
    ([(-40, 120), (300, 60), (340, 700), (-40, 760)], (*RED_7, 70)),
    ([(760, 1380), (1130, 1330), (1130, 1960), (800, 1990)], (21, 170, 191, 80)),
    ([(-30, 1500), (420, 1560), (380, 1960), (-30, 1960)], (*YELLOW_4, 60)),
    ([(640, -30), (1120, -30), (1120, 330), (690, 280)], (*VIOLET_8, 90)),
  ):
    draw.polygon(points, colour)
  img.paste(left, (0, 0), left)
  return img


def _tape(img, x, y, turn):
  tape = Image.new('RGBA', (190, 62), (*YELLOW_1, 170)).rotate(turn, Image.BICUBIC, expand=True)
  img.paste(tape, (round(x - tape.width / 2), round(y - tape.height / 2)), tape)
