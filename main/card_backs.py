"""The back of every member's deck of cards, drawn from what they have done in the
club. Nobody picks or uploads anything, and no two are the same:

- two colours that nobody else has together (colours());
- the signs of their clubs all over it, with the race of whoever plays Warcraft III,
  or the four suits of a plain deck until they join one;
- a gold star for every title, a silver one for a year that ended second and a bronze
  one for a year that ended third;
- a pearl around their letter for every ten tennis matches, from the top down;
- a crown for whoever runs a club, a potato in the middle for a founder;
- their username in Morse around the edge, from the small diamond on, so that even two
  members with the same history can't have the same one.

It is the same from both ends, like a real one: half of it is drawn and then turned.
Only what everybody can see of a member may go on it. Never the poker money, who was at
a night, or anything else that has a door of its own.

The shapes are in card_shapes.py. Plain module: no App Engine imports. Tests in
tests/card_backs_test.py.
"""

from collections import namedtuple
import zlib

from card_shapes import (
  ACROSS,
  CROWN,
  CUTS,
  DOWN,
  LETTERS,
  MIDDLE,
  MORSE,
  PARTS,
  POTATO,
  SIGNS,
  STAR,
  SUITS,
)
import clubs

# `colours` is one of PAIRS and `cut` one of CUTS. `signs` are keys of SIGNS and `stars`
# of METALS, the best first.
Back = namedtuple('Back', 'name colours cut signs stars pearls crown potato')

PEARL = 10  # tennis matches

# The first colour: the card, the lines of its pattern and the signs on it (the 9, the 7
# and the 2 of an Open Color hue).
GROUNDS = {
  'red': ('#c92a2a', '#f03e3e', '#ffc9c9'),
  'blue': ('#1864ab', '#1c7ed6', '#a5d8ff'),
  'green': ('#2b8a3e', '#37b24d', '#b2f2bb'),
  'violet': ('#5f3dc4', '#7048e8', '#d0bfff'),
  'orange': ('#d9480f', '#f76707', '#ffd8a8'),
  'gray': ('#212529', '#495057', '#ced4da'),
  'pink': ('#a61e4d', '#d6336c', '#fcc2d7'),
  'cyan': ('#0b7285', '#1098ad', '#99e9f2'),
  'lime': ('#5c940d', '#74b816', '#d8f5a2'),
  'indigo': ('#364fc7', '#4263eb', '#bac8ff'),
  'grape': ('#862e9c', '#ae3ec9', '#eebefa'),
  'teal': ('#087f5b', '#0ca678', '#96f2d7'),
}
# The second: the frame, the name and what the letter stands on (the 3).
SECONDS = {
  'yellow': '#ffe066',
  'white': '#f1f3f5',
  'cyan': '#66d9e8',
  'red': '#ffa8a8',
  'lime': '#c0eb75',
  'grape': '#e599f7',
  'orange': '#ffc078',
  'indigo': '#91a7ff',
}
PAIRS = tuple((ground, second) for second in SECONDS for ground in GROUNDS)
METALS = {'gold': '#ffd43b', 'silver': '#f8f9fa', 'bronze': '#ffa94d'}

# The pattern comes in two sizes, the finer for whoever has more to show on it. Where a
# sign may go, in half cells from the middle, on the half of the card that is drawn; and
# the stars, along the plate with the letter: the odd one over it and the rest in twos.
Size = namedtuple('Size', 'scale spots stars')


def _size(scale, across, down, plate):
  spots = [
    (x, y)
    for y in range(-down, 1)
    for x in range(-across, across + 1)
    if (x + y) % 2 == 0 and abs(x) + abs(y) > plate and (y or x < 0)
  ]
  ring = [(x, y) for x, y in spots if y and abs(x) + abs(y) == plate + 1]
  return Size(scale, spots, sorted(ring, key=lambda spot: (abs(spot[0]), spot)))


LARGE, FINE = _size(1, 3, 4, 3), _size(0.75, 4, 6, 5)

FRAME = 'M-83-142H83a9 9 0 0 0 9 9V133a9 9 0 0 0-9 9H-83a9 9 0 0 0-9-9V-133a9 9 0 0 0 9-9z'
# The name runs along the top and down the right side, and again on the other half.
EDGE, EDGE_LONG = 'M-95.5-152.5H102.5V145.5', 496
DOT = 2.2  # about how long a dot of the Morse is


def seed(user_id):
  """A number of their own that never changes, for what isn't history."""
  return zlib.crc32(b'back:%d' % user_id)


def colours(user_ids):
  """{id: (ground, second)} for the members in the order they came: two colours that
  nobody else has together, for as many of them as there are pairs. Each gets the pair
  of their own number, or the next free one if somebody before them has it. So nobody
  who comes changes them. When a member is deleted, one that is newer may."""
  found, free = {}, []
  for user_id in user_ids:
    free = free or list(range(len(PAIRS)))
    own = seed(user_id) % len(PAIRS)
    nearest = min(free, key=lambda n: (n - own) % len(PAIRS))
    free.remove(nearest)
    found[user_id] = PAIRS[nearest]
  return found


def pattern(user_id):
  """The one of CUTS that is theirs."""
  return list(CUTS)[seed(user_id) // len(PAIRS) % len(CUTS)]


def signs(club_keys, race=''):
  """The keys of SIGNS for whoever is in these clubs."""
  return tuple(race if race and key == clubs.WARCRAFT else key for key in club_keys) or SUITS


def spelled(username):
  """What there is Morse for: all of it, unless it is older than the rules for one."""
  return ''.join(letter for letter in username.lower() if letter in MORSE).strip('.') or 'poures'


def morse(name):
  """How long every mark and every gap after it is, in dots."""
  lengths = []
  for letter in name:
    for mark in MORSE[letter]:
      lengths += [3 if mark == '-' else 1, 1]
    lengths[-1] = 3
  lengths[-1] = 7
  return lengths


def _spot(sign, spot, look=''):
  x, y = spot
  return '<use href="#%s" x="%d" y="%.1f"%s/>' % (sign, x * ACROSS, y * DOWN, look)


def _pattern(cut, size, colour):
  """The rows of cells, every second one half a cell further along."""
  half = round(6 / size.scale)
  rows = range(-half, half + 1)
  if cut.line:
    rows = ''.join(_spot('row', (y % 2, y)) for y in rows)
  else:  # full cells: every second row stays empty
    rows = ''.join(_spot('row', (0, y)) for y in rows if y % 2 == 0)
  row = ''.join(
    '<path d="M-184 0%s" %s/>' % (cell * 8, look)
    for cell, look in (
      (cut.line, 'fill="none" stroke="%s" stroke-width="1.8"' % colour),
      (cut.thin, 'fill="none" stroke="%s"' % colour),
      (cut.fill, 'fill="%s"' % colour),
    )
    if cell
  )
  return (
    '<defs><g id="row">%s</g></defs><g clip-path="url(#field)"><g transform="scale(%s)">%s</g></g>'
  ) % (row, size.scale, rows)


def _signs(signs, stars, size):
  """The stars along the plate, and the signs of the clubs in turns on the rest."""
  stars = dict(zip(size.stars[len(stars) % 2 == 0 :], stars))
  rest = [spot for spot in size.spots if spot not in stars]
  return ''.join(
    [_spot('s%d' % (n % len(signs)), spot) for n, spot in enumerate(rest)]
    + [_spot('star', spot, ' fill="%s"' % METALS[metal]) for spot, metal in stars.items()]
  )


def _pearls(count):
  """On a string around the letter that has room for forty, from the top to both sides."""
  room = max(40, count)
  before = (room - count) / 2 + 0.5
  return 'pathLength="%d" stroke-dasharray="0 %s%s 0 %d"' % (
    2 * room,
    before,
    ' 0 1' * (count - 1),
    2 * room,
  )


def draw(back):
  """The whole card as SVG, 5 by 7."""
  ground, lines, light = GROUNDS[back.colours[0]]
  second = SECONDS[back.colours[1]]
  cut = CUTS[back.cut]
  stars = back.stars[: len(FINE.stars)]
  # Large as long as the crown isn't in the way and there is room for every sign twice.
  room = len(LARGE.spots) - len(stars) - 2 * len(back.signs)
  size = FINE if back.crown or room < 0 or len(stars) >= len(LARGE.stars) else LARGE
  # The potato needs some room between the two letters.
  gap, letter = (13, 4.7) if back.potato else (9, 5.2)
  name = morse(back.name)
  times = max(1, round(EDGE_LONG / (sum(name) * DOT)))
  shapes = ''.join('<g id="s%d">%s</g>' % (n, SIGNS[key]) for n, key in enumerate(back.signs))
  if stars:
    shapes += '<g id="star">%s</g>' % STAR

  half = '<g transform="scale(%s)" fill="%s" color="%s">%s</g>' % (
    size.scale,
    light,
    light,
    _signs(back.signs, stars, size),
  )
  half += (
    '<path d="%s" fill="none" stroke="%s" stroke-width="4.4" pathLength="%d" stroke-dasharray="%s"/>'
    '<path d="M-102.5-156.5l4 4-4 4-4-4z" fill="%s"/>'
  ) % (EDGE, second, sum(name) * times, ' '.join(map(str, name)), second)
  if back.crown:
    half += (
      '<g transform="translate(0 %d)" fill="%s" stroke="%s" stroke-width="3" '
      'paint-order="stroke">%s</g>'
    ) % (3 - cut.top, second, ground, CROWN)
  half += (
    '<path transform="translate(%.1f %.1f)scale(%s)" d="%s" fill="none" stroke="%s" '
    'stroke-width="1.55"/>'
  ) % (-2 * letter, -gap - 6.75 * letter, letter, LETTERS[back.name[0]], ground)
  if back.pearls:
    half += (
      '<path transform="scale(.87)" d="%s" fill="none" stroke="%s" stroke-width="4.4" '
      'stroke-linecap="round" %s/>'
    ) % (cut.plate, ground, _pearls(back.pearls))

  return ''.join(
    (
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 350">',
      '<defs>%s<clipPath id="field"><path d="%s"/></clipPath></defs>' % (shapes, FRAME),
      '<rect width="250" height="350" rx="16" fill="#fff"/>',
      '<rect x="12" y="12" width="226" height="326" rx="9" fill="%s"/>' % ground,
      '<g transform="translate(125 175)">',
      _pattern(cut, size, lines),
      '<g fill="none" stroke-linejoin="round"><path d="%s" stroke="%s" stroke-width="8"/>'
      % (cut.plate, ground),
      '<path d="%s" fill="%s" stroke="%s" stroke-width="2.4"/>' % (cut.plate, second, second),
      '<path transform="scale(.87)" d="%s" stroke="%s" stroke-width="1.6"/></g>'
      % (cut.plate, ground),
      '<g id="half">%s</g><use href="#half" transform="rotate(180)"/>' % half,
      '<g fill="%s" color="%s">%s</g>' % (ground, ground, POTATO if back.potato else MIDDLE),
      '<path d="%s" fill="none" stroke="%s" stroke-width="2"/>' % (FRAME, second),
      '</g></svg>',
    )
  )


def tile(back, part):
  """A part of the card on its own, for the words that say what it stands for: one of
  SIGNS, METALS or PARTS."""
  ground, _lines, light = GROUNDS[back.colours[0]]
  second = SECONDS[back.colours[1]]
  if part in SIGNS:
    under, colour, shape = ground, light, SIGNS[part]
  elif part in METALS:
    under, colour, shape = ground, METALS[part], STAR
  elif part in ('pearls', 'potato'):  # they are on the plate
    under, colour, shape = second, ground, PARTS[part]
  else:
    under, colour, shape = ground, second, PARTS[part]
  if part == 'morse':  # how the name starts
    start = (morse(back.name) * 4)[:7]
    shape %= (sum(start), ' '.join(map(str, [*start, 99])))
  return (
    '<svg viewBox="-16 -16 32 32" aria-hidden="true"><rect x="-16" y="-16" width="32" height="32" '
    'rx="7" fill="%s"/><g fill="%s" color="%s">%s</g></svg>'
  ) % (under, colour, colour, shape)
