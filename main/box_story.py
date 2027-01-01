"""The story of a pass: tall, 1080x1920, for the Instagram of whoever is in a box (control/box.py).
It is the photo that everybody takes who works at a tournament: their pass, held up in front of
the court, which is out of focus. The pass is the one of /box/ (macro/box_pass.html), and it hangs
from a strap with the address of the site on it.

What matters is between SAFE_TOP and SAFE_BOTTOM, as on the other stories (live_story.py). Nothing
here knows about people: control/box.py hands in the names and the words, in the language of
whoever looks.
"""

import functools
import math
import os

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFilter

import clubs
import live_story
import og_image
import og_live
import og_scenes
from live_story import HEIGHT
from live_story import PAD
from live_story import SAFE_BOTTOM
from live_story import WIDTH
from og_cards import _flag
from og_cards import GRAY_1
from og_cards import GRAY_5
from og_cards import LIME_5
from og_image import _fit
from og_image import _font
from og_live import plate
from og_live import put
from og_scenes import GRAY_2
from og_scenes import GRAY_3
from og_scenes import GRAY_4
from og_scenes import GRAY_6
from og_scenes import GRAY_9
from og_scenes import LIME_4
from og_scenes import RED_7
from og_scenes import TEAL_7
from og_scenes import WHITE
from og_scenes import mix

S = 2  # the pass is drawn at twice its size, so that it is smooth once it leans
WIDE, TALL = 640, 1160  # the pass
ROOM = 80  # around it, for it to lean in
EDGE = 36  # from its side to what is on it
LEAN = -2.6  # degrees
CLIP = WIDTH / 2, 296  # where it hangs from
FACES = 3  # of their players, as many as there is room for
# What og/pages/box-icons.png has, one next to the other: where the pass lets them in, and the
# icons of teams.ROLES.
ICONS = (
  'people-fill',
  'cup-straw',
  'clipboard2-check',
  'clipboard2-plus',
  'megaphone',
  'person-arms-up',
  'arrow-left-right',
  'stopwatch',
  'tools',
  'briefcase',
  'mic',
  'person-badge',
  'life-preserver',
)


###############################################################################
# What is behind it
###############################################################################
@functools.lru_cache(maxsize=1)
def _behind(sport, court, words):
  """Out of focus: the court of the season with a full stand, or the scene of another club."""
  if sport == clubs.TENNIS:
    img = live_story._court(court, words).copy()
    seats = [spot for row in range(live_story.LOW) for spot in live_story._seats(row, 17)]
    og_live.crowd(img, [(x + 5, y + 4) for x, y in seats], live_story.SEAT - 10, len(seats))
  else:
    scene = og_scenes.background(sport).convert('RGB')
    wide = scene.height * WIDTH / HEIGHT
    middle = og_scenes.SQUARE_X.get(sport, og_scenes.TILES[sport][0])
    left = min(middle - wide / 2, scene.width - wide)
    img = scene.resize((WIDTH, HEIGHT), Image.BICUBIC, box=(left, 0, left + wide, scene.height))
  img = img.filter(ImageFilter.GaussianBlur(11))
  # Darker at the bottom, where the words are.
  shade = Image.linear_gradient('L').resize((WIDTH, 760))
  img.paste(GRAY_9, (0, HEIGHT - 760), shade.point(lambda v: v * 3 // 5))
  return img


###############################################################################
# The pass
###############################################################################
def _icon(name, size, colour):
  with Image.open(os.path.join(og_image.ASSETS, 'pages', 'box-icons.png')) as row:
    left = ICONS.index(name) * row.height
    shape = row.crop((left, 0, left + row.height, row.height)).resize((size, size), Image.LANCZOS)
  img = Image.new('RGBA', shape.size, (*colour, 0))
  img.putalpha(shape)
  return img


def _strap(img, words):
  """Its two ends, from the top of the picture to the clip. The one at the back is darker."""
  turn = math.radians(LEAN)
  top = CLIP[0] - math.tan(turn) * CLIP[1], -30
  for side, light, dark in ((-1, LIME_4, og_scenes.LIME_7), (1, LIME_5, LIME_5)):
    x, y = top[0] + side * 128 - CLIP[0], top[1] - CLIP[1]
    long, high = round(math.hypot(x, y)), 48
    band = Image.new('RGBA', (long * S, high * S), dark)
    draw = ImageDraw.Draw(band)
    draw.rectangle([0, 5 * S, band.width, (high - 5) * S], light)
    font = _font('bold', 23 * S)
    step = draw.textlength(words, font) + 26 * S
    for n in range(int(band.width // step) + 1):
      ink = mix(light, GRAY_9, 0.78)
      draw.text((14 * S + n * step, band.height / 2), words, ink, font, 'lm')
    # The words go up on the left end and come down on the right one.
    angle = math.degrees(math.atan2(-y, x)) if side > 0 else math.degrees(math.atan2(y, -x))
    band = band.rotate(angle, Image.BICUBIC, expand=True)
    band = band.resize((band.width // S, band.height // S), Image.LANCZOS)
    middle = CLIP[0] + x / 2, CLIP[1] + y / 2
    put(img, band, middle[0] - band.width / 2, middle[1] - band.height / 2, 70, 8, 10)


def _pass(who, job, year, brand):
  """The pass on its own, S times as big and with ROOM around it."""
  paper = Image.new('RGBA', ((WIDE + 2 * ROOM) * S, (TALL + 2 * ROOM) * S), (*WHITE, 0))
  draw = ImageDraw.Draw(paper)
  left, top, right, bottom = (v * S for v in (ROOM, ROOM, ROOM + WIDE, ROOM + TALL))
  mid, edge = (left + right) // 2, EDGE * S
  draw.rounded_rectangle([left, top, right - 1, bottom - 1], 42 * S, WHITE)

  paper.alpha_composite(og_image._logo(52 * S), (left + edge, top + 76 * S))
  y = top + 102 * S
  draw.text((left + edge + 66 * S, y), brand, GRAY_9, _font('bold', 32 * S), 'lm')
  draw.text((right - edge, y), str(year), GRAY_6, _font('bold', 32 * S), 'rm')

  side, up = WIDE - 2 * EDGE, 146
  face = og_image.avatar(side, who['photo'], who['name'], 34)  # no photo is any bigger
  paper.alpha_composite(
    face.resize((side * S, side * S), Image.BICUBIC), (left + edge, top + up * S)
  )
  flag = _flag(who['flag'], 116 * S)
  spot = right - edge - flag.width + 14 * S, top + (up + side + 18) * S - flag.height
  rim = 7 * S
  frame = [spot[0] - rim, spot[1] - rim, spot[0] + flag.width + rim, spot[1] + flag.height + rim]
  draw.rounded_rectangle(frame, 20 * S, WHITE)
  paper.alpha_composite(flag, spot)

  *first, last = og_image.said('bold', who['name']).split() or ['?']
  y = top + (up + side + 46) * S
  room = right - left - 2 * edge
  text, font = _fit(draw, ' '.join(first), 'medium', 34 * S, room - 130 * S, 22 * S)
  draw.text((left + edge, y), text, GRAY_9, font, 'lm')
  text, font = _fit(draw, og_image._caps(last), 'bold', 66 * S, room, 28 * S)
  draw.text((left + edge - 2 * S, y + 54 * S), text, GRAY_9, font, 'lm')
  y += 112 * S
  paper.alpha_composite(_icon(job['icon'], 34 * S, TEAL_7), (left + edge, y - 17 * S))
  text, font = _fit(draw, job['role'], 'bold', 34 * S, room - 46 * S, 22 * S)
  draw.text((left + edge + 46 * S, y), text, GRAY_9, font, 'lm')
  draw.text((left + edge, y + 40 * S), job['sport'], GRAY_6, _font('medium', 27 * S), 'lm')

  low = bottom - 112 * S
  draw.rectangle([left, low - 104 * S, right - 1, low], LIME_4)
  draw.text((mid, low - 51 * S), 'B O X', GRAY_9, _font('bold', 84 * S), 'mm')
  _zones(paper, draw, (left, low, right, bottom), job['zones'], job['plays'])
  return _hung(paper, mid, top)


def _zones(paper, draw, box, names, plays):
  """Where it lets them in: the stand and the bar, and only a member on the court."""
  left, top, right, bottom = box
  wide = (right - left) / len(names)
  for n, name in enumerate(names):
    x, y, shut = left + wide * (n + 0.5), top + 40 * S, n == 2 and not plays
    if shut:
      # The last corner of the pass is round.
      ground = Image.new('RGBA', (round(wide), bottom - top), GRAY_1)
      corner = paper.getchannel('A').crop((right - ground.width, top, right, bottom))
      paper.paste(ground, (right - ground.width, top), corner)
    if n:
      draw.line([left + wide * n, top, left + wide * n, bottom], GRAY_3, S)
    if n < 2:
      icon = _icon(ICONS[n], 40 * S, TEAL_7)
      paper.alpha_composite(icon, (round(x - icon.width / 2), y - icon.height // 2))
    else:
      _court_from_above(draw, x, y, 2.2 * S, GRAY_5 if shut else TEAL_7)
    if shut:
      draw.line([x - 34 * S, y + 20 * S, x + 34 * S, y - 20 * S], RED_7, 5 * S)
    text, font = _fit(draw, name, 'bold', 23 * S, wide - 16 * S, 15 * S)
    draw.text((x, y + 42 * S), text, GRAY_6 if shut else GRAY_9, font, 'mm')


def _court_from_above(draw, x, y, unit, colour):
  """The one of macro/box_pass.html: its lines, out of 26 by 18."""
  for x1, y1, x2, y2 in (
    (1, 1, 25, 1),
    (1, 17, 25, 17),
    (1, 1, 1, 17),
    (25, 1, 25, 17),
    (1, 4, 25, 4),
    (1, 14, 25, 14),
    (13, 1, 13, 17),
    (7, 4, 7, 14),
    (19, 4, 19, 14),
    (7, 9, 19, 9),
  ):
    spots = [(x + (a - 13) * unit, y + (b - 9) * unit) for a, b in ((x1, y1), (x2, y2))]
    draw.line(spots, colour, round(1.5 * unit))


def _hung(paper, mid, top):
  """The hole with the clip through it, and a little light on the plastic."""
  shine = Image.new('L', paper.size, 0)
  draw = ImageDraw.Draw(shine)
  for x, wide, bright in ((250, 120, 34), (410, 36, 26)):
    x, wide, slant = x * S, wide * S, 420 * S
    ends = [(x + slant, 0), (x + slant + wide, 0), (x + wide - slant, paper.height)]
    draw.polygon([*ends, (x - slant, paper.height)], bright)
  shape = paper.getchannel('A')
  paper.paste((*WHITE, 255), (0, 0), shine)
  ImageDraw.Draw(shape).rounded_rectangle(
    [mid - 70 * S, top + 24 * S, mid + 70 * S, top + 48 * S], 12 * S, 0
  )
  paper.putalpha(shape)
  clip = Image.new('RGBA', (52 * S, 76 * S), GRAY_5)
  shade = ImageDraw.Draw(clip)
  for y in range(clip.height):
    near = abs(y / clip.height - 0.4)
    shade.line([0, y, clip.width, y], mix(GRAY_2, GRAY_6, min(1, near * 1.6)))
  clip.putalpha(og_live.plate(clip.size, 12 * S, WHITE).getchannel('A'))
  paper.alpha_composite(clip, (mid - clip.width // 2, top - 38 * S))
  return paper


###############################################################################
# The picture
###############################################################################
def held_up(who, job, court, year, below, players=(), brand='', address=''):
  """JPEG bytes. who: {name, photo, flag}. job: {icon, role, sport, key: of the sport, zones:
  [the names of the three], plays: whether they go on the court too}. court: its name
  (og_courts.py). below: (what is under the pass, a small line). players: [(photo, name)] of
  whoever they work for; with nobody the first one is a sign that hangs from the pass."""
  img = _behind(job['key'], court, brand.upper()).copy()
  _strap(img, address)
  paper = _pass(who, job, year, brand)
  hole = paper.width / 2, (ROOM + 10) * S
  paper = paper.rotate(-LEAN, Image.BILINEAR, center=hole)
  paper = paper.resize((paper.width // S, paper.height // S), Image.LANCZOS)
  put(img, paper, CLIP[0] - paper.width / 2, CLIP[1] - ROOM - 10, 120, 34, 38)
  (_team if players else _sign)(img, *below, players)
  return og_image.jpeg(img)


def _team(img, title, line, players):
  """Whoever they work for, on a plate under the pass."""
  high, size, faces = 128, 88, players[:FACES]
  before = 20 + len(faces) * (size + 12) + 10
  draw = ImageDraw.Draw(img)
  room = WIDTH - 2 * (PAD - 6) - before - 34
  title = _fit(draw, og_image.said('bold', title), 'bold', 40, room, 26)
  line = _fit(draw, line, 'medium', 28, room, 20)
  wide = before + round(max(draw.textlength(*title), draw.textlength(*line))) + 34
  left, top = (WIDTH - wide) // 2, SAFE_BOTTOM - high
  put(img, plate((wide, high), 28, (*GRAY_9, 240)), left, top, 90, 10, 18)
  for n, (photo, name) in enumerate(faces):
    face = og_image.avatar(size, photo, name, 20)
    img.paste(face, (left + 20 + n * (size + 12), top + 20), face)
  for (text, font), y, ink in ((title, 46, WHITE), (line, 90, GRAY_4)):
    draw.text((left + before, top + y), text, ink, font, 'lm')


def _sign(img, title, line, _players):
  """Nobody has hired them, so it hangs from the pass, with the small print of today."""
  draw = ImageDraw.Draw(img)
  text, font = _fit(draw, title, 'bold', 62, 620, 36)
  wide = round(draw.textlength(text, font)) + 76
  board = Image.new('RGBA', ((wide + 40) * S, 160 * S), (*LIME_4, 0))
  board.alpha_composite(plate((wide * S, 112 * S), 24 * S, LIME_4), (20 * S, 24 * S))
  spot = board.width / 2, 80 * S
  ImageDraw.Draw(board).text(spot, text, GRAY_9, _font('bold', font.size * S), 'mm')
  board = board.rotate(2.4, Image.BICUBIC).resize((wide + 40, 160), Image.LANCZOS)
  put(img, board, (WIDTH - board.width) / 2 + 34, 1432, 110, 12, 16)
  text, font = _fit(draw, line, 'bold', 38, WIDTH - 2 * PAD, 26)
  _shadowed(img, (WIDTH / 2, SAFE_BOTTOM - 24), text, font)


def _shadowed(img, spot, text, font):
  """White words that can be read on any court."""
  shade = Image.new('L', (WIDTH, 100), 0)
  ImageDraw.Draw(shade).text((spot[0], 52), text, 190, font, 'mm')
  img.paste(GRAY_9, (0, round(spot[1]) - 50), shade.filter(ImageFilter.GaussianBlur(6)))
  ImageDraw.Draw(img).text(spot, text, WHITE, font, 'mm')
