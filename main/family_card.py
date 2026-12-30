"""The picture that the link of an invitation to the family shows in a chat
(control/family.py): the same envelope as on its page (family-post.css), with their
name written by hand and in the colours of the house. It is all anybody sees who doesn't
open it.

Drawn twice as big and made smaller, for smooth edges. Tests in
tests/family_tour_test.py.
"""

import functools
import io
import math
import os
import re
from collections import namedtuple

from PIL import Image, ImageDraw, ImageFilter, ImageOps

import og_image

SIZE = 1200, 630
TWICE = SIZE[0] * 2, SIZE[1] * 2
ENVELOPE = 230, 130, 2170, 1130  # on the big one
STRIPE = 44  # as wide as each of the stripes around it is
EDGE = 34

WHITE = (255, 255, 255)
STAMP = (32, 201, 151)  # oc-teal-5
SHADE = (52, 58, 64)  # oc-gray-8

# sky: at the top and at the bottom. stripes: of the air mail. mark: of the post.
Paint = namedtuple('Paint', 'sky paper stripes ink mark')

# By the look of the house (family_homes.LOOKS).
PAINTS = {
  '': Paint(
    ((165, 216, 255), (227, 250, 252)),  # oc-blue-2, oc-cyan-0
    (255, 249, 219),  # oc-yellow-0
    ((240, 62, 62), (28, 126, 214)),  # oc-red-7, oc-blue-7
    (24, 40, 110),  # oc-indigo-9, darker
    SHADE,
  ),
  'crooked': Paint(
    ((44, 38, 70), (103, 48, 158)),  # the night over it
    (48, 41, 77),
    ((130, 201, 30), (121, 80, 242)),  # oc-lime-6, oc-violet-6
    (243, 240, 255),  # oc-violet-0
    (208, 191, 255),  # oc-violet-2
  ),
}


def _hand(size):
  return og_image._font('hand', size)


def _rounded(size, box, radius):
  mask = Image.new('L', size, 0)
  ImageDraw.Draw(mask).rounded_rectangle(box, radius=radius, fill=255)
  return mask


def _night(image):
  """A moon behind it, and whoever flies by."""
  draw = ImageDraw.Draw(image)
  draw.ellipse((1500, -190, 2140, 450), fill=(255, 236, 153))  # oc-yellow-2
  wing = [
    (0, 0),
    (-6, -11),
    (-18, -15),
    (-34, -9),
    (-27, -7),
    (-24, 4),
    (-19, 0),
    (-12, 7),
    (-3, 7),
  ]
  bat = [*wing, (0, 13), *[(-x, y) for x, y in reversed(wing)]]
  for x, y, big in ((330, 84, 2.4), (1180, 66, 1.7), (1850, 70, 2.1)):
    draw.polygon([(x + big * dx, y + big * dy) for dx, dy in bat], fill=(18, 14, 34))


@functools.cache
def _envelope(look):
  """All of it but the name."""
  paint = PAINTS[look]
  top, bottom = [Image.new('RGB', TWICE, color) for color in paint.sky]
  image = Image.composite(bottom, top, Image.linear_gradient('L').resize(TWICE))
  if look:
    _night(image)
  left, top, right, bottom = ENVELOPE
  shadow = _rounded(TWICE, (left + 10, top + 46, right - 10, bottom + 46), 60)
  shadow = shadow.resize(SIZE).filter(ImageFilter.GaussianBlur(20)).resize(TWICE)
  image.paste(Image.new('RGB', TWICE, SHADE), mask=shadow.point(lambda value: value * 2 // 5))

  # The stripes of the air mail, and the paper on them.
  stripes = Image.new('RGB', TWICE, paint.paper)
  draw = ImageDraw.Draw(stripes)
  for n, x in enumerate(range(-TWICE[1], TWICE[0], STRIPE * 2)):
    slope = [(x, TWICE[1]), (x + STRIPE, TWICE[1]), (x + STRIPE + TWICE[1], 0), (x + TWICE[1], 0)]
    draw.polygon(slope, fill=paint.stripes[n % 2])
  image.paste(stripes, mask=_rounded(TWICE, ENVELOPE, 60))
  inner = left + EDGE, top + EDGE, right - EDGE, bottom - EDGE
  ImageDraw.Draw(image).rounded_rectangle(inner, radius=30, fill=paint.paper)

  mark = _postmark(paint.mark)
  for piece, at in ((_stamp(), (right - 520, top + 100)), (mark, (right - 900, top + 120))):
    image.paste(piece, at, piece)
  return image


def _stamp():
  """Its edge is notched, and on it is the potato."""
  width, height, notch = 380, 440, 20
  stamp = Image.new('RGBA', (width + 60, height + 60), (0, 0, 0, 0))
  draw = ImageDraw.Draw(stamp)
  draw.rectangle((30, 30, 30 + width, 30 + height), fill=WHITE)
  for x in range(30 + notch // 2, 30 + width - notch // 2, notch * 2):
    for y in (30, 30 + height - notch // 2):
      draw.rectangle((x, y, x + notch, y + notch // 2), fill=(0, 0, 0, 0))
  for y in range(30 + notch // 2, 30 + height - notch // 2, notch * 2):
    for x in (30, 30 + width - notch // 2):
      draw.rectangle((x, y, x + notch // 2, y + notch), fill=(0, 0, 0, 0))
  draw.rounded_rectangle((62, 62, width - 2, height - 2), radius=16, fill=STAMP)
  logo = Image.open(os.path.join(og_image.ASSETS, 'logo.png')).convert('RGBA')
  logo = ImageOps.contain(logo, (270, 270), Image.LANCZOS)
  at = (stamp.width - logo.width) // 2, (stamp.height - logo.height) // 2
  stamp.alpha_composite(logo, at)
  return stamp.rotate(-3, Image.BICUBIC)


def _postmark(color):
  """A house in a frame, and the waves that go over the stamp."""
  mark = Image.new('RGBA', (720, 320), (0, 0, 0, 0))
  draw = ImageDraw.Draw(mark)
  ink = (*color, 150)
  draw.rounded_rectangle((20, 20, 290, 290), radius=70, outline=ink, width=9)
  draw.rounded_rectangle((48, 48, 262, 262), radius=48, outline=ink, width=6)
  draw.polygon(
    [(155, 88), (88, 150), (110, 150), (110, 218), (200, 218), (200, 150), (222, 150)], fill=ink
  )
  for y in (70, 125, 180, 235):
    wave = [(310 + x, y + 12 * math.sin(x / 26)) for x in range(0, 390, 6)]
    draw.line(wave, fill=ink, width=8, joint='curve')
  return mark.rotate(7, Image.BICUBIC)


def _lines(name):
  """The name in one line, or a long one in two."""
  words = name.split()
  if len(name) < 13 or len(words) < 2:
    return [name]
  cuts = [(' '.join(words[:n]), ' '.join(words[n:])) for n in range(1, len(words))]
  return list(min(cuts, key=lambda cut: max(map(len, cut))))


def draw(name, look=''):
  # Only what can be written by hand.
  name = ' '.join(re.sub(r'[^\w\s.&\'’-]', ' ', name).split())
  image, ink = _envelope(look).copy(), PAINTS[look].ink
  pen = ImageDraw.Draw(image)
  left, _top, right, bottom = ENVELOPE
  lines, size = _lines(name), 300
  wide = right - left - 330
  while size > 60 and max(pen.textlength(line, _hand(size)) for line in lines) > wide:
    size -= 10
  size = min(size, 190) if len(lines) > 1 else size
  middle = left + (right - left) // 2 - 40
  base = bottom - 170
  for n, line in enumerate(reversed(lines)):
    pen.text((middle, base - n * size * 1.05), line, font=_hand(size), fill=ink, anchor='ms')
  half = max(pen.textlength(line, _hand(size)) for line in lines) / 2
  # Under it, as the pen goes.
  stroke = [
    (middle - half + 2 * half * x / 60, base + 62 + 12 * math.sin(x / 9)) for x in range(61)
  ]
  pen.line(stroke, fill=ink, width=12, joint='curve')
  data = io.BytesIO()
  image.resize(SIZE, Image.LANCZOS).save(data, 'JPEG', quality=88, optimize=True)
  return data.getvalue()
