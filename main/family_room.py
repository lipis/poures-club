"""The room of a small one in the family (family.py). Whoever is under 18 has no profile
to fill in: they do up their room, and whoever runs their card (family.runs) gives a hand.
There are three things to do in it and nothing to write, so nobody has to read yet.

- Their favourite colour, out of a box of crayons (CRAYONS). It is on their walls, on
  their card, and on the front of the house when they come home.
- Their favourite animal (ANIMALS). It walks along their road to the next birthday, in
  place of the toy of their age (family_clock.py), and each knows what it goes for.
- A drawing, with a finger. It hangs on the fridge of the house for everybody, and in
  their room it draws itself again, line by line, as they drew it. Every one is kept.

A drawing is a list of lines, [with what, how thick, [x, y, x, y…]], and never a picture:
read() lets in nothing else, and svg() is what it looks like, on the page and while they
draw it (site/family-easel.ts). The small ones have paper, and whoever is a teenager a
wall at night.

Plain module: no App Engine imports. The pages are in control/family_room.py, the looks in
family-room.css, and what a tap does in site/family-room.ts. Tests in
tests/family_room_test.py.
"""

from collections import namedtuple
from datetime import datetime
from datetime import timedelta
import itertools
import json
import math
import random

# A box of twelve, in two rows. paper and wall: what each of them leaves there. The walls
# of a room in these colours are in family-room.css.
Crayon = namedtuple('Crayon', 'name paper wall')
CRAYONS = {
  'red': Crayon('Κόκκινο', '#f03e3e', '#ff6b6b'),  # oc-red-7, oc-red-5, and so on
  'orange': Crayon('Πορτοκαλί', '#fd7e14', '#ffa94d'),
  'yellow': Crayon('Κίτρινο', '#fcc419', '#ffe066'),
  'lime': Crayon('Λαχανί', '#82c91e', '#c0eb75'),
  'green': Crayon('Πράσινο', '#2f9e44', '#69db7c'),
  'cyan': Crayon('Γαλάζιο', '#22b8cf', '#66d9e8'),
  'blue': Crayon('Μπλε', '#1c7ed6', '#4dabf7'),
  'violet': Crayon('Μοβ', '#7048e8', '#9775fa'),
  'grape': Crayon('Φούξια', '#be4bdb', '#e599f7'),
  'pink': Crayon('Ροζ', '#f06595', '#faa2c1'),
  'brown': Crayon('Καφέ', '#945f37', '#d2a679'),
  'black': Crayon('Μαύρο', '#212529', '#ffffff'),  # on a wall at night it is chalk
}
RUBBER = 'rubber'
PAPER, WALL = '#ffffff', '#343a40'

# {an animal: what it goes for}. All of them look to the left, and walk to the right.
ANIMALS = {
  '🐶': '🦴',
  '🐱': '🐟',
  '🐰': '🥕',
  '🐹': '🌰',
  '🐻': '🍯',
  '🐼': '🎋',
  '🐨': '🌿',
  '🦁': '🍖',
  '🐯': '🥩',
  '🐵': '🍌',
  '🐸': '🦟',
  '🐷': '🌽',
  '🐮': '🍀',
  '🦊': '🍇',  # as in Aesop
  '🐺': '🌕',
  '🦄': '🌈',
  '🐴': '🍎',
  '🐘': '🥜',
  '🦒': '🌳',
  '🐢': '🥬',
  '🦔': '🍄',
  '🐧': '🧊',
  '🦉': '🌙',
  '🦅': '🗻',
  '🐥': '🐛',
  '🦋': '🌸',
  '🐝': '🌻',
  '🐬': '🌊',
  '🦈': '🐠',
  '🐳': '🦐',
  '🐙': '🐚',
  '🐍': '🥚',
  '🐊': '🦷',
  '🦥': '🌴',
  '🦖': '🌋',
  '🐉': '🏰',
}

# What they draw on, by how old they are when they do.
SURFACES = {'paper': False, 'wall': True}  # {its name: whether it is night there}
TEENS = 13

SIDE = 2000  # the paper is so many by so many
WIDTHS = 16, 46, 130  # a pencil, a crayon, and one held flat
STAMPS = 200, 360, 620  # their animal, as big as it is pressed
GLOWS = (90, 0.16), (36, 0.3)  # around a line on the wall: so much wider, and so faint
# Lines and points: the paper is FULL a little before there are more of them than get in,
# for the fingers that are still on it.
FULL = 2800, 24_000
MOST = 3000, 30_000

# What makes it wax and not ink: the paper comes through it here and there. And over what
# is on the wall are the bricks.
_grain = random.Random(2)
WAX = ''.join(
  'M%d %dl%d %d'
  % (_grain.randrange(460), _grain.randrange(460), _grain.randrange(2, 10), _grain.randrange(-3, 3))
  for _n in range(620)
)
BRICKS = 'M0 0h400M0 100h400M100 0v100M300 0v100M0 100v100M200 100v100'

# What is printed on a card for a new year (family_midnight.py), to colour in: each number as
# a pen goes, in a box of 100 by 160.
NUMBERS = {
  '0': 'M50 0A50 50 0 0 1 100 50V110A50 50 0 0 1 0 110V50A50 50 0 0 1 50 0z',
  '1': 'M18 32L62 0V160',
  '2': 'M0 50A50 50 0 0 1 100 50C100 88 0 112 0 160H100',
  '3': 'M4 34A46 38 0 1 1 50 74A50 43 0 1 1 0 122',
  '4': 'M72 160V0L0 110H100',
  '5': 'M94 0H16L8 72A50 46 0 1 1 2 126',
  '6': 'M82 2C30 14 0 60 0 110A50 50 0 1 0 50 60C26 60 6 78 1 100',
  '7': 'M0 0H100L36 160',
  '8': 'M50 74A40 37 0 1 1 50 0A40 37 0 1 1 50 74A50 43 0 1 1 50 160A50 43 0 1 1 50 74z',
  '9': 'M18 158C70 146 100 100 100 50A50 50 0 1 0 50 100C74 100 94 82 99 60',
}
PRINTED = 2.9, 160, 14  # so many times as big, how fat they are, and the line around them

REPLAY = 1.5, 9  # seconds, of the shortest one and of the longest
FAST = 4000  # so far a line gets in one of them

# A house and two of them in front of it, for where nobody has drawn anything yet: with
# what, how thick, and its points in tens.
_HOUSE = """
lime 2 -4 171 19 176 42 172 65 176 88 171 112 176 135 170 158 176 181 171 204 177
brown 1 55 95 54 120 56 140 56 165 81 165 106 163 133 164 133 142 132 120 134 98
red 1 43 101 60 83 78 65 95 46 114 66 131 82 146 98 121 97 96 98 71 97 44 98
blue 1 71 165 67 128 92 128 93 145 92 164
orange 1 103 113 124 111 122 130 106 132 104 112
orange 1 112 112 114 131
yellow 1 168 21 177 27 179 36 175 46 168 52 158 52 150 47 144 39 147 28 154 21 164 19 172 22
yellow 1 186 42 197 47
yellow 1 177 56 182 67
yellow 1 159 61 155 72
yellow 1 143 52 132 58
yellow 1 137 36 125 34
violet 0 22 115 27 118 27 124 23 129 18 130 13 127 10 122 13 116 19 114 25 115
violet 0 19 130 19 150
violet 0 13 165 19 150 25 165
pink 0 42 131 45 134 46 138 43 141 39 143 36 140 34 136 36 133 40 130 43 132
pink 0 40 143 40 155
pink 0 36 165 40 155 44 165
violet 0 8 144 19 139 30 146 40 146 48 140
green 1 169 166 170 149 170 133
pink 1 170 124 164 116 160 124 168 126 161 133 169 136 172 128 177 134 180 126 172 124 178 117 170 124
"""
SAMPLE = [
  [tool, int(size), [10 * int(at) for at in path]]
  for tool, size, *path in map(str.split, _HOUSE.strip().splitlines())
]
# The same under what is printed on a card.
SAMPLE_CARD = [
  [tool, size, [at * 2 // 3 + (330, 740)[n % 2] for n, at in enumerate(path)]]
  for tool, size, path in SAMPLE
]


def name_of(person_id, taken, year=None):
  """The id of a sheet of paper: whose it is and when they took it, in ms, so that the same
  one is never hung twice. And of a card for a new year which one (family_midnight.py)."""
  return '-'.join(str(part) for part in (person_id, taken, year) if part is not None)


def taken(sheet):
  """When they took a sheet of paper, in UTC."""
  return datetime(1970, 1, 1) + timedelta(milliseconds=int(sheet.split('-')[1]))


def for_year(sheet):
  """The year that a card is for, and None for every other drawing."""
  return int(sheet.split('-')[2]) if sheet.count('-') > 1 else None


def surface(age):
  return 'wall' if age >= TEENS else 'paper'


def read(text, stamps):
  """The lines of a drawing as the page sends them. ValueError when they aren't any."""
  lines, tools = json.loads(text), {*CRAYONS, RUBBER, *stamps}
  most_lines, most_points = MOST
  if not isinstance(lines, list) or not 0 < len(lines) <= most_lines:
    raise ValueError('lines')
  points = 0
  for line in lines:
    if not isinstance(line, list) or len(line) != 3:
      raise ValueError('line')
    tool, size, path = line
    if not isinstance(tool, str) or tool not in tools or size not in (0, 1, 2):
      raise ValueError('tool')
    if not isinstance(path, list) or not path or len(path) % 2:
      raise ValueError('path')
    # They can go over the edge and draw on the table.
    if not all(type(at) is int and -SIDE <= at <= 2 * SIDE for at in path):
      raise ValueError('point')
    points += len(path) // 2
  if points > most_points:
    raise ValueError('points')
  return [[tool, int(size), path] for tool, size, path in lines]


###############################################################################
# What it looks like
###############################################################################
def ink_of(tool, night=False):
  """What a crayon leaves, or the rubber."""
  if tool == RUBBER:
    return WALL if night else PAPER
  return CRAYONS[tool].wall if night else CRAYONS[tool].paper


def _points(path):
  return list(zip(path[::2], path[1::2], strict=True))


def _path(path):
  points = _points(path)
  moves = ['%d %d' % (to[0] - at[0], to[1] - at[1]) for at, to in itertools.pairwise(points)]
  # Somebody only touched the paper: a dot.
  return 'M%d %d' % points[0] + ('l' + ' '.join(moves) if moves else 'h1')


def times(lines):
  """[(when a line starts, how long it takes)] in seconds, of a drawing that draws itself:
  in the order it was made, and a long one takes longer."""
  far = []
  for _tool, _size, path in lines:
    far.append(max(sum(math.dist(*ends) for ends in itertools.pairwise(_points(path))), SIDE / 8))
  least, most = REPLAY
  second = sum(far) / min(max(sum(far) / FAST, least), most)
  starts = itertools.accumulate(far, initial=0)
  return [(start / second, one / second) for start, one in zip(starts, far, strict=False)]


def _drawn(tool, size, path, night, timing):
  """A line, or their animal where they pressed it."""
  if tool not in CRAYONS and tool != RUBBER:
    place = 'x="%d" y="%d" dy=".35em" font-size="%d"' % (*path[:2], STAMPS[size])
    return '<text fill="#000" %s%s>%s</text>' % (place, timing, tool)
  line = '<path d="%s" stroke="%s" pathLength="1"%s' % (_path(path), ink_of(tool, night), timing)
  around = GLOWS if night and tool != RUBBER else ()
  return ''.join(
    '%s stroke-width="%d" stroke-opacity="%s"/>' % (line, WIDTHS[size] + wider, faint)
    for wider, faint in (*around, (0, 1))
  )


SHEET = (
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %(side)d %(side)d" aria-hidden="true">'
  '<pattern id="%(over)s" width="%(wide)d" height="%(high)d" patternUnits="userSpaceOnUse">'
  '<path d="%(grain)s" fill="none" stroke="%(shade)s" stroke-width="5"/></pattern>'
  '<path d="M0 0h%(side)dv%(side)dH0z" fill="%(under)s"/>'
  '<g fill="none" stroke-linecap="round" stroke-linejoin="round" text-anchor="middle">%(lines)s</g>'
  '<path d="M0 0h%(side)dv%(side)dH0z" fill="url(#%(over)s)" pointer-events="none"/>%(printed)s</svg>'
)


def _printed(year, night):
  """The numbers of a year along the top of a card, only the line around each. They are over
  what is drawn, so whatever goes on them is inside of them."""
  if not year:
    return ''
  big, fat, line = PRINTED
  apart = 100 * big + fat + line
  left = (SIDE - apart * (len(str(year)) - 1) - 100 * big) / 2
  # Fat numbers without thinner ones: what is left is the line. No groups in it, as those are
  # of what draws itself (family-room.css).
  pens = ''.join(
    '<path transform="translate(%d %d) scale(%s)" d="%s" stroke="%s" stroke-width="%.1f"/>'
    % (left + n * apart, fat / 2 + 90, big, NUMBERS[number], tint, thick / big)
    for tint, thick in (('#fff', fat), ('#000', fat - 2 * line))
    for n, number in enumerate(str(year))
  )
  return (
    '<mask id="year-%d" maskUnits="userSpaceOnUse" x="0" y="0" width="%d" height="%d"'
    ' fill="none" stroke-linecap="round" stroke-linejoin="round">%s</mask>'
    '<path d="M0 0h%dv%dH0z" fill="%s" mask="url(#year-%d)" pointer-events="none"/>'
  ) % (year, SIDE, SIDE, pens, SIDE, SIDE, '#868e96' if night else '#adb5bd', year)


def svg(lines, night=False, plays=False, year=None):
  """What a drawing looks like: the paper or the wall, what is on it, and the grain over
  that. plays: it is on a page and draws itself there (family-room.css). year: it is a card
  for that one."""
  timings = [' style="--at:%.2fs;--for:%.2fs"' % one for one in times(lines)] if plays else []
  of_wall = {'over': 'bricks', 'grain': BRICKS, 'wide': 400, 'high': 200, 'shade': '#2b3035'}
  of_paper = {'over': 'wax', 'grain': WAX, 'wide': 460, 'high': 460, 'shade': PAPER}
  return SHEET % {
    'side': SIDE,
    'under': WALL if night else PAPER,
    'lines': ''.join(
      _drawn(*line, night, timing)
      for line, timing in itertools.zip_longest(lines, timings, fillvalue='')
    ),
    'printed': _printed(year, night),
    **(of_wall if night else of_paper),
  }
