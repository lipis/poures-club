# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "brotli==1.2.1",
#   "cairosvg==2.9.1",
#   "fonttools==4.69.1",
#   "manifold3d==4.0.0",
#   "numpy==2.6.0",
#   "pypdf==7.4.2",
#   "shapely==2.2.0",
#   "svgelements==1.9.6",
# ]
# ///
"""Draws the Poures chips, for the site and for whoever makes the real ones.

  pnpm install               # once, for the letters
  uv run bin/poker_chips.py

There is one drawing, in millimetres, so what shows on a screen is what comes out of a
printer. A potato on one side, the same potato as a bowl of puree on the other, and fries
round the rim: one thick one on the 25, cut in two, three and four as the chip is worth more.
They run down the edge too, so a stack can be read from the side, also by somebody who can't
tell the red from the green.

It writes
  main/static/img/chips/     every side of every chip as an SVG, a small one without words, and
                             one that lies on a table, for the piles
  main/og/chips/             that one as a PNG, for the share pictures
  docs/chips/print/          a 3MF of each chip for a printer with four colours
  docs/chips/artwork.pdf     both sides and the edge in real size, for a maker of chips

docs/chips/README.md says how to print or to order them."""

import collections
import io
import math
import os
import zipfile

import cairosvg
import manifold3d
import numpy
import pypdf
import shapely
from fontTools.misc.transform import Transform
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from shapely import affinity
from shapely.geometry import LineString, Polygon
from svgelements import Close, Line, Matrix, Move, Path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, 'main', 'static', 'img', 'chips')
SHARES = os.path.join(ROOT, 'main', 'og', 'chips')
DOCS = os.path.join(ROOT, 'docs', 'chips')
FONT = os.path.join(
  ROOT, 'node_modules', '@fontsource-variable', 'manrope', 'files', 'manrope-%s-wght-normal.woff2'
)

# The size of a casino's chip, and sixteen layers of 0.2 for a printer.
RADIUS, THICK = 19.5, 3.2
LAYER = 0.2
INLAY = 3 * LAYER  # how deep the picture goes on each side
ROUND = 0.4  # what is cut off the sharp edge
BLEED = 0.8  # what the artwork has more all round, for a maker that trims it
# A steel washer in the middle, M6 x 30 x 1.5, gives it the weight of a real one.
POCKET, POCKET_DEEP = 15.3, 1.6

# Only colours of open-color.css.
TONES = {
  'red': '#f03e3e',
  'white': '#ffffff',
  'blue': '#228be6',
  'navy': '#1971c2',
  'green': '#37b24d',
  'black': '#212529',
  'potato': '#ffc078',
  'shade': '#ffa94d',
  'peel': '#e8590c',
  'butter': '#ffe066',
  'ink': '#343a40',
}
# What a printer with four colours takes for each of them.
FILAMENT = {
  'navy': 'blue',
  'potato': 'orange',
  'shade': 'orange',
  'peel': 'orange',
  'butter': 'white',
  'ink': 'black',
}
FILAMENTS = {
  'red': '#f03e3e',
  'white': '#ffffff',
  'blue': '#1971c2',
  'green': '#37b24d',
  'black': '#212529',
  'orange': '#ffa94d',
}

# fries: how many a portion has. The colours are those of .chip-25 and the rest in poker.css.
Chip = collections.namedtuple('Chip', 'value body mark ink bowl number fries')
CHIPS = [
  Chip(25, 'red', 'white', 'white', 'white', 'ink', 1),
  Chip(100, 'white', 'blue', 'navy', 'navy', 'white', 2),
  Chip(500, 'green', 'white', 'white', 'white', 'ink', 3),
  Chip(1000, 'black', 'white', 'white', 'white', 'ink', 4),
]

# One piece of a drawing: a path that is filled, or drawn with a round pen of that width, and
# `at` moves it as in an SVG. With a `shift` it is the same path a little to the side, as much
# of it as is still on itself: the light on a potato.
Shape = collections.namedtuple('Shape', 'tone d width at shift', defaults=(0, '', None))


###############################################################################
# The two drawings, in the 64 units of logo.svg
###############################################################################
SPUD = (
  'M10.5 34c-1.2-9.5 5-18 15-19.5 6-.9 9.5 2.6 14.5 2.3 8.5-.5 14.5 5 14.5 13.2 0 9.5-8 16.5-18 '
  '17.5-6.5.7-10-1.3-15.5-1.5-6.3-.3-9.8-5.5-10.5-12z'
)
LENS = 'h11.5v4.5a4.5 4.5 0 0 1-4.5 4.5h-2.5a4.5 4.5 0 0 1-4.5-4.5z'


def sunglasses(at, arms):
  return [
    Shape('ink', arms, 2.4, at),
    Shape('ink', 'M29.5 28.5q2.5-1.5 5 0', 2.4, at),
    Shape('ink', 'M18.5 26%sM34 26%s' % (LENS, LENS), 0, at),
    Shape('ink', 'M18.5 26%sM34 26%s' % (LENS, LENS), 1.6, at),
    Shape('white', 'M21.5 31.5l3-3.5M37 31.5l3-3.5', 1.5, at),
  ]


def potato():
  """The one of the logo, line by line."""
  tilt = 'rotate(-12 32 33)'
  return [
    Shape('shade', SPUD, 0, tilt),
    Shape('potato', SPUD, 0, tilt, (-2.5, -3)),
    Shape('white', 'M16.5 29c1-5 4.5-8.5 9.5-9.5', 2.6, tilt),
    Shape('peel', 'M44 24.5q2 1.8 4 0', 1.7, tilt + ' rotate(-10 46 24.5)'),
    Shape('peel', 'M21.5 41.5q2 1.8 4 0', 1.7, tilt + ' rotate(20 23.5 41.5)'),
    *sunglasses('', 'M11 26l9 1.5M54 25.8l-10 1.7'),
    Shape('ink', 'M27 40.5c3.5 2.4 8 1.8 10.5-1.5', 2.2),
    Shape('ink', SPUD, 3, tilt),
  ]


HEAP = (
  'M12.2 38.5A7.300 7.300 0 0 1 14 23.500A6.700 6.700 0 0 1 20.500 14.700A6.300 6.300 0 0 1 31.800 '
  '11.100A6.300 6.300 0 0 1 43.500 14.200A6.700 6.700 0 0 1 50 23.500A7.300 7.300 0 0 1 51.800 38.500Z'
)
BUTTER = (
  'M28.300 3.100L37.500 4.400A1.800 1.800 0 0 1 39 6.400L38.200 12.600A1.700 1.700 0 0 1 34.800 12.300A1 1 0 0 0 '
  '32.900 12A1 1 0 0 0 31 11.700A1.700 1.700 0 0 1 27.700 11.200A1.600 1.600 0 0 1 25.800 9.500L26.300 '
  '4.700A1.800 1.800 0 0 1 28.300 3.100Z'
)
RIM = 'M9.600 37.300H54.400A2.100 2.100 0 0 1 54.400 41.500H9.600A2.100 2.100 0 0 1 9.600 37.300Z'
DISH = 'M9.500 41.500H54.500C54 50 47.500 55.900 38.500 57H25.500C16.500 55.900 10 50 9.500 41.500Z'


def puree(chip):
  """Mashed, and he still has his sunglasses on. The bowl says what it is worth."""
  off = 'translate(0 -6.200) rotate(8 32 30)'
  return [
    Shape('shade', HEAP),
    Shape('potato', HEAP, 0, '', (-2.2, -2)),
    Shape('white', 'M14.200 31.600C13.800 28.900 14.900 26.900 16.900 25.900', 2.2),
    Shape('peel', 'M43.600 17.200Q45.700 17.900 46.600 19.800', 1.7),
    Shape('peel', 'M45.400 32.300Q47.400 34 49.400 32.300', 1.7),
    *sunglasses(off, 'M15.500 27l4 .600M50 26.700l-6 .800'),
    Shape('ink', 'M27.300 32.600C30.600 35 34.600 34.900 37 32.600', 2.2),
    Shape('ink', HEAP, 3),
    Shape('butter', BUTTER),
    Shape('ink', BUTTER, 3),
    Shape('butter', BUTTER),
    Shape('ink', 'M25.500 58.600H38.500', 3),
    Shape(chip.bowl, RIM + DISH),
    Shape('ink', RIM + DISH, 3),
    Shape(chip.bowl, RIM + DISH),
    Shape('ink', 'M10.500 42.300H53.500', 1.5),
  ]


###############################################################################
# The letters: Manrope, as heavy as it gets
###############################################################################
CAP = 0.72  # the height of its capitals


class Letters:
  def __init__(self):
    self.fonts = []
    for part in ('latin', 'greek'):
      font = instantiateVariableFont(TTFont(FONT % part), {'wght': 800})
      self.fonts.append((font, font.getGlyphSet(), font.getBestCmap()))

  def _find(self, char):
    for font, glyphs, names in self.fonts:
      if ord(char) in names:
        return glyphs, names[ord(char)], font['head'].unitsPerEm
    raise KeyError(char)

  def _word(self, word, cap, place, space):
    """The path of a word, each letter where place(its middle, along the line) says."""
    size, out = cap / CAP, ''
    found = [self._find(char) for char in word]
    wide = [glyphs[name].width / em * size for glyphs, name, em in found]
    along = -(sum(wide) + space * (len(word) - 1)) / 2
    for (glyphs, name, em), width in zip(found, wide):
      spot = place(along + width / 2).translate(-width / 2, 0).scale(size / em, -size / em)
      pen = SVGPathPen(glyphs, ntos=lambda v: ('%.2f' % v).rstrip('0').rstrip('.'))
      glyphs[name].draw(TransformPen(pen, spot))
      out += pen.getCommands()
      along += width + space
    return out

  def line(self, word, cap, x, y, space=0.0):
    """Straight, with the middle of it at x, y."""
    return self._word(word, cap, lambda along: Transform().translate(x + along, y + cap / 2), space)

  def arc(self, word, cap, radius, turn, space=0.0):
    """Round the middle of the chip, clockwise, `turn` degrees from the top."""
    return self._word(
      word,
      cap,
      lambda along: (
        Transform().rotate(math.radians(turn) + along / radius).translate(0, -radius + cap / 2)
      ),
      space,
    )


###############################################################################
# A side of a chip
###############################################################################
PORTIONS = 'rotate(41)', 'rotate(139) scale(-1 1)', 'rotate(221)', 'rotate(319) scale(-1 1)'
PORTION = 7.7  # as wide as the fries of one are together
GAP = 0.95
DEEP = 14.4  # how far from the middle they start
SHORTER = 0.2, 1.7, 0.6, 2.1  # no two fries are cut the same
HAIR = 0.05  # they reach this much over the edge, or the colour under them shows round them


def fries(chip, reach):
  """The fries round the rim, up to the circle at `reach`."""
  wide = (PORTION - GAP * (chip.fries - 1)) / chip.fries
  out = ''
  for index in range(chip.fries):
    left = -PORTION / 2 + index * (wide + GAP)
    right, end = left + wide, -DEEP - SHORTER[index]
    out += 'M%.2f %.3fA%s %s 0 0 1 %.2f %.3fV%.2fl-.35 .35H%.2fl-.35-.35Z' % (
      *(left, -math.sqrt(reach**2 - left**2), reach, reach),
      *(right, -math.sqrt(reach**2 - right**2), end - 0.35, left + 0.35),
    )
  return [Shape(chip.mark, out, 0, at) for at in PORTIONS]


def disc(radius):
  return 'M-%s 0a%s %s 0 1 1 %s 0a%s %s 0 1 1-%s 0Z' % (
    *(radius, radius, radius, radius * 2),
    *(radius, radius, radius * 2),
  )


def fit(shapes, radius):
  """A drawing in the middle of the chip, as big as a circle of that radius lets it be."""
  all_of_it = shapely.union_all([area(shape) for shape in shapes])
  middle = shapely.minimum_bounding_circle(all_of_it).centroid
  scale = radius / shapely.minimum_bounding_radius(all_of_it)
  at = 'scale(%.4f) translate(%.2f %.2f)' % (scale, -middle.x, -middle.y)
  return [shape._replace(at=(at + ' ' + shape.at).strip()) for shape in shapes]


def side(chip, letters, mashed, reach=RADIUS):
  """Everything on one side of a chip, from the bottom up. `reach` is where it ends."""
  value = str(chip.value)
  words = letters.arc(value, 4.2 if len(value) > 3 else 4.6, 16.4, 0)
  words += letters.arc(value, 4.2 if len(value) > 3 else 4.6, 16.4, 180)
  words += letters.arc('ΠΟΥΡΕΣ' if mashed else 'ΠΑΤΑΤΑ', 3.2, 16.6, 90, 0.2)
  words += letters.arc('ΠΟΥΡΕΣ' if mashed else 'ΠΑΤΑΤΑ', 3.2, 16.6, 270, 0.2)
  art = potato()
  if mashed:
    size = {2: 10.4, 3: 10, 4: 8.9}[len(value)]
    art = [*puree(chip), Shape(chip.number, letters.line(value, size, 32, 49.6, 0.3))]
  return [
    Shape(chip.body, disc(reach)),
    *fries(chip, reach + HAIR),
    Shape(chip.ink, words),
    *fit(art, 13.4),
  ]


def small(chip):
  """For next to a number, where nobody can read a word: the colours, the fries and him."""
  shapes = [shape for shape in potato() if shape.tone != 'peel']
  return [Shape(chip.body, disc(RADIUS)), *fries(chip, RADIUS + HAIR), *fit(shapes, 14.2)]


###############################################################################
# From a path to an area, for the printer
###############################################################################
FINE = 0.01  # how far a straight line may be from the curve, in millimetres


def lines(path):
  """The points of every line of a path."""
  out = []
  for step in path:
    if isinstance(step, Move):
      out.append([step.end])
    elif isinstance(step, Line | Close):
      if step.end is not None:
        out[-1].append(step.end)
    else:
      # A curve this long is never off by more than FINE with so many steps.
      count = max(4, math.ceil(math.sqrt(step.length(error=1e-3) / FINE) / 2))
      out[-1] += [step.point(n / count) for n in range(1, count + 1)]
  return [[(point.x, point.y) for point in line] for line in out if len(line) > 1]


def area(shape):
  """What a shape covers, with everything that moves it."""
  spin = Matrix(shape.at)
  drawn = lines((Path(shape.d) * spin).reify())
  if shape.width:
    pen = shape.width * math.sqrt(abs(spin.determinant)) / 2
    return shapely.union_all([LineString(line).buffer(pen, quad_segs=16) for line in drawn])
  out = Polygon()
  for ring in sorted((Polygon(line).buffer(0) for line in drawn), key=lambda ring: -ring.area):
    # A ring in what is there already is a hole: the letters have some.
    out = out.difference(ring) if out.contains(ring.representative_point()) else out.union(ring)
  if shape.shift:
    x, y = shape.shift
    x, y = spin.a * x + spin.c * y, spin.b * x + spin.d * y
    out = out.intersection(affinity.translate(out, x, y))
  return out


def seen(shapes, names):
  """{name: area} of what shows, each without what lies over it. names: what a tone is called."""
  over, out = Polygon(), {}
  for shape in reversed(shapes):
    name = names.get(shape.tone, shape.tone)
    whole = shapely.set_precision(area(shape), 1e-4)
    out[name] = out.get(name, Polygon()).union(whole.difference(over))
    over = over.union(whole)
  return out


###############################################################################
# From an area to a solid
###############################################################################
def plate(shape, low, high):
  """An area as thick as from low to high."""
  rings = []
  for part in getattr(shape, 'geoms', [shape]):
    if isinstance(part, Polygon) and part.area > 1e-3:
      part = shapely.geometry.polygon.orient(part)
      rings += [numpy.array(ring.coords)[:-1] for ring in (part.exterior, *part.interiors)]
  cut = manifold3d.CrossSection(rings)
  return cut.extrude(high - low).translate((0, 0, low))


def blank():
  """A chip with nothing on it, its edges a little round."""
  half = [
    *((0, 0), (RADIUS - ROUND, 0), (RADIUS, ROUND)),
    *((RADIUS, THICK - ROUND), (RADIUS - ROUND, THICK), (0, THICK)),
  ]
  return manifold3d.CrossSection([half]).revolve(360)


def solids(chip, letters, weighted=False):
  """{filament: solid} of a chip, the potato down on the bed of the printer. They fill it with
  nothing between them and nothing twice."""
  # From above y goes up, and what is on the bed is seen from the other side.
  down = seen(side(chip, letters, False, RADIUS + 1), FILAMENT)
  up = seen(side(chip, letters, True, RADIUS + 1), FILAMENT)
  through = seen([Shape(chip.body, disc(RADIUS + 1)), *fries(chip, RADIUS + 1)], FILAMENT)
  parts = collections.defaultdict(list)
  for areas, turn, low, high in (
    (down, -1, 0, INLAY),
    (through, 1, INLAY, THICK - INLAY),
    (up, 1, THICK - INLAY, THICK),
  ):
    for name, shape in areas.items():
      if not shape.is_empty:
        parts[name].append(plate(affinity.scale(shape, turn, -1, origin=(0, 0)), low, high))
  whole = blank()
  if weighted:
    middle = (THICK - POCKET_DEEP) / 2
    whole -= manifold3d.Manifold.cylinder(POCKET_DEEP, POCKET, POCKET, 180).translate(
      (0, 0, middle)
    )
  return {
    name: manifold3d.Manifold.batch_boolean(plates, manifold3d.OpType.Add) ^ whole
    for name, plates in parts.items()
  }


###############################################################################
# A chip that lies on the table, for the piles of the site
###############################################################################
LOW = 14  # how tall the face is for whoever looks from their chair: it is 39 wide
SHOWS = 5  # how much of the edge they see. More than there is, or nobody could count them
TURNS = -8, 26, -34, 52  # the same chip four times: in a pile no two of them lie the same
ROW = RADIUS  # each is twice as wide as tall, with a little air


def round_edge(first, last):
  """A piece of the edge that whoever looks can see, between two turns from the back."""
  (x, y), (to_x, to_y) = (
    (RADIUS * (1 + math.sin(a)), LOW / 2 * (1 - math.cos(a))) for a in (first, last)
  )
  return 'M%.2f %.2fA%s %s 0 0 1 %.2f %.2fv%sA%s %s 0 0 0 %.2f %.2fZ' % (
    *(x, y, RADIUS, LOW / 2, to_x, to_y, SHOWS),
    *(RADIUS, LOW / 2, x, y + SHOWS),
  )


def lying(chip):
  """The four turns of a chip, one under the other. Over one that is SHOWS lower, it hides all of
  it but the edge."""
  ink, mid = TONES['black'], LOW / 2
  wide = (PORTION - GAP * (chip.fries - 1)) / chip.fries
  front = round_edge(math.pi / 2, math.pi * 3 / 2)
  foot, brow = (f'M39 {y}A19.5 {mid} 0 0 1 0 {y}' for y in (mid + SHOWS - 0.45, mid))
  low = mid + SHOWS
  around = (
    f'M.3 {mid}V{low}A19.2 {mid - 0.3} 0 0 0 38.7 {low}V{mid}A19.2 {mid - 0.3} 0 0 0 .3 {mid}Z'
  )
  line = lambda d, tone, light, thick: (
    f'<path d="{d}" fill="none" stroke="{tone}" stroke-opacity="{light}" stroke-width="{thick}"/>'
  )
  out = (
    f'<defs><linearGradient id="turn"><stop offset=".25" stop-color="{ink}" stop-opacity=".1"/>'
    f'<stop offset="1" stop-color="{ink}" stop-opacity=".45"/></linearGradient>'
    f'<g id="face">{drawn(small(chip))}</g></defs>'
  )
  for index, turn in enumerate(TURNS):
    marks = ''
    for portion in (41, 139, 221, 319):
      middle = math.radians((portion + turn) % 360)
      for fry in range(chip.fries):
        left = -PORTION / 2 + fry * (wide + GAP)
        first = max(middle + math.asin(left / RADIUS), math.pi / 2)
        last = min(middle + math.asin((left + wide) / RADIUS), math.pi * 3 / 2)
        if first < last:
          marks += round_edge(first, last)
    out += (
      f'<g transform="translate(0 {index * ROW + (ROW - LOW - SHOWS) / 2})">'
      f'<path d="{front}" fill="{TONES[chip.body]}"/><path d="{marks}" fill="{TONES[chip.mark]}"/>'
      f'<path d="{front}" fill="url(#turn)"/>{line(foot, ink, 0.5, 0.9)}'
      f'<use href="#face" transform="translate(19.5 {mid}) scale(1 {mid / RADIUS:.4f}) rotate({turn})"/>'
      f'{line(brow, "#fff", 0.5, 0.6)}{line(around, ink, 0.3, 0.6)}</g>'
    )
  return (
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 39 {ROW * len(TURNS)}" '
    f'stroke-linecap="round" stroke-linejoin="round">{out}</svg>\n'
  )


###############################################################################
# The files
###############################################################################
def drawn(shapes):
  """The drawing with its own curves, for in an SVG."""
  out, clips = [], 0
  for shape in shapes:
    tone = TONES[shape.tone]
    paint = 'fill="%s"' % tone
    if shape.width:
      paint = 'fill="none" stroke="%s" stroke-width="%s"' % (tone, shape.width)
    move = ' transform="%s"' % shape.at if shape.at else ''
    if shape.shift:
      clips += 1
      out.append(
        '<clipPath id="c%d"><path d="%s"/></clipPath><g%s clip-path="url(#c%d)">'
        '<path d="%s" %s transform="translate(%s %s)"/></g>'
        % (clips, shape.d, move, clips, shape.d, paint, *shape.shift)
      )
    else:
      out.append('<path d="%s" %s%s/>' % (shape.d, paint, move))
  return ''.join(out)


def svg(shapes, box, size='', ring=0):
  """A drawing on its own. ring: how wide its edge is, for a white chip to show on white."""
  out = drawn(shapes)
  if ring:
    out += '<circle r="%s" fill="none" stroke="%s" stroke-opacity=".2" stroke-width="%s"/>' % (
      *(RADIUS - ring / 2, TONES['black'], ring),
    )
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s"%s stroke-linecap="round" '
    'stroke-linejoin="round">%s</svg>\n' % (box, size, out)
  )


def edge(chip, bleed):
  """The edge of a chip laid out flat, from the top of the chip and clockwise."""
  long, wide = 2 * math.pi * RADIUS, (PORTION - GAP * (chip.fries - 1)) / chip.fries
  out = ''
  for turn in (41, 139, 221, 319):
    for index in range(chip.fries):
      left = -PORTION / 2 + index * (wide + GAP)
      start, end = (
        RADIUS * (math.radians(turn) + math.asin(x / RADIUS)) for x in (left, left + wide)
      )
      out += 'M%.3f-%sH%.3fV%sH%.3fZ' % (start, bleed, end, THICK + bleed, start)
  whole = 'M-%s-%sH%.3fV%sH-%sZ' % (bleed, bleed, long + bleed, THICK + bleed, bleed)
  return [Shape(chip.body, whole), Shape(chip.mark, out)], long


def artwork(letters):
  """A PDF for a maker of chips: for each one the potato, the puree and the edge, a page each,
  as big as they really are and with something to trim. The box to trim to is in the page."""
  book = pypdf.PdfWriter()
  for chip in CHIPS:
    strip, long = edge(chip, BLEED)
    for shapes, x, y, width, height in (
      (side(chip, letters, False, RADIUS + BLEED), -RADIUS, -RADIUS, 2 * RADIUS, 2 * RADIUS),
      (side(chip, letters, True, RADIUS + BLEED), -RADIUS, -RADIUS, 2 * RADIUS, 2 * RADIUS),
      (strip, 0, 0, long, THICK),
    ):
      full = width + 2 * BLEED, height + 2 * BLEED
      drawing = svg(
        shapes,
        '%s %s %s %s' % (x - BLEED, y - BLEED, *full),
        ' width="%smm" height="%smm"' % full,
      )
      page = pypdf.PdfReader(io.BytesIO(cairosvg.svg2pdf(drawing.encode()))).pages[0]
      off = BLEED * 72 / 25.4
      page.trimbox = pypdf.generic.RectangleObject(
        (off, off, float(page.mediabox.right) - off, float(page.mediabox.top) - off)
      )
      page.bleedbox = page.mediabox
      book.add_page(page)
  book.add_metadata({'/Title': 'Poures Chips', '/Producer': 'bin/poker_chips.py'})
  out = io.BytesIO()
  book.write(out)
  return out.getvalue()


def threemf(name, parts):
  """A 3MF as PrusaSlicer writes it, which Bambu Studio and OrcaSlicer open too: one object, a
  part of it for each filament. The colours are in it the way the standard has them, for
  whatever program doesn't know the parts."""
  points, faces, ranges, count = [], [], [], 0
  for index, (filament, solid) in enumerate(parts.items()):
    mesh = solid.to_mesh()
    start, first = count, len(faces)
    points += ['<vertex x="%.4f" y="%.4f" z="%.4f"/>' % tuple(v[:3]) for v in mesh.vert_properties]
    faces += [
      '<triangle v1="%d" v2="%d" v3="%d" pid="1" p1="%d"/>' % (*(tri + start), index)
      for tri in mesh.tri_verts
    ]
    count += len(mesh.vert_properties)
    ranges.append((filament, first, len(faces) - 1))
  model = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<model unit="millimeter" xml:lang="en-US" '
    'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
    'xmlns:slic3rpe="http://schemas.slic3r.org/3mf/2017/06">\n'
    '<metadata name="slic3rpe:Version3mf">1</metadata>\n'
    '<metadata name="Title">%s</metadata>\n'
    '<metadata name="Application">PrusaSlicer-2.7.2</metadata>\n'
    '<resources>\n<basematerials id="1">%s</basematerials>\n'
    '<object id="2" type="model" name="%s"><mesh>\n<vertices>\n%s\n</vertices>\n'
    '<triangles>\n%s\n</triangles>\n</mesh></object>\n</resources>\n'
    '<build><item objectid="2" transform="1 0 0 0 1 0 0 0 1 125 105 0" printable="1"/></build>\n'
    '</model>\n'
  ) % (
    name,
    ''.join('<base name="%s" displaycolor="%sFF"/>' % (f, FILAMENTS[f].upper()) for f in parts),
    name,
    '\n'.join(points),
    '\n'.join(faces),
  )
  config = (
    '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n<object id="2" instances_count="1">\n'
    '<metadata type="object" key="name" value="%s"/>\n%s</object>\n</config>\n'
  ) % (
    name,
    ''.join(
      '<volume firstid="%d" lastid="%d">\n'
      '<metadata type="volume" key="name" value="%s"/>\n'
      '<metadata type="volume" key="volume_type" value="ModelPart"/>\n'
      '<metadata type="volume" key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
      '<metadata type="volume" key="extruder" value="%d"/>\n</volume>\n'
      % (first, last, filament, index + 1)
      for index, (filament, first, last) in enumerate(ranges)
    ),
  )
  out = io.BytesIO()
  with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as file:
    for path, content in (
      (
        '[Content_Types].xml',
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="model" '
        'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>\n',
      ),
      (
        '_rels/.rels',
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>\n',
      ),
      ('3D/3dmodel.model', model),
      ('Metadata/Slic3r_PE_model.config', config),
    ):
      # Always the same date, so a file changes only when the chip does.
      info = zipfile.ZipInfo(path, (2026, 12, 30, 0, 0, 0))
      info.compress_type = zipfile.ZIP_DEFLATED
      file.writestr(info, content)
  return out.getvalue()


def write(path, content):
  os.makedirs(os.path.dirname(path), exist_ok=True)
  with open(path, 'wb') as file:
    file.write(content if isinstance(content, bytes) else content.encode())
  print('%8.1f KB  %s' % (os.path.getsize(path) / 1024, os.path.relpath(path, ROOT)))


def main():
  letters = Letters()
  box = '-%s -%s %s %s' % (RADIUS, RADIUS, 2 * RADIUS, 2 * RADIUS)
  for chip in CHIPS:
    for name, shapes, ring in (
      ('%d', side(chip, letters, False), 0.3),
      ('%d-puree', side(chip, letters, True), 0.3),
      ('%d-small', small(chip), 0.9),
    ):
      write(os.path.join(SITE, name % chip.value + '.svg'), svg(shapes, box, ring=ring))
    turns = lying(chip)
    write(os.path.join(SITE, '%d-lying.svg' % chip.value), turns)
    write(
      os.path.join(SHARES, '%d.png' % chip.value),
      cairosvg.svg2png(turns.encode(), output_width=224),  # CHIP in og_scenes.py, twice
    )
    for name, weighted in (('%d', False), ('%d-weighted', True)):
      parts = solids(chip, letters, weighted)
      write(
        os.path.join(DOCS, 'print', name % chip.value + '.3mf'),
        threemf('Poures %d' % chip.value, parts),
      )
  write(os.path.join(DOCS, 'artwork.pdf'), artwork(letters))


if __name__ == '__main__':
  main()
