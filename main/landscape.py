"""What somebody sees who stands a few kilometres behind a place and looks over it to its highest
mountains, or to the sea where it has none: the real thing (terrain.py) in a few flat colours, as
on the old posters of the railways.

Where they stand, which way they look and which side the light comes from are worked out, so that
any place in the world has a picture:

- View is what they see: how high the ground is and how steep, for ROWS distances and COLUMNS
  directions.
- shapes() puts that on a small picture, from the furthest to the nearest. Each pixel says what
  it is and how far: woods, rock, snow or sea, with the light on it or in the shade.
- paint() gives them their colours on a picture of any size. The further, the more haze.

Only Pillow, as that is all there is on the server. No App Engine in here."""

import array
import itertools
import math

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageMath

from terrain import CELLS, REACH

COLUMNS, ROWS = 640, 500
WIDE = math.radians(50)  # how much of the horizon they see
HALF = math.tan(WIDE / 2)
FIRST, LAST = 1.6, 68  # kilometres from where they stand
BEHIND = 5, 7, 9, 11, 14, 17  # how far behind the place that can be
MOST_LIFTED = 6  # times: in a picture mountains are always lower than we remember them
FLAT = 260  # metres: with less than that there is nothing to call a mountain

BANDS = 9  # of haze, the furthest first
WOODS, ROCK, SNOW, SEA = range(4)
KINDS = 8  # numbers to a band: 1 and every kind twice, in the shade and in the light
TREES = 1750  # metres, with no woods over that
STEEP = 0.06  # how much something goes down towards the light to have it on
# Where the light can be: to the right (1) or to the left, and in front or behind of us.
LIGHTS = (1, 0.12), (-1, 0.12), (1, -0.18), (-1, -0.18), (1, -0.4), (-1, -0.4)


def _numbers(picture):
  return array.array('f', picture.tobytes())


def _cell(east, north):
  """Where that is on the ground, in kilometres from the place."""
  return (east / REACH + 1) / 2 * CELLS, (1 - north / REACH) / 2 * CELLS


def _drop(far):
  """How many metres the earth has gone down by then, less what the air bends it back."""
  return far * far * 0.0683


def _haze(far):
  return min(0.999, max(0, (far - 3) / 55) ** 0.55)


class View:
  def __init__(self, ground):
    self._cells = ground.load()
    self.here = max(0, self._at(0, 0))
    some = sorted(_numbers(ground.resize((80, 80), Image.BOX)))
    self.relief = some[-20] - max(0, some[len(some) // 10])
    self.way, self.behind, self.high = self._stand()
    self.far = [FIRST * (LAST / FIRST) ** (row / (ROWS - 1)) for row in range(ROWS)]
    self._look(ground)

  @property
  def flat(self):
    return self.relief < FLAT

  def _at(self, east, north):
    x, y = _cell(east, north)
    return self._cells[min(max(int(x), 0), CELLS - 1), min(max(int(y), 0), CELLS - 1)]

  def _stand(self):
    """Which way they look, how far behind the place they stand and how high."""
    fan = [
      (part * WIDE, 1.2 - abs(part) * 1.2) for part in (-0.4, -0.27, -0.13, 0, 0.13, 0.27, 0.4)
    ]
    best = None
    for behind in BEHIND:
      for degrees in range(0, 360, 6):
        way = math.radians(degrees)
        east, north = -math.sin(way) * behind, -math.cos(way) * behind
        spokes = [(math.sin(way + turn), math.cos(way + turn), much) for turn, much in fan]
        near = max(
          self._at(east + x * far, north + y * far)
          for far in (0, 1, 2, 3.2, 4.5)
          for x, y, _ in spokes
        )
        high = max(self.here + 220, near + 120)
        wall = sum(
          max(0, (self._at(east + x * far, north + y * far) - high) / far - 25)
          for far in (5.2, 6.2, 7.4)
          for x, y, _ in spokes
        )
        tops, water = [], 0
        for x, y, much in spokes:
          top = -8
          for far in (8.5, 10, 11.7, 13.5, 15.5, 18.5, 22, 26, 31, 37, 44, 52):
            metres = self._at(east + x * far, north + y * far)
            water += much * (metres < 1)
            top = max(top, (max(metres, 0) - high - _drop(far)) / far)
          tops.append((min(top, 100), much))
        # Tall mountains, better with one over the others and some sea, and not from the top of
        # another mountain or with one right in front.
        score = (
          sum(top * much for top, much in tops) / sum(much for _, much in tops)
          + 0.5 * max(top for top, _ in tops)
          + min(14, water * 0.5) * (2.2 if self.flat else 1)
          - 0.15 * wall
          - 0.02 * max(0, high - self.here - 500)
          - 1.1 * abs(behind - 11)
        )
        if best is None or score > best[0]:
          best = score, way, behind, high
    return best[1:]

  def _look(self, ground):
    """The metres and the slopes that they see. Every row is a line across, further away the
    further out it goes, so that what is straight stays straight."""
    sin, cos = math.sin(self.way), math.cos(self.way)
    east, north = -sin * self.behind, -cos * self.behind
    mesh = []
    for row, far in enumerate(self.far):
      left, right = (
        _cell(east + far * (sin + side * cos * HALF), north + far * (cos - side * sin * HALF))
        for side in (-1, 1)
      )
      mesh.append(((0, row, COLUMNS, row + 1), (*left, *left, *right, *right)))

    def seen(picture):
      return picture.transform((COLUMNS, ROWS), Image.MESH, mesh, Image.BILINEAR)

    self.metres = seen(ground)
    # The slopes are of the big things only: every small one would be a spot of its own.
    soft = ground.resize((CELLS // 2, CELLS // 2), Image.BOX).resize(ground.size, Image.BICUBIC)
    two = 4000 * REACH / CELLS

    def slope(x, y):
      return ImageMath.lambda_eval(
        lambda of: (of['after'] - of['before']) / two,
        after=ImageChops.offset(soft, -x, y),
        before=ImageChops.offset(soft, x, -y),
      )

    to_east, to_north = slope(1, 0), slope(0, 1)
    across = seen(
      ImageMath.lambda_eval(lambda of: of['e'] * cos - of['n'] * sin, e=to_east, n=to_north)
    )
    away = seen(
      ImageMath.lambda_eval(lambda of: of['e'] * sin + of['n'] * cos, e=to_east, n=to_north)
    )
    # The light that is on about two parts in five of the mountains.
    tall = self.high * 0.8 + 60

    def share(count, **pictures):
      """How much of what is neither right in front nor at the end of the world."""
      mask = ImageMath.lambda_eval(count, metres=self.metres, **pictures)
      middle = 0, ROWS * 0.35, COLUMNS, ROWS * 0.95
      return mask.resize((1, 1), Image.BOX, middle).getpixel((0, 0))

    mountains = max(0.001, share(lambda of: of['float'](of['metres'] > tall)))

    def light(side, front):
      """How far from that it is when it comes from there, and how steep everything is to it."""
      slope = ImageMath.lambda_eval(
        lambda of: of['across'] * side + of['away'] * front, across=across, away=away
      )
      lit = share(
        lambda of: of['float']((of['metres'] > tall) * (of['slope'] < -STEEP)), slope=slope
      )
      return abs(lit / mountains - 0.42) + 0.02 * (side < 0) + 0.03 * (front < 0), side, slope

    _, self.side, self.slope = min((light(*one) for one in LIGHTS), key=lambda one: one[0])


def shapes(view, tall, level, peak, snow):
  """The land on a picture COLUMNS wide: 0 for the sky, and for the rest a number that says how far
  something is, what it is and if the light is on it (KINDS). level and peak are how far down the
  horizon and the highest top go, and snow from how many metres on there is some."""
  metres = _numbers(view.metres)
  lens = COLUMNS / 2 / HALF / 1000
  over = max(
    (max(metres[row * COLUMNS : (row + 1) * COLUMNS]) - view.high - _drop(far)) / far
    for row, far in enumerate(view.far)
    if far > 4
  )
  lift = min(MOST_LIFTED, max(1, (level - peak) / (over * lens))) if over > 0 else MOST_LIFTED

  def each(size, numbers):
    """One number for every row or for every column, over the whole picture."""
    one = Image.frombytes('F', size, array.array('f', numbers).tobytes())
    return one.resize((COLUMNS, ROWS), Image.NEAREST)

  def rows(number):
    return each((1, ROWS), [number(far) for far in view.far])

  # What is right in front is only a dark edge, whatever grows there.
  never = 99999
  # Where the snow and the woods end isn't a line that somebody drew with a ruler.
  waves = [
    math.sin(x / 14 + 1) * 40 + math.sin(x / 33) * 60 + math.sin(x / 5.6) * 22
    for x in range(COLUMNS)
  ]
  given = {
    'up': view.metres,
    'down': view.slope,
    'wave': each((COLUMNS, 1), waves),
    'white': rows(lambda far: snow if far > 5 else never),
    'bare': rows(lambda far: TREES if far > 5 else never),
    'first': rows(lambda far: 1 + KINDS * (BANDS - 1 - int(BANDS * _haze(far)))),
    'eye': rows(lambda far: level + (view.high + _drop(far)) * lens * lift / far),
    'much': rows(lambda far: lens * lift / far),
  }

  def number(of):
    land = of['up'] > 0.5
    white = of['up'] + of['wave'] > of['white']
    bare = of['up'] + of['wave'] > of['bare']
    kind = land * (white * SNOW + (1 - white) * bare * ROCK) + (1 - land) * SEA
    return of['first'] + kind * 2 + (of['down'] < -STEEP)

  numbers = _numbers(ImageMath.lambda_eval(number, **given))
  tops = _numbers(
    ImageMath.lambda_eval(lambda of: of['eye'] - of['max'](of['up'], 0) * of['much'], **given)
  )
  land = Image.new('L', (COLUMNS, tall))
  draw = ImageDraw.Draw(land)
  points = array.array('f', range(2 * COLUMNS))
  points[::2] = array.array('f', [-1, *(x + 0.5 for x in range(1, COLUMNS - 1)), COLUMNS + 1])
  edges = [tops[at : at + COLUMNS] for at in range(0, len(tops), COLUMNS)]
  for row in range(ROWS - 1, -1, -1):
    points[1::2] = edges[row]
    # Down to where the next one is, which hides the rest.
    low = max(*edges[row], *edges[row - 1]) + 2 if row else tall + 9
    left = 0
    for number, run in itertools.groupby(numbers[row * COLUMNS : (row + 1) * COLUMNS]):
      right = left + len(list(run))
      edge = points[2 * left : 2 * right + 2]
      if len(edge) > 2:
        edge.extend((edge[-2], low, edge[0], low))
        draw.polygon(edge, fill=int(number))
      left = right
  return land.filter(ImageFilter.ModeFilter(5))


def mix(one, other, much):
  return tuple(round(a + (b - a) * much) for a, b in zip(one, other))


def _colour(look, band, kind, lit):
  far = 1 - band / (BANDS - 1)
  if kind == SEA:
    return mix(look['sea'][1], look['sea'][0], far)
  shade = look[('woods', 'rock', 'snow')[kind]][0 if lit else 1]
  haze = mix(look['haze'], (255, 255, 255), 0.16 if lit else 0)
  return mix(shade, haze, far * (0.95, 0.88, 0.55)[kind])


def paint(picture, land, look):
  """Puts the shapes on the picture, as wide as it is, with edges as clean as if they were cut out
  of paper. look: the colours, 'haze' and the two of 'woods', 'rock', 'snow' and 'sea'."""
  there = {number for _, number in land.getcolors()}
  for band in range(BANDS):
    first = 1 + KINDS * band
    numbers = {number - first for number in there if first <= number < first + KINDS}
    if numbers:
      _paint_band(picture, land, look, band, numbers)


def _paint_band(picture, land, look, band, numbers):
  """All that is as far as that, and what is nearer goes on top of it later. numbers: which of
  the KINDS there are."""
  first = 1 + KINDS * band
  own = land.point([level - first + 1 if 0 <= level - first < KINDS else 0 for level in range(256)])
  # Only the rows of the picture that it is in.
  _, top, _, low = own.getbbox()
  top, low = max(0, top - 6), min(land.height, low + 7)
  size = picture.width / land.width
  over, under = math.floor(top * size), math.ceil((low - 1) * size)
  box = 0, max(0, over / size - top), land.width, min(low - top, under / size - top)
  sharp = max(1.6, 3.2 * size)
  ramp = [min(255, max(0, round((level - 128) * sharp + 128))) for level in range(256)]

  def where(rows, levels):
    """A mask of the picture where the rows of the land have one of these."""
    mask = rows.point([255 * (level in levels) for level in range(256)])
    mask = mask.filter(ImageFilter.GaussianBlur(1.3))
    return mask.resize((picture.width, under - over), Image.BICUBIC, box).point(ramp)

  own = own.crop((0, top, land.width, low))
  # A little further out than its edges, or a line of another colour shows there.
  own = Image.composite(own, own.filter(ImageFilter.MaxFilter(7)), own.point([0] + [255] * 255))
  kinds = sorted({number // 2 for number in numbers})
  shade, light = (
    Image.new('RGB', (picture.width, under - over), _colour(look, band, kinds[0], lit))
    for lit in (False, True)
  )
  for kind in kinds[1:]:
    mask = where(own, range(2 * kind + 1, KINDS + 1))
    shade.paste(_colour(look, band, kind, False), (0, 0), mask)
    light.paste(_colour(look, band, kind, True), (0, 0), mask)
  if any(number % 2 for number in numbers):
    shade.paste(light, (0, 0), where(own, range(2, KINDS + 1, 2)))
  picture.paste(shade, (0, over), where(land.crop((0, top, land.width, low)), range(first, 256)))


def water(land):
  """A mask of where the sea is."""
  return land.point([255 * bool(level and (level - 1) % KINDS == 2 * SEA) for level in range(256)])
