"""How high the ground is round a place, for the drawings of the summits: ground() is all of it, for
their posters (landscape.py), and ridges() a few lines of it, for their T-shirts (summit_shirts.py).

It comes from the Terrain Tiles that Mapzen gave to everybody, as AWS keeps them
(registry.opendata.aws/terrain-tiles, and og/README.md for whose the numbers are). A tile is a
picture where the red and the green of a pixel are metres over the sea, and the sea itself is
under 0. What is around a place are nine to sixteen of them.

Nothing goes with the question: neither who asks nor what for.

No App Engine in here: whoever asks keeps what they get, packed, as it never changes."""

import array
import concurrent.futures
import io
import math
import random
import zlib

from PIL import Image, ImageFilter, ImageMath
import requests

TILES = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png'
ZOOM = 9  # some 200 metres to a pixel in Europe
TILE = 256  # pixels
TIMEOUT = 6  # seconds for a tile
DEGREE = 111.32  # kilometres from one to the next
REACH = 64  # kilometres to every side of the place
CELLS = 640  # from one end to the other, so 200 metres each

LINES, POINTS = 58, 420  # what ridges() leaves of it
AROUND = 55  # kilometres to every side that they show
LEAST = 120  # metres: with less than that between its highest and its lowest, it stays low


def _tile(spot):
  answer = requests.get(TILES % (ZOOM, *spot), timeout=TIMEOUT)
  answer.raise_for_status()
  return Image.open(io.BytesIO(answer.content)).convert('RGB')


def _spot(lat, lon):
  """Where it is on the whole map, in pixels."""
  world = TILE * 2**ZOOM
  down = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2
  return (lon + 180) / 360 * world, down * world


def ground(lat, lon):
  """Metres over the sea as a picture of CELLS by CELLS, with the north up. Raises what requests
  does when there is no answer."""
  high = REACH / DEGREE
  wide = high / math.cos(math.radians(lat))
  left, top = _spot(lat + high, lon - wide)
  right, bottom = _spot(lat - high, lon + wide)
  columns, rows = (
    range(int(low // TILE), int(high // TILE) + 1) for low, high in ((left, right), (top, bottom))
  )
  found = Image.new('RGB', (len(columns) * TILE, len(rows) * TILE))
  spots = [(x, y) for x in columns for y in rows]
  with concurrent.futures.ThreadPoolExecutor(6) as pool:
    for (x, y), tile in zip(spots, pool.map(_tile, spots)):
      found.paste(tile, ((x - columns[0]) * TILE, (y - rows[0]) * TILE))
  red, green, _ = found.split()
  metres = ImageMath.lambda_eval(
    lambda of: of['float'](of['red']) * 256 + of['green'] - 32768, red=red, green=green
  )
  x, y = columns[0] * TILE, rows[0] * TILE
  box = left - x, top - y, right - x, bottom - y
  # A number here and there is wrong, and would stand on a mountain like a needle.
  return metres.resize((CELLS, CELLS), Image.BILINEAR, box).filter(ImageFilter.MedianFilter(3))


def packed(found):
  """The same in half a megabyte at most, with whole metres."""
  metres = array.array('f', found.tobytes())
  return zlib.compress(array.array('h', map(round, metres)).tobytes())


def unpacked(data):
  metres = array.array('h', zlib.decompress(data))
  return Image.frombytes('F', (CELLS, CELLS), array.array('f', metres).tobytes())


###############################################################################
# As lines, one behind the other
###############################################################################
def _low_and_high(rows):
  """Without the few that are lower and higher than all the rest."""
  every = sorted(metres for row in rows for metres in row)
  return every[len(every) * 6 // 100], every[len(every) * 997 // 1000]


def _level(rows, much):
  """Leans the ground back, by so much of the slope that all of it has."""
  middle_x, middle_y = (POINTS - 1) / 2, (LINES - 1) / 2
  along = sum((x - middle_x) * metres for row in rows for x, metres in enumerate(row))
  across = sum((y - middle_y) * sum(row) for y, row in enumerate(rows))
  along /= LINES * sum((x - middle_x) ** 2 for x in range(POINTS))
  across /= POINTS * sum((y - middle_y) ** 2 for y in range(LINES))
  return [
    [
      metres - much * (along * (x - middle_x) + across * (y - middle_y))
      for x, metres in enumerate(row)
    ]
    for y, row in enumerate(rows)
  ]


def ridges(found):
  """LINES lines of POINTS points, from 0 to about 1, the furthest first.

  They are drawn from the back to the front, so the highest ones have to be at the back: when they
  are in the south, we look from the north. A plain is leaned back until it is level, or the slope
  of all of it would hide the few hills that it has."""
  out = CELLS * (REACH - AROUND) / (2 * REACH)
  # Each line is only its own strip of the ground, a third of the way to the next one.
  strips = found.resize((POINTS, LINES * 3), Image.BILINEAR, (out, out, CELLS - out, CELLS - out))
  metres = array.array('f', strips.tobytes())
  rows = [
    [max(0, one) for one in metres[at * POINTS : (at + 1) * POINTS]]  # the sea is flat
    for at in range(1, LINES * 3, 3)
  ]
  half = LINES // 2
  if sum(map(sum, rows[half:])) > sum(map(sum, rows[:half])):
    rows = [row[::-1] for row in rows[::-1]]
  low, high = _low_and_high(rows)
  plain = min(1, max(0, (700 - (high - low)) / 400))
  if plain:
    rows = _level(rows, plain)
    low, high = _low_and_high(rows)
  tall = max(high - low, LEAST)
  hand = random.Random(1)  # not one of them is dead flat, as if somebody had drawn them
  lines = []
  for row in rows:
    for _ in range(2):
      row = [
        (before + 2 * here + after) / 4
        for before, here, after in zip(row[:1] + row[:-1], row, row[1:] + row[-1:])
      ]
    line, shake = [], 0
    for x, here in enumerate(row):
      shake = shake * 0.86 + hand.gauss(0, 1) * 0.0052
      # They come down to nothing at both ends.
      end = min(1, (1 - abs(2 * x / (POINTS - 1) - 1)) / 0.62)
      up = min(1.12, max(0, (here - low) / tall)) ** 1.12 + abs(shake)
      line.append(up * end * end * (3 - 2 * end))
    lines.append(line)
  return lines
