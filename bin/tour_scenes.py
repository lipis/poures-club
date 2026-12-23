#!/usr/bin/env python3
"""Draws the backgrounds of the tour of the clubs (/tour/): the scenes of the
share images (main/og_scenes.py) with no words on them, as JPEGs in
main/static/img/tour/. Tennis and Agents have covers of their own there. Run it
again after changing a scene:

  temp/venv/bin/python bin/tour_scenes.py
"""

import os
import sys

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from PIL import Image, ImageDraw  # noqa: E402

import og_scenes  # noqa: E402

WIDTH, HEIGHT = 1800, 945

for key, look in og_scenes.LOOKS.items():
  if key in ('tennis', 'agents'):
    continue
  size = og_scenes.WIDTH * og_scenes.S, og_scenes.HEIGHT * og_scenes.S
  scene = look.base(size).convert('RGBA')
  layer = Image.new('RGBA', size, (0, 0, 0, 0))
  look.art(layer, ImageDraw.Draw(layer))
  scene.alpha_composite(layer)
  path = os.path.join(MAIN, 'static', 'img', 'tour', '%s.jpg' % key)
  scene.convert('RGB').resize((WIDTH, HEIGHT), Image.LANCZOS).save(
    path, quality=82, optimize=True, progressive=True
  )
  print('%s %d KB' % (path, os.path.getsize(path) // 1024))
