"""Writes the two letters that the hand of Excalidraw doesn't have, Δ and Ω, as it would have
written them: main/static/src/font/poures-hand.woff2, for the drawings of the guide.

  uv run --no-project --with fonttools --with brotli --with shapely bin/guide_letters.py

A letter is a few strokes of the pen, each a line of points that gets round between them. The
pen, the height and the room around them are those of Excalifont: 1000 to the em, letters about
700 high on a line at 0.
"""

import os

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from shapely.geometry import LineString
from shapely.ops import unary_union

OUT = os.path.join(
  os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
  'main/static/src/font/poures-hand.woff2',
)
PEN = 42  # half of how thick a line is

# (how wide with its room, its strokes)
LETTERS = {
  'Δ': (
    700,
    [
      [(62, -4), (120, 84), (214, 228), (302, 398), (378, 606), (396, 684)],
      [(392, 676), (424, 560), (498, 330), (566, 136), (612, 2)],
      [(48, 4), (180, 14), (350, 4), (500, 10), (640, -6)],
    ],
  ),
  'Ω': (
    770,
    [
      [(48, -2), (130, 8), (252, 2)],
      [(252, 4), (168, 92), (98, 226), (96, 398), (186, 566), (352, 650), (520, 618), (640, 486),
       (672, 312), (608, 146), (500, 2)],
      [(498, 0), (600, 10), (724, -6)],
    ],
  ),
}  # fmt: skip


def rounded(points, steps=14):
  """The same line with no corners at its points (a Catmull-Rom spline)."""
  line = [points[0], *points, points[-1]]
  out = []
  for a, b, c, d in zip(line, line[1:], line[2:], line[3:], strict=False):
    for step in range(steps):
      t = step / steps
      out.append(
        tuple(
          0.5
          * (
            2 * b[i]
            + (c[i] - a[i]) * t
            + (2 * a[i] - 5 * b[i] + 4 * c[i] - d[i]) * t * t
            + (3 * b[i] - a[i] - 3 * c[i] + d[i]) * t * t * t
          )
          for i in (0, 1)
        )
      )
  return [*out, points[-1]]


def glyph(strokes):
  shape = unary_union([LineString(rounded(one)).buffer(PEN, 6) for one in strokes]).simplify(1.2)
  pen = TTGlyphPen(None)
  for i, ring in enumerate([shape.exterior, *shape.interiors]):
    points = [(round(x), round(y)) for x, y in ring.coords[:-1]]
    # The outside goes with the clock, a hole against it.
    if ring.is_ccw == (i == 0):
      points.reverse()
    pen.moveTo(points[0])
    for point in points[1:]:
      pen.lineTo(point)
    pen.closePath()
  return pen.glyph()


def main():
  names = {letter: 'uni%04X' % ord(letter) for letter in LETTERS}
  font = FontBuilder(1000, isTTF=True)
  font.setupGlyphOrder(['.notdef', *names.values()])
  font.setupCharacterMap({ord(letter): name for letter, name in names.items()})
  font.setupGlyf(
    {'.notdef': TTGlyphPen(None).glyph()} | {names[key]: glyph(LETTERS[key][1]) for key in LETTERS}
  )
  glyf = font.font['glyf']
  font.setupHorizontalMetrics(
    {'.notdef': (500, 0)}
    | {names[key]: (LETTERS[key][0], glyf[names[key]].xMin) for key in LETTERS}
  )
  font.setupHorizontalHeader(ascent=886, descent=-374)
  font.setupNameTable({'familyName': 'Poures Hand', 'styleName': 'Regular'})
  font.setupOS2(sTypoAscender=886, sTypoDescender=-374, usWinAscent=886, usWinDescent=374)
  font.setupPost()
  font.font.flavor = 'woff2'
  font.save(OUT)
  print(OUT, os.path.getsize(OUT), 'bytes')


if __name__ == '__main__':
  main()
