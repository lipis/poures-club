"""The look of each club's share images: a scene drawn with Pillow and the
colours that go with it (og_image.py puts the words and the photos on top).

Poker is a felt table with a hand of Texas Hold'em, Warcraft III a night
sky with the banners of its four races, the Marathon a bend of the track,
Cycling a mountain stage and Chess a board with a few pieces. Every scene is
drawn once per instance, at twice the size and scaled down so its edges come
out smooth, with the art on the right and the left kept calm for the text. A
member's card uses the scene of their first club, faded.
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
INDIGO_1 = (219, 228, 255)  # oc-indigo-1
INDIGO_7 = (66, 99, 235)  # oc-indigo-7
INDIGO_9 = (54, 79, 199)  # oc-indigo-9
BLUE_1 = (208, 235, 255)  # oc-blue-1
BLUE_5 = (51, 154, 240)  # oc-blue-5
BLUE_7 = (28, 126, 214)  # oc-blue-7
GREEN_1 = (211, 249, 216)  # oc-green-1
GREEN_7 = (55, 178, 77)  # oc-green-7
GREEN_8 = (47, 158, 68)  # oc-green-8
GREEN_9 = (43, 138, 62)  # oc-green-9
YELLOW_3 = (255, 224, 102)  # oc-yellow-3
YELLOW_4 = (255, 212, 59)  # oc-yellow-4
YELLOW_5 = (252, 196, 25)  # oc-yellow-5
ORANGE_1 = (255, 232, 204)  # oc-orange-1
ORANGE_7 = (247, 103, 7)  # oc-orange-7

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


CHIP = 112, 38, 14  # a chip's width, the height of its face as we see it, its thickness
INLAYS = 6  # the marks round a chip's rim, each as wide as the gap to the next


@functools.cache
def _chip(colour, stripe):
  """One chip seen a little from above. The inlays of its rim run over the
  edge, so its side shows them as upright stripes, one of them facing us."""
  width, height, thick = px(*CHIP)
  chip = Image.new('RGBA', (width, height + thick), (0, 0, 0, 0))
  draw = ImageDraw.Draw(chip)

  def arc(first, last, reach=1.0, drop=0):
    turns = [first + (last - first) * step / 6.0 for step in range(7)]
    return [
      (width / 2.0 * (1 + math.cos(a) * reach), height / 2.0 * (1 + math.sin(a) * reach) + drop)
      for a in turns
    ]

  edge = mix(colour, GRAY_9, 0.16)
  draw.rectangle([0, height // 2, width - 1, height // 2 + thick], fill=edge)
  draw.ellipse([0, thick, width - 1, thick + height - 1], fill=edge)
  step = math.pi * 2 / INLAYS
  marks = [((mark + 0.25) * step, (mark + 0.75) * step) for mark in range(INLAYS)]
  for first, last in marks:
    # Only the half of the edge that faces us shows.
    first, last = max(first, 0), min(last, math.pi)
    if first < last:
      draw.polygon(arc(first, last) + arc(last, first, drop=thick), fill=mix(stripe, GRAY_9, 0.08))
  # A dark line where the chip sits on the one below.
  draw.arc(
    [0, thick, width - 1, thick + height - 1],
    0,
    180,
    fill=mix(edge, GRAY_9, 0.45),
    width=int(1.5 * S),
  )
  # The edge is round: lit towards the left, darker as it turns away.
  row = Image.new('L', (256, 1))
  row.putdata([int(150 * ((x / 255.0 - 0.3) / 0.7) ** 2) if x > 76 else 0 for x in range(256)])
  dark = Image.new('RGBA', chip.size, GRAY_9 + (0,))
  dark.putalpha(ImageChops.multiply(row.resize(chip.size, Image.BILINEAR), chip.getchannel('A')))
  chip.alpha_composite(dark)
  draw.ellipse([0, 0, width - 1, height - 1], fill=colour)
  for first, last in marks:
    draw.polygon(arc(first, last) + arc(last, first, reach=0.74), fill=stripe)
  draw.ellipse(
    [width * 0.21, height * 0.21, width * 0.79, height * 0.79], outline=stripe, width=int(1.5 * S)
  )
  # A thin light line where the face meets the edge.
  draw.arc([0, 0, width - 1, height - 1], 0, 180, fill=mix(colour, WHITE, 0.45), width=S)
  return chip


def _chips(layer, x, y, count, colour, stripe, seed):
  """A stack of chips, its foot at (x, y), none sitting quite square on the
  one below."""
  rng = random.Random(seed)
  width, height, thick = CHIP
  chip = _chip(colour, stripe)
  for index in range(count):
    slip = rng.uniform(-3, 3) if index else 0
    left, top = px(x - width / 2.0 + slip, y - index * thick - height / 2.0)
    layer.alpha_composite(chip, (int(left), int(top)))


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
    (1046, 510, 5, GRAY_0, INDIGO_7, 1),
    (1118, 556, 3, GRAY_9, GRAY_0, 2),
    (996, 566, 2, RED_7, GRAY_0, 3),
  ]
  for x, y, count, colour, stripe, seed in stacks:
    _shadow(
      layer,
      lambda d, fill, dx, dy, x=x, y=y: d.ellipse(
        px(x - 60 + dx, y - 6 + dy, x + 60 + dx, y + 36 + dy), fill=fill
      ),
      offset=(0, 4),
      blur=6,
      alpha=120,
    )
    _chips(layer, x, y, count, colour, stripe, seed)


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
    draw.ellipse(
      px(x - radius, y - radius, x + radius, y + radius), fill=WHITE + (rng.randint(50, 210),)
    )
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
  glow = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  ImageDraw.Draw(glow).ellipse(px(700, 190, 880, 370), fill=YELLOW_3 + (120,))
  layer.alpha_composite(_soft(glow, 40))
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
# Chess: a board seen from the side, with a few pieces left on it
###############################################################################
BOARD_CENTER = 900, 432
BOARD_STEP = 50, 26  # half a square across, and down


def _square(file, rank):
  """Where the middle of a square is on the card (files and ranks 0 to 7)."""
  return (
    BOARD_CENTER[0] + (file - rank) * BOARD_STEP[0],
    BOARD_CENTER[1] + (file + rank - 7) * BOARD_STEP[1],
  )


def _piece(draw, x, y, light, king=False):
  body, shade = (GRAY_0, GRAY_4) if light else (GRAY_8, GRAY_9)
  tall = 78 if king else 44
  draw.ellipse(px(x - 23, y - 9, x + 23, y + 9), fill=shade + (255,))
  draw.ellipse(px(x - 23, y - 13, x + 23, y + 5), fill=body + (255,))
  draw.polygon(
    px([(x - 17, y - 4), (x + 17, y - 4), (x + 7, y - tall), (x - 7, y - tall)]), fill=body + (255,)
  )
  draw.polygon(
    px([(x + 4, y - 4), (x + 17, y - 4), (x + 7, y - tall), (x + 2, y - tall)]), fill=shade + (255,)
  )
  draw.ellipse(px(x - 12, y - tall - 5, x + 12, y - tall + 5), fill=body + (255,))
  if king:
    draw.polygon(
      px(
        [
          (x - 9, y - tall - 2),
          (x + 9, y - tall - 2),
          (x + 13, y - tall - 24),
          (x - 13, y - tall - 24),
        ]
      ),
      fill=body + (255,),
    )
    draw.rectangle(px(x - 2.5, y - tall - 46, x + 2.5, y - tall - 24), fill=body + (255,))
    draw.rectangle(px(x - 9, y - tall - 40, x + 9, y - tall - 35), fill=body + (255,))
  else:
    draw.ellipse(px(x - 13, y - tall - 26, x + 13, y - tall), fill=body + (255,))


def _chess_base(size):
  return _linear(size, mix(GRAY_9, GRAY_8, 0.2), mix(GRAY_8, GRAY_7, 0.5), diagonal=True)


def _chess_art(layer, draw):
  board = Image.new('RGBA', layer.size, (0, 0, 0, 0))
  on_board = ImageDraw.Draw(board)
  dx, dy = BOARD_STEP
  for file in range(8):
    for rank in range(8):
      x, y = _square(file, rank)
      colour = GRAY_6 if (file + rank) % 2 else GRAY_2
      on_board.polygon(
        px([(x, y - dy), (x + dx, y), (x, y + dy), (x - dx, y)]), fill=colour + (255,)
      )
  # The board thins out towards the words on the left.
  fade = Image.linear_gradient('L').rotate(90).resize(layer.size)
  fade = fade.point(lambda value: max(0, min(255, int((value - 105) * 2.6))))
  board.putalpha(Image.composite(board.getchannel('A'), Image.new('L', layer.size, 0), fade))
  layer.alpha_composite(board)
  draw = ImageDraw.Draw(layer)
  # (file, rank, light, king), no two in line with each other from here.
  pieces = [(5, 1, False, False), (3, 2, False, False), (2, 4, False, False), (4, 4, False, True)]
  pieces += [(6, 3, True, True), (7, 2, True, False), (5, 6, True, False), (7, 6, True, False)]
  for file, rank, light, king in sorted(pieces, key=lambda piece: piece[0] + piece[1]):
    x, y = _square(file, rank)
    _piece(draw, x, y + 6, light, king)


LOOKS = {
  'poker': Look(_poker_base, _poker_art, YELLOW_4, mix(GREEN_9, GRAY_9, 0.55), WHITE, GREEN_1, 600),
  'warcraft3': Look(_warcraft_base, _warcraft_art, YELLOW_5, GRAY_9, YELLOW_3, INDIGO_1, 660),
  'marathon': Look(_marathon_base, _marathon_art, YELLOW_4, RED_9, WHITE, ORANGE_1, 716),
  'cycling': Look(
    _cycling_base, _cycling_art, YELLOW_4, mix(INDIGO_9, GRAY_9, 0.4), WHITE, BLUE_1, 750
  ),
  'chess': Look(_chess_base, _chess_art, YELLOW_4, GRAY_9, WHITE, GRAY_3, 640),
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
  return Image.blend(plain, scene, QUIET)
