"""The story picture of a live match: tall, 1080x1920, for the Instagram and Facebook of
whoever is watching. The broadcast (live_stage.py) turned upright: the same court with a
camera that stands higher, the two at its ends, the ball on its way and the scoreboard
of that moment. When it is over the winner is in front, with the numbers of the match.

What matters is between SAFE_TOP and SAFE_BOTTOM: a story has the app's own buttons
over the rest, and a post of 4:5 or 3:4 cuts it off, so one picture is good for all.
Nothing here knows about matches: control/live.py hands in the names, the numbers and
the lines, in the reader's language. og_live.py has the picture of the link, and what
both are made of.
"""

import functools
import os

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFilter

import live_stage
import og_image
import og_live
from og_courts import COURTS
from og_image import _fit
from og_image import _font
from og_live import BLACK
from og_live import RED_8
from og_live import VIOLET_7
from og_live import plate
from og_live import put
from og_scenes import GRAY_9
from og_scenes import LIME_4
from og_scenes import WHITE
from og_scenes import YELLOW_4
from og_scenes import mix
from seasons import FINALS

WIDTH, HEIGHT = 1080, 1920
SAFE_TOP, SAFE_BOTTOM = 285, 1635
PAD = 60
CAMERA = live_stage.Camera(35.1, 18, 40, 2350, WIDTH / 2, 1410)
GRAY_4 = (206, 212, 218)  # oc-gray-4
ORANGE_3 = (255, 192, 120)  # oc-orange-3
ORANGE_4 = (255, 169, 77)  # oc-orange-4
ORANGE_6 = (253, 126, 20)  # oc-orange-6
RED_7 = (240, 62, 62)  # oc-red-7

SEAT, ROWS = 62, 7  # the stand: pixels from one seat to the next, and its rows
LOW = 3  # the rows that it has when there is a city behind it
STAKES = {'break': (ORANGE_6, GRAY_9), 'set': (YELLOW_4, GRAY_9), 'match': (RED_7, WHITE)}
BOARD = SAFE_BOTTOM - 60  # where the last plate ends, with the way in over its edge
HIGH = 270  # how high the scoreboard is
LINE = 58  # and one of the numbers of a match that is over


###############################################################################
# The court and its stand
###############################################################################
@functools.lru_cache(maxsize=1)
def _court(name, words):
  """The empty court of that name (og_courts.COURTS), with nobody in the stand and those words
  on its boards. One is kept: they are 6 MB each."""
  court = COURTS[name]
  img = og_live.ground(CAMERA, CAMERA.court(), (WIDTH, HEIGHT), court)
  draw = ImageDraw.Draw(img)
  for row in range(ROWS):
    for x, y in _seats(row):
      box = [x + 9, y + 20, x + SEAT - 9, y + SEAT - 6]
      draw.rounded_rectangle(box, 7, mix(court.seats, GRAY_9, row / ROWS))
  img = og_live.lit(img, (WIDTH / 2, 940), dark=court.night)
  if court.view:
    view = Image.open(os.path.join(og_image.ASSETS, 'courts', name + '.webp'))
    img.paste(view, ((WIDTH - view.width) // 2, 0))
  _, foot, meter = CAMERA.place(0, live_stage.BACK_WALL)
  draw = ImageDraw.Draw(img)
  words, font = _fit(draw, words, 'bold', 28, 250, 18)
  for x in (226, WIDTH - 226):
    draw.text((x, foot - live_stage.WALL * meter / 2 - 3), words, GRAY_4, font, 'mm')
  return img


def _seats(row, many=19):
  """The corners of the seats of a row, the ones in the middle first."""
  front = CAMERA.place(0, live_stage.BACK_WALL, live_stage.WALL)[1]
  order = sorted(range(many), key=lambda seat: (abs(seat - many // 2), seat))
  return [(WIDTH / 2 + (seat - many / 2) * SEAT, front - (row + 1) * SEAT + 6) for seat in order]


def _open(where, people, sign, colour, blinks=False, falls=0, crowned=False):
  """The court with whoever watches, the potato on the left and the sign on the right.
  falls: how far down there is confetti. The crown of the Finals is over it all, until
  somebody has got it (crowned)."""
  img = _court(*where).copy()
  if COURTS[where[0]].view:
    seats = [spot for row in range(LOW) for spot in _seats(row, 17)]
  else:
    seats = [spot for row in range(3) for spot in _seats(row, 13)]
    seats += [spot for row in range(3, ROWS - 1) for spot in _seats(row, 17)]
  og_live.crowd(img, [(x + 5, y + 4) for x, y in seats], SEAT - 10, people)
  if where[0] == FINALS:
    og_live.beams(img, 1500)
    if not crowned:
      put(img, og_live.crown(130), 455, 52, shade=90, drop=4, blur=12)
  if falls:
    og_live.confetti(img, (WIDTH, HEIGHT), falls)
  put(img, og_image._logo(70), PAD, SAFE_TOP + 13, shade=60, drop=6, blur=10)
  og_live.sign(img, sign, colour, WIDTH - PAD, SAFE_TOP + 13, blinks=blinks)
  return img


###############################################################################
# The two pictures
###############################################################################
def live(sides, columns, title, clock, stake, where, people, address, demo=False):
  """The match as it is now, as JPEG bytes. sides: [{name, photo, flag, serving, points,
  won}], the first one at the far end. stake: (break, set or match, whose, its words) when
  the next point can be one. where: the name of the court and what its boards say. people:
  how many watch."""
  sign = ('VIRTUAL', VIOLET_7) if demo else ('LIVE', RED_8)
  court = COURTS[where[0]]
  img = _open(where, people, *sign, blinks=True)
  first = not sides[1]['serving']  # who has just served
  far, near = CAMERA.place(-1.1, 12.4), CAMERA.place(1.7, -9.3)
  og_live.figure(img, far[:2], 214, sides[0], 0, LIME_4 if first else WHITE)
  if first:
    og_live.flight(img, _serve(far, 214, (790, 540), (752, 772), (0.7, 1.05)), 25)
  og_live.figure(img, near[:2], 300, sides[1], 1, WHITE if first else LIME_4)
  if not first:
    og_live.flight(img, _serve(near, 300, (770, 620), (446, 690), (1.3, 0.8)), 25)
  whose = stake and stake[1]
  right = WIDTH - PAD
  top = og_live.scoreboard(img, court, PAD, right, BOARD, sides, columns, title, clock, whose)
  if stake:
    fill, ink = STAKES[stake[0]]
    draw = ImageDraw.Draw(img)
    font = _font('bold', 32)
    wide = round(draw.textlength(stake[2], font)) + 44
    put(img, plate((wide, 60), 15, fill), PAD - 6, top - 74, shade=80, drop=8, blur=12)
    draw.text((PAD - 6 + wide / 2, top - 44), stake[2], ink, font, 'mm')
  og_live.way_in(img, court, address, WIDTH / 2, SAFE_BOTTOM)
  return og_image.jpeg(img)


def _serve(foot, size, bend, end, grows):
  """The ball on its way, from the racket of whoever stands there and over the net:
  [(x, y, how big)] on the picture."""
  start = foot[0] + 0.83 * size, foot[1] - 0.87 * size
  path = list(og_live.bent((*start, grows[0]), (*bend, sum(grows) / 2), (*end, grows[1]), 40))
  return path[2:]


def final(sides, columns, title, clock, stats, where, people, address, crowned=False):
  """The match when it is over: whoever won in front, the final score and a few numbers of
  it, stats: [(name, [side 0's, side 1's], whose is better or None)]. crowned: they have won
  the Finals."""
  bottom = BOARD - (LINE * len(stats) + 34 if stats else 0)
  foot = bottom - HIGH - 46
  winner = next((number for number, side in enumerate(sides) if side['won']), None)
  court = COURTS[where[0]]
  falls = 0 if winner is None else foot
  img = _open(where, people, 'FINAL SCORE', court.paper, falls=falls, crowned=crowned)
  if stats:
    _numbers(img, court, stats)
  if winner is None:
    for number, x, span in ((0, 368, (PAD, 536)), (1, 712, (544, WIDTH - PAD))):
      og_live.figure(img, (x, foot), 310, sides[number], number, left=number == 0, span=span)
  else:
    other = 1 - winner
    size = min(380, round((foot - 590) / 1.06))
    # The other one is a step behind, with their name where the winner ends.
    back, span = (740, foot - 106), (446 + size / 2, WIDTH - PAD)
    og_live.figure(img, back, round(size * 0.62), sides[other], other, span=span)
    og_live.figure(img, (440, foot), size, sides[winner], winner, LIME_4, left=True)
    if crowned:
      hat = og_live.crown(round(size * 0.42))
      top = foot - 1.06 * size - 0.56 * hat.height
      put(img, hat, 440 - hat.width / 2, top, shade=90, drop=6, blur=12)
    _shout(img, 'GAME, SET & MATCH', 545)
  og_live.scoreboard(img, court, PAD, WIDTH - PAD, bottom, sides, columns, title, clock)
  og_live.way_in(img, court, address, WIDTH / 2, SAFE_BOTTOM, 'Full match')
  return og_image.jpeg(img)


def _shout(img, words, y):
  draw = ImageDraw.Draw(img)
  words, font = _fit(draw, words, 'bold', 84, WIDTH - 2 * PAD, 40)
  shadow = Image.new('L', (WIDTH, 200), 0)
  ImageDraw.Draw(shadow).text((WIDTH / 2, 106), words, 170, font, 'mm')
  img.paste(BLACK, (0, round(y) - 100), shadow.filter(ImageFilter.GaussianBlur(9)))
  draw.text((WIDTH / 2, y), words, WHITE, font, 'mm')


def _numbers(img, court, stats):
  """A few numbers of the match, as the tour has them: what each of the two did, with the
  name of it between them."""
  high = LINE * len(stats) + 20
  top = BOARD - high
  put(img, plate((WIDTH - 2 * PAD + 12, high), 22, (*court.paper, 246)), PAD - 6, top)
  draw = ImageDraw.Draw(img)
  for number, (name, values, best) in enumerate(stats):
    y = top + 10 + LINE * (number + 0.5)
    text, font = _fit(draw, name, 'medium', 30, WIDTH - 2 * PAD - 300, 22)
    draw.text((WIDTH / 2, y), text, GRAY_4, font, 'mm')
    for side, (x, anchor) in enumerate(((PAD + 24, 'lm'), (WIDTH - PAD - 24, 'rm'))):
      ink = court.lit if best == side else WHITE
      draw.text((x, y), values[side], ink, _font('bold', 36), anchor)
