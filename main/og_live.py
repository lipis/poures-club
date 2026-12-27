"""The picture of a live match's link (control/live.py, live_share): the court of its
broadcast, as live_stage.py sees it, and on it the scoreboard, big enough to read in a
chat. og_image.py has the tools it is drawn with.
"""

import functools
import re

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFilter

import live_stage
import og_image
from og_image import HEIGHT
from og_image import PAD
from og_image import WIDTH
from og_scenes import BLUE_7
from og_scenes import BLUE_9
from og_scenes import GRAY_6
from og_scenes import GRAY_9
from og_scenes import GREEN_7
from og_scenes import GREEN_8
from og_scenes import GREEN_9
from og_scenes import LIME_4
from og_scenes import WHITE
from og_scenes import mix

ORANGE_8 = (232, 89, 12)  # oc-orange-8
ORANGE_9 = (217, 72, 15)  # oc-orange-9
CYAN_6 = (21, 170, 191)  # oc-cyan-6
PINK_5 = (240, 101, 149)  # oc-pink-5
RED_8 = (224, 49, 49)  # oc-red-8

# Inside the lines, outside them, and the darker stripes of grass.
SURFACES = {
  'hard': (BLUE_7, BLUE_9, None),
  'clay': (ORANGE_8, ORANGE_9, None),
  'grass': (GREEN_8, GREEN_9, GREEN_7),
}
SIDES = CYAN_6, PINK_5  # the colours of the two, as on the page
TWICE = 2 * WIDTH / live_stage.WIDTH  # drawn at double the size, for smooth edges
ABOVE = 45  # pixels of the scene that stay out, on top
BOARD = 292  # where the scoreboard starts
ROW, GAP = 138, 8
SET = 100  # how wide the column of a set is


def _polygons(path):
  """The shapes of an SVG path of live_stage.py."""
  for shape in path.split('M')[1:]:
    numbers = [float(number) * TWICE for number in re.findall(r'-?\d+(?:\.\d+)?', shape)]
    yield list(zip(numbers[::2], numbers[1::2]))


@functools.cache
def _court(surface):
  """The empty court."""
  inside, outside, stripes = SURFACES[surface]
  shapes = live_stage.court()
  wall = mix(outside, GRAY_9, 0.55)
  img = Image.new('RGB', (2 * WIDTH, round(live_stage.HEIGHT * TWICE)), GRAY_9)
  draw = ImageDraw.Draw(img)
  for name, fill in (
    ('side_stands', mix(outside, GRAY_9, 0.84)),
    ('side_seats', mix(outside, GRAY_9, 0.62)),
    ('ground', outside),
    ('court', inside),
    ('stripes', stripes),
    ('lines', WHITE),
    ('net_shadow', mix(inside, GRAY_9, 0.3)),
    ('back_wall', wall),
    ('side_walls', wall),
    ('net', mix(inside, GRAY_9, 0.5)),
    ('posts', WHITE),
    ('band', WHITE),
    ('strap', WHITE),
  ):
    if fill:
      for polygon in _polygons(shapes[name]):
        draw.polygon(polygon, fill)
  img = img.resize((WIDTH, img.height // 2), Image.LANCZOS)
  return img.crop((0, ABOVE, WIDTH, ABOVE + HEIGHT)).convert('RGBA')


def live_card(sides, columns, surface, on, brand):
  """sides: [{name, photo, serving, won}]. columns: as control/live.columns() has them,
  the sets with the one they play last. on: they still play."""
  img = _court(surface).copy()
  tall = 2 * ROW + GAP
  # The scoreboard darkens what is under it, softly.
  shade = Image.new('RGBA', img.size, (*GRAY_9, 0))
  box = [PAD - 14, BOARD - 14, WIDTH - PAD + 14, BOARD + tall + 14]
  ImageDraw.Draw(shade).rounded_rectangle(box, 30, (*GRAY_9, 255))
  img.alpha_composite(shade.filter(ImageFilter.GaussianBlur(18)))
  img.alpha_composite(shade)
  draw = ImageDraw.Draw(img)
  img.alpha_composite(og_image._logo(60), (PAD, 46))
  draw.text((PAD + 76, 77), brand, WHITE, og_image._font('bold', 34), 'lm')
  text = 'LIVE' if on else 'FINAL SCORE'
  fill = RED_8 if on else GRAY_9
  og_image._pill(
    draw, WIDTH - PAD, 44, text, og_image._font('bold', 38), fill, WHITE, 'r', 64, pad=24
  )
  for number, side in enumerate(sides):
    _row(img, draw, side, number, columns, BOARD + number * (ROW + GAP))
  return og_image.jpeg(img)


def _row(img, draw, side, number, columns, y):
  left, right = PAD, WIDTH - PAD
  dim = side['won'] is False
  draw.rounded_rectangle([left, y, right, y + ROW], 14, mix(GRAY_9, WHITE, 0.1))
  draw.rectangle([left, y, left + 14, y + ROW], SIDES[number])
  face = ROW - 28
  img.alpha_composite(og_image.avatar(face, side['photo'], side['name']), (left + 32, y + 14))
  x = right - 12
  for numbers, small, winner in reversed(columns):
    x -= SET
    now = winner is None
    if now:
      draw.rectangle([x + 4, y, x + SET - 4, y + ROW], mix(GRAY_9, WHITE, 0.24))
    ink = WHITE if now or winner == number else GRAY_6
    middle = x + SET / 2, y + ROW / 2
    draw.text(middle, str(numbers[number]), ink, og_image._font('bold', 80), 'mm')
    if small[number] is not None:
      font = og_image._font('bold', 32)
      draw.text((x + SET - 4, y + 22), str(small[number]), ink, font, 'rt')
  if side['serving']:
    draw.ellipse([x - 44, y + ROW / 2 - 14, x - 16, y + ROW / 2 + 14], LIME_4)
    x -= 44
  start = left + 32 + face + 26
  name, font = og_image._fit(draw, side['name'], 'bold', 68, x - start - 20, 40)
  draw.text((start, y + ROW / 2), name, GRAY_6 if dim else WHITE, font, 'lm')
