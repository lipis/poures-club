"""The T-shirt of the tour: black, with the cracked print of an old band. The band is all of us,
so the potato on the front has something of every club: a racket for a guitar, the king of a
chess board to sing into, the lock of a bike round its neck and the number of a race.

The front is the same for everybody. The back is a list of the nights that whoever wears it was
at, and under it that they were there, by hand. So no two are the same, and nobody can buy one
of a night that they missed. A few nights fill the whole width, like the poster of a concert.
With more of them (FEW) they become a list, and the letters get smaller until all of them fit.

front() and back() are for a print shop: as big as on the shirt, with nothing where the shirt
shows, because black is never printed, and with hard edges, because ink is there or it isn't.
What is worn is worn in the file too, so that a new shirt looks old, and not two of them in the
same places. pdf() has both of them, a page each and as big as on the shirt: a chat makes a
smaller picture out of a picture that somebody sends, and leaves a PDF alone. picture() is how
the back looks on a wall, and tall() is the same on one as tall as a phone, for a story.

Names and places come in as plain values, and who may see a shirt is up to its page. What was
drawn once is in og/shirt/, and og/README.md says how."""

import collections
import functools
import io
import json
import os
import random
import struct

from PIL import Image, ImageChops, ImageDraw, ImageOps

import og_image
from og_live import put

HERE = os.path.join(og_image.ASSETS, 'shirt')

# All of the back is counted in tenths of a millimetre, from the top left of the print.
WIDE, TALL = 2800, 4000  # it fits on an A3, the biggest that most shops can print
DPI = 300  # what they ask for
DOT = DPI / 254  # pixels of the file to a tenth of a millimetre
START = 1734  # the list, under the name of the band and of the tour
SIDE = 60  # free on both sides of it
AISLE = 150  # between two columns
AIR = 120  # between the list and what is written by hand
HAND, HAND_WIDE, STROKE = 400, 2140, 5  # that one: how big, how wide at most, and how thick

ROW = 1458  # of the picture of the wall: the middle of its last bricks
CARD = 16, 440  # where that one is, on a story
LINK = 250  # where a link's picture begins, also of that one

FEW = 5  # nights that are a poster
COLUMNS = (13, 44)  # nights that fit in one column, and in two
GAP = 0.36  # between a day and its place, in capitals

# The inks, by their number in the palette of the files in og/shirt/, which starts with none.
INKS = {'bone': 1, 'orange': 2}
# How each looks on the wall, next to the lightest one.
SHADES = {'bone': (255, 255, 255), 'orange': (246, 171, 95)}

# x and y are where it starts, on the line that it stands on. size is how tall a capital is.
Line = collections.namedtuple('Line', 'text x y size ink')


###############################################################################
# What it says, and where
###############################################################################
@functools.cache
def _capitals():
  """The letters of the list, and how tall a capital of them is."""
  font = og_image._font('news', 1000)
  return font, -font.getbbox('H', anchor='ls')[1]


def _wide(text):
  """How wide it is, in capitals."""
  font, tall = _capitals()
  return font.getlength(text) / tall


def _said(night):
  day, place, *_ = night
  return day.strftime('%d.%m.%y'), og_image._caps(og_image._plain(place))


def lines(nights, room):
  """The nights as they are printed: [Line], and where the last one ends. room is how far down
  they may go."""
  said = [_said(night) for night in sorted(nights, key=lambda night: night[0])]
  if not said:
    raise ValueError('Whoever has been nowhere yet has no shirt.')
  widths = [_wide(day) + GAP + _wide(place) for day, place in said]
  return (_poster if len(said) <= FEW else _list)(said, widths, room)


def _line(day, place, x, y, size):
  return [
    Line(day, x, y, size, 'orange'),
    Line(place, x + (_wide(day) + GAP) * size, y, size, 'bone'),
  ]


def _poster(said, widths, room):
  """Every night as wide as the print."""
  sizes = [min(400, (WIDE - 2 * SIDE) / wide) for wide in widths]
  air = 78
  small = min(1, room / (sum(sizes) + air * (len(said) - 1)))
  found, y = [], START
  for (day, place), wide, size in zip(said, widths, sizes):
    y += size * small
    found += _line(day, place, (WIDE - wide * size * small) / 2, y, size * small)
    y += air * small
  return found, y - air * small


def _list(said, widths, room):
  """All of them as big, but for the few that are too long for that."""
  columns = 1 + sum(len(said) > most for most in COLUMNS)
  rows = -(-len(said) // columns)
  most = (WIDE - 2 * SIDE - (columns - 1) * AISLE) / columns
  step = min(room / rows, 236 if columns == 1 else 190)
  size = step * 0.7
  if columns > 1:  # in a narrow one four out of five have to fit as they are
    size = min(size, most / sorted(widths)[int(len(widths) * 0.8)])
    step = min(step, size / 0.62)
  sizes = [min(size, most / wide) for wide in widths]
  # Each column is as wide as its longest line, and all of them stand in the middle.
  each = [
    max(wide * its for wide, its in zip(widths[at : at + rows], sizes[at : at + rows]))
    for at in range(0, len(said), rows)
  ]
  left = (WIDE - sum(each) - (len(each) - 1) * AISLE) / 2
  found = []
  for index, ((day, place), wide, its) in enumerate(zip(said, widths, sizes)):
    column, row = divmod(index, rows)
    x = left + sum(each[:column]) + column * AISLE if columns > 1 else (WIDE - wide * its) / 2
    found += _line(day, place, x, START + row * step + size - (size - its) / 2, its)
  return found, START + (rows - 1) * step + size


###############################################################################
# The ink
###############################################################################
def _stroke(points, widths, steps=40):
  """One stroke of a brush through three points, that gets thicker and thinner: its outline."""
  (x0, y0), (x1, y1), (x2, y2) = points
  # The curve goes through the one in the middle, so what pulls it is further out.
  px, py = 2 * x1 - (x0 + x2) / 2, 2 * y1 - (y0 + y2) / 2
  up, down = [], []
  for index in range(steps + 1):
    t = index / steps
    x = (1 - t) ** 2 * x0 + 2 * t * (1 - t) * px + t * t * x2
    y = (1 - t) ** 2 * y0 + 2 * t * (1 - t) * py + t * t * y2
    first, second, part = (0, 1, t * 2) if t < 0.5 else (1, 2, t * 2 - 1)
    half = (widths[first] + (widths[second] - widths[first]) * part) / 2
    up.append((x, y - half))
    down.append((x, y + half))
  return up + down[::-1]


def _by_hand(name, dot):
  """That they were there, as somebody writes it on a wall: {ink: where it is}, dot pixels to a
  tenth of a millimetre. Each is as wide as the print, and as tall as it has to be."""
  text = '%s was there' % (og_image._plain(name) or 'I')
  font = og_image._font('hand', 400)
  size = HAND * min(1, HAND_WIDE / (font.getlength(text) / 400 * HAND))
  font = font.font_variant(size=size * dot)
  sheet = Image.new('L', (round(WIDE * dot), round(size * dot * 2.2)))
  at = sheet.width / 2, sheet.height * 0.55
  draw = ImageDraw.Draw(sheet)
  draw.text(at, text, font=font, fill=255, anchor='ms', stroke_width=STROKE * dot)
  sheet = sheet.rotate(4, Image.BICUBIC, center=at)
  left, top, right, bottom = sheet.getbbox()
  tall = bottom - top
  words = Image.new('L', (sheet.width, tall + round(90 * dot)))
  words.paste(sheet.crop((0, top, sheet.width, bottom)))
  under = Image.new('L', words.size)
  draw = ImageDraw.Draw(under)
  line = lambda x, y: (x * dot, tall + y * dot)
  left, right = left / dot, right / dot
  long = line(left + 60, 26), line(WIDE / 2, -40), line(right + 20, -96)
  short = line(left + 260, 62), line(WIDE / 2 + 40, 8), line(right - 160, -40)
  draw.polygon(_stroke(long, [w * dot for w in (10, 30, 4)]), fill=255)
  draw.polygon(_stroke(short, [w * dot for w in (3, 17, 2)]), fill=255)
  return {'orange': under, 'bone': words}


def _worn():
  """Where an old print has cracked, from the list down: 1 where only the letters of a poster may,
  2 where those of a list may too, and 3 where even the small ones of a long one may."""
  return Image.open(os.path.join(HERE, 'worn.png'))


def _gone(name, nights, size=None):
  """Where the ink has gone from the shirt of this one, as big as in the file or of this size."""
  since = 1 + (len(nights) > FEW) + (len(nights) > COLUMNS[0])
  gone = _worn().point([255 * (level >= since) for level in range(256)], 'L')
  luck = random.Random('%s %d' % (name, len(nights)))
  if luck.random() < 0.5:
    gone = gone.transpose(Image.FLIP_LEFT_RIGHT)
  if luck.random() < 0.5:
    gone = gone.transpose(Image.FLIP_TOP_BOTTOM)
  gone = ImageChops.offset(gone, luck.randrange(gone.width), 0)
  return gone.resize(size, Image.BOX) if size else gone


def _under(name, nights, dot):
  """All that is under the name of the tour, dot pixels to a tenth of a millimetre:
  [(ink, where it is, x, y)] from there, and how tall it is."""
  hand = _by_hand(name, dot)
  tall = hand['bone'].height / dot
  found, end = lines(nights, TALL - START - AIR - tall)
  font, capital = _capitals()
  pieces = []
  for line in found:
    font = font.font_variant(size=line.size / capital * 1000 * dot)
    left, top, right, bottom = font.getbbox(line.text, anchor='ls')
    mask = Image.new('L', (int(right - left) + 4, int(bottom - top) + 4))
    x, y = line.x * dot + left, (line.y - START) * dot + top
    ImageDraw.Draw(mask).text((2 - left, 2 - top), line.text, font=font, fill=255, anchor='ls')
    pieces.append((line.ink, mask, round(x) - 2, round(y) - 2))
  low = round((end + AIR - START) * dot)
  pieces += [(ink, mask, 0, low) for ink, mask in hand.items()]
  return pieces, low + hand['bone'].height


###############################################################################
# The files and the picture
###############################################################################
def front():
  """The file of the front."""
  with open(os.path.join(HERE, 'front.png'), 'rb') as file:
    return file.read()


def back(name, nights):
  """The file of somebody's back. nights: [(day, place)] in any order, and what else is in each
  doesn't matter."""
  pieces, tall = _under(name, nights, DOT)
  top = Image.open(os.path.join(HERE, 'back.png'))
  start = round(START * DOT)
  sheet = Image.new('P', (top.width, start + tall))
  sheet.putpalette(top.getpalette())
  hard = [255 * (level > 127) for level in range(256)]
  for ink, mask, x, y in pieces:
    sheet.paste(INKS[ink], (x, start + y), mask.point(hard))
  sheet.paste(0, (0, start), _gone(name, nights))
  sheet.paste(top)
  file = io.BytesIO()
  sheet.save(file, 'PNG', transparency=0, dpi=(DPI, DPI), bits=4)
  return file.getvalue()


def _chunks(png):
  """What is in a PNG: {kind: bytes}, with the picture itself in one piece."""
  found, at = collections.defaultdict(bytes), 8
  while at < len(png):
    size, kind = struct.unpack_from('>I4s', png, at)
    found[kind] += png[at + 8 : at + 8 + size]
    at += size + 12
  return found


def _object(about, stream=None):
  about = '<< %s >>' % about
  if stream is None:
    return about.encode()
  return b'%s\nstream\n%s\nendstream' % (about.encode(), stream)


def _page(png, first):
  """The three objects of a page with one of these files on all of it: the page, its picture and
  where that goes. first: the number of the first one. A PDF keeps a picture packed in the same
  way as a PNG, so nothing of it is drawn again. Its first colour, which is none, stays none."""
  parts = _chunks(png)
  wide, tall, bits = struct.unpack_from('>IIB', parts[b'IHDR'])
  inks, points = parts[b'PLTE'], 72 / DPI
  size = '%.2f %.2f' % (wide * points, tall * points)
  image = (
    '/Type /XObject /Subtype /Image /Width {wide} /Height {tall} /BitsPerComponent {bits} '
    '/ColorSpace [/Indexed /DeviceRGB {last} <{inks}>] /Mask [0 0] /Filter /FlateDecode '
    '/DecodeParms << /Predictor 15 /Colors 1 /BitsPerComponent {bits} /Columns {wide} >> '
    '/Length {length}'
  )
  data, place = parts[b'IDAT'], ('q %s 0 0 %s 0 0 cm /Print Do Q' % tuple(size.split())).encode()
  return [
    _object(
      '/Type /Page /Parent 2 0 R /MediaBox [0 0 %s] /Contents %d 0 R '
      '/Resources << /XObject << /Print %d 0 R >> >>' % (size, first + 2, first + 1)
    ),
    _object(
      image.format(
        wide=wide,
        tall=tall,
        bits=bits,
        last=len(inks) // 3 - 1,
        inks=inks.hex(),
        length=len(data),
      ),
      data,
    ),
    _object('/Length %d' % len(place), place),
  ]


def pdf(*files):
  """One file with these, each on a page of its own."""
  pages = [3 + 3 * index for index in range(len(files))]
  objects = [
    _object('/Type /Catalog /Pages 2 0 R'),
    _object(
      '/Type /Pages /Count %d /Kids [%s]' % (len(pages), ' '.join('%d 0 R' % n for n in pages))
    ),
  ]
  for file, first in zip(files, pages):
    objects += _page(file, first)
  data, starts = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'), []
  for number, one in enumerate(objects, 1):
    starts.append(len(data))
    data += b'%d 0 obj\n%s\nendobj\n' % (number, one)
  table, size = len(data), len(objects) + 1
  data += b'xref\n0 %d\n0000000000 65535 f \n' % size
  data += b''.join(b'%010d 00000 n \n' % start for start in starts)
  data += b'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (size, table)
  return bytes(data)


def _wall():
  """The back on the wall with no nights on it yet, how light a print on it would be, and which
  part of the print is where: og/shirt/wall.json."""
  with open(os.path.join(HERE, 'wall.json')) as file:
    where = json.load(file)
  shirt, light = (
    Image.open(os.path.join(HERE, one)).convert('RGB') for one in ('wall.jpg', 'light.jpg')
  )
  return shirt, light, where


def _hung(name, nights):
  """Somebody's back, on the wall of a basement."""
  shirt, light, where = _wall()
  dot = where['dot']
  pieces, _ = _under(name, nights, dot)
  size = round(WIDE * dot), round((TALL - START) * dot)
  stays = ImageChops.invert(_gone(name, nights, size))
  left, top = where['at']
  room = light.size
  under = shirt.crop((left, top, left + room[0], top + room[1]))
  for ink, shade in SHADES.items():
    print_ = Image.new('L', size)
    for its, mask, x, y in pieces:
      if its == ink:
        print_.paste(255, (x, y), mask)
    print_ = ImageChops.multiply(print_, stays).transform(
      room, Image.MESH, [(tuple(box), quad) for box, quad in where['mesh']], Image.BICUBIC
    )
    inked = ImageChops.multiply(light, Image.new('RGB', room, shade))
    under = Image.composite(inked, under, print_)
  shirt.paste(under, (left, top))
  return shirt


def picture(name, nights):
  """How somebody's back looks: a JPEG."""
  file = io.BytesIO()
  _hung(name, nights).save(file, 'JPEG', quality=88, optimize=True, progressive=True)
  return file.getvalue()


def link():
  """What is on every back, for the link to the page of the tour: a JPEG."""
  wall = Image.open(os.path.join(HERE, 'wall.jpg'))
  return og_image.jpeg(wall.crop((0, LINK, wall.width, LINK + og_image.HEIGHT)))


def tall(name, nights, size):
  """The same as an image of that size, which is a lot taller. The wall goes on over it, with
  what a shop would have next to it, and under it both are mirrored."""
  shirt = _hung(name, nights)
  over = Image.open(os.path.join(HERE, 'over.jpg')).convert('RGB')
  wall = Image.new('RGB', (shirt.width, round(shirt.width * size[1] / size[0])))
  wall.paste(over)
  wall.paste(shirt, (0, over.height))
  low = over.height + ROW
  wall.paste(ImageOps.flip(shirt.crop((0, ROW - (wall.height - low), shirt.width, ROW))), (0, low))
  wall = wall.resize(size, Image.LANCZOS)
  card = Image.open(os.path.join(HERE, 'card.webp')).convert('RGBA')
  put(wall, card, *CARD, shade=150, drop=10, blur=14)
  return wall
