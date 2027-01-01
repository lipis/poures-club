"""The posters of the summits: every summit has one, drawn for it and for no other.

In the sky is its name, with the mountains that are really there in front of it (landscape.py), in
the colours of its season. On a hill stand as many potatoes as were there, as in the photo of a
team: one has the flag, some have what their clubs play with, and one is asleep. The founding
summit has a frame of gold and a seal.

poster() is all of that, on paper that is five by seven. card() is the same place and the same
crew with no words, for a summit with no photo of its own, and hero() only the place, for what the
page writes on it.

The potatoes were drawn once and are in og/summit_posters/ (og/README.md says how). Everything
else is drawn here, so a new summit has its poster as soon as it has a name. No App Engine in here,
and nothing about who may see one: that is control/summit_posters.py."""

import collections
import functools
import io
import json
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import clubs
import landscape
from landscape import mix
import og_image

HERE = os.path.join(og_image.ASSETS, 'summit_posters')
VERSION = 1  # one more when the design changes, or phones keep the picture that they have

# What a poster is about. ref is the summit's own key, and what differs from one to the next comes
# out of it. number is which of the summits it is, when is in English, people is how many were
# there, clubs those that most of them are in, and first says that it is the founding one.
About = collections.namedtuple(
  'About', 'ref number name when tagline people clubs season lat lon first'
)

OMERTA = 'What happens on the summit stays on the summit'
STARTED = 'Where it all started'

MONTHS = {'winter': '12 1 2', 'spring': '3 4 5', 'summer': '6 7 8', 'autumn': '9 10 11'}
NOT_WINTER = 'spring', 'summer', 'autumn'  # one of them when nobody has said when it was
SNOW = {'winter': 800, 'spring': 1900, 'summer': 2900, 'autumn': 2400}  # metres, from there up


def season_of(period):
  """The season of one of summits.PERIODS, a month or a season; '' when nobody has said."""
  found = (key for key, months in MONTHS.items() if period == key or period in months.split())
  return next(found, '')


###############################################################################
# The colours of each season
###############################################################################
def _rgb(text):
  return tuple(int(text[at : at + 2], 16) for at in (0, 2, 4))


def _look(sky, sun, letters, haze, woods, rock, snow, sea, hill):
  """sky is from the top down to the horizon. Of the two of the woods, the rock and the snow the
  first is in the light, and of the sea the far one. The hill is what the crew stands on."""
  more = {'sky': sky, 'woods': woods, 'rock': rock, 'snow': snow, 'sea': sea}
  one = {'sun': sun, 'letters': letters, 'haze': haze, 'hill': hill}
  return {key: [_rgb(part) for part in text.split()] for key, text in more.items()} | {
    key: _rgb(text) for key, text in one.items()
  }


# fmt: off
AMBER = _look(
  'e8984f efb068 f4c582 f9d9a2 fceac4', 'fff6dc', '8d3a28', 'f0c49b',
  '7ea07c 2f5d62', 'dd9263 7a5a6b', 'fff6e4 b9a9bd', 'f2c79a 4f8a8b', '17323f')
DUSK = _look(
  '3b3561 6b4577 a8567a dd7a6b f6ab6c', 'fbc860', 'fff4de', 'c9707a',
  '7a628f 2c2f55', 'bd6d80 4d3f6d', 'ffdcc0 8d6f9c', 'ee9a6e 4a4478', '1a1b38')
NOON = _look(
  '2b89ab 51a5bc 80c0c7 b0d8d1 e2eed9', 'f4744a', 'fff6e0', 'b9d8cf',
  '8dbb77 2f7364', 'dcbd8f 7d7f86', 'ffffff a9c4d6', '8fd0cf 1f7f96', '123c47')
ICE = _look(
  '6a9cbf 8fb5ce b5ced9 d8e2e2 f6eadc', 'ffe0b0', 'c33a2b', 'cbd8df',
  '86a9b8 2f536c', 'b6c3cf 5f7590', 'ffffff 9db9d3', 'c3d6de 4b7894', '1c3550')
NIGHT = _look(
  '0c1930 132746 1c385c 2b4e71 456888', 'f2b35c', 'fbf3da', '5b7d98',
  '4d7f86 14304a', '6e8ea6 29415f', 'e6eef2 6c8bab', '6d93a8 1c3f5e', '08121f')
ROSE = _look(
  '47878b 80a69d babfab edd2b3 fbd9bd', 'f0704f', 'fff3e2', 'e9c2ab',
  '7ea886 2d5f67', 'e39b80 86667a', 'fff4e8 c1a7bb', 'f0cdb0 3f8288', '15333d')
MEADOW = _look(
  'eebf4d f2cd6e f6da91 f9e6b4 fcf1d6', 'f2683f', '1c5a4c', 'e6dcae',
  '9dbb62 3d7a56', 'cfa468 7f7a68', 'fffdf0 b7c2b4', 'c9dcb8 4d9a8c', '173a34')
DAWN = _look(
  'c9b3d1 dcc3d3 ecd3d3 f7e2d3 fdf0dc', 'f58a5e', '2b3a6b', 'e6cfd6',
  '8f9fc0 41527f', 'cfa3ad 6d6690', 'ffffff b3b4d6', 'dccfde 6d7fae', '1d2547')
HARVEST = _look(
  'b8452f cd6240 df8456 eea873 f8cd9b', 'ffd98a', 'fff1da', 'e3a27c',
  'b58a4d 5b4a45', 'd9824f 6e4145', 'ffeedb c79a92', 'efb283 7a5a5f', '2a1c26')
RIVIERA = _look(
  '1c62a5 3f84bd 74a9d0 aecde0 e4edec', 'ffd44f', 'fff8e6', 'bdd3e2',
  '86b48a 2c6a75', 'e2c39a 7d8398', 'ffffff a5bfdc', '7cc4dc 1b6fa8', '0f2f52')
# fmt: on

LOOKS = {
  'winter': (ICE, NIGHT, DAWN),
  'spring': (ROSE, MEADOW, NOON, DAWN),
  'summer': (NOON, DUSK, RIVIERA, AMBER),
  'autumn': (AMBER, HARVEST, DUSK, ROSE),
}
PAPER, GOLD, INK = _rgb('f6ecd6'), _rgb('dda83a'), _rgb('7a5210')


###############################################################################
# The crew
###############################################################################
# What a potato is drawn with, by the number of each colour in crew.png.
TONES = {
  key: _rgb(text)
  for key, text in {
    'line': '1b2430',
    'skin': 'e7a44a',
    'skin, dark': 'b9742f',
    'skin, light': 'f6cf86',
    'bone': 'fbf1dc',
    'bone, dark': 'd3c3a6',
    'red': 'd5502f',
    'red, dark': '96321f',
    'teal': '2f8f8a',
    'teal, dark': '1d5f62',
    'wood': '8a5a35',
    'gold': 'f3b72e',
    'gold, dark': 'c58416',
  }.items()
}
UNIT = 2  # pixels of crew.png to one of the units that they are counted in; one is 190 tall

# How much room each needs to its left and to its right, in units.
ROOM = {
  'flag': (84, 84),
  'racket': (62, 74),
  'ace': (100, 84),
  'chart': (92, 84),
  'pack': (84, 80),
  'selfie': (72, 84),
  'sleep': (110, 130),
  'bike': (64, 130),
  'run': (92, 92),
  'chess': (66, 128),
  'mug': (64, 84),
  'guitar': (68, 104),
  'ski': (80, 96),
  'fries': (100, 70),
  'cheer': (78, 78),
  'swim': (90, 104),
  'agent': (70, 70),
  'orc': (92, 126),
  'volley': (64, 76),
  'basket': (64, 100),
  'padel': (92, 64),
}
# With their things over their heads: they stand behind, where they hide nobody.
TALL = 'flag', 'ski', 'selfie', 'racket', 'mug', 'cheer', 'pack', 'volley', 'basket', 'padel'
# With something out to their left (-1) or to their right: they stand at that end.
SIDE = {'run': -1, 'chart': -1, 'fries': -1, 'bike': 1, 'guitar': 1, 'chess': 1, 'orc': 1}
# Whom a club sends. Poker sends nobody: who plays it is not for a poster to say.
OF_CLUB = {
  clubs.TENNIS: 'racket',
  clubs.CHESS: 'chess',
  clubs.AGENTS: 'agent',
  clubs.MARATHON: 'run',
  clubs.CYCLING: 'bike',
  clubs.SNOW: 'ski',
  clubs.STUDIO: 'guitar',
  clubs.WARCRAFT: 'orc',
  'padel': 'padel',
  'beach-volley': 'volley',
  '3on3': 'basket',
}
OF_SEASON = {'winter': 'ski', 'summer': 'swim'}


def crew(about, season):
  """Who stands there, one for each of them: the one with the flag, the one of the season, up to
  half of them from their clubs, and the rest are whoever comes along."""
  theirs = [OF_CLUB[key] for key in about.clubs if key in OF_CLUB][: about.people // 2]
  others = [name for name in ROOM if name not in {'flag', *OF_CLUB.values(), *OF_SEASON.values()}]
  random.Random(about.ref).shuffle(others)
  first = ['flag', *([OF_SEASON[season]] if season in OF_SEASON else []), *theirs]
  names = first + others + [name for name in OF_CLUB.values() if name not in theirs]
  people = max(1, about.people)
  return [names[at % len(names)] for at in range(people)]


def _rows(names):
  """As in the photo of a team: some stand behind, some in front of them, and whoever is asleep
  lies in front of them all."""
  asleep = ['sleep'] if len(names) > 3 and 'sleep' in names else []
  up = [name for name in names if name not in asleep]
  rows = [up]
  if len(up) > 6:
    up.sort(key=lambda name: name not in TALL)
    rows = [up[: len(up) // 2], up[len(up) // 2 :]]
  for row in rows:
    row.sort(key=lambda name: SIDE.get(name, 0))
    if 'flag' in row:
      row.remove('flag')
      row.insert((len(row) + 1) // 2, 'flag')
  return rows, asleep


def _long(row):
  return sum(sum(ROOM[name]) for name in row)


@functools.cache
def _sheet():
  with open(os.path.join(HERE, 'crew.json'), encoding='utf-8') as file:
    places = json.load(file)
  picture = Image.open(os.path.join(HERE, 'crew.png'))
  picture.load()
  return picture, places


def _potato(name, size, light):
  """One of them, size pixels to a unit, and where between its feet is. light: a colour that is on
  everything there."""
  picture, places = _sheet()
  left, top, wide, tall, x, y = places[name]
  one = picture.crop((left, top, left + wide, top + tall))
  one.putpalette([0, 0, 0] + [part for tone in TONES.values() for part in mix(tone, light, 0.1)])
  one.info['transparency'] = 0
  part = size / UNIT
  one = one.convert('RGBA').resize((round(wide * part), round(tall * part)), Image.LANCZOS)
  return one, x * part, y * part


###############################################################################
# The picture, from the back to the front
###############################################################################
def _clean(size, draw_on, more=2):
  """A mask that is drawn bigger than it has to be, so that its edges are clean."""
  mask = Image.new('L', (size[0] * more, size[1] * more))
  draw_on(ImageDraw.Draw(mask), more)
  return mask.resize(size, Image.LANCZOS)


def _split(name):
  """A long name on two lines, as even as they get."""
  words = name.split()
  if len(name) <= 10 or len(words) < 2:
    return [name]
  ways = [(' '.join(words[:at]), ' '.join(words[at:])) for at in range(1, len(words))]
  return min(ways, key=lambda way: max(map(len, way)))


def _lines(name, wide, tall):
  """Where each line of the name goes: the text, the size of its letters, and its left, top and
  height in pixels."""
  lines, y = _split(og_image.said('peaks', name).upper()), tall * 0.062
  high = tall * (0.235 if len(lines) == 1 else 0.155)
  placed = []
  for text in lines:
    left, top, right, bottom = og_image._font('peaks', 1000).getbbox(text)
    size = min(wide * 0.9 / (right - left), high / (bottom - top))
    x = (wide - (right - left) * size) / 2 - left * size
    placed.append((text, round(size * 1000), x, y - top * size, (bottom - top) * size))
    y += (bottom - top) * size + tall * 0.022
  return placed


def _tree(draw, x, y, tall, fir):
  """A fir where it is cold, a cypress where it isn't."""
  if fir:
    draw.rectangle((x - tall * 0.025, y - tall * 0.2, x + tall * 0.025, y + 4), fill=255)
    for step in range(5):
      half, low = tall * (0.26 - 0.042 * step), y - tall * (0.1 + 0.165 * step)
      draw.polygon([(x - half, low), (x, low - tall * 0.3), (x + half, low)], fill=255)
    return
  steps = [step / 14 for step in range(15)]
  edge = [(math.sin(math.pi * up**0.72) * tall * 0.105, y - tall * (0.04 + up)) for up in steps]
  outline = [(x - half, up) for half, up in edge] + [(x + half, up) for half, up in edge[::-1]]
  draw.polygon(outline, fill=255)
  draw.rectangle((x - tall * 0.018, y - tall * 0.1, x + tall * 0.018, y + 4), fill=255)


Shape = collections.namedtuple('Shape', 'level crest words crew unit')
# level: how far down the horizon is. crest: how far down the top of the hill. crew: how much of
# the width it may take. unit: how many of them the width of the poster is, for the crew.
POSTER = Shape(0.575, 0.80, True, 0.90, 932)
CARD = Shape(0.60, 0.87, False, 0.80, 1080)
HERO = Shape(0.62, 0.95, False, 0, 1)


def _picture(about, ground, wide, tall, shape):
  hand = random.Random(about.ref)
  season = about.season or hand.choice(NOT_WINTER)
  looks = LOOKS[season]
  look = looks[0 if about.first else about.number % len(looks)]
  view = landscape.View(ground)
  level = tall * shape.level
  picture = Image.new('RGB', (wide, tall))
  draw = ImageDraw.Draw(picture)
  for at, colour in enumerate(look['sky']):
    draw.rectangle((0, level * at / 5, wide, tall), fill=colour)

  # The highest top comes up to the name and hides a little of it. The sun is behind the mountains,
  # on the side that the light comes from.
  lines = _lines(about.name, wide, tall) if shape.words else []
  under = lines[-1][3] + lines[-1][4] if lines else 0
  if lines:
    text, size, _, top, high = lines[-1]
    under = top + og_image._font('peaks', size).getbbox(text)[3]
    peak = under - high * 0.24
  else:
    under = tall * 0.34
    peak = tall * 0.17
  round_ = min(wide, tall) * 0.19
  x, y = wide * (0.5 + 0.21 * view.side), under + round_ * 0.3
  if view.flat:
    round_, x = round_ * 1.35, wide / 2
    y, peak = level - round_ * 0.35, tall * (shape.level - 0.075)
  if look is NIGHT:
    for _ in range(90):
      left, top = hand.random() * wide, hand.random() ** 1.4 * level
      half = hand.choice((1.1, 1.1, 1.6, 2.2)) * wide / 1000
      star = mix(look['letters'], look['sky'][1], hand.random() * 0.6)
      draw.ellipse((left - half, top - half, left + half, top + half), fill=star)
  box = [math.floor(x - round_), math.floor(y - round_)]
  side = math.ceil(round_ * 2)
  disc = _clean((side, side), lambda pen, more: pen.ellipse((0, 0, side * more, side * more), 255))
  picture.paste(look['sun'], tuple(box), disc)

  shade = mix(look['sky'][0], (8, 16, 30), 0.38)
  for text, size, left, top, _ in lines:
    font = og_image._font('peaks', size)
    if sum(look['letters']) > 600:  # light ones stand out from the sky with a shadow
      for step in range(round(wide * 0.0075), 0, -1):
        draw.text((left + step, top + step), text, shade, font)
    draw.text((left, top), text, look['letters'], font)

  part = landscape.COLUMNS / wide
  land = landscape.shapes(
    view, round(tall * (shape.crest + 0.06) * part), level * part, peak * part, SNOW[season]
  )
  landscape.paint(picture, land, look)
  _glitter(picture, land, look, hand, x, round_, level, tall * shape.crest)

  rows, asleep = _rows(crew(about, season)) if shape.crew else ([], [])
  unit = wide / shape.unit * (0.9 if len(rows) == 2 else 1)
  unit = min(unit, wide * shape.crew / max(map(_long, rows), default=1))
  bump = 46 * unit if len(rows) == 2 else 0
  lean = hand.random() * 6

  def hill(x):
    """How far down the hill is there. Two rows of people need it a little higher."""
    across = x / wide
    return (
      tall * (shape.crest + 0.045 * (1 - math.cos((across - 0.5) * 2.6)))
      + tall * 0.004 * math.sin(across * 7 + lean)
      - bump * max(0, math.cos((across - 0.5) * 3.3)) ** 0.7
    )

  _ground(picture, look, hand, hill, tall * (shape.crest - 0.24), about, view, season)
  for at, row in enumerate(rows):
    behind = len(rows) == 2 and at == 0
    size = unit * (0.96 if behind else 1)
    x = wide / 2 - _long(row) * size / 2
    for name in row:
      left, right = ROOM[name]
      x += left * size
      down = 10 if behind else 104 if len(rows) == 2 else 14
      _put(picture, name, size, look, x, hill(x) + down * unit)
      x += right * size
  for name in asleep:
    x = wide / 2 + hand.choice((-30, 40)) * unit
    _put(picture, name, unit * 0.95, look, x, hill(x) + (138 if len(rows) == 2 else 46) * unit)
  return picture, look


def _put(picture, name, size, look, x, y):
  one, left, top = _potato(name, size, look['sky'][-1])
  picture.paste(one, (round(x - left), round(y - top)), one)


def _glitter(picture, land, look, hand, x, half, level, low):
  """What the sun does on the water, right under it."""
  sea = landscape.water(land)
  if not sea.getbbox():
    return
  mask = Image.new('L', picture.size)
  draw = ImageDraw.Draw(mask)
  one, y = picture.width / 932, level
  while y < low:
    near = min(1, (y - level) / (low - level))
    wide = half * (0.95 - 0.5 * near) * (0.55 + 0.6 * hand.random())
    middle, thick = x + (hand.random() - 0.5) * half * 0.4, (2.4 + 7 * near) * one
    draw.rounded_rectangle((middle - wide, y, middle + wide, y + thick), thick / 2, 235)
    y += thick * 2.2 + 2 * one
  size = picture.width, round(land.height * picture.width / land.width)
  sea = sea.filter(ImageFilter.MinFilter(3)).resize(size, Image.BICUBIC)
  mask = ImageChops.multiply(mask, sea.crop((0, 0, *picture.size)))
  picture.paste(mix(look['sun'], look['sea'][0], 0.25), (0, 0), mask)


def _ground(picture, look, hand, hill, top, about, view, season):
  """The hill in front, with its grass and with some trees at both ends."""
  wide, tall = picture.size
  one = tall / 1332
  fir = season == 'winter' or about.lat > 43 or view.here > 350 or view.relief > 1500

  def draw_on(draw, more):
    edge = [(x * more, (hill(x) - top) * more) for x in range(-4, wide + 8, 4)]
    low = tall * more
    draw.polygon([*edge, (wide * more + 9, low), (-9, low)], fill=255)
    for _ in range(46):
      x = hand.random() * wide
      y, blade = hill(x) - top + 3 * one, (7 + 9 * hand.random()) * one
      for lean in (-0.45, 0, 0.4):
        tip = x + blade * lean, y - 3 * one - blade * (1 - abs(lean) * 0.4)
        leaf = (x - 2.2 * one, y), tip, (x + 2.2 * one, y)
        draw.polygon([(a * more, b * more) for a, b in leaf], fill=255)
    for across, size in (0.03, 1), (0.105, 0.68), (0.165, 0.42), (0.835, 0.46), (0.89, 0.74), (0.965, 1.12):  # fmt: skip
      x = across * wide + (hand.random() - 0.5) * 20 * one
      y = hill(x) - top + 6 * one
      _tree(draw, x * more, y * more, size * tall * 0.165 * more, fir)

  mask = _clean((wide, math.ceil(tall - top)), draw_on)
  picture.paste(look['hill'], (0, round(top)), mask)


###############################################################################
# What the pages show
###############################################################################
def _spaced(draw, middle, y, text, size, colour, room):
  """A line with some air between its letters, smaller when it doesn't fit."""
  while True:
    font, air = og_image._font('peaks-small', size), size * 0.12
    wide = sum(map(font.getlength, text)) + air * (len(text) - 1)
    if wide <= room or size <= 8:
      break
    size -= 1
  x = middle - wide / 2
  for letter in text:
    draw.text((x, y), letter, colour, font)
    x += font.getlength(letter) + air


@functools.cache
def _seal(size):
  """The one of the founding summit: gold, with teeth."""
  big = size * 3
  seal = Image.new('RGBA', (big, big))
  draw = ImageDraw.Draw(seal)
  middle = big / 2

  def star(far, teeth=26):
    points = []
    for at in range(teeth * 2):
      out, turn = far * (1 if at % 2 else 0.93), math.pi * at / teeth
      points.append((middle + out * math.cos(turn), middle + out * math.sin(turn)))
    return points

  draw.polygon(star(big * 0.495), fill=INK)
  draw.polygon(star(big * 0.475), fill=GOLD)
  for far, thick in (0.395, 0.01), (0.372, 0.004):
    box = [middle - big * far] * 2 + [middle + big * far] * 2
    draw.ellipse(box, outline=INK, width=max(1, round(big * thick)))
  for text, y, tall in ('THE', 0.265, 0.115), ('FIRST', 0.5, 0.265), ('ONE', 0.735, 0.115):
    font = og_image._font('peaks', round(big * tall))
    draw.text((middle, big * y), text, mix(INK, (0, 0, 0), 0.5), font, 'mm')
  return seal.rotate(12, Image.BICUBIC).resize((size, size), Image.LANCZOS)


def _jpeg(picture, quality=88):
  out = io.BytesIO()
  picture.save(out, 'JPEG', quality=quality, subsampling=0, optimize=True)
  return out.getvalue()


def poster(about, ground, wide=1000):
  tall = wide * 7 // 5
  one = wide / 1000
  edge = round(34 * one)
  picture, look = _picture(about, ground, wide - 2 * edge, tall - 2 * edge, POSTER)
  draw = ImageDraw.Draw(picture)
  middle, high = picture.width / 2, picture.height
  first = 'Poures summit Nº %d' % about.number + (' · %s' % about.when if about.when else '')
  second = about.tagline or (STARTED if about.first else OMERTA)
  y, room = high * 0.905, picture.width * 0.88
  _spaced(
    draw, middle, y, og_image.said('peaks-small', first).upper(), round(43 * one), PAPER, room
  )
  _spaced(
    draw,
    middle,
    y + 52 * one,
    og_image.said('peaks-small', second).upper(),
    round(25 * one),
    mix(look['hill'], PAPER, 0.72),
    room,
  )
  paper = Image.new('RGB', (wide, tall), GOLD if about.first else PAPER)
  paper.paste(picture, (edge, edge))
  if about.first:
    line = edge - 5 * one
    box = line, line, wide - line - 1, tall - line - 1
    ImageDraw.Draw(paper).rectangle(box, outline=INK, width=max(1, round(1.6 * one)))
    seal = _seal(round(196 * one))
    paper.paste(seal, (round(wide - 252 * one), round(tall * 0.44)), seal)
  return _jpeg(paper)


def card(about, ground, wide=720):
  return _jpeg(_picture(about, ground, wide, wide * 2 // 3, CARD)[0])


def hero(about, ground, wide=1600):
  return _jpeg(_picture(about, ground, wide, wide * 9 // 16, HERO)[0])
