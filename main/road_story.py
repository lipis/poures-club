"""The special story pictures of the page of road.py: all of it and its parts, each told in
its own way, with a joke.

- fans_story(): all of it, as an announcement to the fans for the year that comes.
- climb_story(): all the metres up, one on top of the other, past the space station.
- days_story(): the days in a row with a mountain in each, as an old travel poster.
- passport_story(): a journey by bike, as the passport of a potato with a stamp a day, and
  one more for whoever climbed a mountain on the day after.
- board_story(): a journey that ended where it began, as a board game.
- card_story(): the rides of 200 and more, as the card that wins a coffee.
- ring_story(): the two of them, as a boxing match.
- bill_story(): all of it, as a bill that is paid in potatoes.

They are as big as the plain one of run_story.py, and here too nothing knows whose they are:
control/road.py and road_jokes.py hand in the numbers and the words, already in the reader's
language. A title is three lines at most and the last one, in yellow, is the point of it.
What has to be seen stays between SAFE_TOP and SAFE_BOTTOM.

The potato and the few things in og/road/ are drawn once (og/README.md says from what). All
the rest is drawn here, from the roads themselves: a mountain has the shape of the run that
went over it, and the bars of the bill are the months.
"""

import functools
import math
import os
import random
import re

from PIL import Image
from PIL import ImageChops
from PIL import ImageDraw
from PIL import ImageFilter
from PIL import ImageOps

import og_image

from match_story import HEIGHT
from match_story import PAD
from match_story import SAFE_BOTTOM
from match_story import SAFE_TOP
from match_story import WIDTH
from match_story import _apart
from og_scenes import mix
from road import FANS
from road import SPACE_FROM
from road import STATION
from run_story import SHARP
from run_story import _jpeg
from run_story import _lights
from run_story import _shade

SIZE = WIDTH, HEIGHT
WHITE = (255, 255, 255)  # oc-white
BLACK = (0, 0, 0)  # oc-black
VIOLET_9 = (95, 61, 196)  # oc-violet-9
GRAPE_9 = (134, 46, 156)  # oc-grape-9
PINK_7 = (214, 51, 108)  # oc-pink-7
PINK_4 = (247, 131, 172)  # oc-pink-4
CYAN_3 = (102, 217, 232)  # oc-cyan-3
ORANGE_5 = (255, 146, 43)  # oc-orange-5
YELLOW_3 = (255, 224, 102)  # oc-yellow-3
LIME_4 = (169, 227, 75)  # oc-lime-4
GRAY_6 = (134, 142, 150)  # oc-gray-6
GRAY_7 = (73, 80, 87)  # oc-gray-7
GRAY_9 = (33, 37, 41)  # oc-gray-9
RED_8 = (224, 49, 49)  # oc-red-8
GREEN_8 = (47, 158, 68)  # oc-green-8
VIOLET_8 = (103, 65, 217)  # oc-violet-8
ORANGE_9 = (217, 72, 15)  # oc-orange-9
BLUE_8 = (25, 113, 194)  # oc-blue-8
YELLOW_0 = (255, 249, 219)  # oc-yellow-0
TEAL_1 = (195, 250, 232)  # oc-teal-1
GREEN_9 = (43, 138, 62)  # oc-green-9
GREEN_7 = (55, 178, 77)  # oc-green-7
RED_7 = (240, 62, 62)  # oc-red-7
ORANGE_6 = (253, 126, 20)  # oc-orange-6
YELLOW_5 = (252, 196, 25)  # oc-yellow-5
CYAN_6 = (21, 170, 191)  # oc-cyan-6
VIOLET_6 = (121, 80, 242)  # oc-violet-6
TEAL_9 = (8, 127, 91)  # oc-teal-9
BLUE_1 = (208, 235, 255)  # oc-blue-1
BLUE_4 = (77, 171, 247)  # oc-blue-4
BLUE_9 = (24, 100, 171)  # oc-blue-9


###############################################################################
# What they are made of
###############################################################################
@functools.cache
def _figure(name, width):
  """One of the drawings of og/road/, that wide."""
  img = Image.open(os.path.join(og_image.ASSETS, 'road', name + '.png')).convert('RGBA')
  return img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)


@functools.cache
def _sticker(name, width, edge=7):
  """One of the drawings cut out with some white paper around it."""
  figure, sharp = _figure(name, width), SHARP
  size = figure.width + edge * 2, figure.height + edge * 2
  shape = Image.new('L', size)
  shape.paste(figure.getchannel('A'), (edge, edge))
  shape = shape.resize([side * sharp for side in size], Image.BICUBIC)
  shape = shape.filter(ImageFilter.GaussianBlur(edge * sharp / 2))
  img = Image.new('RGBA', size, (*WHITE, 0))
  img.putalpha(shape.point(lambda v: min(255, max(0, v - 26) * 24)).reduce(sharp))
  img.alpha_composite(figure, (edge, edge))
  return img


def _rounded(size, radius):
  """The mask of a rounded rectangle, with smooth corners."""
  wide, high = (side * SHARP for side in size)
  mask = Image.new('L', (wide, high))
  ImageDraw.Draw(mask).rounded_rectangle([0, 0, wide - 1, high - 1], radius * SHARP, 255)
  return mask.reduce(SHARP)


def _lay(img, sheet, mask, spot=(0, 0), shade=110, drop=14):
  """Something flat on top of the picture, with its shadow."""
  room = 40
  size = mask.width + room * 2, mask.height + room * 2
  shadow = Image.new('L', size)
  shadow.paste(mask, (room, room))
  # A blur this wide shows no pixels, so it is done on a small one.
  shadow = shadow.reduce(4).filter(ImageFilter.GaussianBlur(5)).resize(size, Image.BICUBIC)
  x, y = spot
  img.paste(BLACK, (x - room, y - room + drop), shadow.point(lambda v: v * shade // 255))
  img.paste(sheet, spot, mask)


def _sky(stops, size=SIZE):
  """From one colour to the next down a picture: [(y, colour)]. With some grain, or a slow
  change shows as stripes."""
  img = Image.merge('RGB', [_shade(size, [(y, c[n]) for y, c in stops]) for n in range(3)])
  return ImageChops.add(img, _grain(size), offset=-2)


@functools.cache
def _grain(size):
  noise = random.Random(4).randbytes(size[0] * size[1])
  return Image.merge('RGB', [Image.frombytes('L', size, noise).point(lambda v: v % 5)] * 3)


def _top(img, brand, link, ink=WHITE):
  """The logo and the name on the left, the address on the right."""
  draw = ImageDraw.Draw(img)
  logo, middle = og_image._logo(72), SAFE_TOP + 36
  img.paste(logo, (PAD, SAFE_TOP), logo)
  draw.text((PAD + 90, middle), brand, font=og_image._font('bold', 38), fill=ink, anchor='lm')
  draw.text((WIDTH - PAD, middle), link, font=og_image._font('bold', 34), fill=ink, anchor='rm')


def _title(draw, lines, top, size, room, last=None, inks=(WHITE, YELLOW_3)):
  """Up to three lines from there on, as big as they fit in that room, the last one in the
  other ink: it is the point of it. last: how wide that one may be. Returns where they
  end."""
  font = lambda size: og_image._font('news', size)
  lines = [og_image._caps(line) for line in lines]
  rooms = [room] * (len(lines) - 1) + [last or room]
  while any(font(size).getlength(line) > wide for line, wide in zip(lines, rooms)):
    size -= 4
  y = top - font(size).getbbox(lines[0], anchor='ls')[1]
  for index, line in enumerate(lines):
    if index:
      y += round(size * _apart(lines[index - 1], line))
    draw.text((PAD - 3, y), line, inks[index == len(lines) - 1], font(size), 'ls')
  return y


def _hand(text):
  """Some words as they are written with a pen, where the accent before a Greek capital takes
  the place of the space."""
  return re.sub(' (?=[ΆΈΉΊΌΎΏ])', '  ', text)


def _by_hand(img, text, x, y, size, room, ink, turn=3):
  """A few words with a pen, from that point on, a little uphill."""
  draw = ImageDraw.Draw(img)
  text, font = og_image._fit(draw, _hand(text), 'hand', size, room, 30)
  wide, high = round(draw.textlength(text, font=font)) + 20, size * 2
  line = Image.new('L', (wide, high))
  ImageDraw.Draw(line).text((10, high // 2), text, 255, font, 'lm')
  line = line.rotate(turn, Image.BICUBIC, True)
  img.paste(ink, (x - 10, y - line.height // 2), line)


def _rays(img, spot, near, far, inks, turns=20, thick=9):
  """Lines all around a spot, a long one and a short one in turns, each in its own ink."""
  size = far * 2 + 20
  for index, ink in enumerate(inks):
    mask = Image.new('L', (size * SHARP, size * SHARP))
    pen, middle, dot = ImageDraw.Draw(mask), size * SHARP / 2, thick * SHARP / 2
    end = far if index == 0 else near + (far - near) * 0.45
    for turn in range(index, turns, len(inks)):
      way = 2 * math.pi * turn / turns
      ends = [
        (middle + math.sin(way) * at * SHARP, middle - math.cos(way) * at * SHARP)
        for at in (near, end)
      ]
      pen.line(ends, 255, thick * SHARP)
      for x, y in ends:
        pen.ellipse([x - dot, y - dot, x + dot, y + dot], fill=255)
    img.paste(ink, (spot[0] - size // 2, spot[1] - size // 2), mask.reduce(SHARP))


def _lines(days):
  """The road of a journey, all its days in one."""
  return [line for day in days for line in day]


def _map(days, wide, high, edge, sharp):
  """Where a (lat, lon) goes on a map that wide and high with the whole road on it, that far
  from its edges. days: as road.on_earth() has them."""
  points = [point for line in _lines(days) for point in line]
  lats, lons = [lat for lat, _ in points], [lon for _, lon in points]
  south, north, west, east = min(lats), max(lats), min(lons), max(lons)
  squeeze = math.cos(math.radians((south + north) / 2))
  zoom = min(
    (wide - 2 * edge) / ((east - west) * squeeze or 1e-9),
    (high - 2 * edge) / (north - south or 1e-9),
  )
  return lambda point: (
    (wide / 2 + (point[1] - (west + east) / 2) * squeeze * zoom) * sharp,
    (high / 2 - (point[0] - (south + north) / 2) * zoom) * sharp,
  )


###############################################################################
# An announcement to the fans
###############################################################################
# Their rows, the furthest one first: how wide each of them is, how far the next one stands,
# where their feet are, how dark it is there and who they are, * for whoever looks the other
# way.
CROWD = (
  (236, 130, 1700, 0.62, 'arms phone* arms bell* arms flag* arms phone* arms'),
  (320, 204, 1815, 0.32, 'scarf arms* phone arms bell* horn'),
  (430, 244, 1958, 0, 'horn* heart* sign bell flag'),
)
DARK = mix(TEAL_9, BLACK, 0.78)
# In the holidays, over the map: where they are, how big and in what colour.
FIREWORKS = (
  (172, 470, 128, YELLOW_3),
  (892, 452, 146, PINK_4),
  (500, 408, 84, LIME_4),
  (654, 590, 104, CYAN_3),
  (366, 606, 76, ORANGE_5),
)


def _crowd(img, name):
  """The fans. The one with the sign has written on it whose they are."""
  sheet = Image.open(os.path.join(og_image.ASSETS, 'road', 'fans.png')).convert('RGBA')
  cell, rnd = sheet.width // len(FANS), random.Random(3)
  for wide, step, feet, dark, row in CROWD:
    high = round(sheet.height * wide / cell)
    for place, one in enumerate(row.split()):
      left = cell * FANS.index(one.strip('*'))
      fan = sheet.crop((left, 0, left + cell, sheet.height)).resize((wide, high), Image.LANCZOS)
      shape, fan = fan.getchannel('A'), fan.convert('RGB')
      fan = Image.blend(fan, Image.new('RGB', fan.size, DARK), dark)
      if one == 'sign':
        pen = ImageDraw.Draw(fan)
        text, font = og_image._fit(pen, name, 'hand', 100, wide * 0.65, 30)
        pen.text((wide * 0.482, high * 0.303), text, RED_8, font, 'mm')
      if one.endswith('*'):
        fan, shape = ImageOps.mirror(fan), ImageOps.mirror(shape)
      spot = 40 + step * place - wide // 2, feet - high + rnd.randint(-12, 12)
      img.paste(fan, spot, shape)


def fans_story(
  layers, box, ground, name, line, title, ready, year, first, party, photo, brand, link
):
  """JPEG bytes. layers, box and ground: the map of all the routes, as run_story._lights() has
  them. name and line: whose fans they are, and what they did. title: two lines, and ready
  the words before the year. first: the name on the sign. party: whether there are fireworks,
  as in the holidays."""
  stops = [(200, 255), (260, 70), (320, 70), (380, 255), (600, 255), (740, 60), (880, 0)]
  img = _lights(ground, layers, box, (50, 300, WIDTH - 100, 440), stops)
  draw = ImageDraw.Draw(img)
  for x, y, big, ink in FIREWORKS if party else ():
    _rays(img, (x, y), round(big * 0.4), big, (ink, ink), 14, 9)
  _top(img, brand, link)
  face, y = 112, 690
  portrait = og_image.avatar(face, photo, name)
  img.paste(portrait, (PAD, y), portrait)
  x, room = PAD + face + 26, WIDTH - PAD * 2 - face - 26
  text, font = og_image._fit(draw, name, 'bold', 52, room)
  draw.text((x, y + 48), text, WHITE, font, 'ls')
  text, font = og_image._fit(draw, line, 'medium', 34, room, 22)
  draw.text((x, y + 96), text, og_image.ASH, font, 'ls')
  room = WIDTH - PAD * 2
  y = _title(draw, title, 838, 146, room, inks=(WHITE, WHITE)) + 98
  text, font = og_image._fit(draw, og_image._caps(ready), 'news', 92, room)
  draw.text((PAD - 2, y), text, YELLOW_3, font, 'ls')
  # The year is from the one side to the other, and they stand in front of it.
  size = int(100 * (room + 20) / og_image._font('news', 100).getlength(str(year)))
  draw.text((PAD - 14, y + 26), str(year), YELLOW_3, og_image._font('news', size), 'lt')
  _crowd(img, first)
  return _jpeg(img)


###############################################################################
# A mountain a day
###############################################################################
FEET = 1540  # where the mountains stand
RISE = 530  # how high the highest one is from there
EVENING = (
  (0, mix(VIOLET_9, BLACK, 0.75)),
  (440, mix(VIOLET_9, BLACK, 0.4)),
  (840, mix(GRAPE_9, PINK_7, 0.35)),
  (1120, mix(PINK_7, ORANGE_5, 0.6)),
  (1340, YELLOW_3),
)
DUSK = mix(VIOLET_9, BLACK, 0.72)
# The side in the light and the one in the shadow, from the top of a mountain to its feet:
# of the one furthest from us and of the nearest.
LIGHT = (mix(PINK_7, ORANGE_5, 0.55), mix(GRAPE_9, PINK_7, 0.4)), (YELLOW_3, ORANGE_5)
SHADOW = (mix(GRAPE_9, PINK_7, 0.3), VIOLET_9), (mix(GRAPE_9, PINK_7, 0.7), DUSK)


def _spur(rnd, x, y, end):
  """The edge between light and shadow, from a top down to there: long steps to the one
  side and short ones back."""
  spots, lean, start = [(x, y)], rnd.uniform(-0.1, 0.16), y
  while y < end:
    big = min(0.25 + (y - start) / 260, 1)
    x, y = x - rnd.uniform(34, 74) * big, y + rnd.uniform(40, 84) * big
    spots.append((x, y))
    # Back to where the edge has to be by now, more or less.
    middle = spots[0][0] + lean * (y - start)
    x, y = middle + rnd.uniform(4, 44) * big, y + rnd.uniform(4, 22) * big
    spots.append((x, y))
  return spots


def _tops(line):
  """The tops of a mountain: the points higher than all that is near them."""
  found = []
  for x, y in line:
    if all(y <= down for at, down in line if abs(at - x) < 40):
      if not found or x - found[-1][0] > 40:
        found.append((x, y))
  return found


def _mountain(img, line, near, seed):
  """One with the light from the left. line: its edge against the sky. near: 0 for the one
  furthest from us, 1 for the nearest."""
  sharp, rnd = SHARP, random.Random(seed)
  size = img.size[0] * sharp, img.size[1] * sharp
  big = lambda spots: [(x * sharp, y * sharp) for x, y in spots]
  (left, _), (right, _) = line[0], line[-1]
  whole, dark = Image.new('L', size), Image.new('L', size)
  ImageDraw.Draw(whole).polygon(big([(left, HEIGHT), *line, (right, HEIGHT)]), fill=255)
  pen, tops = ImageDraw.Draw(dark), _tops(line)
  highest = min(tops, key=lambda top: top[1])
  for x, y in tops:
    after = [spot for spot in line if spot[0] >= x]
    end = HEIGHT
    if (x, y) != highest:
      # The shadow of a smaller one ends where the next one begins.
      low = next((n for n in range(1, len(after)) if after[n][1] < after[n - 1][1] - 3), len(after))
      after = after[:low]
      end = after[-1][1] + 60
    if after[-1][0] - x > 50:  # not a splinter
      foot = [(after[-1][0], HEIGHT)] if end == HEIGHT else []
      pen.polygon(big([*after, *foot, *_spur(rnd, x, y, end)[::-1]]), fill=255)
  _, top = highest
  fade = lambda pair: [(top, pair[0]), ((top + FEET) / 2, pair[1]), (FEET - 20, DUSK)]
  side = lambda pairs: _sky(fade([mix(*both, near) for both in zip(*pairs)]), img.size)
  rock = Image.composite(side(SHADOW), side(LIGHT), dark.reduce(sharp))
  img.paste(rock, (0, 0), whole.reduce(sharp))


def days_story(kicker, title, joke, mountains, total, brand, link):
  """JPEG bytes. title: three lines, the last one is the point of it. mountains: dicts of
  name, top, facts, a line or two under them, and road, [[metres, height]], as they came.
  total: what all of it was."""
  img = _sky(EVENING)
  _stars(img, 150, 900)
  draw = ImageDraw.Draw(img)
  roads = [mountain['road'] for mountain in mountains]
  most = max(up for road in roads for _, up in road)
  least = min(up for road in roads for _, up in road)
  # They stand next to each other, the nearest on the right in front of the rest.
  wide = 640 if len(roads) > 2 else 760
  step = (WIDTH + 80 - wide) / max(len(roads) - 1, 1)
  peaks = []
  for index, road in enumerate(roads):
    x0 = -80 + step * index
    zoom = RISE / (most - least + 60)
    line = [(x0 + wide * at / road[-1][0], FEET - (up - least + 60) * zoom) for at, up in road]
    peaks.append(min(line, key=lambda spot: spot[1]))
    # On both sides it goes on down.
    line = [(line[0][0] - 300, line[0][1] + 330), *line, (line[-1][0] + 300, line[-1][1] + 330)]
    _mountain(img, line, index / max(len(roads) - 1, 1), index + 5)
  _top(img, brand, link)
  text, font = og_image._fit(draw, og_image._caps(kicker), 'bold', 32, WIDTH - PAD * 2 - 40, 22)
  og_image._pill(draw, PAD, 352, text, font, LIME_4, DUSK, height=56, pad=20)
  y = _title(draw, title, 438, 226, 860, 600)
  _by_hand(img, joke, PAD, y + 52, 54, 620, WHITE)
  figure = _figure('top', 200)
  x, y = peaks[-1]
  img.paste(figure, (round(x) - 86, round(y) - figure.height + 8), figure)
  for x, y in peaks[:-1]:
    draw.line([x, y, x + 5, y - 62], WHITE, 5)
    draw.polygon([(x + 5, y - 64), (x + 50, y - 50), (x + 7, y - 34)], LIME_4)
  room = (WIDTH - PAD * 2) / len(mountains)
  for index, mountain in enumerate(mountains):
    x, y = PAD + room * index, 1424
    text, font = og_image._fit(draw, og_image._caps(mountain['name']), 'news', 76, room - 24, 34)
    draw.text((x, y), text, WHITE, font, 'ls')
    draw.text((x, y + 48), mountain['top'], YELLOW_3, og_image._font('bold', 42), 'ls')
    for n, fact in enumerate(mountain['facts']):
      text, font = og_image._fit(draw, fact, 'medium', 28, room - 20, 20)
      draw.text((x, y + 92 + 38 * n), text, WHITE, font, 'ls')
  draw.rectangle([PAD, 1616, WIDTH - PAD, 1618], mix(DUSK, WHITE, 0.35))
  text, font = og_image._fit(draw, total, 'bold', 40, WIDTH - PAD * 2, 24)
  draw.text((PAD, SAFE_BOTTOM - 26), text, WHITE, font, 'ls')
  return _jpeg(img)


###############################################################################
# All the metres up, one on top of the other
###############################################################################
NAVY = mix(BLUE_9, BLACK, 0.82)
SPACE = (
  (0, mix(NAVY, BLACK, 0.5)),
  (900, NAVY),
  (1380, mix(BLUE_9, BLACK, 0.35)),
  (1580, mix(BLUE_9, BLUE_4, 0.45)),
  (1680, mix(BLUE_4, WHITE, 0.45)),
)
GROUND, THERE = 1644, 850  # the sea, and how high he got
STAGE = 890  # where he stands, from the left
OVER_STATION = STATION * 1.15  # km: with less there is no room for both on the picture


def _stars(img, count, end, seed=9):
  """Small ones, fewer of them near the ground."""
  rnd, layer = random.Random(seed), Image.new('RGBA', img.size, (*WHITE, 0))
  pen = ImageDraw.Draw(layer)
  for _ in range(count):
    x, y, side = rnd.uniform(0, img.width), end * rnd.random() ** 1.4, rnd.choice((2, 3, 3, 5))
    alpha = round(rnd.uniform(90, 230) * (1 - y / end))
    pen.rounded_rectangle([x, y, x + side, y + side], side // 2, (*WHITE, alpha))
  img.paste(Image.alpha_composite(img.convert('RGBA'), layer).convert('RGB'))


def _steps(img, spots, ink, small=0.55, big=1.15):
  """Footprints along a way, one foot and then the other, smaller where it begins, far below."""
  shoe = Image.new('RGBA', (64, 64), (*ink, 0))
  pen = ImageDraw.Draw(shoe)
  pen.rounded_rectangle([23, 12, 41, 36], 9, (*ink, 255))
  pen.rounded_rectangle([25, 40, 39, 53], 6, (*ink, 255))
  pieces = list(zip(spots, spots[1:]))
  far = [math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in pieces]
  whole, walked, at, foot = sum(far), 0, 12, 1
  for ((x1, y1), (x2, y2)), long in zip(pieces, far):
    while at <= walked + long:
      share, size = (at - walked) / long, small + (big - small) * at / whole
      turn = math.degrees(math.atan2(x2 - x1, y1 - y2))
      aside = foot * 11 * size / long
      x, y = x1 + (x2 - x1) * share - (y2 - y1) * aside, y1 + (y2 - y1) * share + (x2 - x1) * aside
      side = round(32 * size)
      step = shoe.rotate(-turn, Image.BICUBIC).resize((side, side), Image.LANCZOS)
      img.paste(step, (round(x - side / 2), round(y - side / 2)), step)
      foot, at = -foot, at + 33 * size
    walked += long


def _bubble(img, text, box, tail, size=44):
  """What somebody says. tail: where they are."""
  left, top, right, bottom = box
  sharp = SHARP
  ink = Image.new('L', (img.width * sharp, (bottom + 60) * sharp))
  pen = ImageDraw.Draw(ink)
  pen.rounded_rectangle([value * sharp for value in box], 26 * sharp, 255)
  x = min(max(tail[0], left + 60), right - 60)
  pen.polygon(
    [(at * sharp, y * sharp) for at, y in ((x - 34, top + 20), (x + 14, top + 20), tail)], 255
  )
  img.paste(WHITE, (0, 0), ink.reduce(sharp))
  draw = ImageDraw.Draw(img)
  text, font = og_image._fit(draw, text, 'hand', size, right - left - 44, 26)
  draw.text(((left + right) / 2, (top + bottom) / 2), text, NAVY, font, 'mm')


def climb_story(title, says, up, marks, line, brand, link):
  """JPEG bytes. title: three lines, the last one is the point of it. says: what the potato
  says up there. up: km. marks: the words at Everest, at the edge of space and at the
  station, each with its second line. line: a few words on the ground."""
  img = _sky(SPACE)
  _stars(img, 260, 1500)
  zoom = (GROUND - THERE) / up
  height = lambda km: GROUND - km * zoom
  # The earth, with its thin blue air.
  far = 2300
  air = Image.new('L', (WIDTH // 4, HEIGHT // 4))
  ImageDraw.Draw(air).ellipse(
    [value / 4 for value in (540 - far, GROUND - 14, 540 + far, GROUND + 2 * far)], fill=235
  )
  img.paste(BLUE_1, (0, 0), air.filter(ImageFilter.GaussianBlur(9)).resize(img.size))
  draw = ImageDraw.Draw(img)
  draw.ellipse([540 - far, GROUND, 540 + far, GROUND + 2 * far], fill=TEAL_9)
  # A hill in front, with some firs on it.
  middle, hill = 820, 1500
  draw.ellipse([middle - hill, 1762, middle + hill, 1762 + 2 * hill], mix(TEAL_9, BLACK, 0.22))
  for x, tall in ((262, 38), (300, 54), (346, 42), (905, 46), (948, 64), (1000, 50), (1040, 36)):
    y = 1766 + hill - math.sqrt(hill**2 - (x - middle) ** 2)
    draw.polygon(
      [(x - tall * 0.3, y), (x, y - tall), (x + tall * 0.3, y)], mix(TEAL_9, BLACK, 0.45)
    )
  # The way up there, with its bends.
  bends, spots = 4.5, []
  for n in range(181):
    share = n / 180
    y = GROUND - 14 + (THERE + 34 - GROUND + 14) * share
    reach = 175 * (1 - share) ** 0.35
    spots.append((STAGE - 20 - 60 * (1 - share) + reach * math.sin(share * bends * 2 * math.pi), y))
  _steps(img, spots, YELLOW_3)

  _top(img, brand, link)
  _title(draw, title, 366, 180, 690)

  figure = _figure('astro', 250)
  img.paste(figure, (STAGE - 128, THERE - figure.height + 24), figure)
  _bubble(img, says, (PAD + 150, 792, 706, 868), (STAGE - 112, 752))

  everest, space, station = marks
  figure = _figure('station', 400)
  middle = height(STATION)
  img.paste(figure, (PAD + 20, round(middle - figure.height / 2)), figure)
  y = round(height(SPACE_FROM))
  for x in range(PAD, WIDTH - PAD, 26):
    draw.rectangle([x, y, x + 13, y + 2], mix(BLUE_4, WHITE, 0.6))
  for (name, note), at in (
    (station, middle + figure.height / 2 + 36),
    (space, height(SPACE_FROM) - 56),
    (everest, height(8.8) - 66),
  ):
    text, font = og_image._fit(draw, name, 'bold', 32, 460, 22)
    draw.text((PAD, at), text, WHITE, font, 'ls')
    text, font = og_image._fit(draw, note, 'medium', 28, 460, 20)
    draw.text((PAD, at + 36), text, WHITE, font, 'ls')
  # The highest mountain there is, as big as it is from here, and where to look for it.
  x, tall = PAD + draw.textlength(text, font=font) + 50, 8.8 * zoom
  y = GROUND + far - math.sqrt(far**2 - (x - 540) ** 2) + 3
  shape = (-1.8, 0), (-0.7, -0.5), (0, -1), (0.9, -0.45), (1.9, 0)
  draw.polygon([(x + at * tall, y + up * tall) for at, up in shape], WHITE)
  tip = x, y - tall - 9
  draw.line([(x - 40, at + 26), (x - 14, at + 28), (x, tip[1] - 4)], WHITE, 4, 'curve')
  draw.line([(tip[0] - 11, tip[1] - 13), tip, (tip[0] + 9, tip[1] - 14)], WHITE, 4, 'curve')
  text, font = og_image._fit(draw, line, 'bold', 32, WIDTH - PAD * 2, 22)
  draw.text((WIDTH / 2, SAFE_BOTTOM - 6), text, WHITE, font, 'mm')
  return _jpeg(img)


###############################################################################
# A trip from one place to another, stamped at every stop
###############################################################################
PAGE = mix(WHITE, mix(TEAL_1, YELLOW_0, 0.5), 0.75)
PRINT = mix(PAGE, TEAL_9, 0.2)  # the fine lines on it
COVER = mix(TEAL_9, BLACK, 0.45)
TABLE = mix(BLUE_9, BLACK, 0.7), mix(BLUE_9, BLACK, 0.45)
INKS = BLUE_8, RED_8, GREEN_8, VIOLET_8, ORANGE_9
BOOK = 776, 1900  # where the passport begins and ends
FOLD = 1226


def _fine_lines(size, seed):
  """What keeps others from printing a passport: waves over waves."""
  sharp = SHARP
  img = Image.new('RGB', (size[0] * sharp, size[1] * sharp), PAGE)
  pen = ImageDraw.Draw(img)
  for n in range(-8, size[1] // 13 + 8):
    wave = [
      (
        x * sharp,
        sharp
        * (n * 13 + 26 * math.sin(x / 105 + n * 0.11 + seed) + 9 * math.sin(x / 41 - n * 0.23)),
      )
      for x in range(0, size[0] + 12, 12)
    ]
    pen.line(wave, PRINT, 2, 'curve')
  return img.reduce(sharp)


def _worn(ink, seed):
  """A stamp doesn't leave as much of its ink everywhere."""
  size = ink.width // 3 + 1, ink.height // 3 + 1
  worn = Image.frombytes('L', size, random.Random(seed).randbytes(size[0] * size[1]))
  worn = worn.resize(ink.size, Image.BICUBIC).point(lambda v: 238 if v > 70 else 172)
  return ImageChops.multiply(ink, worn)


@functools.cache
def _bicycle(width):
  return _figure('bicycle', width).getchannel('A')


def _entry(stop, day, far, kind, size=(300, 172)):
  """The ink of one stamp: when, where and how far, in one of the frames that there are."""
  sharp = 3
  wide, high = size[0] * sharp, size[1] * sharp
  ink = Image.new('L', (wide, high))
  pen = ImageDraw.Draw(ink)
  edge, solid = 5 * sharp, kind == 'last'
  box = [edge, edge, wide - edge, high - edge]
  if solid:
    pen.rounded_rectangle(box, 26 * sharp, 255)
  elif kind == 0:
    pen.rounded_rectangle(box, 22 * sharp, outline=255, width=5 * sharp)
    inner = [value + 9 * sharp * way for value, way in zip(box, (1, 1, -1, -1))]
    pen.rounded_rectangle(inner, 15 * sharp, outline=255, width=2 * sharp)
  elif kind == 1:
    cut = 34 * sharp
    left, top, right, bottom = box
    corners = [(left + cut, top), (right - cut, top), (right, top + cut), (right, bottom - cut)]
    corners += [
      (right - cut, bottom),
      (left + cut, bottom),
      (left, bottom - cut),
      (left, top + cut),
    ]
    pen.line([*corners, *corners[:2]], 255, 6 * sharp, 'curve')
  else:
    pen.rounded_rectangle(box, 14 * sharp, outline=255, width=4 * sharp)
    pen.rounded_rectangle([*box[:3], 50 * sharp], 14 * sharp, 255)
  over, under = 0 if solid else 255, 0 if solid or kind == 2 else 255
  small = og_image._font('mono', 25 * sharp)
  middle = 30 * sharp
  pen.text((26 * sharp, middle), og_image._caps(day), under, small, 'lm')
  bike = _bicycle(40 * sharp)
  spot = wide - 26 * sharp - bike.width, middle - bike.height // 2
  ink.paste(under, spot, bike)
  name, font = og_image._fit(pen, og_image._caps(stop), 'news', 80 * sharp, wide - 50 * sharp, 30)
  pen.text((wide / 2, 91 * sharp), name, over, font, 'mm')
  pen.text((wide / 2, high - 30 * sharp), og_image._caps(far), over, small, 'mm')
  return ink


def _day_after(name, day, why, far, up, size=(880, 126)):
  """The ink of the stamp of whoever went on when the trip was over: a wide one."""
  sharp = 3
  wide, high = size[0] * sharp, size[1] * sharp
  ink = Image.new('L', (wide, high))
  pen = ImageDraw.Draw(ink)
  edge, side, middle = 5 * sharp, 30 * sharp, 33 * sharp
  pen.rounded_rectangle([edge, edge, wide - edge, high - edge], 22 * sharp, 0, 255, 5 * sharp)
  bike, small = _bicycle(40 * sharp), og_image._font('mono', 25 * sharp)
  right = wide - side - bike.width
  ink.paste(255, (right, middle - bike.height // 2), bike)
  pen.text((side, middle), og_image._caps('%s · %s' % (day, why)), 255, small, 'lm')
  pen.text((right - 14 * sharp, middle), og_image._caps('%s · %s' % (far, up)), 255, small, 'rm')
  name, font = og_image._fit(pen, og_image._caps(name), 'news', 66 * sharp, wide - 2 * side, 30)
  pen.text((wide / 2, 84 * sharp), name, 255, font, 'mm')
  return ink


def _entries(img, box, stops):
  """The stamps on a page, as they fall: rows of three, a little over each other."""
  left, top, right, bottom = box
  rnd = random.Random(2)
  columns = 3 if len(stops) > 4 else 2
  rows = -(-len(stops) // columns)
  wide, high = (right - left) / columns, (bottom - top) / rows
  size = round(min(wide * 1.05, high * 1.8, 430))
  for index, (stop, day, far) in enumerate(stops):
    row, column = divmod(index, columns)
    some = min(columns, len(stops) - row * columns)
    x = left + (right - left - some * wide) / 2 + (column + 0.5) * wide + rnd.uniform(-7, 7)
    y = top + (row + 0.5) * high + rnd.uniform(-7, 7)
    last = index == len(stops) - 1
    ink = _entry(stop, day, far, 'last' if last else index % 3)
    ink = ink.rotate(rnd.uniform(2, 7) * (1 if rnd.random() < 0.5 else -1), Image.BICUBIC, True)
    scale = size / 900
    ink = ink.resize((round(ink.width * scale), round(ink.height * scale)), Image.LANCZOS)
    colour = RED_8 if last else INKS[index % len(INKS)]
    spot = round(x - ink.width / 2), round(y - ink.height / 2)
    img.paste(colour, spot, _worn(ink, index))


def _watermark(img, box, days):
  """The road of the trip, in the paper of a page, with a spot where each day ended."""
  left, top, right, bottom = box
  sharp, edge = SHARP, 20
  wide, high = right - left + 2 * edge, bottom - top + 2 * edge
  spot = _map(days, wide, high, edge, sharp)
  ink = Image.new('L', (wide * sharp, high * sharp))
  pen = ImageDraw.Draw(ink)
  for line in _lines(days):
    pen.line([spot(point) for point in line], 255, 7 * sharp, 'curve')
  for x, y in [spot(_lines(days)[0][0]), *(spot(day[-1][-1]) for day in days if day)]:
    side = 11 * sharp
    pen.rounded_rectangle([x - side, y - side, x + side, y + side], 7 * sharp, 255)
  img.paste(mix(PAGE, TEAL_9, 0.34), (left - edge, top - edge), ink.reduce(sharp))


def passport_story(
  title, heading, fields, code, stops, after, routes, photo, name, signed, brand, link
):
  """JPEG bytes. title: three lines, the last one is the point of it. heading: whose
  passports these are. fields: rows of one or two (what, which). code: the two lines for the
  machine. stops: (where, when, how far) for each day, and routes as road.on_earth() has
  them. after: the words of _day_after(), or None. signed: their name by hand."""
  img = _sky([(0, TABLE[0]), (HEIGHT, TABLE[1])])
  draw = ImageDraw.Draw(img)
  _top(img, brand, link)
  _title(draw, title, 366, 156, 740, 640)

  left, right, (top, bottom) = 34, WIDTH - 34, BOOK
  book = Image.new('RGB', SIZE, COVER)
  pen = ImageDraw.Draw(book)
  size = right - left - 24, bottom - top - 24
  book.paste(_fine_lines(size, 1), (left + 12, top + 12))
  # The fold, darker towards its thread.
  shade = _shade((size[0], 90), [(0, 0), (45, 80), (46, 80), (90, 0)])
  book.paste(mix(TEAL_9, BLACK, 0.5), (left + 12, FOLD - 45), shade)
  for x in range(left + 40, right - 40, 46):
    pen.line([x, FOLD, x + 26, FOLD], WHITE, 3)

  x, y = left + 44, top + 34
  og_image._pill(
    pen, x, y, og_image._caps(heading), og_image._font('bold', 26), COVER, WHITE, height=44
  )
  face = 200
  portrait = og_image.avatar(face, photo, name, 16)
  book.paste(portrait, (x, y + 58), portrait)
  text, font = og_image._fit(pen, signed, 'hand', 50, face, 26)
  pen.text((x + face / 2, y + 58 + face + 28), text, BLUE_8, font, 'mm')
  across, down = x + face + 34, y + 60
  room = right - 48 - across
  for row in fields:
    for n, (what, which) in enumerate(row):
      wide = room / len(row)
      text, font = og_image._fit(pen, og_image._caps(what), 'bold', 19, wide - 12, 14)
      pen.text((across + wide * n, down + 14), text, GRAY_6, font, 'ls')
      text, font = og_image._fit(pen, which, 'bold', 33, wide - 12, 20)
      pen.text((across + wide * n, down + 47), text, GRAY_9, font, 'ls')
    down += 65
  for n, line in enumerate(code):
    line = line.ljust(44, '<')[:44]
    for at, letter in enumerate(line):
      spot = x + (right - 44 - x) * (at + 0.5) / 44
      pen.text((spot, FOLD - 72 + 38 * n), letter, GRAY_9, og_image._font('mono', 34), 'mm')
  if after:
    ink = _day_after(*after).rotate(-2, Image.BICUBIC, True).reduce(3)
    book.paste(VIOLET_8, ((WIDTH - ink.width) // 2, SAFE_BOTTOM + 18), _worn(ink, 9))
  else:
    _watermark(book, (left + 90, SAFE_BOTTOM + 8, right - 90, bottom - 40), routes)
  _entries(book, (left + 26, FOLD + 20, right - 26, SAFE_BOTTOM + 8), stops)

  mask = Image.new('L', SIZE)
  mask.paste(_rounded((right - left, bottom - top), 34), (left, top))
  turned = lambda one, fill: one.rotate(1.2, Image.BICUBIC, center=(WIDTH / 2, top), fillcolor=fill)
  _lay(img, turned(book, COVER), turned(mask, 0))
  figure = _sticker('rider', 286)
  img.paste(figure, (WIDTH - 26 - figure.width, top - figure.height + 12), figure)
  return _jpeg(img)


###############################################################################
# A trip there and back, as a board game
###############################################################################
BOARD = 34, 772, WIDTH - 34, 1886
SQUARES = 240, 250  # how wide the ones on the sides are, and the one at each end
CLOTH = mix(GREEN_9, BLACK, 0.35), mix(GREEN_9, BLACK, 0.1)
TILES = RED_7, ORANGE_6, YELLOW_5, GREEN_7, CYAN_6, VIOLET_6
WATER = mix(CYAN_6, WHITE, 0.62)
EARTH = mix(YELLOW_0, YELLOW_3, 0.35)


def _tile(img, box, fill, number, name, far, road=None, high=1, ink=WHITE):
  """A square of the board: the day, where it ended, how far that was and, behind them, its
  hills. high: the metres that get to the top of a square."""
  left, top, right, bottom = box
  sharp, size = SHARP, (right - left, bottom - top)
  shape = _rounded(size, 22)
  img.paste(mix(fill, BLACK, 0.35), (left, top + 7), shape)
  square = Image.new('RGB', (size[0] * sharp, size[1] * sharp), fill)
  if road:
    wide, tall = square.size
    first, last = road[0][0], road[-1][0]
    hills = [
      (wide * (at - first) / (last - first), tall * (1 - 0.8 * up / high)) for at, up in road
    ]
    hills = [(0, tall), (0, hills[0][1]), *hills, (wide, hills[-1][1]), (wide, tall)]
    ImageDraw.Draw(square).polygon(hills, mix(fill, BLACK, 0.16))
  img.paste(square.reduce(sharp), (left, top), shape)
  draw, wide = ImageDraw.Draw(img), right - left - 32
  middle = (top + bottom) / 2
  draw.text((left + 16, top + 14), number, ink, og_image._font('news', 46), 'lt')
  far, font = og_image._fit(draw, far, 'bold', 25, wide - 44, 18)
  draw.text((right - 16, top + 18), far, ink, font, 'rt')
  name, font = og_image._fit(draw, og_image._caps(name), 'news', 60, wide, 26)
  draw.text((left + 16, max(middle + 34, bottom - 40)), name, ink, font, 'lm')


def _die(side, spots):
  """One of the dice, with that many spots on it."""
  sharp = SHARP
  shape = _rounded((side, side), side // 5)
  img = Image.new('RGB', (side * sharp, side * sharp), WHITE)
  pen = ImageDraw.Draw(img)
  corners = [(3, 1), (1, 3), (1, 1), (3, 3), (1, 2), (3, 2)]
  for x, y in corners[: spots // 2 * 2] + [(2, 2)] * (spots % 2):
    x, y, dot = x * side * sharp / 4, y * side * sharp / 4, side * sharp / 11
    pen.rounded_rectangle([x - dot, y - dot, x + dot, y + dot], dot * 0.8, RED_7)
  img = img.reduce(sharp)
  img.putalpha(shape)
  whole = Image.new('RGBA', (side, side + 8), (*WHITE, 0))
  whole.paste(mix(WHITE, GRAY_6, 0.6), (0, 8), shape)
  whole.paste(img, (0, 0), shape)
  return whole


def _around(there, back):
  """Where the squares go, [(left, top, right, bottom)]: where it starts, at the top, down on
  the left on the way there, the furthest one at the bottom, and up on the right. The last
  day ends where it all began."""
  left, top, right, bottom = BOARD
  wide, middle = SQUARES
  left, top, right, bottom = left + 34, top + 34, right - 34, SAFE_BOTTOM + 6
  centre = (left + right) // 2
  boxes = [(centre - middle // 2, top, centre + middle // 2, top + 150)]
  sides = (left, there - 1, False), (right - wide, back - 1, True)
  columns = []
  for x, count, up in sides:
    step = (bottom - top + 14) / max(count, 1)
    column = [
      (x, round(top + step * n), x + wide, round(top + step * (n + 1)) - 21) for n in range(count)
    ]
    columns.append(column[::-1] if up else column)
  end = (centre - middle // 2, bottom - 150, centre + middle // 2, bottom - 7)
  return [*boxes, *columns[0], end, *columns[1]]


def board_story(title, start, days, turn, again, routes, land, brand, link):
  """JPEG bytes. title: three lines, the last one is the point of it. start: where it began,
  which is where it ended too. days: (where, how far, its road from the side) for each.
  turn: how many of them were the way there. again: a few words with the dice. routes and
  land: as road.on_earth() has them."""
  img = _sky([(0, CLOTH[0]), (HEIGHT, CLOTH[1])])
  draw = ImageDraw.Draw(img)
  _top(img, brand, link)
  _title(draw, title, 366, 156, 760, 640)
  left, top, right, bottom = BOARD
  size = right - left, bottom - top
  _lay(img, Image.new('RGB', size, YELLOW_0), _rounded(size, 40), (left, top))
  boxes = _around(turn, len(days) - turn)
  # The map in the middle, between the squares.
  wide = SQUARES[0]
  frame = left + wide + 62, boxes[0][3] + 24, right - wide - 62, boxes[turn][1] - 18
  _small_map(img, frame, routes, land, turn)
  # From one square to the next.
  spots = [((a + c) / 2, (b + d) / 2) for a, b, c, d in boxes]
  dots = lambda one, two: [
    (one[0] + (two[0] - one[0]) * n / 40, one[1] + (two[1] - one[1]) * n / 40) for n in range(41)
  ]
  for one, two in zip(spots, [*spots[1:], spots[0]]):
    for n, (x, y) in enumerate(dots(one, two)):
      if n % 2:
        draw.rounded_rectangle([x - 5, y - 5, x + 5, y + 5], 4, mix(YELLOW_0, GRAY_6, 0.7))
  high = max(up for _, _, road in days for _, up in road)
  _tile(img, boxes[0], GRAY_9, '0 / %d' % len(days), start, days[-1][1])
  for index, ((name, far, road), box) in enumerate(zip(days[:-1], boxes[1:])):
    fill = TILES[index % len(TILES)]
    ink = GRAY_9 if fill == YELLOW_5 else WHITE
    _tile(img, box, fill, str(index + 1), name, far, road, high, ink)
  # As many as the days there and the days back.
  for x, spots, turned in ((PAD + 14, turn, 10), (PAD + 128, len(days) - turn, -14)):
    die = _die(104, min(spots, 6)).rotate(turned, Image.BICUBIC, True)
    img.paste(die, (x, 1738 + abs(turned) - 10), die)
  _by_hand(img, again, PAD + 290, 1806, 72, 600, GRAY_9, 2)
  figure = _sticker('rider', 270)
  img.paste(figure, (WIDTH - PAD - figure.width + 22, top - figure.height + 40), figure)
  return _jpeg(img)


def _small_map(img, box, days, land, turn):
  """The road on the land it went through, there in one colour and back in another."""
  left, top, right, bottom = box
  sharp, size = SHARP, (right - left, bottom - top)
  spot = _map(days, *size, 34, sharp)
  part = Image.new('RGB', [side * sharp for side in size], WATER)
  pen = ImageDraw.Draw(part)
  for ring in land:
    if len(ring) > 2:
      pen.polygon([spot(point) for point in ring], fill=EARTH)
  for width, inks in ((13, (WHITE, WHITE)), (7, (RED_7, VIOLET_6))):
    for index, day in enumerate(days):
      for line in day:
        ink = inks[index >= turn]
        pen.line([spot(point) for point in line], ink, width * sharp, 'curve')
  for x, y in [spot(day[-1][-1]) for day in days if day]:
    side = 8 * sharp
    pen.rounded_rectangle(
      [x - side, y - side, x + side, y + side], 5 * sharp, WHITE, GRAY_9, 3 * sharp
    )
  img.paste(part.reduce(sharp), (left, top), _rounded(size, 26))


###############################################################################
# The long rides, on the card of a coffee shop
###############################################################################
CARD = 48, 752, WIDTH - 48, 1692
IN_A_ROW = 3  # stamps on the card
STREET = GRAY_9, mix(GRAY_9, GRAY_6, 0.28)
MILK = mix(WHITE, YELLOW_0, 0.7)
COFFEE = mix(ORANGE_9, BLACK, 0.3)


def _street(stops):
  """Asphalt from above, with the line in the middle of the road."""
  img = _sky(stops)
  noise = random.Random(8).randbytes(WIDTH // 2 * HEIGHT // 2)
  noise = Image.frombytes('L', (WIDTH // 2, HEIGHT // 2), noise).resize(SIZE, Image.BICUBIC)
  img.paste(WHITE, (0, 0), noise.point(lambda v: max(0, v - 190) // 3))
  img.paste(BLACK, (0, 0), noise.point(lambda v: max(0, 70 - v)))
  return img


def _ride_stamp(route, far, when, size):
  """The ink of a ride: its road, and how long it was."""
  sharp = 3
  side = size * sharp
  ink = Image.new('L', (side, side))
  pen = ImageDraw.Draw(ink)
  edge = 5 * sharp
  pen.rounded_rectangle([edge, edge, side - edge, side - edge], 34 * sharp, 0, 255, 6 * sharp)
  box = side * 0.52
  for piece in route:
    spots = [(side * 0.24 + x * box / 100, side * 0.07 + y * box / 100) for x, y in piece]
    pen.line(spots, 255, 5 * sharp, 'curve')
  text, font = og_image._fit(pen, far, 'news', round(size * 0.33) * sharp, side * 0.8, 30)
  pen.text((side / 2, side * 0.72), text, 255, font, 'mm')
  font = og_image._font('mono', round(size * 0.088) * sharp)
  pen.text((side / 2, side * 0.88), og_image._caps(when), 255, font, 'mm')
  return ink


def places(rides):
  """How many there are on the card with that many rides: the last one is the gift."""
  return max(-(-(rides + 1) // IN_A_ROW), 2) * IN_A_ROW


def card_story(title, heading, status, rule, rides, gift, brand, link):
  """JPEG bytes. title: three lines, the last one is the point of it. heading and rule: what
  the card is and how it works. status: what whoever has it is called and since when, or
  None. rides: (route, how far, when) each, the first one first, a route in lines in a box of
  100 x 100. gift: the words in the last place."""
  img = _street([(0, STREET[0]), (HEIGHT, STREET[1])])
  draw = ImageDraw.Draw(img)
  # The words on top are between two of them.
  for y in range(35, HEIGHT, 330):
    draw.polygon([(866, y), (896, y), (886, y + 190), (856, y + 190)], mix(STREET[1], WHITE, 0.55))
  _top(img, brand, link)
  _title(draw, title, 366, 152, 760, 640)
  left, top, right, bottom = CARD
  size = right - left, bottom - top
  card = Image.new('RGB', size, MILK)
  pen = ImageDraw.Draw(card)
  pen.rectangle([0, 0, size[0], 128], COFFEE)
  logo = og_image._logo(84)
  card.paste(logo, (34, 22), logo)
  room = size[0] - 180
  if status:
    (name, year), end = status, size[0] - 36
    pen.text((end, 58), og_image._caps(name), YELLOW_3, og_image._font('bold', 24), 'rm')
    pen.text((end, 96), year, YELLOW_3, og_image._font('news', 46), 'rm')
    room -= 290
  text, font = og_image._fit(pen, og_image._caps(heading), 'news', 74, room, 36)
  pen.text((142, 66), text, WHITE, font, 'lm')
  count = places(len(rides))
  rows = count // IN_A_ROW
  high = (size[1] - 128 - 92) / rows
  wide = (size[0] - 44) / IN_A_ROW
  side = round(min(high - 18, wide - 18))
  rnd = random.Random(6)
  for place in range(count):
    row, column = divmod(place, IN_A_ROW)
    x, y = 22 + wide * (column + 0.5), 140 + high * (row + 0.5)
    box = [round(x - side / 2), round(y - side / 2)]
    if place < len(rides):
      route, far, when = rides[place]
      ink = _ride_stamp(route, far, when, 260)
      ink = ink.rotate(rnd.uniform(-8, 8), Image.BICUBIC, True)
      scale = side * 1.03 / (260 * 3)
      ink = ink.resize([round(value * scale) for value in ink.size], Image.LANCZOS)
      spot = round(x - ink.width / 2), round(y - ink.height / 2)
      card.paste(INKS[place % len(INKS)], spot, _worn(ink, place + 20))
      continue
    last = place == count - 1
    empty = YELLOW_3 if last else mix(MILK, GRAY_6, 0.14)
    card.paste(empty, tuple(box), _rounded((side, side), round(side * 0.13)))
    if last:
      cup = _figure('cup', round(side * 0.5))
      card.paste(cup, (round(x - cup.width / 2), round(y - side * 0.4)), cup)
      text, font = og_image._fit(pen, og_image._caps(gift), 'news', 62, side - 30, 26)
      pen.text((x, y + side * 0.33), text, GRAY_9, font, 'mm')
    else:
      font = og_image._font('news', round(side * 0.42))
      pen.text((x, y), str(place + 1), mix(MILK, GRAY_6, 0.45), font, 'mm')
  text, font = og_image._fit(pen, rule, 'bold', 34, size[0] - 80, 22)
  pen.text((size[0] / 2, size[1] - 50), text, GRAY_9, font, 'mm')
  mask = _rounded(size, 40)
  turned = lambda one, fill: one.rotate(-1.6, Image.BICUBIC, True, fillcolor=fill)
  card, mask = turned(card, MILK), turned(mask, 0)
  spot = left - (mask.width - size[0]) // 2, top - (mask.height - size[1]) // 2
  _lay(img, card, mask, spot, 150)
  figure = _sticker('rider', 280)
  img.paste(figure, (WIDTH - PAD - figure.width + 16, top - figure.height + 24), figure)
  return _jpeg(img)


###############################################################################
# The craziest numbers, on the bill
###############################################################################
BILL = 120, 214, WIDTH - 120, 1792
PAPER = mix(WHITE, YELLOW_0, 0.35)
CHECK = 72
CLOTH_RED = RED_8


def _cloth(ink=CLOTH_RED):
  """The checked cloth of a taverna."""
  img = Image.new('RGB', SIZE, WHITE)
  thread = Image.new('L', SIZE)
  pen = ImageDraw.Draw(thread)
  for x in range(0, WIDTH, 2 * CHECK):
    pen.rectangle([x, 0, x + CHECK - 1, HEIGHT], 118)
  across = Image.new('L', SIZE)
  pen = ImageDraw.Draw(across)
  for y in range(0, HEIGHT, 2 * CHECK):
    pen.rectangle([0, y, WIDTH, y + CHECK - 1], 118)
  img.paste(ink, (0, 0), ImageChops.add(thread, across))
  return img


def _torn(size, tooth=26):
  """The shape of a bill: the machine cuts both of its ends in teeth."""
  wide, high = (side * SHARP for side in size)
  mask = Image.new('L', (wide, high), 255)
  pen, step = ImageDraw.Draw(mask), tooth * SHARP
  for x in range(0, wide, step):
    for end, tip in ((0, step // 2), (high, high - step // 2)):
      pen.polygon([(x, end), (x + step, end), (x + step // 2, tip)], fill=0)
  return mask.reduce(SHARP)


def bill_story(heading, title, rows, total, notes, bars, brand, link):
  """JPEG bytes. heading: lines under the name on top. title: what somebody has asked for.
  rows: (how many, of what, how much). total: (its word, how much), and under it notes,
  (what, which). bars: numbers, for the lines of the barcode."""
  img = _cloth()
  left, top, right, bottom = BILL
  size = right - left, bottom - top
  bill = Image.new('RGB', size, PAPER)
  pen = ImageDraw.Draw(bill)
  mono = lambda big: og_image._font('mono', big)
  middle, edge, end = size[0] / 2, 46, size[0] - 46
  y = 44
  logo = og_image._logo(104)
  bill.paste(logo, (round(middle) - 52, y), logo)
  y += 140
  pen.text((middle, y), og_image._caps(brand), GRAY_9, mono(46), 'mm')
  y += 22
  for line in heading:
    y += 34
    text, font = og_image._fit(pen, og_image._caps(line), 'mono', 26, end - edge, 18)
    pen.text((middle, y), text, GRAY_7, font, 'mm')

  def rule(y):
    for x in range(edge, end, 18):
      pen.rectangle([x, y, x + 10, y + 3], GRAY_7)

  y += 34
  rule(y)
  lines, big = [og_image._caps(line) for line in title], 124
  while max(og_image._font('news', big).getlength(line) for line in lines) > end - edge:
    big -= 4
  for line in lines:
    y += round(big * 0.84)
    pen.text((middle, y), line, GRAY_9, og_image._font('news', big), 'ms')
  y += 34
  rule(y)
  y += 12
  for many, what, much in rows:
    y += 50
    font = mono(31)
    pen.text((edge, y), many, GRAY_9, font, 'lm')
    pen.text((end, y), og_image._caps(much), GRAY_9, font, 'rm')
    start = edge + 116
    room = end - pen.textlength(og_image._caps(much), font=font) - 18 - start
    text, font = og_image._fit(pen, og_image._caps(what), 'mono', 31, room, 20)
    pen.text((start, y), text, GRAY_9, font, 'lm')
  y += 40
  rule(y)
  word, much = total
  y += 64
  pen.text((edge, y), og_image._caps(word), GRAY_9, mono(40), 'lm')
  y += 92
  text, font = og_image._fit(pen, og_image._caps(much), 'news', 172, end - edge, 60)
  pen.text((middle, y), text, RED_8, font, 'mm')
  y += 80
  for what, which in notes:
    y += 40
    pen.text((edge, y), og_image._caps(what), GRAY_9, mono(29), 'lm')
    pen.text((end, y), og_image._caps(which), GRAY_9, mono(29), 'rm')
  y += 44
  # A line for every number, as wide as it is big.
  unit = (end - edge) / sum(bars)
  x = edge
  for index, bar in enumerate(bars):
    if index % 2 == 0:
      pen.rectangle([round(x), y, round(x + bar * unit) - 1, y + 104], GRAY_9)
    x += bar * unit
  y += 140
  pen.text((middle, y), link, GRAY_9, mono(30), 'mm')
  mask = _torn(size)
  turned = lambda one, fill: one.rotate(1.8, Image.BICUBIC, True, fillcolor=fill)
  bill, mask = turned(bill, PAPER), turned(mask, 0)
  spot = left - (mask.width - size[0]) // 2, top - (mask.height - size[1]) // 2
  _lay(img, bill, mask, spot, 130)
  figure = _sticker('shock', 330)
  img.paste(figure, (WIDTH - 20 - figure.width, HEIGHT - figure.height + 26), figure)
  return _jpeg(img)


###############################################################################
# The two of them, in the ring
###############################################################################
CORNERS = (ORANGE_6, mix(ORANGE_9, BLACK, 0.45)), (GRAPE_9, mix(GRAPE_9, BLACK, 0.62))
FACE = 404
FACES = 800  # where the photos start
ROUNDS = 6  # on the picture, the latest ones


def _corners():
  """The ring has two: one is in the colour that he has on the page, one in the other's."""
  sides = [
    _sky([(0, dark), (600, mix(dark, light, 0.3)), (1000, light), (1700, dark)])
    for light, dark in CORNERS
  ]
  sharp = SHARP
  mask = Image.new('L', (WIDTH * sharp, HEIGHT * sharp))
  cut = [
    (x * sharp, y * sharp) for x, y in ((700, 0), (556, FACES + 10), (524, 1236), (420, HEIGHT))
  ]
  ImageDraw.Draw(mask).polygon([(0, 0), *cut, (0, mask.height)], 255)
  img = Image.composite(*sides, mask.reduce(sharp))
  # Between the photos it is a flash.
  flash = ((572, 742), (500, 930), (548, 922), (508, 1262), (592, 1080), (540, 1088), (584, 930))
  line = Image.new('L', mask.size)
  ImageDraw.Draw(line).polygon([(x * sharp, y * sharp) for x, y in flash], 255)
  img.paste(WHITE, (0, 0), line.reduce(sharp))
  return img


def ring_story(title, two, score, rounds, dare, after, brand, link):
  """JPEG bytes. title: three lines, the last one is the point of it. two: (name, photo) of
  each. score: how many each has won. rounds: (the time of the one, when, that of the other,
  which was first, 0 or 1), the latest first. dare: a few words about the next one, and after
  is its number."""
  img = _corners()
  draw = ImageDraw.Draw(img)
  _top(img, brand, link)
  _title(draw, title, 366, 164, 680)
  # On top of the photo there is somebody with the number of the next one.
  figure = _figure('ring', 236).copy()
  scale, spot = figure.width / 88, (WIDTH - PAD - figure.width - 4, FACES - 4)
  font = og_image._font('news', round(50 * scale))
  ImageDraw.Draw(figure).text((44 * scale, 31 * scale), str(after), RED_8, font, 'mm')
  img.paste(figure, (spot[0], spot[1] - figure.height + 6), figure)
  y = FACES
  for index, (name, photo) in enumerate(two):
    x = PAD - 10 if not index else WIDTH - PAD - FACE + 10
    face = Image.new('RGB', (FACE + 20, FACE + 20), WHITE)
    portrait = og_image.avatar(FACE, photo, name, 40)
    face.paste(portrait, (10, 10), portrait)
    mask = _rounded(face.size, 48)
    turned = lambda one, fill, by=3 - 6 * index: one.rotate(by, Image.BICUBIC, True, fillcolor=fill)
    _lay(img, turned(face, WHITE), turned(mask, 0), (x - 20, y - 20), 140)
    text, font = og_image._fit(draw, og_image._caps(name), 'news', 104, FACE + 20, 40)
    draw.text((x + FACE / 2 + 10, y + FACE + 78), text, WHITE, font, 'mm')
  wide, high = 250, 150
  plate = _rounded((wide, high), 34).rotate(-4, Image.BICUBIC, True)
  middle = WIDTH // 2, y + FACE // 2 + 10
  spot = middle[0] - plate.width // 2, middle[1] - plate.height // 2
  _lay(img, Image.new('RGB', plate.size, YELLOW_3), plate, spot, 150)
  text = Image.new('L', (wide, high))
  text_draw = ImageDraw.Draw(text)
  text_draw.text((wide / 2, high / 2 - 2), '%d–%d' % score, 255, og_image._font('news', 150), 'mm')
  text = text.rotate(-4, Image.BICUBIC, True)
  img.paste(GRAY_9, (middle[0] - text.width // 2, middle[1] - text.height // 2), text)
  y += FACE + 158
  for row in rounds[:ROUNDS]:
    one, when, other, first = row
    for text, x, anchor, won in (
      (one, PAD + 214, 'mm', first == 0),
      (other, WIDTH - PAD - 214, 'mm', first == 1),
    ):
      draw.text(
        (x, y), text, YELLOW_3 if won else WHITE, og_image._font('bold', 38 if won else 34), anchor
      )
    text, font = og_image._fit(draw, when, 'medium', 28, 260, 20)
    draw.text((WIDTH / 2, y), text, WHITE, font, 'mm')
    y += 46
  _by_hand(img, dare, PAD + 60, SAFE_BOTTOM - 30, 68, WIDTH - PAD * 2 - 90, WHITE, 2)
  return _jpeg(img)
