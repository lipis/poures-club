#!/usr/bin/env python3
"""The ground, the runs and the lifts of a mountain of Snow (main/mountains.py), for its map in 3D:

  uv run --no-project --with pyarrow --with shapely --with numpy --with pillow \\
    bin/mountain.py 3-5-pigadia 21.9565 40.6225 21.9785 40.6445

The numbers are the corner in the south-west and the one in the north-east. It writes
main/static/mountains/<key>.json, which site/mountain.ts draws, and says which line is which, for the
`lines` of mountains.py.

- The runs and the lifts are those of OpenStreetMap (© its contributors, ODbL), as the Overture Maps
  Foundation keeps them on AWS (overturemaps.org). Its last release is the one to ask for.
- The heights come from the Terrain Tiles of Mapzen, like those of main/terrain.py."""

import base64
import concurrent.futures
import io
import itertools
import json
import math
import os
import sys
import urllib.request

import numpy as np
from PIL import Image
import pyarrow.compute as pc
import pyarrow.dataset as ds
import pyarrow.fs as fs
import shapely

RELEASE = '2026-12-16.0'
TILES = 'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/%d/%d/%d.png'
ZOOM, TILE = 14, 256
CELL = 25  # metres from one height to the next
DEGREE = 111320  # metres
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main', 'static')


def lines(kind, west, south, east, north):
  """What of that kind is there: [(id, what it is, its tags, [(lon, lat)])]."""
  s3 = fs.S3FileSystem(
    anonymous=True,
    region='us-west-2',
    proxy_options=os.environ.get('HTTPS_PROXY') or None,
    tls_ca_file_path=os.environ.get('SSL_CERT_FILE') or None,
  )
  path = 'overturemaps-us-west-2/release/%s/theme=base/type=%s/' % (RELEASE, kind)
  box = lambda side: pc.field('bbox', side)
  found = ds.dataset(path, filesystem=s3, format='parquet').to_table(
    columns=['subtype', 'class', 'sources', 'source_tags', 'names', 'geometry'],
    filter=(box('xmin') < east)
    & (box('xmax') > west)
    & (box('ymin') < north)
    & (box('ymax') > south),
  )
  for row in found.to_pylist():
    shape = shapely.from_wkb(row['geometry'])
    if row['subtype'] in ('winter_sports', 'aerialway') and shape.geom_type == 'LineString':
      tags = dict(row['source_tags'] or [])
      name = (row['names'] or {}).get('primary')
      one = row['sources'][0]['record_id'].split('@')[0]
      yield one, row['class'], name or tags.get('piste:difficulty'), list(shape.coords)


def heights(west, south, east, north, columns, rows):
  def spot(lon, lat):
    world = TILE * 2**ZOOM
    down = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2
    return (lon + 180) / 360 * world, down * world

  (left, top), (right, bottom) = spot(west, north), spot(east, south)
  across = range(int(left // TILE), int(right // TILE) + 1)
  down = range(int(top // TILE), int(bottom // TILE) + 1)

  def tile(at):
    with urllib.request.urlopen(TILES % (ZOOM, *at), timeout=30) as answer:
      rgb = np.asarray(Image.open(io.BytesIO(answer.read())).convert('RGB')).astype('f4')
    return rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768

  spots = [(x, y) for y in down for x in across]
  with concurrent.futures.ThreadPoolExecutor(6) as pool:
    tiles = list(pool.map(tile, spots))
  wide = len(across)
  ground = np.vstack([np.hstack(tiles[at : at + wide]) for at in range(0, len(tiles), wide)])
  # The ground was measured every 30 metres, and what is between is the steps of that.
  ground = Image.fromarray(ground.astype('f4'))
  x, y = across[0] * TILE, down[0] * TILE
  # A height is that of a corner of the net, so half a cell more is asked for on every side.
  half_x, half_y = (right - left) / (columns - 1) / 2, (bottom - top) / (rows - 1) / 2
  box = (left - half_x - x, top - half_y - y, right + half_x - x, bottom + half_y - y)
  return smooth(np.asarray(ground.resize((columns, rows), Image.BICUBIC, box)))


def smooth(ground):
  padded = np.pad(ground, 1, mode='edge')
  for axis in (0, 1):
    before, after = np.roll(padded, 1, axis), np.roll(padded, -1, axis)
    padded = (before + 2 * padded + after) / 4
  return padded[1:-1, 1:-1]


def main(key, *corners):
  west, south, east, north = map(float, corners)
  squeeze = math.cos(math.radians((south + north) / 2))
  wide, high = (east - west) * DEGREE * squeeze, (north - south) * DEGREE
  columns, rows = round(wide / CELL) + 1, round(high / CELL) + 1
  ground = heights(west, south, east, north, columns, rows)
  found = {}
  for kind in ('land_use', 'infrastructure'):
    for one, what, name, spots in lines(kind, west, south, east, north):
      here = [
        (round((lon - west) * DEGREE * squeeze), round((north - lat) * DEGREE))
        for lon, lat, *_ in spots
      ]
      found[one] = [metres for spot in here for metres in spot]
      print(one, what, name, '%d m' % sum(math.dist(*two) for two in itertools.pairwise(here)))
  file = {
    'wide': round(wide),
    'high': round(high),
    'columns': columns,
    'rows': rows,
    # Tenths of a metre, two bytes each, the small one first. From the north-west, row by row.
    'ground': base64.b64encode(np.round(ground * 10).astype('<i2').tobytes()).decode(),
    'lines': dict(sorted(found.items())),
  }
  with open(os.path.join(STATIC, 'mountains', key + '.json'), 'w', encoding='utf-8') as out:
    json.dump(file, out, separators=(',', ':'))
    out.write('\n')
  print('%d by %d, %d to %d m' % (columns, rows, ground.min(), ground.max()))


if __name__ == '__main__':
  main(*sys.argv[1:])
