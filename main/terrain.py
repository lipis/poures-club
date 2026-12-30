"""How high the ground is round a place, for the drawings of the summits (landscape.py).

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
