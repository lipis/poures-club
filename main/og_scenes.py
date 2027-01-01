"""The look of each club's share images: a scene drawn with Pillow and the
colours that go with it (og_image.py puts the words and the photos on top).

Tennis is a hard court with a racket and a ball on its way, Poker a felt
table with a hand of Texas Hold'em, Warcraft III a night sky with the banners
of its four races, the Marathon a bend of the track, Cycling a mountain stage,
Trails the map of a mountain with the shape of our potato, Snow a slope that somebody has come
down on two planks and somebody else on one, Chess the green
board of chess.com, Agents a screen with a potato in dark glasses and one dead
pixel, the Bulldogs a pub with its lights on and the Studio a microphone over
its desk. Every scene is drawn once per
instance, at twice the size and scaled down so its edges come out smooth, with
the art on the right and the left kept calm for the text. A member's card uses
the scene of their first club, faded.
"""

import collections
import functools
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

WIDTH, HEIGHT = 1200, 630
S = 2  # scenes are drawn at this many times their size
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'og')
QUIET = 0.3  # how much of the art a member's card keeps
QUIETER = {'agents': 0.14, 'chess': 0.2}  # bright squares right behind the name

WHITE = (255, 255, 255)  # oc-white
GRAY_0 = (248, 249, 250)  # oc-gray-0
GRAY_2 = (233, 236, 239)  # oc-gray-2
GRAY_3 = (222, 226, 230)  # oc-gray-3
GRAY_4 = (206, 212, 218)  # oc-gray-4
GRAY_6 = (134, 142, 150)  # oc-gray-6
GRAY_7 = (73, 80, 87)  # oc-gray-7
GRAY_8 = (52, 58, 64)  # oc-gray-8
GRAY_9 = (33, 37, 41)  # oc-gray-9
RED_7 = (240, 62, 62)  # oc-red-7
RED_9 = (201, 42, 42)  # oc-red-9
GRAPE_7 = (174, 62, 201)  # oc-grape-7
GRAPE_9 = (134, 46, 156)  # oc-grape-9
TEAL_7 = (12, 166, 120)  # oc-teal-7
TEAL_9 = (8, 127, 91)  # oc-teal-9
TEAL_1 = (195, 250, 232)  # oc-teal-1
LIME_2 = (216, 245, 162)  # oc-lime-2
LIME_4 = (169, 227, 75)  # oc-lime-4
LIME_7 = (116, 184, 22)  # oc-lime-7
INDIGO_1 = (219, 228, 255)  # oc-indigo-1
INDIGO_7 = (66, 99, 235)  # oc-indigo-7
INDIGO_9 = (54, 79, 199)  # oc-indigo-9
BLUE_1 = (208, 235, 255)  # oc-blue-1
BLUE_5 = (51, 154, 240)  # oc-blue-5
BLUE_7 = (28, 126, 214)  # oc-blue-7
GREEN_1 = (211, 249, 216)  # oc-green-1
GREEN_2 = (178, 242, 187)  # oc-green-2
GREEN_4 = (81, 207, 102)  # oc-green-4
GREEN_7 = (55, 178, 77)  # oc-green-7
GREEN_8 = (47, 158, 68)  # oc-green-8
GREEN_9 = (43, 138, 62)  # oc-green-9
YELLOW_3 = (255, 224, 102)  # oc-yellow-3
YELLOW_4 = (255, 212, 59)  # oc-yellow-4
YELLOW_5 = (252, 196, 25)  # oc-yellow-5
ORANGE_1 = (255, 232, 204)  # oc-orange-1
ORANGE_7 = (247, 103, 7)  # oc-orange-7
ORANGE_3 = (255, 192, 120)  # oc-orange-3
ORANGE_9 = (217, 72, 15)  # oc-orange-9
BLUE_9 = (24, 100, 171)  # oc-blue-9

# base(size) paints the plain background, art(layer, draw) the scene on a
# see-through layer S times the card; then the colours of the words, and how
# far right the row of numbers may run before it meets the art.
Look = collections.namedtuple('Look', 'base art accent accent_text title muted room')


def mix(one, two, share):
  """A colour between two: share 0 is the first, 1 the second."""
  return tuple(int(round(a + (b - a) * share)) for a, b in zip(one, two))


def px(*values):
  """Card coordinates to the scene's own (S times bigger)."""
  if len(values) == 1 and not isinstance(values[0], (int, float)):
    return [(x * S, y * S) for x, y in values[0]]
  return [value * S for value in values]


@functools.cache
def _font(size):
  return ImageFont.truetype(os.path.join(ASSETS, 'Inter-ExtraBold.ttf'), size)


def _linear(size, top, bottom, diagonal=False):
  mask = Image.linear_gradient('L')
  if diagonal:
    mask = mask.rotate(45, resample=Image.BICUBIC, expand=True)
    mask = mask.crop((mask.width // 4, mask.height // 4, mask.width * 3 // 4, mask.height * 3 // 4))
  mask = mask.resize(size, Image.BICUBIC)
  return Image.composite(Image.new('RGB', size, bottom), Image.new('RGB', size, top), mask)


def _radial(size, inner, outer, center=(0.5, 0.5)):
  width, height = size
  reach = max(width, height) * 2
  mask = Image.radial_gradient('L').resize((reach, reach), Image.BICUBIC)
  left = reach // 2 - int(center[0] * width)
  top = reach // 2 - int(center[1] * height)
  mask = mask.crop((left, top, left + width, top + height))
  return Image.composite(Image.new('RGB', size, outer), Image.new('RGB', size, inner), mask)


def _soft(shade, blur):
  """A layer blurred by about blur card pixels. A shadow has no detail to
  lose, so it is blurred at a quarter of the size, which is far quicker."""
  small = shade.resize((shade.width // 4, shade.height // 4), Image.BILINEAR)
  small = small.filter(ImageFilter.GaussianBlur(blur * S / 4.0))
  return small.resize(shade.size, Image.BILINEAR)


def _shadow(layer, shape, offset=(6, 10), blur=10, alpha=90):
  """The shape's own outline, dark and soft, under where it will go."""
  shade = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  shape(ImageDraw.Draw(shade), (0, 0, 0, alpha), offset[0], offset[1])
  layer.alpha_composite(_soft(shade, blur))


###############################################################################
# Tennis: a hard court from the stands, a racket and a ball on its way
###############################################################################
COURT_WIDE, COURT_LONG = 10.97, 23.77  # metres, doubles
SINGLES = 1.37  # from the doubles line to the singles line
SERVICE = 6.40  # from the net to the service line
CAMERA = -7.6, -9.5, 8.2  # where we look from, the court's near corner is 0, 0
TURN, TILT, ZOOM = 33.0, 25.0, 930.0
AIM = 905, 270  # what is straight ahead of the camera, on the card


def _seen(x, y, z=0.0):
  """A point of the court (metres) on the card."""
  x, y, z = x - CAMERA[0], y - CAMERA[1], z - CAMERA[2]
  turn, tilt = math.radians(TURN), math.radians(TILT)
  x, y = x * math.cos(turn) - y * math.sin(turn), x * math.sin(turn) + y * math.cos(turn)
  depth = y * math.cos(tilt) - z * math.sin(tilt)
  up = y * math.sin(tilt) + z * math.cos(tilt)
  return AIM[0] + ZOOM * x / depth, AIM[1] - ZOOM * up / depth


def _racket(width):
  """A racket standing up, its head width card pixels wide."""
  wide, tall = int(width * 1.1), int(width * 2.75)
  racket = Image.new('RGBA', (wide * S, tall * S), (0, 0, 0, 0))
  draw = ImageDraw.Draw(racket)
  cx, rim = wide / 2.0, width * 0.075
  head = (cx - width / 2, 4, cx + width / 2, 4 + width * 1.28)
  # Strings, only inside the head.
  strings = Image.new('RGBA', racket.size, (0, 0, 0, 0))
  lines = ImageDraw.Draw(strings)
  gap = width / 13.0
  for index in range(-7, 8):
    x = cx + index * gap
    lines.line(px(x, 0, x, head[3]), fill=GRAY_0 + (225,), width=int(1.6 * S))
  for index in range(20):
    y = head[1] + index * gap
    lines.line(px(0, y, wide, y), fill=GRAY_0 + (225,), width=int(1.6 * S))
  inside = Image.new('L', racket.size, 0)
  ImageDraw.Draw(inside).ellipse(px(*head), fill=255)
  racket.paste(strings, (0, 0), ImageChops.multiply(inside, strings.getchannel('A')))
  # The throat, then the head over it, then the handle.
  neck = head[3] + width * 0.42
  for side in (-1, 1):
    draw.line(
      px(cx + side * width * 0.31, head[3] - width * 0.17, cx + side * rim * 0.6, neck),
      fill=GRAY_9 + (255,),
      width=int(rim * S),
    )
  draw.ellipse(px(*head), outline=GRAY_9 + (255,), width=int(rim * S))
  draw.arc(px(*head), 200, 340, fill=LIME_4 + (255,), width=int(rim * S))
  draw.rounded_rectangle(
    px(cx - rim * 1.1, neck - rim, cx + rim * 1.1, tall - 4), radius=6 * S, fill=GRAY_9 + (255,)
  )
  draw.rounded_rectangle(
    px(cx - rim * 1.35, neck + width * 0.22, cx + rim * 1.35, tall - 4),
    radius=7 * S,
    fill=GRAY_0 + (255,),
  )
  y = neck + width * 0.32
  while y < tall - 14:
    draw.line(
      px(cx - rim * 1.35, y + 7, cx + rim * 1.35, y), fill=GRAY_4 + (255,), width=int(2 * S)
    )
    y += width * 0.1
  return racket


def _ball(radius):
  size = int(radius * 2 * S)
  shade = _radial((size, size), LIME_2, mix(LIME_4, LIME_7, 0.75), center=(0.36, 0.3))
  ball = shade.convert('RGBA')
  draw = ImageDraw.Draw(ball)
  for cx in (-0.42, 1.42):
    draw.ellipse(
      [(cx - 0.62) * size, -0.12 * size, (cx + 0.62) * size, 1.12 * size],
      outline=GRAY_0 + (255,),
      width=max(1, int(size * 0.045)),
    )
  mask = Image.new('L', (size, size), 0)
  ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
  ball.putalpha(mask)
  return ball.rotate(-28, resample=Image.BICUBIC)


def _tennis_base(size):
  return _linear(size, TEAL_7, TEAL_9, diagonal=True)


def _tennis_art(layer, draw):
  net = COURT_LONG / 2

  def flat(x0, y0, x1, y1, fill):
    draw.polygon(px([_seen(x0, y0), _seen(x1, y0), _seen(x1, y1), _seen(x0, y1)]), fill=fill)

  flat(0, 0, COURT_WIDE, COURT_LONG, BLUE_7 + (255,))
  half = 0.05
  white = GRAY_0 + (255,)
  for x in (0, SINGLES, COURT_WIDE - SINGLES, COURT_WIDE):
    flat(x - half, 0, x + half, COURT_LONG, white)
  flat(COURT_WIDE / 2 - half, net - SERVICE, COURT_WIDE / 2 + half, net + SERVICE, white)
  for y in (0, COURT_LONG):
    flat(0, y - half, COURT_WIDE, y + half, white)
  for y in (net - SERVICE, net + SERVICE):
    flat(SINGLES, y - half, COURT_WIDE - SINGLES, y + half, white)
  # The net and its shadow.
  flat(-0.9, net, COURT_WIDE + 0.9, net + 1.1, GRAY_9 + (60,))
  ends = -0.9, COURT_WIDE + 0.9
  mesh = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  lines = ImageDraw.Draw(mesh)
  tall = 1.0
  lines.polygon(
    px([_seen(ends[0], net), _seen(ends[1], net), _seen(ends[1], net, tall)])
    + px([_seen(ends[0], net, tall)]),
    fill=GRAY_9 + (90,),
  )
  for index in range(65):
    x = ends[0] + (ends[1] - ends[0]) * index / 64.0
    lines.line(px([_seen(x, net), _seen(x, net, tall)]), fill=GRAY_9 + (150,), width=S)
  for index in range(6):
    z = tall * index / 6.0
    lines.line(px([_seen(ends[0], net, z), _seen(ends[1], net, z)]), fill=GRAY_9 + (150,), width=S)
  layer.alpha_composite(mesh)
  draw.line(
    px([_seen(ends[0], net, tall), _seen(ends[1], net, tall)]), fill=white, width=int(6 * S)
  )
  for x in ends:
    draw.line(px([_seen(x, net), _seen(x, net, tall + 0.08)]), fill=GRAY_9 + (255,), width=5 * S)

  racket = _racket(196).rotate(-34, resample=Image.BICUBIC, expand=True)
  spot = int(1010 * S - racket.width / 2), int(452 * S - racket.height / 2)
  shade = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  shade.paste((0, 0, 0, 120), (spot[0] - 14 * S, spot[1] + 22 * S), racket)
  layer.alpha_composite(_soft(shade, 9))
  layer.alpha_composite(racket, spot)

  # The ball, with the air behind it.
  x, y, radius = 800, 236, 46
  for index in range(26, 0, -1):
    share = index / 26.0
    trail = radius * (1 - share * 0.75)
    air = Image.new('L', (int(trail * 2 * S),) * 2, 0)
    ImageDraw.Draw(air).ellipse([0, 0, air.width - 1, air.height - 1], fill=int(26 * (1 - share)))
    at = int((x - share * 150 - trail) * S), int((y - share * 84 - trail) * S)
    layer.paste(Image.new('RGBA', air.size, LIME_2 + (255,)), at, air)
  ball = _ball(radius)
  layer.alpha_composite(ball, (int((x - radius) * S), int((y - radius) * S)))


###############################################################################
# Agents: a wall of green code and a screen with a potato in dark glasses
###############################################################################
GLYPHS = '01ΠΟΥΡΕΣΑΒΓΔΖΘΛΞΣΦΨΩ<>/{}=+*'


def _agents_base(size):
  """Dark screen with faint columns of green code, brighter at the bottom of
  each drop and dimmer on the left, where the words go."""
  rng = random.Random(2002)
  scale = size[0] / float(WIDTH)
  img = Image.new('RGBA', size, GRAY_9 + (255,))
  overlay = Image.new('RGBA', size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  font = ImageFont.truetype(os.path.join(ASSETS, 'Inter-Medium.ttf'), int(22 * scale))
  for x in range(10, WIDTH, 30):
    length = rng.randint(6, 18)
    start = rng.randint(-8, 20)
    for index in range(length):
      y = (start + index) * 28
      if y < 0 or y > HEIGHT:
        continue
      alpha = 25 + int(110 * (index + 1) / length)
      last = index == length - 1
      fill = GREEN_2 + (min(255, alpha + 60),) if last else GREEN_4 + (alpha,)
      draw.text((x * scale, y * scale), rng.choice(GLYPHS), font=font, fill=fill)
  img.alpha_composite(overlay)
  dark = Image.new('RGBA', size, GRAY_9 + (0,))
  shade = Image.linear_gradient('L').rotate(-90).resize(size)
  dark.putalpha(shade.point(lambda value: int(60 + value * 0.7)))
  img.alpha_composite(dark)
  return img.convert('RGB')


# The potato of the logo, undercover: o skin, g glasses, w their shine, m the
# mouth, e the earpiece, s the suit, t the shirt, k the tie. The x never lights.
POTATO = [
  '......................',
  '......oooooooooo......',
  '....oooooooooooooo....',
  '...ooooooooooooxooo...',
  '..oooooooooooooooooo..',
  '..oooooooooooooooooo..',
  '..oggggggggggggggggo..',
  '..oogwwgggoogwwgggoe..',
  '..oogwggggoogwggggoe..',
  '..ooogggoooooogggooe..',
  '..ooooooooooooooooeo..',
  '...ooooooooooooooooe..',
  '...oooommmmmmmoooeo...',
  '....oooooooooooooe....',
  '......oooooooooo.e....',
  '.....sssttkkttsss.....',
  '..ssssssttkkttssssss..',
  '.sssssssstkktssssssss.',
  '.ssssssssskksssssssss.',
]
PIXELS = {
  'o': GREEN_4,
  'g': (0, 0, 0),
  'w': GRAY_0,
  'm': GREEN_9,
  'e': GRAY_0,
  's': GRAY_6,
  't': GRAY_0,
  'k': GREEN_7,
  'x': (0, 0, 0),
}


def _agents_art(layer, draw):
  pixel, gap = 18, 4
  step = pixel + gap
  wide = len(POTATO[0]) * step - gap
  tall = len(POTATO) * step - gap
  left, top, edge = 662, 74, 22
  box = left - edge, top - edge, left + wide + edge, top + tall + edge
  # The light of the screen on what is around it.
  light = Image.new('L', layer.size, 0)
  ImageDraw.Draw(light).rounded_rectangle(px(*box), radius=30 * S, fill=110)
  halo = Image.new('RGBA', layer.size, GREEN_7 + (0,))
  halo.putalpha(_soft(light, 34))
  layer.alpha_composite(halo)
  middle = (box[0] + box[2]) / 2
  draw.polygon(
    px(
      [
        (middle - 52, box[3]),
        (middle + 52, box[3]),
        (middle + 70, box[3] + 46),
        (middle - 70, box[3] + 46),
      ]
    ),
    fill=GRAY_8 + (255,),
  )
  draw.rounded_rectangle(
    px(middle - 130, box[3] + 42, middle + 130, box[3] + 58), radius=8 * S, fill=GRAY_7 + (255,)
  )
  draw.rounded_rectangle(px(*box), radius=30 * S, fill=GRAY_7 + (255,))
  draw.rounded_rectangle(
    px(box[0] + 8, box[1] + 8, box[2] - 8, box[3] - 8),
    radius=22 * S,
    fill=mix(GRAY_9, (0, 0, 0), 0.45) + (255,),
  )
  off = mix(GRAY_9, GREEN_9, 0.28)
  for row, line in enumerate(POTATO):
    for column, kind in enumerate(line):
      x, y = left + column * step, top + row * step
      draw.rounded_rectangle(
        px(x, y, x + pixel, y + pixel), radius=4 * S, fill=PIXELS.get(kind, off) + (255,)
      )


###############################################################################
# Poker: a felt table, a hand of Texas Hold'em and a few stacks of chips
###############################################################################
def _suit(draw, suit, cx, cy, size, fill):
  """A card suit ('s', 'h', 'd' or 'c') about size wide, centred."""
  if suit == 'd':
    half = size * 0.4
    draw.polygon(
      [(cx, cy - size * 0.54), (cx + half, cy), (cx, cy + size * 0.54), (cx - half, cy)], fill=fill
    )
    return
  stem = [(cx - size * 0.17, cy + size * 0.54), (cx + size * 0.17, cy + size * 0.54)]
  if suit == 'c':
    radius = size * 0.24
    for x, y in ((0, -0.26), (-0.27, 0.08), (0.27, 0.08), (0, 0)):
      draw.ellipse(
        [
          cx + x * size - radius,
          cy + y * size - radius,
          cx + x * size + radius,
          cy + y * size + radius,
        ],
        fill=fill,
      )
    draw.polygon(stem + [(cx, cy)], fill=fill)
    return
  # A heart, and a spade is one upside down on a stem.
  turn = -1 if suit == 's' else 1
  lobes = cy - turn * size * 0.17
  radius = size * 0.27
  for side in (-1, 1):
    x = cx + side * size * 0.235
    draw.ellipse([x - radius, lobes - radius, x + radius, lobes + radius], fill=fill)
  draw.polygon(
    [
      (cx - size * 0.48, lobes + turn * size * 0.09),
      (cx + size * 0.48, lobes + turn * size * 0.09),
      (cx, cy + turn * size * 0.54),
    ],
    fill=fill,
  )
  if suit == 's':
    draw.polygon(stem + [(cx, cy + size * 0.1)], fill=fill)


def _card(rank, suit, width, height):
  card = Image.new('RGBA', (width, height), (0, 0, 0, 0))
  draw = ImageDraw.Draw(card)
  draw.rounded_rectangle(
    [0, 0, width - 1, height - 1],
    radius=int(width * 0.09),
    fill=GRAY_0 + (255,),
    outline=GRAY_4 + (255,),
    width=S,
  )
  colour = RED_7 if suit in 'hd' else GRAY_9
  font = _font(int(width * (0.25 if len(rank) == 1 else 0.22)))
  draw.text((width * 0.18, height * 0.13), rank, font=font, fill=colour, anchor='mm')
  _suit(draw, suit, width * 0.18, height * 0.29, width * 0.16, colour)
  _suit(draw, suit, width * 0.5, height * 0.58, width * 0.44, colour)
  return card


# The club's own chips as they lie on a table (bin/poker_chips.py): the size of one, where the
# middle of its face is, and how much higher the next one on top of it lies.
CHIP = 112, 56
FACE = 21
THICK = 14


@functools.cache
def _chip(value):
  """The four turns of a chip."""
  width, height = px(*CHIP)
  drawing = Image.open(os.path.join(ASSETS, 'chips', '%d.png' % value)).convert('RGBA')
  return [drawing.crop((0, top, width, top + height)) for top in range(0, 4 * height, height)]


def _chips(layer, x, y, count, value, seed):
  """A stack of chips, the face of the lowest at (x, y), none sitting quite square on the one
  below."""
  rng = random.Random(seed)
  first, *others = _chip(value)
  for index in range(count):
    slip = rng.uniform(-3, 3) if index else 0
    left, top = px(x - CHIP[0] / 2.0 + slip, y - index * THICK - FACE)
    turn = rng.choice(others) if index < count - 1 else first
    layer.alpha_composite(turn, (int(left), int(top)))


def _poker_base(size):
  return _radial(size, mix(GREEN_9, GREEN_7, 0.25), mix(GREEN_9, GRAY_9, 0.7), center=(0.72, 0.6))


# Texas Hold'em: five cards on the table and two in hand, a royal flush with
# the 7 and the 2 of the club's bounty in between.
BOARD = [('Q', 's'), ('7', 'd'), ('J', 's'), ('2', 'h'), ('10', 's')]
HAND = [('A', 's', 742, 452, -9), ('K', 's', 836, 458, 8)]  # its centre and its tilt


def _poker_art(layer, draw):
  def deal(rank, suit, x, y, width, tilt=0):
    card = _card(rank, suit, width * S, int(width * 1.42) * S)
    card = card.rotate(-tilt, resample=Image.BICUBIC, expand=True)
    left, top = int(x * S - card.width / 2), int(y * S - card.height / 2)
    shade = Image.new('RGBA', layer.size, (0, 0, 0, 0))
    shade.paste((0, 0, 0, 110), (left - 4 * S, top + 8 * S), card)
    layer.alpha_composite(_soft(shade, 7))
    layer.alpha_composite(card, (left, top))

  for index, (rank, suit) in enumerate(BOARD):
    deal(rank, suit, 672 + 112 * index, 190, 102)
  for rank, suit, x, y, tilt in HAND:
    deal(rank, suit, x, y, 156, tilt)
  stacks = [
    (1128, 496, 3, 500, 4),
    (1020, 506, 5, 100, 1),
    (1096, 560, 2, 1000, 2),
    (976, 568, 3, 25, 3),
  ]
  for x, y, count, value, seed in stacks:
    _shadow(
      layer,
      lambda d, fill, dx, dy, x=x, y=y: d.ellipse(
        px(x - 60 + dx, y - 6 + dy, x + 60 + dx, y + 36 + dy), fill=fill
      ),
      offset=(0, 4),
      blur=6,
      alpha=120,
    )
    _chips(layer, x, y, count, value, seed)


###############################################################################
# Warcraft III: a night sky, a gold frame and the banners of the four races
###############################################################################
BANNERS = [('human', BLUE_7), ('orc', GREEN_8), ('undead', GRAPE_7), ('nightelf', INDIGO_7)]


@functools.cache
def _race_icon(key, size):
  path = os.path.join(ASSETS, 'races', '%s.png' % key)
  return Image.open(path).convert('RGBA').resize((size, size), Image.LANCZOS)


def _warcraft_base(size):
  return _linear(size, mix(GRAY_9, INDIGO_9, 0.42), mix(GRAY_9, INDIGO_9, 0.06))


def _warcraft_art(layer, draw):
  rng = random.Random(2002)
  for _ in range(170):
    x, y = rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT * 0.8)
    radius = rng.choice([0.8, 1, 1, 1.4, 2])
    light = rng.randint(50, 210)
    # None behind the words: a star there reads as a dot on a letter.
    if x < 660 and y > 150:
      continue
    draw.ellipse(px(x - radius, y - radius, x + radius, y + radius), fill=WHITE + (light,))
  # Hills on the horizon, darker than the sky.
  ridge = [(0, HEIGHT)]
  x = 0
  while x <= WIDTH:
    ridge.append((x, HEIGHT - 46 - 34 * math.sin(x / 97.0) - rng.uniform(0, 26)))
    x += rng.randint(22, 46)
  ridge += [(WIDTH, HEIGHT - 60), (WIDTH, HEIGHT)]
  draw.polygon(px(ridge), fill=mix(GRAY_9, INDIGO_9, 0.16) + (255,))

  gold = YELLOW_5
  lefts, wide, tail = [686, 806, 926, 1046], 98, 34
  lengths = [372, 430, 398, 344]

  def shape(left, length, inset=0):
    return [
      (left + inset, 36),
      (left + wide - inset, 36),
      (left + wide - inset, length - inset * 1.6),
      (left + wide / 2, length - tail - inset * 0.6),
      (left + inset, length - inset * 1.6),
    ]

  for (key, colour), left, length in zip(BANNERS, lefts, lengths):
    _shadow(
      layer,
      lambda d, fill, dx, dy, left=left, length=length: d.polygon(
        px([(x + dx, y + dy) for x, y in shape(left, length)]), fill=fill
      ),
      offset=(8, 10),
      blur=9,
      alpha=120,
    )
    draw.polygon(px(shape(left, length)), fill=gold + (255,))
    draw.polygon(px(shape(left, length, 5)), fill=colour + (255,))
    # The lower part a shade darker, as cloth hangs.
    draw.polygon(
      px(
        [
          (left + 5, length * 0.62),
          (left + wide - 5, length * 0.62),
          (left + wide - 5, length - 8),
          (left + wide / 2, length - tail - 3),
          (left + 5, length - 8),
        ]
      ),
      fill=mix(colour, GRAY_9, 0.22) + (255,),
    )
    draw.line(px(left + 14, 42, left + 14, length - 30), fill=gold + (150,), width=S)
    draw.line(px(left + wide - 14, 42, left + wide - 14, length - 30), fill=gold + (150,), width=S)
    icon = _race_icon(key, 56 * S)
    layer.alpha_composite(icon, (int((left + wide / 2 - 28) * S), int((length * 0.3) * S)))
    cx, cy = left + wide / 2, length * 0.3 + 86
    draw.polygon(px([(cx, cy - 9), (cx + 7, cy), (cx, cy + 9), (cx - 7, cy)]), fill=gold + (255,))
  # The rod they hang from.
  draw.rounded_rectangle(px(664, 30, 1166, 42), radius=6 * S, fill=gold + (255,))
  draw.rounded_rectangle(px(664, 37, 1166, 42), radius=3 * S, fill=mix(gold, GRAY_9, 0.3) + (255,))
  # A thin gold frame around it all, with a stud in each corner.
  draw.rounded_rectangle(
    px(16, 16, WIDTH - 16, HEIGHT - 16), radius=20 * S, outline=gold + (120,), width=2 * S
  )
  for cx in (16, WIDTH - 16):
    for cy in (16, HEIGHT - 16):
      inner_x = cx + (14 if cx < WIDTH / 2 else -14)
      inner_y = cy + (14 if cy < HEIGHT / 2 else -14)
      draw.polygon(
        px(
          [
            (inner_x, inner_y - 9),
            (inner_x + 9, inner_y),
            (inner_x, inner_y + 9),
            (inner_x - 9, inner_y),
          ]
        ),
        fill=gold + (230,),
      )


###############################################################################
# Marathon: the bend of a running track, six lanes around the infield
###############################################################################
LANES, LANE, INFIELD = 6, 62, 540
TRACK_CENTER = 1610, 770


def _marathon_base(size):
  return _linear(size, ORANGE_7, RED_9, diagonal=True)


def _turned(text, size, angle, fill):
  """A word on its own little layer, turned by angle degrees."""
  font = _font(size)
  box = font.getbbox(text)
  word = Image.new('RGBA', (box[2] + 8 * S, box[3] + 8 * S), (0, 0, 0, 0))
  ImageDraw.Draw(word).text((4 * S, 4 * S), text, font=font, fill=fill)
  return word.rotate(angle, resample=Image.BICUBIC, expand=True)


def _marathon_art(layer, draw):
  cx, cy = TRACK_CENTER
  outer = INFIELD + LANES * LANE
  draw.ellipse(
    px(cx - outer, cy - outer, cx + outer, cy + outer), fill=mix(RED_9, GRAY_9, 0.18) + (255,)
  )
  draw.ellipse(px(cx - INFIELD, cy - INFIELD, cx + INFIELD, cy + INFIELD), fill=GREEN_8 + (255,))
  # Mown stripes on the grass, as rings around the same centre.
  for ring in range(INFIELD - 60, 0, -120):
    draw.ellipse(
      px(cx - ring, cy - ring, cx + ring, cy + ring), outline=GREEN_7 + (255,), width=60 * S
    )
  for lane in range(LANES + 1):
    radius = INFIELD + lane * LANE
    draw.ellipse(
      px(cx - radius, cy - radius, cx + radius, cy + radius), outline=GRAY_0 + (240,), width=4 * S
    )

  def spot(radius, degrees):
    return (
      cx + radius * math.cos(math.radians(degrees)),
      cy + radius * math.sin(math.radians(degrees)),
    )

  # The finish line across every lane, and each lane's number before it.
  line = 205.0
  draw.polygon(
    px(
      [spot(INFIELD, line), spot(outer, line), spot(outer, line + 0.9), spot(INFIELD, line + 0.9)]
    ),
    fill=GRAY_0 + (255,),
  )
  for lane in range(LANES):
    radius = INFIELD + (lane + 0.5) * LANE
    degrees = line - 2.6 * INFIELD / radius - 1.2
    word = _turned(str(lane + 1), 34 * S, 270 - degrees, GRAY_0 + (235,))
    x, y = spot(radius, degrees)
    layer.alpha_composite(word, (int(x * S - word.width / 2), int(y * S - word.height / 2)))


###############################################################################
# Cycling: a mountain stage, with the road winding up to the summit
###############################################################################
def _ridge(rng, points, step=9, rough=5):
  """The control points joined by a line that is a little rocky."""
  line = []
  for (x0, y0), (x1, y1) in zip(points, points[1:]):
    count = max(1, int((x1 - x0) / step))
    for index in range(count):
      share = index / float(count)
      line.append((x0 + (x1 - x0) * share, y0 + (y1 - y0) * share + rng.uniform(-rough, rough)))
  line.append(points[-1])
  return line


def _cycling_base(size):
  return _linear(size, mix(INDIGO_9, GRAY_9, 0.3), BLUE_5)


def _cycling_art(layer, draw):
  rng = random.Random(1903)
  # The sun low over the far range, with its glow.
  light = Image.new('L', layer.size, 0)
  ImageDraw.Draw(light).ellipse(px(700, 190, 880, 370), fill=120)
  glow = Image.new('RGBA', layer.size, YELLOW_3 + (0,))
  glow.putalpha(_soft(light, 40))
  layer.alpha_composite(glow)
  draw = ImageDraw.Draw(layer)
  draw.ellipse(px(748, 238, 832, 322), fill=YELLOW_3 + (255,))
  ranges = [
    (
      [
        (0, 520),
        (150, 470),
        (300, 500),
        (470, 420),
        (640, 450),
        (800, 360),
        (960, 400),
        (1200, 320),
      ],
      mix(BLUE_5, INDIGO_9, 0.45),
    ),
    (
      [
        (300, 630),
        (460, 560),
        (600, 500),
        (740, 430),
        (860, 350),
        (960, 400),
        (1080, 380),
        (1200, 440),
      ],
      mix(INDIGO_9, GRAY_9, 0.2),
    ),
    (
      [(560, 630), (700, 570), (840, 470), (960, 330), (1050, 200), (1120, 290), (1200, 360)],
      mix(INDIGO_9, GRAY_9, 0.55),
    ),
  ]
  for points, colour in ranges:
    line = _ridge(rng, points)
    draw.polygon(px(line + [(WIDTH, HEIGHT), (points[0][0], HEIGHT)]), fill=colour + (255,))
  # Snow on the summit.
  draw.polygon(
    px(
      [
        (1050, 200),
        (1010, 262),
        (1028, 252),
        (1042, 276),
        (1058, 254),
        (1074, 272),
        (1088, 250),
      ]
    ),
    fill=GRAY_0 + (245,),
  )
  # The road: hairpin after hairpin up to the top.
  road = [
    (700, 640),
    (880, 572),
    (770, 540),
    (950, 486),
    (850, 452),
    (990, 404),
    (916, 372),
    (1020, 330),
    (968, 300),
    (1040, 268),
  ]
  draw.line(px(road), fill=GRAY_0 + (235,), width=5 * S, joint='curve')
  # The flag on the summit.
  draw.line(px(1050, 202, 1050, 152), fill=GRAY_0 + (255,), width=3 * S)
  draw.polygon(px([(1052, 152), (1092, 164), (1052, 178)]), fill=YELLOW_4 + (255,))


###############################################################################
# Trails: the map of a mountain, and the path up to the top of it
###############################################################################
# The mountain is the potato of the logo: its outline, as curves from a first point.
SPUD = -22, 2
SPUD_CURVES = (
  ((-1.2, -9.5), (5, -18), (15, -19.5)),
  ((6, -0.9), (9.5, 2.6), (14.5, 2.3)),
  ((8.5, -0.5), (14.5, 5), (14.5, 13.2)),
  ((0, 9.5), (-8, 16.5), (-18, 17.5)),
  ((-6.5, 0.7), (-10, -1.3), (-15.5, -1.5)),
  ((-6.3, -0.3), (-9.8, -5.5), (-10.5, -12)),
)
CONTOURS, THICK = 19, 5  # lines of the same height, and every which one is a thick one
FOOT, PEAK = (908, 384), (998, 218)  # the middle of the lowest line and of the highest
TRAIL = [
  (740, 720), (812, 616), (900, 576), (992, 604), (1072, 554), (1062, 478), (968, 440), (872, 408),
  (862, 340), (924, 308), (1006, 350), (1080, 320), (1066, 256), PEAK,
]  # fmt: skip


def _curve(points, steps=20):
  """A smooth line through all of the points."""
  line = []
  for i in range(len(points) - 1):
    a, b, c, d = (points[min(max(i + n, 0), len(points) - 1)] for n in (-1, 0, 1, 2))
    for step in range(steps):
      t = step / steps
      line.append(
        tuple(
          0.5
          * (
            2 * q
            + (r - p) * t
            + (2 * p - 5 * q + 4 * r - w) * t**2
            + (3 * q - p - 3 * r + w) * t**3
          )
          for p, q, r, w in zip(a, b, c, d)
        )
      )
  return [*line, points[-1]]


def _dashes(line, dash, gap):
  """The line in pieces of dash, with a gap after each."""
  pieces, piece, left, on = [], [line[0]], dash, True
  for (x0, y0), (x1, y1) in zip(line, line[1:]):
    length = gone = math.hypot(x1 - x0, y1 - y0)
    while gone > left:
      gone -= left
      spot = x1 + (x0 - x1) * gone / length, y1 + (y0 - y1) * gone / length
      if on:
        pieces.append([*piece, spot])
      piece, on = [spot], not on
      left = dash if on else gap
    left -= gone
    piece.append((x1, y1))
  return pieces + [piece] * on


def _spud(middle, size, turn, steps=16):
  """The outline of the potato around there, so many times its size."""
  line, (x, y) = [], SPUD
  for one, two, end in SPUD_CURVES:
    for step in range(steps):
      t = step / steps
      parts = 3 * t * (1 - t) ** 2, 3 * t**2 * (1 - t), t**3
      line.append(
        tuple(
          start + sum(part * point[n] for part, point in zip(parts, (one, two, end)))
          for n, start in enumerate((x, y))
        )
      )
    x, y = x + end[0], y + end[1]
  cos, sin = math.cos(math.radians(turn)), math.sin(math.radians(turn))
  return [
    (middle[0] + size * (x * cos - y * sin), middle[1] + size * (x * sin + y * cos))
    for x, y in line
  ]


def _trails_base(size):
  return _linear(size, mix(GREEN_9, GRAY_9, 0.5), mix(TEAL_9, GRAY_9, 0.15), diagonal=True)


def _trails_art(layer, draw):
  # From dark woods to snow, a lighter green on every line.
  shades = [mix(TEAL_9, GRAY_9, 0.3), TEAL_9, TEAL_7, GREEN_2, WHITE]
  for n in range(CONTOURS):
    share = n / (CONTOURS - 1)
    middle = [foot + (peak - foot) * share for foot, peak in zip(FOOT, PEAK)]
    shape = _spud(middle, 26 * (1 - share) ** 1.25 + 0.9, 28 * share - 14)
    # The first ones are only lines, far out behind the words.
    if n > 2:
      at = (n - 3) / (CONTOURS - 4) * (len(shades) - 1.001)
      colour = mix(shades[int(at)], shades[int(at) + 1], at % 1)
      draw.polygon(px(shape), fill=colour + (255,))
    thick = n % THICK == THICK - 1
    line = mix(TEAL_1, TEAL_9, share)
    draw.line(
      px([*shape, *shape[:2]]),
      fill=line + ((44 if n < 3 else 80) + 50 * thick,),
      width=(4 if thick else 2) * S,
      joint='curve',
    )
  # The path, in the paint that marks one, and the flag at the end of it.
  for piece in _dashes(_curve(TRAIL), 17, 14):
    draw.line(px(piece), fill=mix(TEAL_9, GRAY_9, 0.55) + (255,), width=13 * S, joint='curve')
  for piece in _dashes(_curve(TRAIL), 17, 14):
    draw.line(px(piece), fill=YELLOW_4 + (255,), width=7 * S, joint='curve')
  x, y = PEAK
  draw.line(px(x, y + 4, x, y - 74), fill=GRAY_9 + (255,), width=5 * S)
  draw.polygon(px([(x + 2, y - 74), (x + 58, y - 57), (x + 2, y - 38)]), fill=RED_7 + (255,))


###############################################################################
# Snow: a slope with pines on it, and who has been there: two planks, and one
###############################################################################
SLOPE = [(560, 660), (680, 560), (800, 430), (930, 330), (1060, 250), (1200, 196)]
# The middle of each track, from the top of the slope to the bottom of the card.
SKIS = [(1128, 236), (1086, 290), (1120, 346), (1040, 414), (1072, 492), (960, 570), (984, 660)]
SNOWBOARD = [(1164, 226), (1182, 300), (1128, 372), (1176, 452), (1100, 540), (1146, 660)]
PINES = (  # (x, where it stands, how tall)
  (742, 520, 96), (806, 470, 120), (868, 420, 84), (690, 596, 78), (776, 606, 128), (932, 372, 62),
)  # fmt: skip


def _snow_base(size):
  return _linear(size, mix(BLUE_9, GRAY_9, 0.5), mix(BLUE_7, BLUE_9, 0.35), diagonal=True)


def _pine(draw, x, foot, tall):
  """With what has stayed on its branches."""
  wide = tall * 0.3
  draw.rectangle(px(x - tall * 0.04, foot - 4, x + tall * 0.04, foot + tall * 0.1), fill=GRAY_8)
  for n in range(3):
    top, low = foot - tall * (1 - n * 0.27), foot - tall * (0.5 - n * 0.25)
    half = wide * (0.62 + n * 0.19)
    green = [(x, top), (x + half, low), (x - half, low)]
    draw.polygon(px(green), fill=mix(TEAL_9, GRAY_9, 0.35) + (255,))
    drop = (low - top) * 0.46
    lies = [(x, top), (x + half * 0.46, top + drop), (x + half * 0.14, top + drop * 0.8)]
    lies += [(x - half * 0.12, top + drop * 1.15), (x - half * 0.46, top + drop)]
    draw.polygon(px(lies), fill=WHITE + (255,))


def _track(layer, middle, lines):
  """What is left behind in the snow: wider the closer it gets. lines: (how far from the middle,
  how wide), for one of it."""
  draw, line = ImageDraw.Draw(layer), _curve(middle)
  for n, (one, two) in enumerate(zip(line, line[1:])):
    near = 0.35 + 0.65 * n / len(line)
    for far, wide in lines:
      shift = far * near
      ends = [(one[0] + shift, one[1]), (two[0] + shift, two[1])]
      draw.line(
        px(ends), fill=mix(BLUE_1, BLUE_5, 0.5) + (255,), width=max(1, round(wide * near * S))
      )


def _snow_art(layer, draw):
  rng = random.Random(1965)  # the year of two skis tied together, the first snowboard
  behind = [(440, 650), (560, 490), (660, 380), (760, 250), (850, 310), (960, 170), (1080, 250)]
  line = _ridge(rng, [*behind, (WIDTH, 130)])
  far = mix(BLUE_7, BLUE_1, 0.34)
  draw.polygon(px([*line, (WIDTH, HEIGHT)]), fill=far + (255,))
  for x, y, size in ((760, 250, 1), (960, 170, 1.25)):
    cap = [(0, 0), (-44, 48), (-24, 42), (-8, 64), (8, 44), (26, 58), (40, 34)]
    draw.polygon(px([(x + a * size, y + b * size) for a, b in cap]), fill=WHITE + (255,))
  slope = _curve(SLOPE)
  draw.polygon(px([*slope, (WIDTH, HEIGHT), (560, HEIGHT)]), fill=WHITE + (255,))
  # Where the light doesn't reach.
  shade = [(x, y + 92 + (x - 560) * 0.2) for x, y in slope]
  draw.polygon(px([*shade, (WIDTH, HEIGHT), (560, HEIGHT)]), fill=mix(WHITE, BLUE_1, 0.45) + (255,))
  _track(layer, SKIS, ((-11, 6), (11, 6)))
  _track(layer, SNOWBOARD, ((0, 20),))
  for pine in sorted(PINES, key=lambda one: one[1]):
    _pine(draw, *pine)
  # It is still coming down, and only a little of it over the words.
  air = Image.new('RGBA', layer.size, WHITE + (0,))
  draw = ImageDraw.Draw(air)
  for _ in range(190):
    x, y, size = rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT), rng.uniform(2, 6.5)
    alpha = round(215 * max(0.1, min(1, (x - 420) / 320)))
    box = px(x, y, x + size, y + size)
    draw.rounded_rectangle(box, radius=size * S * 0.4, fill=WHITE + (alpha,))
  layer.alpha_composite(air)


###############################################################################
# Chess: the green board of chess.com up close, the way we play
###############################################################################
SQUARE = 126  # a side on the card: five rows, with the h8 corner top right
# The colours of .chess-board (chess-stage.css), the exception to Open Color.
LIGHT, DARK = (238, 238, 210), (118, 150, 86)
MOVED = {LIGHT: (245, 246, 130), DARK: (185, 202, 67)}
# Carlsen's 50.Qh6+ that won the 2016 world title, as in the tour of the clubs.
CHESS_FEN = '2R5/4bppk/1p1p3Q/5R1P/4P3/5P2/r4q1P/7K'
CHESS_MOVE = (5, 4), (7, 2)  # (file, row from the top) of f4 and h6


@functools.cache
def _chess_piece(name):
  return Image.open(os.path.join(ASSETS, 'chess', name + '.png')).convert('RGBA')


def _chess_pieces():
  """(piece file, file, row from the top) of everything on the board."""
  for row, squares in enumerate(CHESS_FEN.split('/')):
    file = 0
    for one in squares:
      if one.isdigit():
        file += int(one)
      else:
        yield ('w' if one.isupper() else 'b') + one.upper(), file, row
        file += 1


def _chess_base(size):
  return _linear(size, mix(GRAY_9, GRAY_8, 0.2), mix(GRAY_8, GRAY_7, 0.5), diagonal=True)


def _chess_art(layer, draw):
  side = SQUARE * S
  board = Image.new('RGBA', (side * 8, side * 8))
  on_board = ImageDraw.Draw(board)
  for file in range(8):
    for row in range(8):
      colour = DARK if (file + row) % 2 else LIGHT
      if (file, row) in CHESS_MOVE:
        colour = MOVED[colour]
      x, y = file * side, row * side
      on_board.rectangle((x, y, x + side - 1, y + side - 1), fill=colour + (255,))
  for name, file, row in _chess_pieces():
    piece = _chess_piece(name).resize((side, side), Image.LANCZOS)
    board.alpha_composite(piece, (file * side, row * side))
  left = board.width - layer.width
  board = board.crop((left, 0, left + layer.width, layer.height))
  # The board thins out towards the words on the left.
  fade = Image.new('L', (WIDTH, 1))
  for x in range(WIDTH):
    share = max(0, min(1, (x - 500) / 300))
    fade.putpixel((x, 0), round(255 * share * share * (3 - 2 * share)))
  fade = fade.resize(layer.size, Image.BILINEAR)
  board.putalpha(ImageChops.multiply(board.getchannel('A'), fade))
  layer.alpha_composite(board)


###############################################################################
# Bulldogs: a pub at night and the smaller door with the food, with somebody in them already
###############################################################################
# The street of their page (static/img/bulldogs/) as one picture, twice its size: the two houses,
# the shadows, the sign and a taxi, without a season, a sky or the ground.
PUB = os.path.join(ASSETS, 'pub.png')
PUB_LEFT, PUB_TALL = 571, 490  # on the card, where it stands on the bottom
# The ground goes on under the words: (where each part begins, of its height, the colour), as in
# .dogs-front::before (bulldogs.css).
STREET = ((0.8095, GRAY_9), (0.8145, GRAY_7), (0.8796, GRAY_6), (0.8931, GRAY_8))
STARS = ((612, 96), (704, 44), (792, 108), (868, 62), (961, 118), (1046, 50), (1132, 92))


def _bulldogs_base(size):
  return _linear(size, mix(INDIGO_9, GRAY_9, 0.66), mix(RED_9, GRAY_9, 0.76), diagonal=True)


def _bulldogs_art(layer, draw):
  pub = Image.open(PUB).convert('RGBA')
  wide, tall = round(PUB_TALL * pub.width / pub.height) * S, PUB_TALL * S
  pub = pub.resize((wide, tall), Image.LANCZOS)
  left, top = PUB_LEFT * S, layer.height - tall
  for share, colour in STREET:
    draw.rectangle((0, top + round(tall * share), layer.width, layer.height), fill=colour + (255,))
  for x, y in px(STARS):
    draw.ellipse((x - 2 * S, y - 2 * S, x + 2 * S, y + 2 * S), fill=WHITE + (190,))
  layer.alpha_composite(pub.crop((0, 0, min(wide, layer.width - left), tall)), (left, top))


###############################################################################
# The Studio: foam on the wall, the red light, and a microphone over the desk
###############################################################################
FOAM = 84  # a side of one piece of it on the card
MIC = 806, 232  # its middle
FADERS = (0.3, 0.62, 0.44, 0.8, 0.2, 0.55, 0.7, 0.36, 0.5, 0.74, 0.28, 0.6)


def _studio_base(size):
  return _linear(size, mix(GRAPE_9, GRAY_9, 0.72), mix(ORANGE_9, GRAY_9, 0.78), diagonal=True)


def _studio_art(layer, draw):
  # The wall, that thins out towards the words.
  wall = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  on_wall = ImageDraw.Draw(wall)
  for left in range(WIDTH - FOAM * 8, WIDTH, FOAM):
    for top in range(-20, HEIGHT, FOAM):
      right, bottom, x, y = left + FOAM, top + FOAM, left + FOAM * 0.5, top + FOAM * 0.46
      for one, two, fill in (
        ((left, top), (right, top), WHITE + (26,)),
        ((left, top), (left, bottom), WHITE + (12,)),
        ((right, top), (right, bottom), (0, 0, 0, 40)),
        ((left, bottom), (right, bottom), (0, 0, 0, 74)),
      ):
        on_wall.polygon(px([one, two, (x, y)]), fill=fill)
  fade = Image.new('L', (WIDTH, 1))
  for x in range(WIDTH):
    share = max(0, min(1, (x - 540) / 360))
    fade.putpixel((x, 0), round(255 * share * share * (3 - 2 * share)))
  fade = fade.resize(layer.size, Image.BILINEAR)
  wall.putalpha(ImageChops.multiply(wall.getchannel('A'), fade))
  layer.alpha_composite(wall)

  # The light that says to be quiet.
  box = 944, 72, 1146, 150
  glow = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  around = box[0] - 34, box[1] - 30, box[2] + 34, box[3] + 30
  ImageDraw.Draw(glow).rounded_rectangle(px(*around), 40 * S, fill=RED_7 + (150,))
  layer.alpha_composite(_soft(glow, 26))
  draw.rounded_rectangle(
    px(*box), 16 * S, fill=RED_7 + (255,), outline=GRAY_9 + (255,), width=6 * S
  )
  draw.text(px(1045, 111), 'ON AIR', font=_font(42 * S), fill=WHITE + (255,), anchor='mm')

  # The desk: every fader is somewhere else.
  top = 462
  _shadow(
    layer,
    lambda d, fill, dx, dy: d.polygon(
      px([(690 + dx, top + dy), (WIDTH, top + dy), (WIDTH, HEIGHT), (628 + dx, HEIGHT)]), fill=fill
    ),
    offset=(0, -6),
    blur=16,
    alpha=150,
  )
  draw.polygon(px([(690, top), (WIDTH, top), (WIDTH, HEIGHT), (628, HEIGHT)]), fill=GRAY_8 + (255,))
  draw.polygon(
    px([(690, top), (WIDTH, top), (WIDTH, top + 12), (685, top + 12)]), fill=GRAY_6 + (255,)
  )
  for n, at in enumerate(FADERS):
    x, share = 718 + n * 41, n / (len(FADERS) - 1)
    lean = -16 * (1 - share)  # the nearest to the words leans like the side of the desk
    first, last = top + 62, HEIGHT - 14
    for k in range(3):
      colour = (GREEN_4, YELLOW_4, RED_7)[2 - k] if at * 3 > 2 - k else GRAY_7
      y = top + 24 + k * 10
      draw.rounded_rectangle(px(x - 9, y, x + 9, y + 6), 2 * S, fill=colour + (255,))
    draw.line(px(x, first, x + lean, last), fill=GRAY_9 + (255,), width=6 * S)
    y = last - 14 - (last - first - 28) * at
    middle = x + lean * (y - first) / (last - first)
    knob = mix(ORANGE_3, WHITE, 0.2) if n % 4 == 1 else GRAY_2
    draw.rounded_rectangle(px(middle - 13, y - 9, middle + 13, y + 9), 5 * S, fill=knob + (255,))
    draw.line(px(middle - 9, y, middle + 9, y), fill=GRAY_9 + (255,), width=3 * S)

  # The microphone, on an arm that comes from above.
  x, y = MIC
  mic = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  on_mic = ImageDraw.Draw(mic)
  dark = GRAY_9 + (255,)
  on_mic.line(px(x + 128, -40, x + 96, y - 8), fill=dark, width=18 * S)
  on_mic.line(px(x + 128, -40, x + 96, y - 8), fill=GRAY_6 + (255,), width=8 * S)
  cage = [(x - 96, y - 20), (x - 96, y + 150), (x + 96, y + 150), (x + 96, y - 20)]
  on_mic.line(px(cage), fill=dark, width=14 * S, joint='curve')
  for side in (-1, 1):
    for at in (0, 128):
      on_mic.line(
        px(x + side * 96, y - 6 + at, x + side * 58, y + 22 + at),
        fill=ORANGE_7 + (255,),
        width=5 * S,
      )
  on_mic.rounded_rectangle(px(x - 70, y - 172, x + 70, y + 40), 62 * S, fill=GRAY_3 + (255,))
  # Its grille.
  grille = Image.new('L', layer.size, 0)
  ImageDraw.Draw(grille).rounded_rectangle(px(x - 60, y - 162, x + 60, y + 30), 53 * S, fill=255)
  lines = Image.new('RGBA', layer.size, GRAY_7 + (255,))
  on_lines = ImageDraw.Draw(lines)
  for n in range(-22, 44):
    for turn in (-1, 1):
      on_lines.line(
        px(x - 110 * turn, y - 170 + n * 11, x + 110 * turn, y - 60 + n * 11),
        fill=GRAY_4 + (150,),
        width=2 * S,
      )
  mic.paste(lines, (0, 0), grille)
  on_mic.rounded_rectangle(px(x - 78, y + 8, x + 78, y + 36), 10 * S, fill=YELLOW_5 + (255,))
  on_mic.rounded_rectangle(px(x - 64, y + 36, x + 64, y + 190), 26 * S, fill=GRAY_7 + (255,))
  on_mic.rounded_rectangle(px(x - 64, y + 36, x - 34, y + 190), 26 * S, fill=GRAY_6 + (255,))
  on_mic.rounded_rectangle(px(x - 16, y + 84, x + 16, y + 116), 9 * S, fill=ORANGE_3 + (255,))
  shade = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  shade.paste((0, 0, 0, 120), (12 * S, 20 * S), mic)
  layer.alpha_composite(_soft(shade, 12))
  layer.alpha_composite(mic)


LOOKS = {
  'tennis': Look(_tennis_base, _tennis_art, LIME_4, TEAL_9, WHITE, TEAL_1, 650),
  'agents': Look(_agents_base, _agents_art, GREEN_4, GRAY_9, GREEN_4, GREEN_2, 626),
  'poker': Look(_poker_base, _poker_art, YELLOW_4, mix(GREEN_9, GRAY_9, 0.55), WHITE, GREEN_1, 600),
  'warcraft3': Look(_warcraft_base, _warcraft_art, YELLOW_5, GRAY_9, YELLOW_3, INDIGO_1, 660),
  'marathon': Look(_marathon_base, _marathon_art, YELLOW_4, RED_9, WHITE, ORANGE_1, 716),
  'cycling': Look(
    _cycling_base, _cycling_art, YELLOW_4, mix(INDIGO_9, GRAY_9, 0.4), WHITE, BLUE_1, 750
  ),
  'trails': Look(
    _trails_base, _trails_art, YELLOW_4, mix(GREEN_9, GRAY_9, 0.6), WHITE, GREEN_1, 760
  ),
  'snow': Look(_snow_base, _snow_art, YELLOW_4, mix(BLUE_9, GRAY_9, 0.5), WHITE, BLUE_1, 640),
  'chess': Look(_chess_base, _chess_art, YELLOW_4, GRAY_9, WHITE, GRAY_3, 640),
  'bulldogs': Look(_bulldogs_base, _bulldogs_art, YELLOW_4, GRAY_9, WHITE, GRAY_3, 640),
  'studio': Look(_studio_base, _studio_art, ORANGE_3, GRAY_9, WHITE, ORANGE_1, 640),
}


@functools.cache
def _scene(key):
  look = LOOKS[key]
  size = WIDTH * S, HEIGHT * S
  img = look.base(size).convert('RGBA')
  layer = Image.new('RGBA', size, (0, 0, 0, 0))
  look.art(layer, ImageDraw.Draw(layer))
  img.alpha_composite(layer)
  return img.resize((WIDTH, HEIGHT), Image.LANCZOS)


def background(key, quiet=False):
  """The club's scene as a new picture to draw on; quiet keeps only a hint of
  the art, for cards that put a photo and more words on top."""
  scene = _scene(key)
  if not quiet:
    return scene.copy()
  plain = LOOKS[key].base((WIDTH, HEIGHT)).convert('RGBA')
  return Image.blend(plain, scene, QUIETER.get(key, QUIET))


# The part of each scene that says which club it is, for the picture of all of
# them together: its middle and its height on the card.
TILES = {
  'tennis': (955, 380, 440),
  'poker': (788, 456, 280),
  'chess': (1074, 252, 252),
  'agents': (902, 308, 484),
  'marathon': (935, 465, 330),
  'cycling': (930, 260, 260),
  'trails': (968, 292, 330),
  'snow': (1010, 372, 400),
  'warcraft3': (915, 165, 250),
  'bulldogs': (668, 306, 180),
  'studio': (880, 250, 420),
}

# Another middle for a square tile, where the wide one would cut the summit.
SQUARE_X = {'cycling': 1045, 'studio': 806}
# And another place for a wide one: closer where there is a lot of nothing next to it, and as
# far as it takes for both doors of the Bulldogs.
WIDE = {'tennis': (940, 300, 270), 'bulldogs': (896, 372, 350), 'studio': (930, 236, 300)}


def tile(key, wide, tall):
  """The club's scene as a picture wide by tall pixels."""
  x, y, height = WIDE.get(key, TILES[key]) if wide > tall * 1.5 else TILES[key]
  if wide == tall:
    x = SQUARE_X.get(key, x)
  width = height * wide / tall
  left = min(max(x - width / 2, 0), WIDTH - width)
  top = min(max(y - height / 2, 0), HEIGHT - height)
  box = left, top, left + width, top + height
  return _scene(key).resize((wide, tall), Image.LANCZOS, box=box)
