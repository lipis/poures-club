"""The share images of the pages with a look of their own: a teapot, a house with a floor
for each generation, a map full of pins. og_image.py has those of the clubs and of the
members, and the tools that all of them are drawn with.

What never changes in a picture is a drawing of og/pages/: some have their SVG next to
them, and the rest are browser screenshots of what a page has already, as it says below.
The words, the numbers and the faces go on top of it when somebody asks for it. They are
all JPEGs: a chat shows nothing over 600 KB. drawn() in control/og.py keeps each one.
"""

import collections
import io
import itertools
import os
import zipfile

from PIL import Image
from PIL import ImageChops
from PIL import ImageDraw
from PIL import ImageFilter
from PIL import ImageOps

import flags
from match_story import _even
import og_image
from og_image import HEIGHT
from og_image import PAD
from og_image import Palette
from og_image import WIDTH
from og_scenes import BLUE_1
from og_scenes import BLUE_7
from og_scenes import GRAY_6
from og_scenes import GRAY_8
from og_scenes import GRAY_9
from og_scenes import GREEN_9
from og_scenes import LIME_4
from og_scenes import RED_7
from og_scenes import RED_9
from og_scenes import TEAL_1
from og_scenes import TEAL_7
from og_scenes import TEAL_9
from og_scenes import WHITE
from og_scenes import YELLOW_4
from og_scenes import mix

SIZE = WIDTH, HEIGHT
BLACK = (0, 0, 0)  # oc-black
YELLOW_1 = (255, 243, 191)  # oc-yellow-1
YELLOW_2 = (255, 236, 153)  # oc-yellow-2
YELLOW_0 = (255, 249, 219)  # oc-yellow-0
YELLOW_5 = (252, 196, 25)  # oc-yellow-5
YELLOW_6 = (250, 176, 5)  # oc-yellow-6
YELLOW_9 = (230, 119, 0)  # oc-yellow-9
LIME_3 = (192, 235, 117)  # oc-lime-3
GREEN_1 = (211, 249, 216)  # oc-green-1
GREEN_5 = (81, 207, 102)  # oc-green-5
TEAL_4 = (56, 217, 169)  # oc-teal-4
TEAL_8 = (9, 146, 104)  # oc-teal-8
BLUE_4 = (77, 171, 247)  # oc-blue-4
GRAY_1 = (241, 243, 245)  # oc-gray-1
GRAY_7 = (73, 80, 87)  # oc-gray-7
CYAN_9 = (11, 114, 133)  # oc-cyan-9
ORANGE_3 = (255, 192, 120)  # oc-orange-3
ORANGE_6 = (253, 126, 20)  # oc-orange-6
RED_8 = (224, 49, 49)  # oc-red-8
BLUE_9 = (24, 100, 171)  # oc-blue-9
GRAPE_8 = (156, 54, 181)  # oc-grape-8
ORANGE_7 = (247, 103, 7)  # oc-orange-7
ORANGE_9 = (217, 72, 15)  # oc-orange-9
RED_BLACK = mix(BLACK, RED_9, 0.07)  # --ink of style/radio.css


###############################################################################
# What they are made of
###############################################################################
def _path(name):
  return os.path.join(og_image.ASSETS, 'pages', name)


def drawing(name):
  """One that needs nothing on it, as it is: the drawing of its page (band.jpg, bus.jpg),
  1200x630, without the words and the photos."""
  with open(_path(name + '.jpg'), 'rb') as file:
    return file.read()


def _open(name, width=None):
  img = Image.open(_path(name)).convert('RGBA')
  return img.resize((width, round(img.height * width / img.width)), Image.LANCZOS) if width else img


def _put(img, art, x, y, shade=70, drop=16):
  """A drawing with a soft shadow under it."""
  shadow = Image.new('RGBA', img.size, (*BLACK, 0))
  shadow.paste(BLACK, (x, y + drop), art.getchannel('A').point(lambda v: v * shade // 255))
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(14)))
  img.alpha_composite(art, (x, y))


def _slope(top, bottom):
  """From one colour to the other, corner to corner like the top of a page."""
  mask = Image.linear_gradient('L').rotate(45, resample=Image.BICUBIC, expand=True)
  mask = mask.crop((mask.width // 4, mask.height // 4, mask.width * 3 // 4, mask.height * 3 // 4))
  mask = mask.resize(SIZE, Image.BICUBIC)
  return Image.composite(Image.new('RGB', SIZE, bottom), Image.new('RGB', SIZE, top), mask).convert(
    'RGBA'
  )


def _lines(draw, text, size, width, most=2, least=36, kind='bold'):
  """(the lines of a text, their font), as big as they go in so much room."""
  while True:
    font = og_image._font(kind, size)
    rows = og_image._wrap(draw, text, font, width)
    if len(rows) <= most and max(draw.textlength(row, font=font) for row in rows) <= width:
      return rows, font
    if size <= least:
      return [og_image._fit(draw, row, kind, size, width, size)[0] for row in rows[:most]], font
    size -= 4


def _header(img, brand, fill):
  img.alpha_composite(og_image._logo(56), (PAD, 52))
  font = og_image._font('bold', 30)
  ImageDraw.Draw(img).text((PAD + 72, 80), brand, font=font, fill=fill, anchor='lm')


def _words(
  img, title, kicker, line, palette, brand, size=92, width=560, top=160, most=2, by_hand=False
):
  """The logo and the name, and under them a pill, a title and a few words. Returns where
  they end. most: the lines of the title. by_hand: it and the words are in handwriting."""
  _header(img, brand, palette.title)
  draw = ImageDraw.Draw(img)
  y = top
  if kicker:
    pill, font = og_image._fit(draw, og_image._caps(kicker), 'bold', 22, width - 36, 18)
    og_image._pill(draw, PAD, y, pill, font, palette.accent, palette.accent_text, height=44)
    y += 70
  rows, font = _lines(draw, title, size, width, most, kind='hand' if by_hand else 'bold')
  # By their baselines: a row with no tall letter in it would go up to the one before it.
  base = y - font.getbbox(rows[0], anchor='ls')[1]
  leading = round(font.size * 1.04)
  for n, row in enumerate(rows):
    draw.text((PAD, base + leading * n), row, font=font, fill=palette.title, anchor='ls')
  y += leading * len(rows) + 18
  if line:
    kind, size = ('hand', 44) if by_hand else ('medium', 32)
    rows, font = _lines(draw, line, size, width, most=3, least=24, kind=kind)
    if ' '.join(rows) == line:  # all of it is there
      rows = _even(draw, line, font, width)
    for row in rows:
      draw.text((PAD, y), row, font=font, fill=palette.muted, anchor='lt')
      y += round(font.size * 1.375)
  return y


def _faces(img, spots, size, border=4):
  """Framed pictures in a row or in many: [(x, y, photo, name)], one shadow for all."""
  shadow, frames = (Image.new('RGBA', img.size, (*BLACK, 0)) for _ in range(2))
  dark, light = ImageDraw.Draw(shadow), ImageDraw.Draw(frames)
  for x, y, _, _ in spots:
    box = [x - border, y - border, x + size + border - 1, y + size + border - 1]
    dark.rounded_rectangle([box[0], box[1] + 6, box[2], box[3] + 6], size // 5, (*BLACK, 110))
    light.rounded_rectangle(box, size // 6 + border, WHITE)
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(7)))
  img.alpha_composite(frames)
  for x, y, photo, name in spots:
    img.alpha_composite(og_image.avatar(size, photo, name), (x, y))


###############################################################################
# The potato of the logo, as a teapot, in an egg and as a padlock
###############################################################################
def teapot_card(line, brand):
  img = Image.new('RGBA', SIZE, YELLOW_1)
  img.alpha_composite(_open('teapot.png'), (510, 46))
  palette = Palette(None, None, TEAL_7, GRAY_8)
  _words(img, '418', '', line, palette, brand, size=230, width=500, top=168)
  return og_image.jpeg(img)


def eggs_card(line, brand):
  img = Image.new('RGBA', SIZE, LIME_4)
  # The ones to find still hide, so only their tops show.
  egg = _open('asks.png')
  for n in range(11):
    img.alpha_composite(egg, (18 + 106 * n, HEIGHT - (70, 46, 60)[n % 3]))
  _put(img, _open('egg.png'), 724, 26)
  palette = Palette(GRAY_9, LIME_3, GRAY_9, GRAY_9)
  _words(img, 'Σσσσ…', 'Easter eggs', line, palette, brand, size=112)
  return og_image.jpeg(img)


BARS = (  # of a test card
  (173, 181, 189),  # oc-gray-5
  (255, 212, 59),  # oc-yellow-4
  (59, 201, 219),  # oc-cyan-4
  (81, 207, 102),  # oc-green-5
  (204, 93, 232),  # oc-grape-5
  (250, 82, 82),  # oc-red-6
  (28, 126, 214),  # oc-blue-7
)


def tv_card(title, line, brand):
  """The test card of the channel, with the set in front of it."""
  img = Image.new('RGBA', SIZE, GRAY_9)
  draw, left = ImageDraw.Draw(img), 664
  wide = (WIDTH - left) / len(BARS)
  for n, fill in enumerate(BARS):
    draw.rectangle([round(left + wide * n), 0, round(left + wide * (n + 1)) - 1, HEIGHT], fill)
  _put(img, _open('tv.png').rotate(-5, Image.BICUBIC, expand=True), 672, 40)
  palette = Palette(LIME_4, GRAY_9, WHITE, BARS[0])
  _words(img, title, '', line, palette, brand, size=104, width=560, top=216, most=1)
  return og_image.jpeg(img)


def station_card(title, line, brand):
  """The studio of the radio (og/pages/station.webp), as it is on its page while somebody listens."""
  img = _slope(mix(BLACK, BLUE_9, 0.46), mix(BLACK, BLUE_9, 0.3))
  img.alpha_composite(_open('station.webp'), (WIDTH - 690, 0))
  palette = Palette(None, None, WHITE, TEAL_4)
  _words(img, title, '', line, palette, brand, size=88, width=480, top=190, most=2)
  return og_image.jpeg(img)


def fans_card(title, line, brand):
  """The stand full of fans (og/pages/fans.webp), one of them with the scarf up."""
  img = _slope(GREEN_9, GRAY_9)
  img.alpha_composite(_open('fans.webp'))
  _words(
    img, title, '', line, Palette(None, None, WHITE, LIME_3), brand, size=96, width=560, top=150
  )
  return og_image.jpeg(img)


def guide_card(title, kicker, line, brand):
  """What is on top of the guide (og/pages/guide.webp), on a canvas with dots."""
  img = Image.new('RGBA', SIZE, WHITE)
  draw = ImageDraw.Draw(img)
  for y in range(15, HEIGHT, 30):
    for x in range(15, WIDTH, 30):
      draw.rectangle([x, y, x + 1, y + 1], GRAY_3)
  art = _open('guide.webp')
  img.alpha_composite(art, (WIDTH - art.width - 16, (HEIGHT - art.height) // 2 + 4))
  palette = Palette(LIME_3, GRAY_9, GRAY_9, GRAY_7)
  _words(img, title, kicker, line, palette, brand, size=88, width=520, top=164, most=3)
  return og_image.jpeg(img)


def privacy_card(title, line, brand):
  img = og_image._background(court=False).copy()
  lock = _open('padlock.png').rotate(-8, Image.BICUBIC, expand=True)
  _put(img, lock, 716, 56)
  _words(img, title, 'Open source', line, og_image.COURT, brand)
  return og_image.jpeg(img)


###############################################################################
# The house of the family: a roof and a floor for each look, 584px wide, all empty
###############################################################################
ROOF, FLOOR, BOARD = 92, 160, 10  # the heights in og/pages/house.png
FLOORS = ('pendulum', 'flaps', 'radio', 'phone')  # as the looks of family_clock.py


def _house(looks, tall):
  """With a floor for each of these looks, each so tall."""
  art = _open('house.png')
  img = Image.new('RGBA', (art.width, ROOF + tall * len(looks)), (0, 0, 0, 0))
  img.paste(art.crop((0, 0, art.width, ROOF)))
  for n, look in enumerate(looks):
    top = ROOF + FLOORS.index(look) * FLOOR
    y = ROOF + tall * n
    img.paste(art.crop((0, top, art.width, top + tall - BOARD)), (0, y))
    board = art.crop((0, top + FLOOR - BOARD, art.width, top + FLOOR))
    img.paste(board, (0, y + tall - BOARD))
  return img


def _in_rows(people, wide, tall, gap=16):
  """[(x, y, photo, name)] and how big their pictures are, in one row or in two if there
  are so many that they are bigger like that. From the middle of the room they have."""
  found = []
  for rows in (1, 2):
    some = -(-len(people) // rows)
    size = min((tall - gap * (rows - 1)) // rows, wide // some - gap)
    found.append((size, [people[at : at + some] for at in range(0, len(people), some)]))
  size, rows = max(found, key=lambda one: one[0])
  step = size + gap
  return [
    (step * at - (step * len(row) - gap) // 2, step * n - (step * len(rows) - gap) // 2, *person)
    for n, row in enumerate(rows)
    for at, person in enumerate(row)
  ], size


def family_card(title, line, floors, brand):
  """floors: [(the look of a generation, [(photo, name)])], the oldest on top."""
  img = _slope(TEAL_8, CYAN_9)
  palette = Palette(LIME_4, CYAN_9, WHITE, TEAL_1)
  _words(img, title, '', line, palette, brand, size=84, width=480, top=236, most=1)
  tall = min(FLOOR, (HEIGHT - 20 - ROOF) // len(floors))
  house = _house([look for look, _ in floors], tall)
  left, top = WIDTH - house.width - 32, HEIGHT - house.height
  _put(img, house, left, top, drop=6)
  for n, (_, people) in enumerate(floors):
    spots, size = _in_rows(people, house.width - 70, tall - BOARD - 32)
    x = left + house.width // 2
    y = top + ROOF + tall * n + (tall - BOARD) // 2
    _faces(img, [(x + dx, y + dy, *person) for dx, dy, *person in spots], size)
  return og_image.jpeg(img)


###############################################################################
# The summits, on static/img/summits/europe.svg, 2100px wide
###############################################################################
MAP = 540  # where it starts, from the left
SOFT = 110  # how much of it comes out of the dark, with no pin on it


def _on_map(chart):
  """(the part of the land that goes from MAP to the edge, what turns a pin of
  summits.chart() into a point of the card)."""
  land = _open('europe.png')
  # The page shows this part of it, in the shape of its own frame.
  wide = land.width * 100 / chart['width']
  tall = wide / chart['ratio']
  x, y = -chart['left'] / 100 * wide, -chart['top'] / 100 * tall
  # All of that, and as much around it as there is room for.
  width = WIDTH - MAP
  zoom = min((width - SOFT) / wide, HEIGHT / tall, 1.6)
  zoom = max(zoom, width / land.width, HEIGHT / land.height)
  left = x + wide / 2 - (width + SOFT) / 2 / zoom
  left = min(max(left, 0), land.width - width / zoom)
  top = min(max(y + tall / 2 - HEIGHT / 2 / zoom, 0), land.height - HEIGHT / zoom)
  box = left, top, left + width / zoom, top + HEIGHT / zoom
  place = lambda pin: (
    round(MAP + (x + pin['x'] / 100 * wide - left) * zoom),
    round((y + pin['y'] / 100 * tall - top) * zoom),
  )
  return land.resize((width, HEIGHT), Image.LANCZOS, box=box), place


def _named(draw, spots, font):
  """[(x, y, name, the anchor of its text)] of the names that have room next to their
  pin, without falling on one another. spots: [(x, y, name, its side on the page)]."""
  sides = {'right': (19, 0, 'lm'), 'left': (-19, 0, 'rm'), 'top': (0, -17, 'mb')}
  sides['bottom'] = 0, 17, 'mt'
  apart = lambda a, b: a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]
  taken = [(x - 13, y - 13, x + 13, y + 13) for x, y, *_ in spots]
  found = []
  for x, y, name, side in spots:
    for dx, dy, anchor in [sides[side], *sides.values()]:
      box = draw.textbbox((x + dx, y + dy), name, font, anchor)
      inside = (
        MAP + SOFT - 20 < box[0] and box[2] < WIDTH - 8 and 8 < box[1] and box[3] < HEIGHT - 8
      )
      if inside and all(apart(box, other) for other in taken):
        taken.append(box)
        found.append((x + dx, y + dy, name, anchor))
        break
  return found


def summits_card(title, kicker, line, chart, brand):
  """chart: the map of summits.chart(), or None with nothing to pin."""
  img = _slope(TEAL_8, GRAY_9)
  if chart:
    part, place = _on_map(chart)
    # The land comes out of the dark, behind the words.
    fade = Image.linear_gradient('L').rotate(90).resize((SOFT, HEIGHT))
    mask = Image.new('L', part.size, 255)
    mask.paste(fade)
    part.putalpha(mask)
    img.alpha_composite(part, (MAP, 0))
    draw = ImageDraw.Draw(img)
    font = og_image._font('bold', 22)
    spots = [(*place(pin), pin['name'], pin['side']) for pin in chart['pins']]
    for x, y, name, anchor in _named(draw, spots, font):
      draw.text((x, y), name, GRAY_9, font, anchor, stroke_width=4, stroke_fill=WHITE)
    for (x, y, _, _), pin in zip(spots, chart['pins']):
      fill = ORANGE_6 if pin['summit'].founding else TEAL_7
      draw.rounded_rectangle([x - 11, y - 11, x + 11, y + 11], 7, fill, WHITE, 4)
  palette = Palette(LIME_4, TEAL_8, WHITE, TEAL_1)
  _words(img, title, kicker, line, palette, brand, size=100, width=440)
  return og_image.jpeg(img)


# The peaks of a summit without a photo: the sky, the far ones and the near ones of each
# tone of summits.css, and the shapes of its drawing in parts of the picture.
TONES = (
  ((150, 242, 215), (56, 217, 169), TEAL_7),  # oc-teal-2, oc-teal-4
  ((165, 216, 255), (77, 171, 247), (28, 126, 214)),  # oc-blue-2, oc-blue-4, oc-blue-7
  ((255, 216, 168), (145, 167, 255), (66, 99, 235)),  # oc-orange-2, oc-indigo-3, oc-indigo-7
  (YELLOW_2, (59, 201, 219), (16, 152, 173)),  # oc-cyan-4, oc-cyan-7
  ((197, 246, 250), (81, 207, 102), (47, 158, 68)),  # oc-cyan-1, oc-green-4, oc-green-8
)
FAR = (-0.08, 0.72, 0.58), ((0, 1), (0.38, 0.14), (0.52, 0.4), (0.64, 0.26), (1, 1))
NEAR_ROOM = 0.3, 0.8, 0.74  # left, width, height
NEAR = NEAR_ROOM, ((0, 1), (0.46, 0), (0.62, 0.26), (0.72, 0.18), (1, 0.78), (1, 1))
SNOW = (
  NEAR_ROOM,
  ((0.33, 0.28), (0.46, 0), (0.584, 0.2), (0.52, 0.17), (0.47, 0.26), (0.41, 0.19)),
)


def _peaks(year):
  sky, far, near = TONES[year % len(TONES)]
  size = WIDTH * 2, HEIGHT * 2
  img = Image.composite(
    Image.new('RGB', size, WHITE),
    Image.new('RGB', size, sky),
    Image.linear_gradient('L').resize(size),
  )
  draw = ImageDraw.Draw(img)
  for ((left, wide, tall), shape), fill in ((FAR, far), (NEAR, near), (SNOW, WHITE)):
    draw.polygon(
      [((left + x * wide) * size[0], (1 - tall + y * tall) * size[1]) for x, y in shape], fill
    )
  return img.resize(SIZE, Image.LANCZOS).convert('RGBA')


def summit_card(name, when, line, photo, year, people, brand):
  """A summit: its photo behind everything, or the peaks of its year, and who was there.

  people: [(photo, name)]."""
  if photo:
    photo = Image.open(io.BytesIO(photo)).convert('RGB')
    img = ImageOps.fit(photo, SIZE, Image.LANCZOS).convert('RGBA')
  else:
    img = _peaks(year)
  # Dark at the bottom for the words, and on a photo a little on top for the club's name.
  shade = Image.linear_gradient('L').resize(SIZE)
  dark = Image.new('RGBA', SIZE, GRAY_9)
  dark.putalpha(shade.point(lambda v: max(110 - v * 2 if photo else 0, (v - 70) * 1.2)))
  img.alpha_composite(dark)
  _header(img, brand, WHITE if photo else GRAY_9)
  draw = ImageDraw.Draw(img)
  y = HEIGHT - 52
  if people:
    size, gap = 72, 14
    room = (WIDTH - PAD * 2 + gap) // (size + gap)
    y -= size
    spots = [(PAD + (size + gap) * n, y, *person) for n, person in enumerate(people[:room])]
    _faces(img, spots, size)
    y -= 26
  text = ' · '.join(part for part in (when, line) if part)
  text, font = og_image._fit(draw, text, 'medium', 34, WIDTH - PAD * 2, 26)
  draw.text((PAD, y), text, font=font, fill=WHITE, anchor='ls')
  rows, font = _lines(draw, name, 96, WIDTH - PAD * 2)
  y -= 52
  for row in reversed(rows):
    draw.text((PAD, y), row, font=font, fill=WHITE, anchor='ls')
    y -= round(font.size * 1.06)
  return og_image.jpeg(img)


###############################################################################
# An invitation: its envelope, sealed and open
###############################################################################
LEANS = 3  # degrees, around the middle of the envelope
MIDDLE = WIDTH // 2, 366
INK = mix(GRAY_9, YELLOW_9, 0.3)


def _leaning(img, middle, rows):
  """Words that lean the way of what they are written on, drawn twice as big for smooth edges:
  [(text, font, colour, left, top, which part of it is there)]."""
  words = Image.new('RGBA', (WIDTH * 2, HEIGHT * 2), (*GRAY_9, 0))
  draw = ImageDraw.Draw(words)
  for text, font, colour, x, y, anchor in rows:
    draw.text((x * 2, y * 2), text, colour, font, anchor)
  words = words.rotate(LEANS, Image.BICUBIC, center=(middle[0] * 2, middle[1] * 2))
  img.alpha_composite(words.resize(SIZE, Image.LANCZOS))


def _envelope(name, rows, lights):
  """One of its two drawings with words on it: [(text, font, colour, how low)]. lights: the
  string of the holidays over it."""
  img = _open(name)
  if lights:
    img.alpha_composite(_open('lights.png'))
  _leaning(img, MIDDLE, [(*row[:3], WIDTH // 2, row[3], 'mm') for row in rows])
  return og_image.jpeg(img)


def sealed_card(title, line, lights):
  """All that a chat shows of a link that tells nothing."""
  title = title, og_image._font('hand', 128), GRAY_9, 482
  return _envelope('envelope.jpg', [title, (line, og_image._font('hand', 80), INK, 546)], lights)


def night_card(name, kicker, line, lights):
  """The page behind it: the card of the night comes out of the envelope."""
  rows, font = _lines(ImageDraw.Draw(Image.new('L', (1, 1))), name, 108, 1080)
  words = [(og_image._caps(kicker), og_image._font('bold', 48), INK, 184)]
  words += [(row, font, GRAY_9, 269 + 31 * (2 * n + 1 - len(rows))) for n, row in enumerate(rows)]
  words.append((line, og_image._font('hand', 88), INK, 574))
  return _envelope('envelope-open.jpg', words, lights)


###############################################################################
# The teams (teams.py): what they sign, on its clipboard, and their flags
###############################################################################
PAPER = 16, 74, 424, 566  # left, top, right and bottom of the paper in og/pages/clipboard.png
INK = (24, 100, 171)  # oc-blue-9
GRAY_1 = (241, 243, 245)  # oc-gray-1
GRAY_5 = (173, 181, 189)  # oc-gray-5
LIME_5 = (148, 216, 45)  # oc-lime-5


def _flag(key, wide):
  """The club's own, as on the pages (teams.css), or one of flags.WORLD, out of
  og/flags.zip, which has them all 200px wide."""
  size = wide, wide * 3 // 4
  if key == flags.OURS:
    flag, logo = Image.new('RGBA', size, LIME_4), og_image._logo(size[1])
    flag.alpha_composite(logo, ((wide - size[1]) // 2, 0))
  else:
    with zipfile.ZipFile(os.path.join(og_image.ASSETS, 'flags.zip')) as world:
      flag = Image.open(io.BytesIO(world.read(key + '.webp'))).convert('RGBA')
    flag = flag.resize(size, Image.LANCZOS)
  edge = Image.new('L', (wide * 4, size[1] * 4), 0)
  ImageDraw.Draw(edge).rounded_rectangle([0, 0, edge.width - 1, edge.height - 1], wide // 3, 255)
  img = Image.new('RGBA', size, (0, 0, 0, 0))
  img.paste(flag, (0, 0), ImageChops.multiply(edge.resize(size), flag.getchannel('A')))
  return img


def _with_flags(paper, people, top, tall):
  """The faces in as many rows as they need, each with its flag on the corner."""
  left, _, right, _ = PAPER
  columns = min(len(people), 2)
  rows, gap = -(-len(people) // columns), 34
  size = min(196, (right - left - 48 - gap * (columns - 1)) // columns, tall // rows - gap)
  top += (tall - rows * (size + gap) + gap) // 2
  spots = []
  for n, (photo, name, _) in enumerate(people):
    row, column = divmod(n, columns)
    some = min(columns, len(people) - row * columns)
    x = (left + right - some * (size + gap) + gap) // 2 + column * (size + gap)
    spots.append((x, top + row * (size + gap), photo, name))
  _faces(paper, spots, size)
  for (x, y, _, _), (_, _, flag) in zip(spots, people):
    if flag:
      _put(paper, _flag(flag, size // 2), x + size * 5 // 8, y + size * 3 // 4, shade=90, drop=3)


def contract_card(title, kicker, line, people, name, signed, brand):
  """people: [(photo, name, flag)], whoever is on the paper, six at most, or nobody yet.
  name: what it says under one alone. signed: the signature, '' for nobody yet."""
  img = _slope(TEAL_8, GRAY_9)
  paper = _open('clipboard.png')
  draw = ImageDraw.Draw(paper)
  left, top, right, bottom = PAPER
  if people:
    _with_flags(paper, people[:6], top + 24, (216 if name else bottom - top - 60))
  else:
    for n, wide in enumerate((180, 300, 260, 310, 220)):
      y = top + 50 + 44 * n
      draw.rounded_rectangle([left + 34, y, left + 34 + wide, y + 16], 8, GRAY_1)
  if name or not people:
    text, font = og_image._fit(draw, name, 'bold', 40, right - left - 48, 24)
    draw.text(((left + right) // 2, top + 290), text, GRAY_9, font, 'mm')
    draw.line([left + 34, bottom - 60, right - 34, bottom - 60], GRAY_6, 2)
    text, font = og_image._fit(draw, signed or '×', 'hand', 64, right - left - 90, 34)
    draw.text((left + 44, bottom - 74), text, INK if signed else RED_8, font, 'ls')
  _put(img, paper.rotate(-4, Image.BICUBIC, expand=True), 690, 0, shade=110)
  most = 3 if people else 2
  _words(img, title, kicker, line, og_image.COURT, brand, size=80, width=540, most=most)
  return og_image.jpeg(img)


def pass_card(title, kicker, line, name, role, brand):
  """The pass of /box/ (macro/box_pass.html), for whoever will hang it around their neck. Drawn
  twice as big, so that its corners are smooth once it leans."""
  img = _slope(TEAL_8, GRAY_9)
  wide, tall = 660, 1040
  paper = Image.new('RGBA', (wide + 160, tall + 340))
  draw = ImageDraw.Draw(paper)
  mid, top = paper.width // 2, 260
  left, right, bottom = mid - wide // 2, mid + wide // 2, top + tall
  for lean, colour in ((-92, LIME_5), (92, LIME_4)):  # the two ends of the strap
    ends = [(mid + lean, 0), (mid + lean + 52, 0), (mid + 26, top), (mid - 26, top)]
    draw.polygon(ends, colour)
  draw.rounded_rectangle([left, top, right, bottom], 52, WHITE)
  draw.rounded_rectangle([mid - 68, top + 28, mid + 68, top + 56], 14, GRAY_9)
  draw.rounded_rectangle([mid - 26, top - 16, mid + 26, top + 40], 12, GRAY_5)
  paper.alpha_composite(og_image._logo(68), (left + 48, top + 88))
  draw.text((left + 136, top + 124), brand, GRAY_9, og_image._font('bold', 44), 'lm')
  side = 472
  photo = [mid - side // 2, top + 188, mid + side // 2, top + 188 + side]
  draw.rounded_rectangle(photo, 44, GRAY_1)
  draw.text((mid, top + 188 + side // 2), '?', GRAY_5, og_image._font('bold', 300), 'mm')
  text, font = og_image._fit(draw, name, 'bold', 64, wide - 80, 36)
  draw.text((mid, top + 732), text, GRAY_9, font, 'mm')
  text, font = og_image._fit(draw, role, 'medium', 44, wide - 80, 28)
  draw.text((mid, top + 804), text, GRAY_6, font, 'mm')
  draw.rectangle([left, bottom - 176, right, bottom - 52], LIME_4)
  draw.rounded_rectangle([left, bottom - 120, right, bottom], 52, LIME_4)
  draw.text((mid, bottom - 92), 'B O X', GRAY_9, og_image._font('bold', 104), 'mm')
  paper = paper.rotate(-4, Image.BICUBIC, expand=True)
  paper = paper.resize((paper.width // 2, paper.height // 2), Image.LANCZOS)
  _put(img, paper, 736, -60, shade=110)
  _words(img, title, kicker, line, og_image.COURT, brand, size=80, width=540, most=2)
  return og_image.jpeg(img)


def diploma_card(kicker, certifies, says, name, work, number, who, boss, academy, brand):
  """The diploma of somebody who can sit in a box (macro/diploma.html). who: them, as one of the
  people in contract_card(). boss: the name of whoever signed it for the Academy."""
  img = _open('diploma.webp')
  draw = ImageDraw.Draw(img)
  photo, short, flag = who
  left, right = 96, WIDTH - 96
  side = 236
  _faces(img, [(left, 176, photo, short)], side)
  _put(img, _flag(flag, 84), left + side - 60, 176 + side - 40, shade=80, drop=4)
  mark = Image.open(os.path.join(og_image.ASSETS, 'academy', 'mark.png')).convert('RGBA')
  img.alpha_composite(mark.resize((64, 64), Image.LANCZOS), (left, 78))
  text, font = og_image._fit(draw, academy, 'bold', 34, 420, 24)
  draw.text((left + 80, 110), text, GRAY_9, font, 'lm')
  draw.text((right, 110), brand, GRAY_6, og_image._font('medium', 28), 'rm')
  x, room = left + side + 56, right - left - side - 56
  text, font = og_image._fit(draw, og_image._caps(kicker), 'bold', 74, room, 44)
  draw.text((x - 3, 212), text, TEAL_9, font, 'lm')
  text, font = og_image._fit(draw, certifies, 'medium', 28, room, 20)
  draw.text((x, 272), text, GRAY_8, font, 'lm')
  text, font = og_image._fit(draw, name, 'hand', 76, room, 40)
  draw.text((x, 334), text, INK, font, 'lm')
  seal, beside = _open('diploma-seal.png', 152), room - 176
  text, font = og_image._fit(draw, work, 'bold', 32, beside, 22)
  draw.text((x, 418), text, GRAY_9, font, 'lm')
  font = og_image._font('medium', 26)
  for n, row in enumerate(og_image._wrap(draw, says, font, beside)[:3]):
    draw.text((x, 468 + 34 * n), row, GRAY_8, font, 'lm')
  draw.line([left, 528, left + side, 528], GRAY_6, 2)
  text, font = og_image._fit(draw, boss, 'hand', 52, side - 8, 28)
  draw.text((left + 4, 518), text, INK, font, 'ls')
  _put(img, seal, right - seal.width, 384, shade=80, drop=8)
  text, font = og_image._fit(draw, number, 'bold', 40, 88, 20)
  draw.text((right - seal.width // 2, 384 + 72), text, GRAY_9, font, 'mm')
  return og_image.jpeg(img)


###############################################################################
# A contract: closed, for the link of any of them (contracts.py), and open, for the jobs that
# wait for somebody (hiring.py)
###############################################################################
FOLDER = WIDTH // 2, 345  # what it leans around
LABEL = 556, 478  # where the word before the name ends, on its line
SHEET = 900, 1140  # the paper of a contract, twice as big as it gets
GRAY_3 = (222, 226, 230)  # oc-gray-3
GRAY_4 = (206, 212, 218)  # oc-gray-4


def folder_card(word, brand):
  """What a chat shows of every contract. Nobody can tell which one it is: it is closed, and the
  name on it is blacked out. word: what is written before that name."""
  img = _open('folder.webp')
  _header(img, brand, WHITE)
  word, font = og_image._fit(ImageDraw.Draw(img), word, 'hand', 136, 330, 80)
  _leaning(img, FOLDER, [(word, font, GRAY_9, *LABEL, 'rs')])
  return og_image.jpeg(img)


def _signed_sheet(heading, here, boss, brand):
  """The same paper as on the page (macro/hiring.html): the CEO has signed it, and there is room
  for one more."""
  wide, tall = SHEET
  sheet, left, right = Image.new('RGBA', SHEET, WHITE), 60, wide - 60
  draw = ImageDraw.Draw(sheet)
  sheet.alpha_composite(og_image._logo(64), (left, 52))
  text, font = og_image._fit(draw, og_image._caps(heading), 'bold', 30, 300, 18)
  draw.text((right, 85), text, GRAY_6, font, 'rm')
  draw.text((left + 82, 85), brand, GRAY_9, og_image._font('bold', 38), 'lm')
  for y in (140, 149):
    draw.line([left, y, right, y], GRAY_4, 3)
  sheet.alpha_composite(og_image._logo(180), (left, 200))
  rows, font = _lines(draw, brand, 74, right - left - 220, least=40)
  y = 290 - len(rows) * font.size // 2
  for row in rows:
    draw.text((left + 220, y), row, GRAY_9, font, 'la')
    y += round(font.size * 1.06)
  for n, share in enumerate((0.92, 0.7, 0.98, 0.6, 0.84, 0.76)):
    y = 462 + 62 * n
    draw.rounded_rectangle(
      [left + 58, y, left + 58 + (right - left - 58) * share, y + 20], 10, GRAY_3
    )
    draw.line([(left + 4, y + 10), (left + 14, y + 20), (left + 32, y - 2)], TEAL_7, 7, 'curve')
  base, half = tall - 130, (right - left - 60) // 2
  for x in (left, right - half):
    draw.line([x, base, x + half, base], GRAY_8, 4)
  text, font = og_image._fit(draw, boss or brand, 'hand', 100, half - 128, 40)
  draw.text((left + 6, base - 14), text, INK, font, 'ls')
  if boss:
    draw.text((left + 4, base + 18), 'CEO', GRAY_6, og_image._font('medium', 32), 'la')
  sheet.alpha_composite(_open('seal.png', 176), (left + half - 112, base - 88))
  draw.text((right - half + 16, base - 8), '×', RED_8, og_image._font('hand', 150), 'ls')
  text, font = og_image._fit(draw, here, 'bold', 40, 190, 26)
  long = round(draw.textlength(text, font=font)) + 84
  tip, top = wide - long - 26, base - 92
  draw.polygon(
    [(tip, top + 36), (tip + 36, top), (wide, top), (wide, top + 72), (tip + 36, top + 72)],
    YELLOW_4,
  )
  draw.text((tip + 52, top + 36), text, GRAY_9, font, 'lm')
  return sheet


def hired_card(title, line, heading, here, boss, brand):
  """The page with the open positions. boss: the CEO. here: what the little flag says where
  somebody signs."""
  img = _slope(BLUE_9, GRAY_9)
  sheet = _signed_sheet(heading, here, boss, brand)
  sheet = ImageOps.expand(sheet, 4, (*WHITE, 0))  # so that its edges are as smooth as the rest
  sheet = sheet.rotate(-4, Image.BICUBIC, expand=True)
  sheet = sheet.resize((sheet.width // 2, sheet.height // 2), Image.LANCZOS)
  _put(img, sheet, 672, (HEIGHT - sheet.height) // 2 + 8, shade=120)
  palette = Palette(YELLOW_4, GRAY_9, WHITE, BLUE_1)
  _words(img, title, '', line, palette, brand, size=92, width=560, top=200, most=3)
  return og_image.jpeg(img)


###############################################################################
# The business card of whoever has signed one: on its page (training.html), and to pass around
###############################################################################
CARD = 1200, 776  # 85 x 55 mm, from edge to edge
BONE = mix(mix(WHITE, YELLOW_0, 0.6), GRAY_1, 0.45)
EDGE = 64  # what stays empty around the words


def _engraved(draw, x, y, text, size, room, gap=0, anchor='ls', least=30):
  """One line in the serif of a real one, as big as it goes in so much room, with some air
  between its letters and a light edge under each of them. The y is that of its baseline."""
  text = og_image.said('serif', text)
  while True:
    font = og_image._font('serif', size)
    steps = [font.getlength(letter) + gap * size for letter in text]
    long = sum(steps) - gap * size
    if long <= room:
      break
    if size > least:
      size -= 2
    else:
      text = text[:-2] + '…'
  x -= {'l': 0, 'm': long / 2, 'r': long}[anchor[0]]
  for letter, step in zip(text, steps):
    draw.text((x + 1, y + 2), letter, WHITE, font, 'ls')
    draw.text((x, y), letter, GRAY_9, font, 'ls')
    x += step


def business_card(name, title, place, address, line, brand):
  """title, place: what they are, and of which department."""
  wide, tall = CARD
  img = Image.new('RGBA', CARD, BONE)
  # The potato is in the paper: hardly there, and only if somebody holds it against the light.
  mark = _open('watermark.png')
  faint = mark.copy()
  faint.putalpha(mark.getchannel('A').point(lambda v: v * 7 // 100))
  img.alpha_composite(faint, ((wide - mark.width) // 2, (tall - mark.height) // 2 + 6))
  draw, room, caps = ImageDraw.Draw(img), wide - 2 * EDGE, og_image._caps
  _engraved(draw, EDGE, 108, address, 44, room * 0.56, 0.01)
  _engraved(draw, wide - EDGE, 108, caps(brand), 44, room * 0.4, 0.06, 'rs')
  _engraved(draw, wide - EDGE, 160, caps(place), 34, room * 0.5, 0.06, 'rs', 24)
  _engraved(draw, wide / 2, 412, caps(name), 100, room, 0.05, 'ms', 40)
  _engraved(draw, wide / 2, 482, caps(title), 46, room, 0.08, 'ms')
  _engraved(draw, wide / 2, tall - EDGE - 8, line, 43, room, 0.01, 'ms')
  return og_image.jpeg(img)


###############################################################################
# The Poures Finals (camps.py): a postcard from everybody who plays, with the pictures of
# static/img/camps/ out of og/camps/, 640px wide
###############################################################################
def _postcard(camp, size):
  """The picture of a place in a white frame."""
  photo = Image.open(os.path.join(og_image.ASSETS, 'camps', camp + '.jpg')).convert('RGBA')
  # Twice as big and then half of it, for smooth corners.
  wide, tall = size[0] * 2, size[1] * 2
  photo = ImageOps.fit(photo, (wide - 24, tall - 24), Image.LANCZOS)
  corners = Image.new('L', photo.size, 0)
  ImageDraw.Draw(corners).rounded_rectangle((0, 0, wide - 25, tall - 25), 26, 255)
  card = Image.new('RGBA', (wide, tall), (*WHITE, 0))
  ImageDraw.Draw(card).rounded_rectangle((0, 0, wide - 1, tall - 1), 36, WHITE)
  card.paste(photo, (12, 12), corners)
  return card.resize(size, Image.LANCZOS)


def finals_card(name, line, people, brand):
  """people: [(photo, name, camp, flag)], in the order of the Race."""
  img = _slope(GRAPE_8, GRAY_9)
  _header(img, brand, WHITE)
  draw = ImageDraw.Draw(img)
  room, gap = WIDTH - 2 * PAD, 24
  title, font = og_image._fit(draw, name, 'bold', 88, room)
  draw.text((PAD, 218), title, WHITE, font, 'ls')
  said, font = og_image._fit(draw, line, 'bold', 38, room, 24)
  draw.text((PAD, 278), said, LIME_3, font, 'ls')
  many = max(len(people), 4)
  wide, tall, top = (room + gap) // many - gap, 158, 324
  face = min(100, wide * 3 // 4)
  spots = []
  for n, (photo, who, camp, flag) in enumerate(people):
    x = PAD + n * (wide + gap)
    _put(img, _postcard(camp, (wide, tall)), x, top, drop=8)
    stamp = _flag(flag, min(64, wide // 2)).rotate(-6, Image.BICUBIC, expand=True)
    _put(img, stamp, x + wide - stamp.width + 8, top - 12, shade=100, drop=3)
    spots.append((x + (wide - face) // 2, top + tall - face // 2, photo, who))
    text, font = og_image._fit(draw, who, 'bold', 32, wide, 18)
    draw.text((x + wide // 2, top + tall + face // 2 + 32), text, WHITE, font, 'mm')
  _faces(img, spots, face)
  return og_image.jpeg(img)


###############################################################################
# The marathons that hang from the ceiling, with bit/old_shoes.html, 320px wide
###############################################################################
ARENA = mix(BLACK, RED_9, 0.22)
BEAM = 72  # how thick it is
SIGN = 80, 196, 700, 416  # left, top, right, bottom
SIDE = 800  # where the photo starts


def _arena():
  """Dark, with two lights from above."""
  img = Image.new('RGB', SIZE, ARENA)
  round_light = Image.radial_gradient('L').resize((1500, 1100), Image.BICUBIC)
  for x, colour, strong in ((400, YELLOW_2, 0.34), (1020, ORANGE_3, 0.26)):
    # 180 is what the gradient has in the middle of its sides.
    light = round_light.point([round(max(0, 180 - v) * strong) for v in range(256)])
    img.paste(colour, (x - 750, -620), light)
  return img.convert('RGBA')


def rafters_card(name, number, years, races, kicker, days, line, photo, face, brand):
  """The top of the page of rafters.py: the last marathons on the ceiling, [(year,
  time)], the distance under them, and how many days ago the last one was.

  photo: the one of the page, or None: then it is face, (their picture, their name)."""
  img = _arena()
  if photo:
    photo = Image.open(io.BytesIO(photo)).convert('RGB')
    size = WIDTH - SIDE, HEIGHT
    img.paste(ImageOps.fit(photo, size, Image.LANCZOS, centering=(0.5, 0.32)), (SIDE, 0))
  else:
    _faces(img, [(SIDE + 20, 190, *face)], 300, border=8)
  draw = ImageDraw.Draw(img)
  left, top, right, bottom = SIGN
  # The ropes of the sign go behind the banners.
  for x in (left + 150, right - 150):
    draw.rectangle([x, BEAM, x + 2, top], fill=GRAY_6)
  races, wide, gap = races[-4:], 140, 20
  start = (left + right - (wide + gap) * len(races) + gap) // 2
  for n, (year, time) in enumerate(races):
    x = start + (wide + gap) * n
    for rope in (x + 18, x + wide - 20):
      draw.rectangle([rope, BEAM, rope + 1, 92], fill=GRAY_6)
    cloth = mix(BLACK, RED_9, 0.93 - 0.12 * (len(races) - 1 - n))
    draw.rounded_rectangle([x, 92, x + wide, 170], 6, cloth)
    draw.text((x + wide // 2, 113), year, WHITE, og_image._font('medium', 19), 'mm')
    draw.text((x + wide // 2, 145), time, WHITE, og_image._font('bold', 31), 'mm')

  shadow = Image.new('RGBA', SIZE, (*BLACK, 0))
  under = [left, top + 16, right, bottom + 16]
  ImageDraw.Draw(shadow).rounded_rectangle(under, 12, (*BLACK, 150))
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(16)))
  draw.rounded_rectangle(SIGN, 12, WHITE)
  middle = (left + right) // 2
  text, font = og_image._fit(draw, name, 'bold', 32, right - left - 40, 20)
  draw.text((middle, top + 32), text, GRAY_9, font, 'mm')
  draw.text((middle, top + 110), number, RED_8, og_image._font('bold', 158), 'mm')
  draw.text((middle, bottom - 26), years, GRAY_9, og_image._font('bold', 25), 'mm')
  img.alpha_composite(_open('shoes.png', 190), (right - 130, bottom - 34))

  # The beam has the name of the club on it.
  draw.rectangle([0, 0, SIDE if photo else WIDTH, BEAM], fill=GRAY_8)
  img.alpha_composite(og_image._logo(44), (PAD, 14))
  draw.text((PAD + 58, BEAM // 2), brand, WHITE, og_image._font('bold', 26), 'lm')
  text, font = og_image._fit(draw, og_image._caps(kicker), 'bold', 20, 440, 14)
  og_image._pill(draw, PAD, bottom + 28, text, font, YELLOW_4, GRAY_9, height=40, pad=14)
  days, font = og_image._fit(draw, days, 'bold', 110, 320)
  draw.text((PAD - 4, HEIGHT - 44), days, YELLOW_4, font, 'ls')
  after = PAD + draw.textlength(days, font=font) + 18
  font = og_image._font('bold', 34)
  for n, row in enumerate(og_image._wrap(draw, line, font, 330)[:2]):
    draw.text((after, HEIGHT - 122 + 42 * n), row, WHITE, font, 'lt')
  return og_image.jpeg(img)


###############################################################################
# The one on the mountain
###############################################################################
def champ_card(name, kicker, days, line, photo, brand):
  """Until the page has the pictures of its file: the mountains of its top, and there
  the face of their profile in a frame."""
  img = _open('champ.jpg')
  size = 330
  tilted = Image.new('RGBA', (size + 80, size + 80), (0, 0, 0, 0))
  _faces(tilted, [(40, 40, photo, name)], size, border=12)
  img.alpha_composite(tilted.rotate(2, Image.BICUBIC), (900 - size // 2 - 40, 130))
  draw = ImageDraw.Draw(img)
  _header(img, brand, GRAY_9)
  og_image._pill(draw, PAD, 140, kicker, og_image._font('bold', 40), RED_7, WHITE, height=66)
  rows, font = _lines(draw, name, 120, 600)
  y = 232
  for row in rows:
    draw.text((PAD, y), row, GRAY_9, font, 'lt')
    y += round(font.size * 1.02)
  draw.text((PAD, HEIGHT - 32), days, WHITE, og_image._font('bold', 64), 'ls')
  after = PAD + draw.textlength(days, font=og_image._font('bold', 64)) + 16
  draw.text((after, HEIGHT - 32), line, WHITE, og_image._font('bold', 32), 'ls')
  return og_image.jpeg(img)


###############################################################################
# A chess player, and the god of chess that they are
###############################################################################
HALL, LIT = mix(GRAY_9, TEAL_9, 0.3), mix(GRAY_9, TEAL_9, 0.75)  # as .chess-stage has them


def god_card(name, tag, kicker, photo, flag, god, brand):
  """The top of their page: the player in colour, and next to them the champion in black and
  white, coming out of the dark. og/gods/ has each one by its key, 504x630. god: None for
  whoever has played too little to be one, and is still a pawn."""
  img = _slope(LIT, HALL)
  if god:
    art = Image.open(os.path.join(og_image.ASSETS, 'gods', god + '.jpg')).convert('RGBA')
    out_of_the_dark = Image.linear_gradient('L').rotate(90).resize(art.size)
    art.putalpha(out_of_the_dark.point(lambda v: min(255, v * 255 // 130)))
    img.alpha_composite(art, (WIDTH - art.width, 0))
  else:
    pawn = Image.open(os.path.join(og_image.ASSETS, 'chess', 'wP.png')).convert('RGBA')
    pawn = pawn.resize((480, 480), Image.LANCZOS)
    _put(img, pawn, WIDTH - pawn.width - 30, (HEIGHT - pawn.height) // 2)
  _header(img, brand, WHITE)
  draw = ImageDraw.Draw(img)
  og_image._pill(draw, PAD, 146, kicker, og_image._font('bold', 26), LIME_4, GRAY_9, height=48)
  rows, font = _lines(draw, name, 96, 600, most=1)
  draw.text((PAD, 306), rows[0], WHITE, font, 'ls')
  rows, font = _lines(draw, tag, 46, 610, most=1, least=30)
  draw.text((PAD, 366), rows[0], LIME_4, font, 'ls')
  size = 176
  top = HEIGHT - 48 - size
  _faces(img, [(PAD, top, photo, name)], size, border=6)
  _put(img, _flag(flag, 76), PAD + size + 26, top + size - 57)
  return og_image.jpeg(img)


def _cloth(check=42):
  """The checked cloth of a taverna, as big as a picture."""
  img, thread = Image.new('RGBA', SIZE, WHITE), (*BLUE_4, 97)
  for box in [(x, 0, x + check - 1, HEIGHT) for x in range(0, WIDTH, 2 * check)] + [
    (0, y, WIDTH, y + check - 1) for y in range(0, HEIGHT, 2 * check)
  ]:
    stripe = Image.new('RGBA', SIZE, (0, 0, 0, 0))
    ImageDraw.Draw(stripe).rectangle(box, thread)
    img.alpha_composite(stripe)
  return img


def _shapes(size, *shapes):
  """Rounded shapes with smooth edges, one on top of the other: (box, radius, fill)."""
  big = 4
  img = Image.new('RGBA', (size[0] * big, size[1] * big), (0, 0, 0, 0))
  draw = ImageDraw.Draw(img)
  for (left, top, right, bottom), radius, fill in shapes:
    box = [left * big, top * big, right * big - 1, bottom * big - 1]
    draw.rounded_rectangle(box, radius * big, fill)
  return img.resize(size, Image.LANCZOS)


def foodie_card(name, line, brand):
  """Until the page has the pictures of its file: the order, an empty plate and what to eat
  with."""
  img, rims = _cloth(), ((0, WHITE), (14, BLUE_7), (20, WHITE), (74, GRAY_1), (80, WHITE))
  plate = _shapes((400, 400), *(((n, n, 400 - n, 400 - n), 150 - n * 0.7, c) for n, c in rims))
  _put(img, plate.rotate(8, Image.BICUBIC, expand=True), 700, 110)
  tines = [((x, 0, x + 8, 110), 4, GRAY_6) for x in (6, 20, 34)]
  fork = *tines, ((6, 80, 42, 140), 16, GRAY_6), ((17, 120, 31, 410), 7, GRAY_6)
  knife = ((76, 0, 102, 220), 13, GRAY_6), ((82, 180, 98, 410), 8, GRAY_6)
  tools = _shapes((120, 420), *fork, *knife)
  _put(img, tools.rotate(-12, Image.BICUBIC, expand=True), 960, 116, drop=8)

  wide, high = 600, 390
  pad = _shapes((wide, high), ((0, 0, wide, high), 14, WHITE))
  draw = ImageDraw.Draw(pad)
  for y in range(118, high - 20, 48):
    draw.line([0, y, wide, y], BLUE_1, 2)
  rows, font = _lines(draw, name, 150, wide - 90, most=1)
  draw.text((44, 214), rows[0], BLUE_7, font, 'ls')
  line, font = og_image._fit(draw, line, 'hand', 58, wide - 90, 30)
  draw.text((46, 304), line, GRAY_8, font, 'ls')
  _put(img, pad.rotate(3, Image.BICUBIC, expand=True), 56, 146)
  long = round(ImageDraw.Draw(img).textlength(brand, font=og_image._font('bold', 30)))
  img.alpha_composite(
    _shapes((long + 110, 88), ((0, 0, long + 110, 88), 22, WHITE)), (PAD - 18, 36)
  )
  _header(img, brand, GRAY_9)
  return og_image.jpeg(img)


###############################################################################
# A DJ: the stage of the page (site/dj-floor.ts) without a name on it. The alpha of
# og/pages/dj.webp says how much of what is on the wall and on the booth gets past the people
# and the lights. It is one browser screenshot with all of that white, less one with it black.
###############################################################################
LAMP = 10  # pixels
OVERHEAD = 19  # rows of lamps, down to the head of whoever is at the decks
BOOTH = 336, 387, 864, 483  # left, top, right, bottom
# What a lamp looks like, from one that is off to one that hurts: heat() in site/dj-wall.ts.
HEAT = (
  (0, BLACK),
  (56, mix(BLACK, RED_9, 0.45)),
  (115, RED_8),
  (163, ORANGE_7),
  (209, YELLOW_5),
  (255, YELLOW_0),
)


def _hot(level):
  """The colour of every lamp, from how hot it is."""
  colors = []
  for n in range(256):
    (low, one), (high, other) = next(two for two in itertools.pairwise(HEAT) if n <= two[1][0])
    colors.append(mix(one, other, (n - low) / (high - low)))
  return Image.merge('RGB', [level.point([color[c] for color in colors]) for c in range(3)])


def _in_lamps(name):
  """The name over their head, one dot for each lamp, on one line or on two: as big as it
  gets."""
  wide, fine = WIDTH // LAMP, 8  # drawn so many times bigger: small letters come out uneven
  wall = Image.new('L', (wide * fine, (HEIGHT // LAMP) * fine), 0)
  draw, words = ImageDraw.Draw(wall), og_image._caps(name).split()
  halves = ([' '.join(words[:n]), ' '.join(words[n:])] for n in range(1, len(words)))

  def size(rows):
    long = max(draw.textlength(row, font=og_image._font('bold', 100)) for row in rows)
    return min(wide * 94 / long, OVERHEAD / len(rows))

  rows = max([[' '.join(words)], *halves], key=size)
  big = size(rows) * fine
  top = (OVERHEAD * 1.08 * fine - 0.9 * big * len(rows)) / 2
  for n, row in enumerate(rows):
    at = wall.width / 2, top + (0.9 * n + 0.81) * big
    draw.text(at, row, 255, og_image._font('bold', big), 'ms')
  wall = wall.resize((wide, HEIGHT // LAMP), Image.BOX)
  up = Image.new('L', wall.size)
  for y in range(wall.height):
    up.paste(round(255 * max(0.97 - 0.34 * y / OVERHEAD, 0)), (0, y, wide, y + 1))
  return _hot(ImageChops.multiply(wall, up))


def _on_the_booth(name, flag):
  left, top, right, bottom = BOOTH
  wide, tall = right - left, bottom - top
  text = Image.new('L', (wide, tall), 0)
  draw = ImageDraw.Draw(text)
  name, font = og_image._fit(draw, name, 'bold', 56, wide - 130, 20)
  flag = _flag(flag, round(font.size * 1.1))
  long = draw.textlength(name, font=font)
  start, middle = (wide - long - flag.width - 14) / 2, tall * 0.46
  draw.text((start, middle), name, 255, font, 'lm')
  sign = Image.new('RGB', text.size, BLACK)
  sign.paste(ORANGE_6, (0, 0), text.filter(ImageFilter.GaussianBlur(10)))
  sign.paste(WHITE, (0, 0), text)
  sign.paste(flag, (round(start + long + 14), round(middle - flag.height * 0.46)), flag)
  return sign


def dj_card(name, flag):
  """Whoever is at the decks, with everybody's hands in the air: their name in the lamps
  behind them, and on the booth with their flag."""
  stage = _open('dj.webp')
  img, seen = stage.convert('RGB'), stage.getchannel('A')
  lamps = _in_lamps(name)
  # The light that is in the air around them, and nothing of it on whoever is in front.
  glow = lamps.resize(SIZE, Image.BICUBIC).filter(ImageFilter.GaussianBlur(24))
  past = seen.filter(ImageFilter.MaxFilter(5))
  img = ImageChops.add(img, ImageChops.multiply(glow, Image.merge('RGB', [past] * 3)))
  light = lamps.resize(SIZE, Image.NEAREST)
  light.paste(_on_the_booth(name, flag), BOOTH[:2])
  img = ImageChops.add(img, ImageChops.multiply(light, Image.merge('RGB', [seen] * 3)))
  return og_image.jpeg(img)


###############################################################################
# A DJ with a radio: og/pages/radio.webp is the radio of the page (templates/radio.html) as a
# browser draws it, switched on and on the air, with nobody in the speaker and no words on it.
###############################################################################
SHELF = 602  # where it begins: the radio stands a little way in
TIP = 908, 120  # of the antenna
SPEAKER = 250.4, 262.4, 319.2, 51  # left, top, a side of it, how many holes on that
LABELS = 627, 474, 156, 34  # left, top, how wide one gets, from one to the next
GLASS = 743, 385  # where the words on it begin, and their middle


def _on_the_wall(name):
  """The name as big as it gets, on one line or on two, down to the radio. What the antenna
  sends goes all over the wall."""
  fine = 3  # drawn so many times bigger
  wall = Image.new('RGB', (WIDTH * fine, HEIGHT * fine), RED_8)
  draw, (x, y) = ImageDraw.Draw(wall), (fine * n for n in TIP)
  for n in range(9):
    r = (46 + 47 * n + 9) * fine
    draw.ellipse((x - r, y - r, x + r, y + r), outline=RED_9, width=18 * fine)
  words = og_image.said('bold', og_image._caps(name)).split() or ['DJ']
  halves = ([' '.join(words[:n]), ' '.join(words[n:])] for n in range(1, len(words)))
  top, floor, tall = 34, 236, 0.75  # of a letter, in heights of the font

  def size(rows):
    return min(1096 / max(map(og_image.wide, rows)), (floor - top) / len(rows) / (tall + 0.04))

  rows = max([[' '.join(words)], *halves], key=size)
  big = size(rows)
  for n, row in enumerate(reversed(rows)):
    at = WIDTH / 2 * fine, (floor - n * big * (tall + 0.06)) * fine
    draw.text(at, row, RED_BLACK, og_image._font('bold', big * fine), 'ms')
  draw.rectangle((0, SHELF * fine, wall.width, wall.height), mix(BLACK, RED_9, 0.34))
  draw.rectangle((0, (SHELF + 10) * fine, wall.width, wall.height), RED_BLACK)
  return wall.resize(SIZE, Image.BOX)


def _holes(dots):
  """The speaker: each hole is as big as the picture is dark there (site/radio-speaker.ts)."""
  _, _, side, count = SPEAKER
  if dots:
    seen = ImageOps.fit(Image.open(io.BytesIO(dots)).convert('L'), (count, count), Image.BOX)
  else:
    seen = Image.new('L', (count, count), 128)
  fine = 4
  step = side * fine / count
  holes = Image.new('L', (round(side * fine),) * 2, 0)
  draw = ImageDraw.Draw(holes)
  for n, light in enumerate(seen.tobytes()):
    y, x = (step * (one + 0.5) for one in divmod(n, count))
    r = step * (0.47 - 0.37 * light / 255)
    draw.ellipse((x - r, y - r, x + r, y + r), 255)
  return holes.resize((round(side),) * 2, Image.BOX)


def radio_card(name, music, dots):
  """The name of a DJ behind their radio. music: what they play, for the front of it, one or
  two. dots: the picture that the speaker is (photo.dots()), or None."""
  img = _on_the_wall(name).convert('RGBA')
  img.alpha_composite(_open('radio.webp'))
  left, top, *_ = SPEAKER
  holes = _holes(dots)
  img.paste(RED_BLACK, (round(left), round(top)), holes)
  draw = ImageDraw.Draw(img)
  line = 'Κάθε set, ένας σταθμός.'
  draw.text(GLASS, line, WHITE, og_image._fit(draw, line, 'bold', 16, 200, 12)[1], 'lm')
  x, y, most, step = LABELS
  for n, one in enumerate(music[:2]):
    one, font = og_image._fit(
      draw, og_image.said('bold', og_image._caps(one)), 'bold', 20, most, 12
    )
    wide = draw.textlength(one, font=font)
    box = (x, y + n * step, x + wide + 20, y + n * step + 28)
    draw.rounded_rectangle(box, 2, RED_9 if n else RED_BLACK)
    draw.text((x + 10, y + n * step + 14), one, WHITE, font, 'lm')
  return og_image.jpeg(img)


###############################################################################
# The Poures Academy: its logo, as it is in macro/academy.html without a place.
###############################################################################
ACADEMY = 2  # goes up when the look of this one changes


def academy_card(name, place, line, brand):
  """The logo of the Academy as big as it goes, and where it is."""
  img = _slope(TEAL_9, GREEN_9)
  glow = Image.new('L', SIZE, 0)
  ImageDraw.Draw(glow).ellipse((620, 40, 1240, 660), fill=96)
  img.paste(LIME_4, (0, 0), glow.filter(ImageFilter.GaussianBlur(110)))
  _put(img, _open('academy.png', 520), 636, 118)
  palette = Palette(LIME_3, GRAY_9, WHITE, mix(TEAL_9, WHITE, 0.84))
  _words(img, name, place, line, palette, brand, size=88, width=540)
  return og_image.jpeg(img)


###############################################################################
# A drawing with the words of its page on the left. Each is og/pages/<name>.svg, and says in there
# what it is of.
###############################################################################
SCENES_VERSION = 1  # goes up when the look of any of these changes

# size: of the title, at the most. width: of the words, up to where the drawing begins. by_hand:
# in chalk.
Scene = collections.namedtuple('Scene', 'palette size width by_hand', defaults=(False,))
AT_THE_ACADEMY = Palette(LIME_3, GRAY_9, WHITE, mix(TEAL_9, WHITE, 0.84))
SCENES = {
  'malaga': Scene(Palette(YELLOW_4, RED_9, WHITE, YELLOW_1), 84, 410),
  'metrisis': Scene(Palette(LIME_3, GRAY_9, WHITE, BLUE_1), 96, 470),
  'sauna': Scene(Palette(ORANGE_3, GRAY_9, WHITE, GRAY_4), 84, 410),
  'welcome': Scene(AT_THE_ACADEMY, 92, 450),
  'team': Scene(AT_THE_ACADEMY, 92, 460),
  'press': Scene(AT_THE_ACADEMY, 88, 440),
  'out': Scene(Palette(None, None, WHITE, YELLOW_1), 128, 500, by_hand=True),
  'mountain': Scene(Palette(YELLOW_4, BLUE_9, WHITE, BLUE_1), 84, 550),
  'off-tour': Scene(Palette(LIME_4, GRAY_9, WHITE, BLUE_1), 92, 430),
  'support': Scene(Palette(None, None, WHITE, BLUE_1), 88, 440),
}


def scene_card(name, title, kicker, line, brand):
  scene = SCENES[name]
  img = _open(name + '.webp')
  size, width, by_hand = scene.size, scene.width, scene.by_hand
  _words(img, title, kicker, line, scene.palette, brand, size, width, most=3, by_hand=by_hand)
  return og_image.jpeg(img)


###############################################################################
# The animals of whoever runs or rides (animals.py). og/animals.zip has each of them where it
# lives, by its key: 1200x630 with the animal on the right.
###############################################################################
ANIMALS = 1  # goes up when the look of these changes
PLATE = 540  # how wide the white one with the words is, from the left


def _animal(key):
  with zipfile.ZipFile(os.path.join(og_image.ASSETS, 'animals.zip')) as zoo:
    return Image.open(io.BytesIO(zoo.read(key + '.webp'))).convert('RGBA')


def _with_plate(img, tall, line):
  """A white plate over the land, so tall and with a few words in handwriting at the end of
  it. Returns where the rest goes: (its left, its top, its width)."""
  left, wide, big = PAD + 40, PLATE - 80, 4
  size = 42
  while True:
    font = og_image._font('hand', size)
    rows = og_image._wrap(ImageDraw.Draw(img), line, font, wide)
    if len(rows) <= 3 or size <= 30:
      break
    size -= 2
  step = round(size * 1.2)
  words = tall + step * len(rows) + 34
  mask = Image.new('L', (PLATE * big, words * big), 0)
  ImageDraw.Draw(mask).rounded_rectangle((0, 0, PLATE * big - 1, words * big - 1), 34 * big, 255)
  plate = Image.new('RGBA', (PLATE, words), (*WHITE, 255))
  plate.putalpha(mask.resize(plate.size, Image.LANCZOS))
  top = (HEIGHT - words) // 2
  _put(img, plate, PAD, top, shade=90)
  draw = ImageDraw.Draw(img)
  for n, row in enumerate(rows):
    draw.text((left, top + tall + step * n + step // 2), row, font=font, fill=GRAY_8, anchor='lm')
  return left, top, wide


def animal_card(key, animal, line, name, photo):
  """Somebody, and the animal that they are."""
  img = _animal(key)
  left, top, wide = _with_plate(img, 332, line)
  draw = ImageDraw.Draw(img)
  img.alpha_composite(og_image.avatar(140, photo, name), (left, top + 40))
  img.alpha_composite(og_image._logo(48), (left + wide - 48, top + 40))
  name, font = og_image._fit(draw, name, 'bold', 76, wide)
  draw.text((left, top + 236), name, font=font, fill=GRAY_9, anchor='lm')
  animal, font = og_image._fit(draw, animal, 'bold', 40, wide)
  draw.text((left, top + 298), animal, font=font, fill=TEAL_7, anchor='lm')
  return og_image.jpeg(img)


def herd_card(title, line, brand):
  """Some of them, on the same grass."""
  img = _animal('herd')
  left, top, wide = _with_plate(img, 226, line)
  draw = ImageDraw.Draw(img)
  img.alpha_composite(og_image._logo(56), (left, top + 40))
  font = og_image._font('bold', 30)
  draw.text((left + 72, top + 68), brand, font=font, fill=GRAY_6, anchor='lm')
  title, font = og_image._fit(draw, title, 'bold', 84, wide)
  draw.text((left, top + 166), title, font=font, fill=GRAY_9, anchor='lm')
  return og_image.jpeg(img)


###############################################################################
# Something good that an athlete did (deeds.py): their number on a track, with the lights on
###############################################################################
END = 830, 300  # where all the lanes go
LANE = 236  # how wide one is at the bottom
MEDAL = 118


def _stadium(ground, line):
  """The track at night, from the start of it."""
  sky, floor = mix(BLACK, BLUE_9, 0.2), mix(BLACK, ground, 0.72)
  img = _slope(mix(BLACK, BLUE_9, 0.08), sky)
  lights = Image.new('L', SIZE, 0)
  draw = ImageDraw.Draw(lights)
  for x, to in ((90, (120, 640)), (1130, (420, 1180))):
    draw.polygon([(x - 14, 0), (x + 14, 0), (to[1], 640), (to[0], 640)], fill=58)
  img.paste(mix(WHITE, YELLOW_4, 0.3), (0, 0), lights.filter(ImageFilter.GaussianBlur(26)))
  draw = ImageDraw.Draw(img)
  # Whoever is watching has a phone.
  draw.rectangle((0, END[1] - 78, WIDTH, END[1]), fill=mix(BLACK, BLUE_9, 0.12))
  for n in range(230):
    x, y = (n * 337) % WIDTH, END[1] - 70 + (n * 53) % 62
    shine = mix(BLACK, YELLOW_2, 0.35 + (n * 29) % 60 / 100)
    draw.rectangle((x, y, x + 2 + n % 3, y + 3 + n % 3), fill=shine)
  draw.rectangle((0, END[1], WIDTH, HEIGHT), fill=floor)
  shade = Image.new('L', SIZE, 0)
  ImageDraw.Draw(shade).rectangle((0, END[1], WIDTH, END[1] + 90), fill=150)
  img.paste(mix(BLACK, ground, 0.3), (0, 0), shade.filter(ImageFilter.GaussianBlur(50)))
  draw = ImageDraw.Draw(img)
  draw.rectangle((0, END[1] - 4, WIDTH, END[1]), fill=mix(BLACK, line, 0.7))
  big = Image.new('L', (WIDTH * 2, (HEIGHT - END[1]) * 2), 0)
  draw = ImageDraw.Draw(big)
  for n in range(-6, 7):
    x = END[0] + n * LANE
    draw.polygon([(END[0] * 2, 0), (x * 2 - 11, big.height), (x * 2 + 11, big.height)], fill=225)
  # Where the words go they are only a hint.
  fade = Image.linear_gradient('L').rotate(90).resize(big.size)
  fade = fade.point(lambda v: 34 + min(max((v - 120) * 4, 0), 221))
  lines = ImageChops.multiply(big, fade).resize((WIDTH, HEIGHT - END[1]), Image.LANCZOS)
  img.paste(line, (0, END[1]), lines)
  return img


def _medal(size):
  """With a potato's head on it, as every coin has somebody."""
  big = size * 4
  img = Image.new('RGBA', (big, big), (*YELLOW_6, 0))
  draw = ImageDraw.Draw(img)
  draw.rounded_rectangle((0, 0, big - 1, big - 1), big * 0.36, fill=YELLOW_9)
  edge = big * 0.05
  draw.rounded_rectangle((edge, edge, big - edge, big - edge), big * 0.32, fill=YELLOW_4)
  edge = big * 0.13
  draw.rounded_rectangle((edge, edge, big - edge, big - edge), big * 0.25, fill=YELLOW_6)
  img = img.resize((size, size), Image.LANCZOS)
  mark = og_image._logo(size * 5 // 8)
  img.alpha_composite(mark, ((size - mark.width) // 2, (size - mark.height) // 2))
  return img


def deed_card(name, number, unit, what, on_wheels, photo, brand):
  """Somebody with a medal, and what it is for. number: '' when it is only in words."""
  # The wood of a velodrome, dark enough for the number.
  wood = mix(BLACK, mix(ORANGE_9, YELLOW_6, 0.4), 0.66)
  ground, line = (wood, mix(CYAN_9, WHITE, 0.3)) if on_wheels else (ORANGE_9, WHITE)
  img = _stadium(ground, line)
  side, left, top = 300, WIDTH - PAD - 316, 84
  middle, low = left + side // 2, top + side + 74
  draw = ImageDraw.Draw(img)
  for x, fill in ((-1, ORANGE_7), (1, mix(CYAN_9, WHITE, 0.2))):
    far = middle + x * 128
    draw.polygon([(far - 34, 0), (far + 34, 0), (middle + 30, low), (middle - 30, low)], fill=fill)
  frame = Image.new('RGBA', (side + 16, side + 16), (*WHITE, 255))
  frame.putalpha(og_image._rounded_mask(side + 16, 62))
  _put(img, frame, left - 8, top - 8, shade=150)
  img.alpha_composite(og_image.avatar(side, photo, name, radius=56), (left, top))
  _put(img, _medal(MEDAL), middle - MEDAL // 2, low - 24, shade=150, drop=8)
  _header(img, brand, WHITE)
  draw, wide = ImageDraw.Draw(img), left - PAD - 60
  # A long name on two lines, before it gets too small to read.
  small, names = og_image._font('bold', 40), [name]
  if draw.textlength(name, font=small) > wide:
    names = og_image._wrap(draw, name, small, wide)[:2]
  for n, row in enumerate(names):
    text, font = og_image._fit(draw, row, 'bold', 64 if len(names) == 1 else 40, wide, 28)
    draw.text((PAD, 178 + 46 * n - 23 * (len(names) - 1)), text, font=font, fill=WHITE, anchor='lm')
  if not number:
    size = 74
    while size > 40 and len(og_image._wrap(draw, what, og_image._font('hand', size), wide)) > 3:
      size -= 4
    font = og_image._font('hand', size)
    for n, row in enumerate(og_image._wrap(draw, what, font, wide)[:5]):
      draw.text((PAD, 322 + round(size * 1.2) * n), row, font=font, fill=WHITE, anchor='lt')
    return og_image.jpeg(img)
  small = og_image._font('bold', 62)
  room = draw.textlength(unit, font=small) + 20 if unit else 0
  text, font = og_image._fit(draw, number, 'bold', 214, wide - room, 90)
  draw.text((PAD - 6, 488), text, font=font, fill=YELLOW_4, anchor='ls')
  if unit:
    after = PAD + 14 + draw.textlength(text, font=font)
    draw.text((after, 488), unit, font=small, fill=YELLOW_4, anchor='ls')
  text, font = og_image._fit(draw, what, 'bold', 46, wide, 30)
  draw.text((PAD, 556), text, font=font, fill=WHITE, anchor='lm')
  return og_image.jpeg(img)


###############################################################################
# One brush, two ways: the canvas of picasso.html, a screenshot of it 500px wide the way
# he would paint the potato and one of 300px the way we do. New ones when OURS or HIS
# change in picasso.py.
###############################################################################
def picasso_card(name, shout, brand):
  img = Image.new('RGBA', SIZE, GRAY_9)
  draw = ImageDraw.Draw(img)
  # The wall, in pieces like the one of the page (picasso.css).
  for fill, much, corners in (
    (BLUE_9, 0.42, ((0, 170), (330, 0), (560, 0), (210, HEIGHT), (0, HEIGHT))),
    (ORANGE_9, 0.36, ((330, HEIGHT), (690, 0), (860, 0), (640, HEIGHT))),
    (YELLOW_9, 0.3, ((880, 0), (WIDTH, 0), (WIDTH, 330))),
    (BLUE_9, 0.3, ((WIDTH, 380), (WIDTH, HEIGHT), (960, HEIGHT))),
  ):
    draw.polygon(corners, mix(GRAY_9, fill, much))
  _put(img, _open('picasso-his.jpg'), 644, 58, shade=150, drop=22)
  ours = _open('picasso-ours.jpg', 250).rotate(7, Image.BICUBIC, expand=True)
  _put(img, ours, 478, 328, shade=150)
  _header(img, brand, WHITE)
  for n, word in enumerate(name.split()):
    draw.text((PAD, 226 + n * 96), word, font=og_image._font('bold', 96), fill=WHITE, anchor='lm')
  draw.text((PAD, 470), shout, font=og_image._font('bold', 112), fill=og_image.SHOUT, anchor='lm')
  return og_image.jpeg(img)


###############################################################################
# A strip of film with the five that he became: a screenshot of the one on day_lewis.html,
# made bigger and taken across the picture.
###############################################################################
def day_lewis_card(name, shout, brand):
  img = _open('day-lewis.jpg')
  draw = ImageDraw.Draw(img)
  _header(img, brand, WHITE)
  draw.text((PAD, 182), name, font=og_image._font('bold', 88), fill=WHITE, anchor='lm')
  font = og_image._font('bold', 112)
  draw.text((WIDTH - PAD, 166), shout, font=font, fill=og_image.SHOUT, anchor='rm')
  return og_image.jpeg(img)


###############################################################################
# The pass of a band (control/mtv_pass.py): og/pages/pass.webp is the one of
# macro/mtv_pass.html as a browser draws it, over the rays of the channel, with nobody's name
###############################################################################
PASS = 600, 380, 860  # the middle of the name on it, and how wide the pass is
PASS_LEANS = 4.4  # degrees: the pass, and the name on it a little more
PASS_ROOM = 0.8, 0.16  # for the name, in parts of the width
PASS_BIG = 0.115  # and it never gets bigger than this


def by_hand(name):
  """(the lines, how big they are) of a name on a pass, in parts of its width: on one line or on
  two, whichever is bigger."""
  wide, tall = PASS_ROOM
  words = name.split()

  def size(rows):
    long = max(og_image.wide(og_image.said('hand', row) or '-', 'hand') for row in rows)
    return min(PASS_BIG, wide / long, tall / len(rows))

  halves = [[' '.join(words[:n]), ' '.join(words[n:])] for n in range(1, len(words))]
  rows = max([[' '.join(words)], *halves], key=size)
  return rows, size(rows)


def band_pass_card(name):
  middle, low, across = PASS
  rows, size = by_hand(name)
  words = Image.new('RGBA', (WIDTH * 2, HEIGHT * 2), (*GRAY_9, 0))
  draw = ImageDraw.Draw(words)
  size *= across
  for n, row in enumerate(rows):
    y = low + (n - (len(rows) - 1) / 2) * size * 0.98
    font = og_image._font('hand', round(size * 2))
    draw.text((middle * 2, y * 2), og_image.said('hand', row), BLUE_9, font, 'mm')
  img = _open('pass.webp')
  words = words.rotate(PASS_LEANS, Image.BICUBIC, center=(middle * 2, low * 2))
  img.alpha_composite(words.resize(SIZE, Image.LANCZOS))
  return og_image.jpeg(img)


###############################################################################
# A band of the Studio: its newest records, one on the other
###############################################################################
SLEEVE = 330  # pixels, a side of the newest one
SLEEVES = (852, 318, 5), (980, 242, -7), (1064, 168, 9)  # the middle of each, and how it leans


def studio_band_card(name, line, covers, brand):
  """covers: the pictures of up to three records, the newest one first."""
  img, palette = og_image._look('studio', quiet=bool(covers))
  for n in reversed(range(len(covers))):
    x, y, leans = SLEEVES[n]
    side = round(SLEEVE * (1 - 0.14 * n))
    cover = Image.open(io.BytesIO(covers[n])).convert('RGBA')
    cover = ImageOps.expand(ImageOps.fit(cover, (side * 2, side * 2), Image.LANCZOS), 8, WHITE)
    cover = cover.rotate(-leans, Image.BICUBIC, expand=True)
    cover = cover.resize((cover.width // 2, cover.height // 2), Image.LANCZOS)
    _put(img, cover, x - cover.width // 2, y - cover.height // 2, shade=120, drop=12)
  _words(img, name, 'Studio', line, palette, brand, width=540)
  return og_image.jpeg(img)


###############################################################################
# The river of the last twelve months (flow.py), as on its page: style/flow.css has these colours
# and flow.html these two trees
###############################################################################
LAND = (235, 251, 238), (244, 252, 227)  # oc-green-0, oc-lime-0
WATER = (  # --tone
  (34, 139, 230),  # oc-blue-6
  (12, 166, 120),  # oc-teal-7
  (66, 99, 235),  # oc-indigo-7
  (21, 170, 191),  # oc-cyan-6
  BLUE_9,
  (32, 201, 151),  # oc-teal-5
)
LEAVES, TRUNKS = mix(LAND[0], (55, 178, 77), 0.62), mix(LAND[0], ORANGE_9, 0.45)
FIR = (13, 1), (23, 15), (18, 15), (25, 25), (1, 25), (8, 15), (3, 15)  # in 26 x 32
CROWN = (5, 2, 21, 18), (1, 8, 25, 24)
RIVER = 286, 634  # where its room starts and ends, from the top
TODAY = 86  # how far along (of 100) the right edge of the picture is


def flow_card(title, line, streams, trees, brand):
  """streams: flow.outlines(), trees: flow.trees(). It says nobody's name."""
  big = 2
  img = _slope(*LAND)
  art = Image.new('RGBA', (WIDTH * big, HEIGHT * big), (*LAND[0], 0))
  draw = ImageDraw.Draw(art)

  def spot(along, across):
    top, bottom = RIVER
    # It comes from a little outside of the picture, or its end would show.
    return (along * WIDTH / TODAY - 4) * big, (top + across * (bottom - top) / 100) * big

  for tone, shape in streams:
    around = [spot(along / 10, across / 10) for along, across in shape]
    draw.polygon(around, WATER[tone])
    draw.line([*around, around[0]], LAND[1], 2 * big, joint='curve')
  for kind, size, along, across in trees:
    (x, y), much = spot(along, across), 1.5 * size * big
    left, top = x - 13 * much, y - 16 * much
    foot = 24 - 4 * kind
    draw.rectangle([left + 11 * much, top + foot * much, left + 15 * much, top + 31 * much], TRUNKS)
    if kind:
      for box in CROWN:
        draw.ellipse([(left, top)[n % 2] + side * much for n, side in enumerate(box)], LEAVES)
    else:
      draw.polygon([(left + a * much, top + b * much) for a, b in FIR], LEAVES)
  img.alpha_composite(art.resize(SIZE, Image.LANCZOS))
  palette = Palette(None, None, GRAY_9, GRAY_8)
  _words(img, title, '', line, palette, brand, size=84, width=WIDTH - 2 * PAD, top=140, most=1)
  return og_image.jpeg(img)
