"""The picture of a live match's link (control/live.py, live_share), and what its story
(live_story.py) is made of too: the court of the broadcast, as live_stage.py sees it, the
players with their rackets and the ball. og_image.py has the tools it is all drawn with.

A chat and Facebook keep the picture that a link had the first time. So while they play
it is a poster, the two of them with no score on it, and when they finish the link gets
the scoreboard with the final score.
"""

import functools
import random
import re

from PIL import Image
from PIL import ImageChops
from PIL import ImageDraw
from PIL import ImageFilter

import live_stage
import og_cards
import og_image
from og_courts import BLACK
from og_courts import COURTS
from og_courts import CYAN_6
from og_courts import GRAPE_3
from og_courts import ORANGE_3
from og_courts import ORANGE_4
from og_image import HEIGHT
from og_image import WIDTH
from og_scenes import GRAY_6
from og_scenes import GRAY_8
from og_scenes import GRAY_9
from og_scenes import LIME_4
from og_scenes import WHITE
from og_scenes import YELLOW_4
from og_scenes import mix
from seasons import FINALS

PINK_5 = (240, 101, 149)  # oc-pink-5
RED_8 = (224, 49, 49)  # oc-red-8
VIOLET_7 = (112, 72, 232)  # oc-violet-7
GRAY_3 = (222, 226, 230)  # oc-gray-3
GRAY_4 = (206, 212, 218)  # oc-gray-4

SIDES = CYAN_6, PINK_5  # the colours of the two, as on the page
EDGE = 3  # what has a round edge is drawn at so many times its size
SHADES = ORANGE_4, YELLOW_4, ORANGE_3, LIME_4  # of the potatoes, as on the page
PAPER = CYAN_6, PINK_5, LIME_4, YELLOW_4, WHITE  # the confetti


###############################################################################
# What they are made of
###############################################################################
def _polygons(path, scale):
  """The shapes of an SVG path of live_stage.py."""
  for shape in path.split('M')[1:]:
    numbers = [float(number) * scale for number in re.findall(r'-?\d+(?:\.\d+)?', shape)]
    yield list(zip(numbers[::2], numbers[1::2]))


def ground(camera, shapes, size, court, scale=1.0):
  """The empty court as a camera sees it. court: its colours, of og_courts.py. scale: the
  pixels of one of its pixels."""
  twice = 2 * scale
  img = Image.new('RGB', (2 * size[0], 2 * size[1]), court.dark)
  draw = ImageDraw.Draw(img)

  def fill(name, colour):
    for polygon in _polygons(shapes.get(name, ''), twice):
      draw.polygon(polygon, colour)

  # The ground goes on under the camera, for as far as the picture does.
  end = 2 * scale * camera.place(0, live_stage.FRONT)[1]
  if end < img.height:
    draw.rectangle([0, end - 1, img.width, img.height], court.outside)
  for name, colour in (
    ('side_stands', court.dark),
    ('side_seats', court.sides),
    ('ground', court.outside),
    ('court', court.inside),
  ):
    fill(name, colour)
  if court.stripes and court.inside != court.outside:
    fill('stripes', court.stripes)
  elif court.stripes:
    # The lawn of a Slam is mown in one piece, from wall to wall and on under the camera.
    for (x1, y1), (x2, y2), (x3, y3), (x4, y4) in _polygons(shapes['lanes'], twice):
      down = (img.height - y4) / (y1 - y4)
      near = (x4 + (x1 - x4) * down, img.height), (x3 + (x2 - x3) * down, img.height)
      draw.polygon([*near, (x3, y3), (x4, y4)], court.stripes)
  fill('lines', WHITE)
  fill('net_shadow', mix(court.inside, GRAY_9, 0.3))
  fill('back_wall', court.wall)
  fill('side_walls', court.wall)
  if court.trim:
    fill('trim', court.trim)
  fill('net', mix(court.inside, GRAY_9, 0.5))
  _mesh(draw, camera, twice, mix(court.inside, GRAY_3, 0.42))
  for name in ('posts', 'band', 'strap'):
    fill(name, WHITE)
  return img.resize(size, Image.LANCZOS)


def _mesh(draw, camera, scale, colour):
  """The net: a string every so many centimeters."""
  top, low, post = live_stage.NET, live_stage.NET_MIDDLE, live_stage.POST
  for step in range(-32, 33):
    x = step * post / 32
    high = low + (top - low) * abs(x) / post
    spots = [camera.place(x, 0, z)[:2] for z in (0, high)]
    draw.line([(a * scale, b * scale) for a, b in spots], colour, 1)
  for step in range(1, 6):
    spots = [camera.place(x, 0, z * step / 6)[:2] for x, z in ((-post, top), (0, low), (post, top))]
    draw.line([(a * scale, b * scale) for a, b in spots], colour, 1)


def lit(img, middle, light=0.13, dark=0.36):
  """The floodlights: bright around the middle, (x, y), and darker towards the edges."""
  wide, high = img.size
  reach = 2 * max(wide, high)
  mask = Image.radial_gradient('L').resize((reach // 8, reach // 8), Image.BICUBIC)
  left, top = (reach / 2 - middle[0]) / 8, (reach / 2 - middle[1]) / 8
  mask = mask.crop((round(left), round(top), round(left + wide / 8), round(top + high / 8)))
  mask = mask.resize(img.size, Image.BICUBIC)
  img = Image.composite(
    Image.new('RGB', img.size, BLACK), img, mask.point(lambda v: min(255, round(v * dark * 1.5)))
  )
  return Image.composite(
    Image.new('RGB', img.size, WHITE), img, mask.point(lambda v: max(0, round((150 - v) * light)))
  )


def _stroke(draw, points, colour, wide):
  """A line with round ends."""
  draw.line(points, colour, round(wide), 'curve')
  for x, y in (points[0], points[-1]):
    draw.ellipse([x - wide / 2, y - wide / 2, x + wide / 2, y + wide / 2], colour)


def bent(start, middle, end, steps=12):
  """A curve from one point to another, pulled towards the one in the middle."""
  for step in range(steps + 1):
    t = step / steps
    yield tuple(
      (1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for a, b, c in zip(start, middle, end)
    )


@functools.lru_cache(maxsize=8)
def _racket(size, colour):
  """The racket of the page (live/stage.html) next to a face of that size. The hand that
  holds it is 12% from the left of the picture and as much from the bottom."""
  unit = EDGE * size / 108
  img = Image.new('RGBA', (round(112 * unit),) * 2, (*WHITE, 0))
  draw = ImageDraw.Draw(img)

  def at(*points):
    return [((12 + x) * unit, (100 + y) * unit) for x, y in points]

  _stroke(draw, at((16, -20), (0, 0)), GRAY_3, 9 * unit)
  for bend, end in (((20, -34), (29, -39)), ((30, -20), (38, -28))):
    _stroke(draw, at(*bent((16, -20), bend, end)), colour, 4 * unit)
  # The head stands up, and then it leans.
  wide, high, rim = 34 * unit, 50 * unit, 5 * unit
  head = Image.new('RGBA', (round(wide + 2 * rim), round(high + 2 * rim)), (*colour, 0))
  box = [rim / 2, rim / 2, head.width - rim / 2, head.height - rim / 2]
  inside = Image.new('L', head.size, 0)
  ImageDraw.Draw(inside).rounded_rectangle(box, head.width / 2, 255)
  strings = Image.new('L', head.size, 46)
  lines = ImageDraw.Draw(strings)
  for step in range(-4, 5):
    x, y = head.width / 2 + step * 4.6 * unit, head.height / 2 + step * 5.4 * unit
    lines.line([x, 0, x, head.height], 190, max(1, round(0.9 * unit)))
    lines.line([0, y, head.width, y], 190, max(1, round(0.9 * unit)))
  head.paste(WHITE, (0, 0), ImageChops.multiply(inside, strings))
  ImageDraw.Draw(head).rounded_rectangle(box, head.width / 2, None, colour, round(rim))
  head, inside = (layer.rotate(-38, Image.BICUBIC, True) for layer in (head, inside))
  x, y = at((42, -51))[0]
  spot = round(x - head.width / 2), round(y - head.height / 2)
  img.paste((*WHITE, 0), spot, inside)  # nothing of the throat shows through the strings
  img.alpha_composite(head, spot)
  return img.resize((round(112 * size / 108),) * 2, Image.LANCZOS)


def plate(size, radius, colour):
  """A plate with round corners."""
  mask = Image.new('L', (size[0] * EDGE, size[1] * EDGE), 0)
  ImageDraw.Draw(mask).rounded_rectangle(
    [0, 0, mask.width - 1, mask.height - 1], radius * EDGE, colour[3] if len(colour) > 3 else 255
  )
  img = Image.new('RGBA', size, (*colour[:3], 0))
  img.putalpha(mask.resize(size, Image.LANCZOS))
  return img


def put(img, art, x, y, shade=80, drop=12, blur=16):
  """Something with a soft shadow under it."""
  room = 2 * blur
  shadow = Image.new('L', (art.width + 2 * room, art.height + 2 * room), 0)
  shadow.paste(art.getchannel('A').point(lambda v: v * shade // 255), (room, room))
  shadow = shadow.filter(ImageFilter.GaussianBlur(blur))
  img.paste(BLACK, (round(x) - room, round(y) - room + drop), shadow)
  img.paste(art, (round(x), round(y)), art)


def figure(img, foot, size, player, number, frame=WHITE, left=False, flag=False, span=None):
  """A player on the court, as on the page: their picture on its feet at that point, with
  the racket in the colour of their side and their name. left: they hold it on the left.
  span: from where to where on the picture their name can be, if something is next to it."""
  x, y = foot
  wide, high = round(size * 1.04), round(size * 0.17)
  shade = Image.new('L', (wide + 60, high + 60), 0)
  ImageDraw.Draw(shade).ellipse([30, 30, 30 + wide, 30 + high], 105)
  shade = shade.filter(ImageFilter.GaussianBlur(10))
  img.paste(BLACK, (round(x - wide / 2) - 30, round(y - high / 2) - 30), shade)
  top = y - size * 1.06
  racket = _racket(size, SIDES[number])
  # The hand is by the edge of the picture, two thirds down.
  across, down = (0.12 * racket.width, 0.88 * racket.height)
  if left:
    racket = racket.transpose(Image.FLIP_LEFT_RIGHT)
    across = racket.width - across
  hand = x + size * (-0.44 if left else 0.44), top + size * 0.66
  put(img, racket, hand[0] - across, hand[1] - down, shade=60, drop=8, blur=8)
  border = round(size * 0.045)
  put(img, plate((size, size), round(size * 0.24), frame), x - size / 2, top)
  face = og_image.avatar(size - 2 * border, player['photo'], player['name'], round(size * 0.2))
  img.paste(face, (round(x - size / 2) + border, round(top) + border), face)
  _name(img, x, y, size, player, flag and player['flag'], span or (0, img.width))


def _name(img, x, y, size, player, flag, span):
  """On the picture's lower edge."""
  draw = ImageDraw.Draw(img)
  high, wide = round(size * 0.29), round(size * 0.24) if flag else 0
  gap = round(size * 0.07) if flag else 0
  room = min(size * 1.5, span[1] - span[0] - size * 0.2) - wide - gap
  text, font = og_image._fit(draw, player['name'], 'bold', round(size * 0.2), room, 22)
  words = round(draw.textlength(text, font))
  tag = max(round(size * 0.66), wide + gap + words + round(size * 0.2)), high
  left = round(max(span[0], min(x - tag[0] / 2, span[1] - tag[0])))
  top = round(y - high * 0.74)
  dark = plate(tag, round(size * 0.075), (*GRAY_9, 232))
  img.paste(dark, (left, top), dark)
  start = left + round((tag[0] - wide - gap - words) / 2)
  if flag:
    art = og_cards._flag(flag, wide)
    img.paste(art, (start, round(top + (high - art.height) / 2)), art)
  draw.text((start + wide + gap, top + high / 2), text, WHITE, font, 'lm')


def flight(img, spots, radius):
  """The ball where it is now, the last of these points (x, y, how big), and the way it
  came through the others."""
  trail = Image.new('L', img.size, 0)
  draw = ImageDraw.Draw(trail)
  for number, (x, y, big) in enumerate(spots):
    share = number / len(spots)
    r = radius * big * (0.25 + 0.65 * share)
    draw.ellipse([x - r, y - r, x + r, y + r], round(30 + 140 * share))
  img.paste(LIME_4, (0, 0), trail.filter(ImageFilter.GaussianBlur(3)))
  x, y, big = spots[-1]
  ball = tennis_ball(round(2 * radius * big))
  put(img, ball, x - ball.width / 2, y - ball.height / 2, shade=90, drop=6, blur=6)


@functools.lru_cache(maxsize=8)
def tennis_ball(size):
  big = size * 4
  felt = Image.new('RGB', (big, big), LIME_4)
  draw = ImageDraw.Draw(felt)
  for x in (-0.3, 1.3):
    draw.ellipse(
      [(x - 0.62) * big, -0.12 * big, (x + 0.62) * big, 1.12 * big], None, WHITE, big // 11
    )
  shape = Image.new('L', (big, big), 0)
  ImageDraw.Draw(shape).ellipse([0, 0, big - 1, big - 1], 255)
  felt.putalpha(shape)
  return felt.rotate(-24, Image.BICUBIC).resize((size, size), Image.LANCZOS)


POTATO = (  # the outline of the one in the stand (live/stage.html), out of 64
  ((8, 38), (6, 20), (18, 8), (34, 9)),
  ((34, 9), (50, 10), (58, 21), (57, 37)),
  ((57, 37), (56, 53), (47, 61), (32, 61)),
  ((32, 61), (17, 61), (10, 55), (8, 38)),
)


@functools.lru_cache(maxsize=16)
def potato(size, colour):
  """Somebody in the stand."""
  unit = 4 * size / 64
  img = Image.new('RGBA', (4 * size, 4 * size), (*colour, 0))
  draw = ImageDraw.Draw(img)
  points = []
  for a, b, c, d in POTATO:
    for step in range(16):
      t = step / 16
      weights = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3
      points.append(
        tuple(unit * sum(w * p[axis] for w, p in zip(weights, (a, b, c, d))) for axis in (0, 1))
      )
  draw.polygon(points, colour)
  draw.line([*points, points[0], points[1]], GRAY_8, round(3.5 * unit), 'curve')
  for x in (23, 40):
    _stroke(draw, [(x * unit, 32 * unit), (x * unit, 37 * unit)], GRAY_8, 4 * unit)
  smile = [tuple(unit * v for v in spot) for spot in bent((24, 46), (32, 52), (40, 46))]
  _stroke(draw, smile, GRAY_8, 4 * unit)
  return img.resize((size, size), Image.LANCZOS)


def sign(img, words, colour, x, y, high=70, blinks=False):
  """LIVE, or what it is now, on a plate that ends at x. blinks: with the light of a
  camera that is on."""
  font = og_image._font('bold', round(high * 0.54))
  draw = ImageDraw.Draw(img)
  pad, dot = round(high * 0.36), round(high * 0.28)
  wide = round(draw.textlength(words, font)) + 2 * pad + (round(dot * 1.75) if blinks else 0)
  left, middle = round(x - wide), y + high / 2
  put(img, plate((wide, high), high // 4, colour), left, y, shade=60, drop=6, blur=10)
  if blinks:
    light = plate((dot, dot), dot // 3, WHITE)
    img.paste(light, (left + pad, round(middle - dot / 2)), light)
  draw.text((x - pad, middle), words, WHITE, font, 'rm')


def way_in(img, court, address, middle, bottom, words='Tune in', high=72):
  """Tune in, on a piece of the court as in the header of the site, and where."""
  font = og_image._font('bold', round(high * 0.47))
  draw = ImageDraw.Draw(img)
  pad, lean = round(high * 0.45), round(high * 0.28)
  start = pad + round(high * 0.58)  # after the arrow
  edge = start + round(draw.textlength(words, font)) + pad + lean // 2
  size = edge + round(draw.textlength(address, font)) + pad + lean // 2, high
  door = plate(size, high // 4, WHITE)
  shape = door.getchannel('A')
  piece = Image.new('L', (4 * size[0], 4 * high), 0)
  draw = ImageDraw.Draw(piece)
  draw.polygon([(0, 0), (4 * edge, 0), (4 * (edge - lean), 4 * high), (0, 4 * high)], 255)
  arrow = [(pad, high * 0.29), (pad, high * 0.71), (pad + high * 0.36, high / 2)]
  draw.polygon([(4 * x, 4 * y) for x, y in arrow], 0)
  door.paste(court.door, (0, 0), piece.resize(size, Image.LANCZOS))
  draw = ImageDraw.Draw(door)
  draw.text((start, high / 2), words, WHITE, font, 'lm')
  draw.text((edge + lean // 2, high / 2), address, GRAY_9, font, 'lm')
  door.putalpha(shape)
  put(img, door, middle - size[0] / 2, bottom - high, shade=90, drop=8, blur=14)


def crowd(img, seats, size, people):
  """Whoever watches. They are all potatoes, as these pictures leave the club."""
  for number, (x, y) in enumerate(seats[:people]):
    fan = potato(size, SHADES[(number * 7 + number // 9) % 4])
    img.paste(fan, (round(x), round(y)), fan)


CROWN = (  # as on the page (live/looks.html), around the middle of its foot
  (-36, -9),
  (-43, -53),
  (-22, -37),
  (0, -67),
  (22, -37),
  (43, -53),
  (36, -9),
  (0, -13.5),
)


@functools.lru_cache(maxsize=4)
def crown(size):
  """The crown of the Finals, so many pixels wide."""
  unit = 4 * size / 100
  art = Image.new('RGBA', (4 * size, round(3.4 * size)), (*YELLOW_4, 0))
  draw = ImageDraw.Draw(art)

  def at(x, y):
    return (50 + x) * unit, (76 + y) * unit

  draw.polygon([at(*spot) for spot in CROWN], YELLOW_4)
  _stroke(draw, [at(*spot) for spot in bent((-35, 0), (0, -9), (35, 0))], YELLOW_4, 6 * unit)
  return art.resize((size, round(0.85 * size)), Image.LANCZOS)


def beams(img, bottom):
  """The lights of the arena where the Finals are, from above the picture to this height."""
  wide, high = img.width // 4, bottom // 4
  light = Image.new('L', (wide, high), 0)
  for turn in (-0.62, -0.34, -0.12, 0.12, 0.34, 0.62):
    beam = Image.new('L', light.size, 0)
    x, foot = wide * (0.5 + 0.62 * turn), wide * (0.5 + 1.1 * turn)
    ImageDraw.Draw(beam).polygon(
      [(x - 2, 0), (x + 2, 0), (foot + wide * 0.09, high), (foot - wide * 0.09, high)], 90
    )
    light = ImageChops.add(light, beam)
  fade = Image.linear_gradient('L').transpose(Image.FLIP_TOP_BOTTOM).resize(light.size)
  light = ImageChops.multiply(light, fade).filter(ImageFilter.GaussianBlur(2))
  img.paste(GRAPE_3, (0, 0), light.resize((img.width, bottom), Image.BICUBIC))


def confetti(img, size, bottom):
  """It has been falling for a while: the lower, the more of it."""
  dice = random.Random(7)
  for _ in range(110):
    x, y = dice.randrange(size[0]), round(bottom * (0.05 + 0.95 * dice.random() ** 0.7))
    piece = plate((dice.randrange(12, 24), dice.randrange(7, 13)), 2, dice.choice(PAPER))
    piece = piece.rotate(dice.randrange(180), Image.BICUBIC, True)
    img.paste(piece, (x, y), piece)


def scoreboard(img, court, left, right, bottom, sides, columns, title, clock='', big=None, row=104):
  """The scoreboard of the broadcast in the colours of that court, ending at this bottom.
  sides: [{name, flag, serving, points, won}]. columns: as control/live.columns() has them.
  big: the side with a break, a set or a match point. Returns where it starts."""
  line, gap = round(row * 0.48), 6
  high = line + 2 * (row + gap)
  top = bottom - high
  board = plate((right - left + 2 * gap, high), row // 5, (*court.paper, 246))
  put(img, board, left - gap, top, shade=110, drop=14, blur=24)
  draw = ImageDraw.Draw(img)
  font = og_image._font('bold', round(row * 0.25))
  end, middle = right - 14, top + line / 2 + 2
  if clock:
    draw.text((end, middle), clock, GRAY_4, font, 'rm')
    end -= draw.textlength(clock, font) + 24
  title, font = og_image._fit(draw, og_image._caps(title), 'bold', font.size, end - left - 14, 18)
  draw.text((left + 14, middle), title, GRAY_4, font, 'lm')
  for number, side in enumerate(sides):
    y = top + line + number * (row + gap)
    _row(img, draw, court, left, right, y, row, side, number, columns, big == number)
  return top


def _row(img, draw, court, left, right, y, high, side, number, columns, big):
  middle, x, cell = y + high / 2, right, round(high * 0.75)
  digits, small = (og_image._font('bold', round(high * share)) for share in (0.6, 0.25))
  draw.rectangle([left, y, right, y + high], mix(court.paper, WHITE, 0.1))
  draw.rectangle([left, y, left + 12, y + high], SIDES[number])
  if side['points'] is not None:
    wide = round(high * 1.27)
    x -= wide
    draw.rectangle([x, y, right, y + high], court.big if big else court.lit)
    draw.text((x + wide / 2, middle), side['points'], GRAY_9, digits, 'mm')
  elif columns and columns[-1][2] is not None:
    x -= round(high * 0.16)  # so that the points of a tie-break aren't on the edge
  for numbers, points, winner in reversed(columns):
    now = winner is None
    x -= cell + (6 if now else 0)
    if now:
      draw.rectangle([x, y, x + cell, y + high], mix(court.paper, WHITE, 0.24))
    ink = WHITE if now or winner == number else GRAY_6
    draw.text((x + cell / 2, middle), str(numbers[number]), ink, digits, 'mm')
    if points[number] is not None:
      draw.text((x + cell, y + high * 0.15), str(points[number]), ink, small, 'rt')
  if side['serving']:
    ball = tennis_ball(round(high * 0.29))
    img.paste(ball, (round(x - ball.width * 1.45), round(middle - ball.height / 2)), ball)
    x -= round(ball.width * 1.6)
  start = left + 34
  if side['flag']:
    flag = og_cards._flag(side['flag'], round(high * 0.62))
    img.paste(flag, (start, round(middle - flag.height / 2)), flag)
    start += flag.width + 20
  size = round(high * 0.52)
  name, font = og_image._fit(
    draw, og_image._caps(side['name']), 'bold', size, x - start - 14, round(high * 0.28)
  )
  draw.text((start, middle), name, GRAY_6 if side['won'] is False else WHITE, font, 'lm')


###############################################################################
# The two pictures of the link
###############################################################################
CAMERA = live_stage.Camera(25, 8.2, 14, 1500, WIDTH / 2, 262)  # nearer and lower down
EDGES = 44  # what is left free on every side
SEAT = 60  # pixels from one seat of the stand to the next


@functools.lru_cache(maxsize=2)
def _stadium(name):
  """The empty court of that name (og_courts.COURTS)."""
  court = COURTS[name]
  img = ground(CAMERA, CAMERA.court(), (WIDTH, HEIGHT), court)
  draw = ImageDraw.Draw(img)
  for row in range(3):
    for x, y in _seats(row):
      draw.rounded_rectangle([x + 9, y + 19, x + SEAT - 9, y + SEAT - 6], 7, court.seats)
  return lit(img, (WIDTH / 2, 330), dark=court.night)


def _seats(row, many=21):
  """The corners of the seats of a row, the ones in the middle first."""
  front = CAMERA.place(0, live_stage.BACK_WALL, live_stage.WALL)[1]
  order = sorted(range(many), key=lambda seat: (abs(seat - many // 2), seat))
  return [(WIDTH / 2 + (seat - many / 2) * SEAT, front - (row + 1) * SEAT + 6) for seat in order]


def _full_house(name):
  img = _stadium(name).copy()
  crowd(img, [(x + 5, y + 4) for row in range(3) for x, y in _seats(row)[:17]], SEAT - 10, 47)
  if name == FINALS:
    beams(img, HEIGHT)
  return img


def poster(sides, title, name, address, demo=False):
  """While they play: who against whom, and where to watch. title: of a tournament. name: of
  the court."""
  img = _full_house(name)
  put(img, og_image._logo(72), EDGES, 36, shade=60, drop=6, blur=10)
  what = ('VIRTUAL', VIOLET_7) if demo else ('LIVE', RED_8)
  sign(img, *what, WIDTH - EDGES, 36, 72, blinks=True)
  if title:
    draw = ImageDraw.Draw(img)
    title, font = og_image._fit(draw, og_image._caps(title), 'bold', 32, 660, 22)
    wide = round(draw.textlength(title, font)) + 52
    back = plate((wide, 60), 15, COURTS[name].paper)
    put(img, back, (WIDTH - wide) / 2, 42, shade=60, drop=6, blur=10)
    draw.text((WIDTH / 2, 72), title, WHITE, font, 'mm')
  for number, side in enumerate(sides):
    spot = WIDTH / 2 + (266 if number else -266), 474
    figure(img, spot, 290, side, number, left=bool(number), flag=True)
  way_in(img, COURTS[name], address, WIDTH / 2, HEIGHT - 26)
  return og_image.jpeg(img)


def final_score(sides, columns, title, name, address, crowned=False):
  """When it is over: whoever won and the score. crowned: they have won the Finals."""
  court = COURTS[name]
  img = _full_house(name)
  winner = next((number for number, side in enumerate(sides) if side['won']), None)
  left = EDGES + 6
  if winner is not None:
    left = 468
    confetti(img, (WIDTH, HEIGHT), HEIGHT)
    span = 24, left - 14
    figure(img, (292, 512), 270, sides[winner], winner, LIME_4, left=True, span=span)
    if crowned:
      put(img, crown(150), 292 - 75, 226 - 112, shade=90, drop=6, blur=10)
  put(img, og_image._logo(72), EDGES, 36, shade=60, drop=6, blur=10)
  sign(img, 'FINAL SCORE', court.paper, WIDTH - EDGES, 36, 72)
  right = WIDTH - EDGES - 6
  scoreboard(img, court, left, right, HEIGHT - 86, sides, columns, title, row=122)
  way_in(img, court, address, (left + right) / 2, HEIGHT - 26, 'Full match')
  return og_image.jpeg(img)
