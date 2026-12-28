"""The poster of a Slam's draw: the draw as it came out on draw night, with
its brackets, in the colours of the Slam page. A picture to pass around:
1080x1350 (4:5), the tallest a chat or a feed shows whole.

Drawn on request like the share images and with their tools (og_image.py).
Nothing here knows about Slams: control/slam.py hands in the names, already
in the reader's language, as parts that go under each other:

  ('groups', [dict(name, entries)])  the groups, side by side
  ('tree', dict(entries, first, end, trophy))
      a bracket in two halves that meet in the middle: the first half of the
      entries comes in from the left, the second from the right. first: the
      name of its first round, end: what is played in the middle, trophy:
      whether that is the match for the trophy.

An entry is a line of the draw: dict(name, photo, seed, mark) for a player
(photo: JPEG bytes or None, seed: a number or None, mark: 'WC' or ''),
dict(kind='bye', name) for an empty line and dict(kind='blank', name) for a
place nobody holds yet ("winner of the group").
"""

import functools
import math
import os

from PIL import Image
from PIL import ImageDraw

import og_image

WIDTH, HEIGHT = 1080, 1350
PAD = 48
AREA = 340, HEIGHT - 112  # where the draw goes: under the title, over the link

TOP = (25, 113, 194)  # oc-blue-8, as the top of the Slam page
BOTTOM = (33, 37, 41)  # oc-gray-9
WHITE = (255, 255, 255)  # oc-white
MUTED = (208, 235, 255)  # oc-blue-1
SEED = (255, 212, 59)  # oc-yellow-4, the seeds of the Slam page
DARK = (33, 37, 41)  # oc-gray-9
LINE = (255, 255, 255, 150)
RULE = (255, 255, 255, 46)
PLATE = (255, 255, 255, 34)
PLATE_EMPTY = (255, 255, 255, 15)
PANEL = (255, 255, 255, 16)
MARK = (255, 255, 255, 70)  # behind a WC

STROKE = 4  # the lines of a bracket
SMALL_TREE = 200  # the room of a bracket of two under something bigger
MID_TREE = 330  # and of a bracket of four
PAIR_GAP = 260  # two matches of a half are never further apart than this
NAME_MIN, NAME_MAX = 22, 48  # the sizes a name is written in


@functools.lru_cache(maxsize=1)
def _background():
  mask = Image.linear_gradient('L').rotate(45, resample=Image.BICUBIC, expand=True)
  mask = mask.crop((mask.width // 4, mask.height // 4, mask.width * 3 // 4, mask.height * 3 // 4))
  mask = mask.resize((WIDTH, HEIGHT), Image.BICUBIC)
  size = (WIDTH, HEIGHT)
  return Image.composite(Image.new('RGB', size, BOTTOM), Image.new('RGB', size, TOP), mask).convert(
    'RGBA'
  )


@functools.cache
def _trophy(size, colour=SEED):
  """The trophy of the Slam page (Bootstrap Icons), in the colour of the seeds."""
  shape = Image.open(os.path.join(og_image.ASSETS, 'trophy.png')).convert('RGBA')
  shape = shape.resize((size, size), Image.LANCZOS)
  tile = Image.new('RGBA', (size, size), colour + (0,))
  tile.putalpha(shape.getchannel('A'))
  return tile


def _round(img, box, radius, fill):
  """A rectangle with round corners, smooth ones (drawn bigger and scaled down)."""
  x0, y0, x1, y1 = [int(round(value)) for value in box]
  width, height = max(x1 - x0, 1), max(y1 - y0, 1)
  mask = Image.new('L', (width * 3, height * 3), 0)
  ImageDraw.Draw(mask).rounded_rectangle(
    [0, 0, width * 3 - 1, height * 3 - 1], radius=radius * 3, fill=255
  )
  mask = mask.resize((width, height), Image.LANCZOS)
  alpha = fill[3] if len(fill) > 3 else 255
  tile = Image.new('RGBA', (width, height), tuple(fill[:3]) + (0,))
  tile.putalpha(mask.point(lambda value: value * alpha // 255))
  img.alpha_composite(tile, (x0, y0))


class _Sheet:
  """The poster while it is drawn. The see-through things (plates, lines) go
  on a layer of their own; the names, pictures and marks come over them at
  the end (`over`: what to paint then)."""

  def __init__(self):
    self.img = _background().copy()
    self.layer = Image.new('RGBA', self.img.size, (0, 0, 0, 0))
    self.under = ImageDraw.Draw(self.layer)
    self.draw = ImageDraw.Draw(self.img)
    self.over = []

  def line(self, x0, y0, x1, y1):
    """A line of a bracket, level or upright."""
    half = STROKE / 2.0
    self.under.rectangle(
      [min(x0, x1) - half, min(y0, y1) - half, max(x0, x1) + half - 1, max(y0, y1) + half - 1],
      fill=LINE,
    )

  def text(self, xy, text, weight, size, fill, anchor):
    self.over.append(
      lambda: self.draw.text(xy, text, font=og_image._font(weight, size), fill=fill, anchor=anchor)
    )

  def png(self):
    self.img.alpha_composite(self.layer)
    for paint in self.over:
      paint()
    return og_image._png(self.img)


def _fittings(sheet, entry, width, height):
  """What a line of the draw holds besides the name, for a plate of that
  size: dict(pad, picture, chip, chips, room). picture: the side of the
  player's picture (0: none); chips: [(text, fill, text colour, width)] of
  the seed and the mark, each `chip` high; room: what is left for the name."""
  player = (entry.get('kind') or 'player') == 'player'
  pad = max(5, int(height * 0.11))
  picture = height - 2 * pad if player else 0
  room = width - 2 * pad - ((picture + pad + 6) if player else 2 * (pad + 4))
  chip = max(20, min(38, int(height * 0.42)))
  font = og_image._font('bold', int(chip * 0.58))
  chips = []
  for text, fill, color in (
    (str(entry.get('seed') or ''), SEED, DARK),
    (entry.get('mark') or '', MARK, WHITE),
  ):
    if text:
      chip_width = int(max(chip, sheet.draw.textlength(text, font=font) + chip * 0.56))
      chips.append((text, fill, color, chip_width))
      room -= chip_width + 8
  return dict(pad=pad, picture=picture, chip=chip, chips=chips, room=room)


def _name_size(sheet, entries, width, height):
  """One size for every name of a set of plates: the biggest that the
  longest name still fits in. Not below NAME_MIN: a name longer than that
  gets smaller by itself, and cut if it must."""
  size = max(NAME_MIN, min(NAME_MAX, int(height * 0.37)))
  for entry in entries:
    weight = 'bold' if (entry.get('kind') or 'player') == 'player' else 'medium'
    room = _fittings(sheet, entry, width, height)['room']
    while size > NAME_MIN and (
      sheet.draw.textlength(entry.get('name') or '', font=og_image._font(weight, size)) > room
    ):
      size -= 1
  return size


def _plate(sheet, entry, x, y, width, height, size, flip=False):
  """A line of the draw: the picture at the outer end, the seed and the mark
  at the end where the bracket starts. size: of the name; flip: on the right
  half, mirrored."""
  kind = entry.get('kind') or 'player'
  x, y, width, height = int(round(x)), int(round(y)), int(round(width)), int(round(height))
  _round(
    sheet.layer,
    (x, y, x + width, y + height),
    min(18, height // 4),
    PLATE if kind == 'player' else PLATE_EMPTY,
  )
  fit = _fittings(sheet, entry, width, height)
  pad, middle = fit['pad'], y + height // 2

  def paint():
    left, right = x + pad, x + width - pad
    if kind == 'player':
      picture = og_image.avatar(fit['picture'], entry.get('photo'), entry.get('name') or '')
      sheet.img.alpha_composite(picture, (right - fit['picture'] if flip else left, y + pad))
      if flip:
        right -= fit['picture'] + pad + 6
      else:
        left += fit['picture'] + pad + 6
    else:
      left, right = left + pad + 4, right - pad - 4
    # The seed and the mark, from the end where the bracket starts.
    chip = fit['chip']
    font = og_image._font('bold', int(chip * 0.58))
    for text, fill, color, chip_width in fit['chips']:
      chip_x = left if flip else right - chip_width
      _round(
        sheet.img,
        (chip_x, middle - chip // 2, chip_x + chip_width, middle - chip // 2 + chip),
        chip // 4,
        fill,
      )
      sheet.draw.text((chip_x + chip_width / 2.0, middle), text, font=font, fill=color, anchor='mm')
      if flip:
        left += chip_width + 8
      else:
        right -= chip_width + 8
    text, font = og_image._fit(
      sheet.draw,
      entry.get('name') or '',
      'bold' if kind == 'player' else 'medium',
      size,
      right - left,
      min_size=16,
    )
    sheet.draw.text(
      (right if flip else left, middle),
      text,
      font=font,
      fill=WHITE if kind == 'player' else MUTED,
      anchor='rm' if flip else 'lm',
    )

  sheet.over.append(paint)


# How wide a line of the draw is, by how many rounds its half has after it.
PLATE_WIDTHS = {0: 372, 1: 326, 2: 320, 3: 250}
PLATE_MAX, BIG_PLATE = 104, 146  # and how high at most


def _tree(sheet, tree, top, bottom):
  """A bracket in two halves, between top and bottom: the lines, their
  pairs joined round by round, and what they play for in the middle."""
  entries = tree['entries']
  half = max(len(entries) // 2, 1)
  levels = int(round(math.log2(half)))
  trophy = tree.get('trophy', True)
  first, end = tree.get('first') or '', tree.get('end') or ''
  if first:
    top += 40
  height = bottom - top
  centre = WIDTH // 2
  # A draw of four with the poster to itself is drawn bigger.
  big = half <= 2 and height >= 600
  plate_max = BIG_PLATE if big else PLATE_MAX
  mark = 168 if big else 120 if height >= 420 else 96  # the trophy
  room = mark // 2 + 10  # half of the room in the middle
  side = centre - room - PAD
  plate_width = PLATE_WIDTHS.get(levels, 230)
  step = (side - plate_width) / float(levels) if levels else 0

  # Where the lines of a half sit: two that meet stay close, and the pairs
  # share the height with a little less room at the two ends.
  if half == 1:
    plate_height = int(min(plate_max, height - 24))
    middles = [top + height / 2.0]
  else:
    pairs = half // 2
    pitch = height / float(pairs)
    inner = max(4, min(12, pitch * 0.04))
    outer = max(10, min(44, pitch * 0.13))
    plate_height = int(min(plate_max, (pitch - outer - inner) / 2))
    block = 2 * plate_height + inner
    free = height - pairs * block
    between = min(free / (pairs - 1 + 0.6), PAIR_GAP) if pairs > 1 else 0
    start = top + (height - pairs * block - (pairs - 1) * between) / 2.0
    middles = []
    for pair in range(pairs):
      middle = start + pair * (block + between) + block / 2.0
      middles += [middle - (plate_height + inner) / 2.0, middle + (plate_height + inner) / 2.0]

  if first:
    label_y = int(middles[0] - plate_height / 2.0 - 14)
    label = og_image._caps(first)
    sheet.text((PAD, label_y), label, 'bold', 20, MUTED, 'ls')
    sheet.text((WIDTH - PAD, label_y), label, 'bold', 20, MUTED, 'rs')

  size = _name_size(sheet, entries, plate_width, plate_height)
  reach = room if trophy else 9
  for flip, lines in ((False, entries[:half]), (True, entries[half:])):
    sign = -1 if flip else 1
    edge = (WIDTH - PAD - plate_width) if flip else (PAD + plate_width)
    for entry, middle in zip(lines, middles):
      _plate(
        sheet,
        entry,
        edge if flip else PAD,
        middle - plate_height / 2.0,
        plate_width,
        plate_height,
        size,
        flip,
      )
    x, ys = edge, list(middles)
    while len(ys) > 1:
      elbow = x + sign * step * 0.42
      joined = []
      for index in range(0, len(ys), 2):
        one, two = ys[index], ys[index + 1]
        sheet.line(x, one, elbow, one)
        sheet.line(x, two, elbow, two)
        sheet.line(elbow, one, elbow, two)
        joined.append((one + two) / 2.0)
        sheet.line(elbow, joined[-1], x + sign * step, joined[-1])
      x, ys = x + sign * step, joined
    sheet.line(x, ys[0], centre - sign * reach, ys[0])

  middle = int(top + height / 2.0)
  if trophy:
    picture = _trophy(mark)
    sheet.over.append(
      lambda: sheet.img.alpha_composite(picture, (centre - mark // 2, middle - mark // 2))
    )
    if end:
      sheet.text(
        (centre, middle + mark // 2 + 12),
        og_image._caps(end),
        'bold',
        26 if big else 22,
        WHITE,
        'mt',
      )
  else:
    _round(sheet.layer, (centre - 9, middle - 9, centre + 9, middle + 9), 4, WHITE)
    font = og_image._font('bold', 17)
    for index, line in enumerate(og_image._wrap(sheet.draw, og_image._caps(end), font, room * 2)):
      sheet.text((centre, middle + 22 + index * 22), line, 'bold', 17, MUTED, 'mt')


GROUP_HEAD = 66  # the name of a group, over its players
GROUP_FOOT = 14
GROUP_ROWS = 60, 100  # how high a player's line in a group may be


def _group_row(groups, height):
  """How high a player's line is when the groups may be `height` high."""
  rows = max(len(group['entries']) for group in groups)
  low, high = GROUP_ROWS
  return int(max(low, min(high, (height - GROUP_HEAD - GROUP_FOOT) / float(rows))))


def _groups(sheet, groups, top, height):
  """The groups side by side, each a panel with its name and its players,
  in at most `height`. Returns how much of it they took."""
  row = _group_row(groups, height)
  gap = 24
  if len(groups) > 1:
    width = (WIDTH - 2 * PAD - gap * (len(groups) - 1)) // len(groups)
    left = PAD
  else:
    width = 680
    left = (WIDTH - width) // 2
  everyone = [entry for group in groups for entry in group['entries']]
  size = _name_size(sheet, everyone, width - 24, row - 10)
  for index, group in enumerate(groups):
    x = left + index * (width + gap)
    bottom = top + GROUP_HEAD + len(group['entries']) * row + GROUP_FOOT
    _round(sheet.layer, (x, top, x + width, bottom), 26, PANEL)
    sheet.text((x + 24, top + 36), og_image._caps(group['name']), 'bold', 24, SEED, 'lm')
    for line, entry in enumerate(group['entries']):
      _plate(sheet, entry, x + 12, top + GROUP_HEAD + line * row, width - 24, row - 10, size)
  rows = max(len(group['entries']) for group in groups)
  return GROUP_HEAD + rows * row + GROUP_FOOT


def poster(title, kicker, facts, parts, brand, link):
  """The PNG. title: the Slam's name; kicker: what this is ("Draw"); facts:
  a few short ones for the line under the title; link: where it lives."""
  sheet = _Sheet()
  draw = sheet.draw

  # The top: whose it is, what it is, the name and a line of facts.
  logo = og_image._logo(60)
  sheet.over.append(lambda: sheet.img.alpha_composite(logo, (PAD, 44)))
  sheet.text((PAD + 76, 74), brand, 'bold', 32, WHITE, 'lm')
  if kicker:
    font = og_image._font('bold', 24)
    text = og_image._caps(kicker)
    width = int(draw.textlength(text, font=font)) + 44
    _round(sheet.layer, (WIDTH - PAD - width, 50, WIDTH - PAD, 98), 12, SEED)
    sheet.text((WIDTH - PAD - width / 2.0, 74), text, 'bold', 24, DARK, 'mm')
  text, font = og_image._fit(draw, og_image._caps(title), 'bold', 108, WIDTH - 2 * PAD, min_size=48)
  sheet.over.append(lambda: draw.text((PAD, 196), text, font=font, fill=WHITE, anchor='lm'))
  line, font_facts = og_image._fit(
    draw, '  ·  '.join(fact for fact in facts if fact), 'medium', 30, WIDTH - 2 * PAD, min_size=22
  )
  sheet.over.append(lambda: draw.text((PAD, 282), line, font=font_facts, fill=MUTED, anchor='lm'))

  # The draw. What comes first is the big thing and takes the room that the
  # rest leaves; a bracket under it is a small one of a known size. Room
  # that nobody takes is shared out around the parts.
  gap = 30
  top, bottom = AREA
  under = [SMALL_TREE if len(part['entries']) <= 2 else MID_TREE for _kind, part in parts[1:]]
  room = (bottom - top) - sum(under) - gap * len(under)
  kind, part = parts[0]
  if kind == 'groups':
    low = GROUP_HEAD + GROUP_FOOT
    rows = max(len(group['entries']) for group in part)
    taken = low + rows * _group_row(part, room)
  else:
    taken = room
  spare = max(room - taken, 0) / float(len(parts))
  y = top + spare / 2.0
  for index, (kind, part) in enumerate(parts):
    size = taken if not index else under[index - 1]
    if kind == 'groups':
      _groups(sheet, part, y, size)
    else:
      _tree(sheet, part, y, y + size)
    y += size + gap + spare

  # The bottom: where it lives.
  sheet.under.rectangle([PAD, HEIGHT - 96, WIDTH - PAD, HEIGHT - 95], fill=RULE)
  sheet.text((WIDTH // 2, HEIGHT - 52), link, 'medium', 26, MUTED, 'mm')
  return sheet.png()
