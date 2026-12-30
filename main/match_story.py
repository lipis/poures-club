"""The story picture of a match: tall, 1080x1920 (9:16), the size of an Instagram story.
It's the front page of "Η Πατάτα", the club's own newspaper (Lipis, 2026-12-28), lying on
the court: a headline from how the match went (headlines.py), its photos (match_photos.py),
the score, and what the two told the press (press.py). What there is lays out the page:

  one photo that lies down, or more of them: over the scoreboard, as on TV
  one that stands up: next to the court from above, with the two on its ends and the
    score hung on its net
  none: the two of them are the photo, on both sides of the net

Under its name the page says what the match was for:

  a Slam and its stage: a night session, with the court lit in the dark, and the winner in
    the gold of the seeds
  a day with more people on the court: its tournament
  a bet (bets.py): the food and the sets that each of the two still needs, or who won it. A
    piece of that food is on the court, next to the ball

The final of a Slam and the match that settles a bet are a special edition, with a stamp.

Drawn on request like the share images and with their tools (og_image.py). Nothing here
knows about matches, Slams or bets: control/match.py hands in the names and the lines,
already in the reader's language.

Instagram lays its own buttons over the top and the bottom of a story, and cuts a post to
4:5. The page is between TOP and BOTTOM, so one picture is good for both. The stories of the
year and of the runs, which are only stories, stay between SAFE_TOP and SAFE_BOTTOM.
"""

import functools
import io
import itertools
import math
import random

from PIL import Image
from PIL import ImageChops
from PIL import ImageDraw
from PIL import ImageFilter
from PIL import ImageOps

import og_image
import slam_poster
from og_image import _caps
from og_image import _fit
from og_image import _font
from og_scenes import BLUE_9
from og_scenes import GRAY_4
from og_scenes import GRAY_6
from og_scenes import GRAY_7
from og_scenes import GRAY_8
from og_scenes import mix

WIDTH, HEIGHT = 1080, 1920
SAFE_TOP, SAFE_BOTTOM = 250, 1700
TOP, BOTTOM = 285, 1635
PAD = 64

WHITE = (255, 255, 255)  # oc-white
BLACK = (0, 0, 0)  # oc-black
DARK = (33, 37, 41)  # oc-gray-9
LIME = (169, 227, 75)  # oc-lime-4: the ball, and the winner
GOLD = slam_poster.SEED  # the winner of a Slam's match
RED = (224, 49, 49)  # oc-red-8
QUIET = GRAY_4
LINE = (255, 255, 255, 235)
NIGHT = mix(BLUE_9, BLACK, 0.74)
PAPER = mix((241, 243, 245), (255, 249, 219), 0.4)  # oc-gray-1 with oc-yellow-0

# surface: (the court, the ground around it)
SURFACES = {
  'clay': ((247, 103, 7), (217, 72, 15)),  # oc-orange-7, oc-orange-9
  'hard': ((28, 126, 214), (24, 100, 171)),  # oc-blue-7, oc-blue-9
  'grass': ((55, 178, 77), (43, 138, 62)),  # oc-green-7, oc-green-9
}

# A court is 23.77 m long and 10.97 m wide with the doubles alleys (1.37 m
# each); the service lines are 6.40 m from the net.
LENGTH, BREADTH, ALLEY, SERVICE = 23.77, 10.97, 1.37, 6.40
FAR, NEAR = 372, 1572  # the two baselines
STROKE = 7
POST = 46  # how far the net runs past the court
PHOTO = 250  # the size of a player's
SCORE = 92  # half the height of the score's plate

# The newspaper.
PAGE = 988, 1326
EDGE = 42  # its margin
INSIDE = PAGE[0] - 2 * EDGE
FOOT = PAGE[1] - 56  # where its last line starts
TURN = 1.2  # degrees, on the court
LEAD = 0.8  # from one line of the headline to the next, in its own size, or more: _apart()
BREATHS = ',.:;!?'
ROW = 86  # one player on the scoreboard
BOARD = 2 * ROW + 26
PRESS = 246  # what they said, under the photo
GAP = 24
PRINTS = 10  # between two photos
BALL = 168
FOOD = 250  # the piece next to it, when the match was for a bet
BAND = 62  # what the match was for, under the name of the newspaper
BET = 92


###############################################################################
# The court from above. The year in review is drawn on it too (year_story.py)
###############################################################################
def _plate(img, box, radius, fill, blur=18, drop=12, shade=70):
  """A rounded plate with a soft shadow under it."""
  left, top, right, bottom = (int(round(value)) for value in box)
  wide, high = right - left, bottom - top
  # Four times as big first, for smooth corners.
  shape = Image.new('L', (wide * 4, high * 4), 0)
  ImageDraw.Draw(shape).rounded_rectangle([0, 0, wide * 4 - 1, high * 4 - 1], radius * 4, 255)
  shape = shape.reduce(4)
  room = blur * 3  # around the plate, for the shadow to fade out in
  patch = Image.new('RGBA', (wide + room * 2, high + room * 2 + drop), (0, 0, 0, 0))
  patch.paste((0, 0, 0, shade), (room, room + drop), shape)
  patch = patch.filter(ImageFilter.GaussianBlur(blur))
  plate = Image.new('RGBA', shape.size, fill)
  plate.putalpha(shape.point(lambda v: v * fill[3] // 255))
  patch.alpha_composite(plate, (room, room))
  img.alpha_composite(patch, (left - room, top - room))


def _drop(img, figure, x, y):
  """Something that lies on the court, with its shadow."""
  room = 42
  patch = Image.new('RGBA', (figure.width + 2 * room, figure.height + 2 * room + 18), (0, 0, 0, 0))
  patch.paste((0, 0, 0, 130), (room, room + 18), figure.getchannel('A'))
  patch = patch.filter(ImageFilter.GaussianBlur(14))
  patch.alpha_composite(figure, (room, room))
  img.alpha_composite(patch, (x - room, y - room))


@functools.cache
def _ball(size):
  """A tennis ball: drawn bigger and scaled down, for a smooth edge."""
  big = size * 4
  shape = Image.new('L', (big, big), 0)
  ImageDraw.Draw(shape).ellipse([0, 0, big - 1, big - 1], fill=255)
  # The seam: the arcs of two rings that sit left and right of the ball.
  felt = Image.new('RGBA', (big, big), LIME + (255,))
  pen = ImageDraw.Draw(felt)
  reach = big * 0.62
  for x in (-big * 0.3, big * 1.3):
    pen.ellipse(
      [x - reach, big / 2 - reach, x + reach, big / 2 + reach], outline=WHITE, width=big // 11
    )
  felt.putalpha(shape)
  return felt.reduce(4)


@functools.lru_cache(maxsize=2)
def _court(surface, night):
  """The empty court of a surface with its net, by day or as a Slam's night."""
  inside, around = SURFACES.get(surface) or SURFACES['hard']
  size = (WIDTH, HEIGHT)
  top, bottom = (NIGHT, DARK) if night else (around, tuple(int(c * 0.82) for c in around))
  img = Image.composite(
    Image.new('RGB', size, bottom),
    Image.new('RGB', size, top),
    Image.linear_gradient('L').resize(size),
  ).convert('RGBA')

  scale = (NEAR - FAR) / LENGTH
  left, right = (WIDTH - BREADTH * scale) / 2, (WIDTH + BREADTH * scale) / 2
  net = (FAR + NEAR) / 2
  if night:
    # The floodlights: the ground is lit around the court.
    light = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(light).rounded_rectangle(
      [left - 70, FAR - 70, right + 70, NEAR + 70], radius=60, fill=inside + (120,)
    )
    img.alpha_composite(light.filter(ImageFilter.GaussianBlur(70)))
  draw = ImageDraw.Draw(img)
  draw.rectangle([left, FAR, right, NEAR], fill=inside)
  if surface == 'grass':
    # Mown in bands.
    band = (NEAR - FAR) / 12
    lighter = tuple(min(255, c + 14) for c in inside)
    for i in range(0, 12, 2):
      draw.rectangle([left, FAR + i * band, right, FAR + (i + 1) * band], fill=lighter)

  lines = Image.new('RGBA', size, (0, 0, 0, 0))
  pen = ImageDraw.Draw(lines)
  alley, service = ALLEY * scale, SERVICE * scale
  pen.rectangle([left, FAR, right, NEAR], outline=LINE, width=STROKE)
  for x in (left + alley, right - alley):
    pen.line([x, FAR, x, NEAR], fill=LINE, width=STROKE)
  for y in (net - service, net + service):
    pen.line([left + alley, y, right - alley, y], fill=LINE, width=STROKE)
  pen.line([WIDTH / 2, net - service, WIDTH / 2, net + service], fill=LINE, width=STROKE)
  for y in (FAR, NEAR - 22):  # the centre marks of the baselines
    pen.line([WIDTH / 2, y, WIDTH / 2, y + 22], fill=LINE, width=STROKE)
  img.alpha_composite(lines)

  shadow = Image.new('RGBA', size, (0, 0, 0, 0))
  ImageDraw.Draw(shadow).rectangle(
    [left - POST, net + 6, right + POST, net + 26], fill=(0, 0, 0, 90)
  )
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
  draw = ImageDraw.Draw(img)
  draw.rectangle([left - POST, net - 7, right + POST, net + 7], fill=DARK)
  draw.rectangle([left - POST, net - 7, right + POST, net - 3], fill=WHITE)
  for x in (left - POST, right + POST):
    draw.rounded_rectangle([x - 11, net - 16, x + 11, net + 16], radius=6, fill=DARK)
  return img


def _player(img, draw, player, top, size, accent, gap=34, room=520):
  """A player on their side: the photo, and a plate with the name and the line."""
  middle = img.width / 2
  left = int(middle - size / 2)
  border = max(6, size // 25)
  _plate(
    img,
    [left - border, top - border, left + size + border, top + size + border],
    size // 6 + border,
    (accent if player.get('won') else WHITE) + (255,),
  )
  name = player.get('name') or '?'
  img.alpha_composite(og_image.avatar(size, player.get('photo'), name), (left, top))

  text, font = _fit(draw, name, 'bold', max(30, size // 4), room, min_size=22)
  line = player.get('line') or ''
  small = _font('medium', max(24, size * 3 // 25))
  pad = round(size * 0.072)
  wide = max(draw.textlength(text, font=font), draw.textlength(line, font=small))
  y = top + size + gap
  high = font.size + (small.size + pad if line else 0) + 2 * pad + 2
  box = [middle - wide / 2 - 2 * pad, y, middle + wide / 2 + 2 * pad, y + high]
  _plate(img, box, max(14, size // 10), DARK + (235,), blur=14, drop=8, shade=60)
  draw.text((middle, y + pad + font.size * 0.5), text, font=font, fill=WHITE, anchor='mm')
  if line:
    fill = accent if player.get('won') else QUIET
    draw.text((middle, box[3] - pad - 2), line, font=small, fill=fill, anchor='mb')


def _score(img, draw, score, net, high, accent):
  """The score, hung on the net, with a ball between the two numbers."""
  middle, half = img.width / 2, high * 1.09
  box = [middle - half, net - high / 2, middle + half, net + high / 2]
  _plate(img, box, high // 6, DARK + (250,))
  big = _font('bold', round(high * 0.72))
  for sets, other, side in ((*score, -1), (*reversed(score), 1)):
    draw.text(
      (middle + side * high * 0.55, net - high * 0.02),
      str(sets),
      font=big,
      fill=accent if sets > other else WHITE,
      anchor='mm',
    )
  ball = _ball(round(high * 0.26))
  img.alpha_composite(ball, (round(middle - ball.width / 2), round(net - ball.height / 2)))


###############################################################################
# What the newspaper lies on
###############################################################################
@functools.lru_cache(maxsize=1)
def _grain():
  """The grain of a court from up close: (what is darker, what is lighter)."""
  size = WIDTH // 2, HEIGHT // 2
  noise = Image.frombytes('L', size, random.Random(7).randbytes(size[0] * size[1]))
  noise = noise.resize((WIDTH, HEIGHT), Image.BICUBIC)
  return noise.point(lambda v: max(0, 84 - v) // 3), noise.point(lambda v: max(0, v - 172) // 3)


@functools.lru_cache(maxsize=1)
def _sheet():
  """The shape of a page as it lies there. The press cuts its two ends in teeth."""
  wide, high = (2 * side for side in PAGE)
  mask = Image.new('L', (wide, high), 0)
  draw = ImageDraw.Draw(mask)
  draw.rectangle([4, 4, wide - 5, high - 5], fill=255)
  for x in range(0, wide, 26):
    for end, tip in ((0, 11), (high, high - 11)):
      draw.polygon([(x, end), (x + 26, end), (x + 13, tip)], fill=0)
  return mask.resize(PAGE, Image.LANCZOS)


def _lay(img, mask, sheet, drop, blur, shade):
  """A sheet of paper on it, in the middle, with its shadow."""
  left, top = (WIDTH - mask.width) // 2, (TOP + BOTTOM - mask.height) // 2
  # A shadow has no detail to lose: a quarter of its size will do, and is far quicker.
  shadow = Image.new('L', (WIDTH // 4, HEIGHT // 4), 0)
  small = mask.resize((mask.width // 4, mask.height // 4), Image.BILINEAR)
  shadow.paste(small.point(lambda v: v * shade // 255), (left // 4, (top + drop) // 4))
  shadow = shadow.filter(ImageFilter.GaussianBlur(blur / 4))
  img.paste(BLACK, (0, 0), shadow.resize(img.size, Image.BILINEAR))
  img.paste(sheet, (left, top), mask)


@functools.lru_cache(maxsize=1)
def _ground(surface, night):
  """A piece of the court from up close, the lines as wide as they are next to a
  newspaper, with the other pages already on it. One is kept: they are 6 MB each."""
  inside, around = SURFACES.get(surface) or SURFACES['hard']
  # Drawn twice as big, for smooth lines: the one in the middle of the court, down to the
  # baseline, and the ground behind that.
  img = Image.new('RGB', (2 * WIDTH, 2 * HEIGHT), inside)
  draw = ImageDraw.Draw(img)
  for wide, colour, points in (
    (256, WHITE, [(1496, -40), (1836, 3180)]),
    (900, around, [(-100, 3870), (2260, 3630)]),
    (256, WHITE, [(-100, 3424), (2260, 3184)]),
  ):
    draw.line(points, fill=colour, width=wide)
  img = img.resize((WIDTH, HEIGHT), Image.BOX)
  if night:
    # The floodlights reach the page, and not much further.
    dark = Image.new('L', (WIDTH // 8, HEIGHT // 8), 232)
    ImageDraw.Draw(dark).ellipse([-12, 24, 147, 216], fill=60)
    img.paste(NIGHT, (0, 0), dark.filter(ImageFilter.GaussianBlur(20)).resize(img.size))
  else:
    dark = Image.linear_gradient('L').resize(img.size).point(lambda v: v * 50 // 255)
    img.paste(BLACK, (0, 0), dark)
  for shade, grain in zip((BLACK, WHITE), _grain()):
    img.paste(shade, (0, 0), grain)
  mask = _sheet().rotate(TURN - 1.5, Image.BICUBIC, True)
  _lay(img, mask, mix(PAPER, DARK, 0.1), 20, 30, 140)
  return img


###############################################################################
# What is on the page
###############################################################################
def _ends(words, end):
  """How well a line of the headline ends before that word: best where the sentence takes a
  breath, not right after that, not with an article or a number, which belong to the next
  word, and never between a name and its initial."""
  word, after = words[end - 1], words[end]
  if len(after) == 2 and after[-1] == '.':
    return 0.5
  if word[-1] in BREATHS:
    return 1.1
  if len(word) < 4 or word.isdigit():
    return 0.75
  return 0.85 if end > 1 and words[end - 2][-1] in BREATHS else 1


def _apart(over, under):
  """How far a line of the headline is from the one over it, in its own size: close, as they
  are all capitals, and as much more as it takes for a comma or an accent not to touch."""
  font, rows = _font('news', 100), []
  for text in (over, under):
    row = Image.new('L', (round(font.getlength(text)) + 20, 160))
    ImageDraw.Draw(row).text((10, 110), text, font=font, fill=255, anchor='ls')
    rows.append(row)
  far = LEAD
  for x in range(0, min(row.width for row in rows), 10):
    above, below = (row.crop((x - 5, 0, x + 15, row.height)).getbbox() for row in rows)
    if above and below:
      far = max(far, (above[3] - below[1]) / 100 + 0.05)
  return far


def _headline(draw, words, high):
  """([(the first word, the one after the last) of each line], the font, how far a line is
  from the next one): as big as they get in that room, on four lines at most, and rather a
  bit smaller than with one line much shorter than the others, above all between two of
  them."""
  font = _font('news', 100)
  long = {
    (start, end): draw.textlength(' '.join(words[start:end]), font=font)
    for start, end in itertools.combinations(range(len(words) + 1), 2)
  }
  best = None
  for lines in range(1, min(4, len(words)) + 1):
    for cuts in itertools.combinations(range(1, len(words)), lines - 1):
      spans = list(itertools.pairwise([0, *cuts, len(words)]))
      longest = max(long[span] for span in spans)
      size = min(200, 100 * INSIDE / longest, high / lines / LEAD)
      full = sum(long[span] for span in spans) / lines / longest
      hole = any(long[span] < 0.45 * longest for span in spans[1:-1])
      worth = size * math.sqrt(full) * (0.7 if hole else 1)
      worth *= math.prod(_ends(words, end) for _, end in spans[:-1])
      if not best or worth > best[0]:
        best = worth, size, spans
  _, size, spans = best
  rows = [' '.join(words[start:end]) for start, end in spans]
  lead = max([LEAD, *(_apart(over, under) for over, under in itertools.pairwise(rows))])
  size = int(min(size, high / len(rows) / lead))
  return spans, _font('news', size), size * lead


def _head(draw, text, top, high, star, marker):
  """The headline, with a marker over the name of its star. Returns where it ends."""
  words, name = _caps(text).split(), _caps(star).split()
  lines, font, lead = _headline(draw, words, high)
  long = lambda start, end: draw.textlength(' '.join(words[start:end]), font=font)
  # Where the name is, also when a comma or a full stop is stuck to it.
  first = next(
    (
      number
      for number in range(len(words) if name else 0)
      if ' '.join(words[number : number + len(name)]).rstrip(',.:;!') == ' '.join(name).rstrip('.')
    ),
    len(words),
  )
  size = font.size
  # An accent over the first line needs its own room.
  line, y = ' '.join(words[: lines[0][1]]), top + lead / 2
  top += max(0, top - 6 - draw.textbbox((EDGE, y), line, font=font, anchor='lm')[1])
  middles = [top + (number + 0.5) * lead for number in range(len(lines))]
  for y, (start, end) in zip(middles, lines):
    of, to = max(start, first), min(end, first + len(name))
    if of < to:
      near = EDGE + long(start, of) + (draw.textlength(' ', font=font) if of > start else 0)
      far = near + draw.textlength(' '.join(words[of:to]).rstrip(',.:;!'), font=font)
      # By hand, so none of its sides is straight.
      stroke = [(near - 8, y - size * 0.32), (far + 10, y - size * 0.4)]
      stroke += [(far + 6, y + size * 0.35), (near - 12, y + size * 0.4)]
      draw.polygon(stroke, fill=marker)
  for y, (start, end) in zip(middles, lines):
    draw.text((EDGE, y), ' '.join(words[start:end]), font=font, fill=DARK, anchor='lm')
  return round(top + len(lines) * lead)


###############################################################################
# Its photos
###############################################################################
def _cut(photo, size):
  """The photo in that size. Faces are over the middle of a photo, more so when it stands
  up."""
  middle = 0.42 if photo.width > photo.height else 0.18
  return ImageOps.fit(photo, size, Image.LANCZOS, centering=(0.5, middle))


def _shapes(photos):
  return [photo.width / photo.height for photo in photos]


def _whole(row, shapes):
  """How high a row of photos is, as wide as the page, when nothing of them is cut."""
  return (INSIDE - PRINTS * (len(row) - 1)) / sum(shapes[number] for number in row)


def _rows(photos, room):
  """The photos over the scoreboard, in the rows that show the most of them: (how much
  that is, the rows, how high they are). Only their top and their bottom is ever cut."""
  shapes, many = _shapes(photos), len(photos)
  ways = []
  for cuts in itertools.chain.from_iterable(
    itertools.combinations(range(1, many), count) for count in range(many)
  ):
    rows = [range(*span) for span in itertools.pairwise([0, *cuts, many])]
    whole = sum(_whole(row, shapes) for row in rows) + PRINTS * len(cuts)
    high = min(room, whole)
    ways.append((high / whole * high * INSIDE, rows, round(high)))
  return max(ways, key=lambda way: way[0])


def _beside(photos, room):
  """The photos under each other, with the court next to them: (how much of them shows, how
  wide they are). A side that is cut counts more: that is where the two of them stand."""
  whole = (room - PRINTS * (len(photos) - 1)) / sum(1 / shape for shape in _shapes(photos))
  wide = min(max(whole, INSIDE - GAP - room * 0.62), INSIDE - GAP - room * 0.46)
  return min(wide / whole, 1) ** 1.5 * min(whole / wide, 1) * wide * room, round(wide)


def _photos(page, photos, rows, wide, top, bottom):
  """In these rows, from the left edge of the page and as wide as that."""
  shapes = _shapes(photos)
  whole = [_whole(row, shapes) for row in rows]
  scale = (bottom - top - PRINTS * (len(rows) - 1)) / sum(whole)
  y = top
  for row, high in zip(rows, whole):
    end = bottom if row is rows[-1] else round(y + high * scale)
    room = (wide - PRINTS * (len(row) - 1)) / sum(shapes[number] for number in row)
    x = EDGE
    for number in row:
      right = EDGE + wide if number == row[-1] else round(x + shapes[number] * room)
      page.paste(_cut(photos[number], (right - x, end - y)), (x, y))
      x = right + PRINTS
    y = end + PRINTS


###############################################################################
# The score
###############################################################################
def _crown(img, x, y, photo, colour):
  """Somebody drew a crown on the winner, as people do with a newspaper: on the corner of
  the photo that is there, as big as that. Four times as big first, for a smooth edge."""
  size = round(photo * 0.42)
  side = size * 4
  shape = [(6, 84), (2, 30), (27, 56), (48, 12), (71, 55), (98, 26), (95, 82)]
  points = [(across * side / 100, down * side / 100) for across, down in shape]
  crown = Image.new('RGBA', (side, side), (0, 0, 0, 0))
  draw = ImageDraw.Draw(crown)
  draw.polygon(points, fill=colour)
  draw.line([*points, *points[:2]], fill=DARK, width=side // 18, joint='curve')
  crown = crown.reduce(4).rotate(12, Image.BICUBIC, True)
  img.alpha_composite(crown, (max(0, x - photo // 8), max(0, y - photo // 4)))


def _tall(photo, lines):
  """How high a player is there: the photo, and over its end the plate."""
  pad = round(photo * 0.072)
  line = max(24, photo * 3 // 25) + pad if lines else 0
  return round(photo * 0.95) + max(30, photo // 4) + line + 2 * pad + 2


def _from_above(size, far, near, score, surface, night):
  """The court with the two on it, the winner on the far side of the net."""
  wide, high = size
  accent = GOLD if night else LIME
  # As much of the ground around the court as there is room for.
  across = BREADTH * (NEAR - FAR) / LENGTH + 2 * POST + 40
  scale = min(wide / across, high / (NEAR - FAR + 80))
  left, top = (WIDTH - wide / scale) / 2, (FAR + NEAR - high / scale) / 2
  box = left, top, left + wide / scale, top + high / scale
  img = _court(surface, night).resize(size, Image.LANCZOS, box)
  draw = ImageDraw.Draw(img)
  plate = min(high * 0.15, wide * 0.36)
  half = (high - plate) / 2
  # As big as they get between the net and the end of the court. Where that is small, their
  # names are enough.
  photo, lines = next(
    (
      (photo, lines)
      for lines, least in ((True, 84), (False, 50))
      for photo in range(round(wide * 0.5), least, -2)
      if _tall(photo, lines) <= half - 30
    ),
    (50, False),
  )
  for player, start in ((far, 0), (near, high / 2 + plate / 2)):
    y = round(start + (half - _tall(photo, lines)) / 2)
    shown = player if lines else dict(player, line='')
    _player(img, draw, shown, y, photo, accent, gap=-photo // 20, room=wide - 40)
    if player.get('won'):
      _crown(img, (wide - photo) // 2, y, photo, accent)
  _score(img, draw, score, high / 2, plate, accent)
  return img.convert('RGB')


def _over_the_net(size, far, near, surface, night):
  """The two of them, big, with the net in between: the court turned on its side, from so
  close that its outer lines are off the picture."""
  wide, high = size
  accent, long = GOLD if night else LIME, NEAR - FAR
  scale = 1.06 * max(high / (long * BREADTH / LENGTH), wide / long)
  left, top = (FAR + NEAR - wide / scale) / 2, (WIDTH - high / scale) / 2
  court = _court(surface, night).transpose(Image.ROTATE_90)
  img = court.resize(size, Image.LANCZOS, (left, top, left + wide / scale, top + high / scale))
  photo = round(min(wide * 0.4, high * 0.7))
  border, y = photo // 25, round((high - photo * 0.86) / 2)
  for player, middle in ((far, wide * 0.255), (near, wide * 0.745)):
    x, won = round(middle - photo / 2), player.get('won')
    box = [x - border, y - border, x + photo + border, y + photo + border]
    _plate(img, box, photo // 6 + border, (accent if won else WHITE) + (255,))
    img.alpha_composite(og_image.avatar(photo, player.get('photo'), player['name']), (x, y))
    if won:
      _crown(img, x, y, photo, accent)
  return img.convert('RGB')


def _board(page, far, near, score, sets, champion, top, accent):
  """The scoreboard of a broadcast, as wide as the page."""
  draw = ImageDraw.Draw(page)
  left, right = EDGE, EDGE + INSIDE
  draw.rectangle([left, top, right, top + BOARD], fill=DARK)
  for number, player in enumerate((far, near)):
    y = top + 10 + number * (ROW + 6)
    middle, won = y + ROW / 2, player.get('won')
    draw.rectangle([left + 10, y, right - 10, y + ROW], fill=GRAY_8)
    face = og_image.avatar(ROW - 12, player.get('photo'), player['name'], 12)
    page.paste(face, (left + 18, y + 6), face)
    x = right - 114
    draw.rectangle([x, y, right - 10, y + ROW], fill=accent if won else GRAY_7)
    ink = DARK if won else WHITE
    draw.text((x + 52, middle - 2), str(score[number]), ink, _font('bold', 66), 'mm')
    x -= 10
    for games in reversed(sets):
      x -= 56
      ink = WHITE if games[number] > games[1 - number] else GRAY_6
      draw.text((x + 28, middle), str(games[number]), ink, _font('bold', 40), 'mm')
    start = left + ROW + 26
    line, small = player.get('line') or '', _font('medium', 26)
    if won and champion:
      line, small = _caps(champion), _font('bold', 26)
    room = x - start - draw.textlength(line, font=small) - 40
    name, font = _fit(draw, _caps(player['name']), 'bold', 46, room, 26)
    draw.text((start, middle), name, WHITE, font, 'lm')
    start += draw.textlength(name, font=font) + 20
    draw.text((start, middle + 4), line, accent if won else QUIET, small, 'lm')


###############################################################################
# What they said
###############################################################################
def _even(draw, text, font, wide):
  """The text on lines that are about as long, and no more of them than it takes."""
  lines = og_image._wrap(draw, text, font, wide)
  for narrow in range(round(wide), 0, -12):
    tighter = og_image._wrap(draw, text, font, narrow)
    if len(tighter) > len(lines) or _longest(draw, tighter, font) > narrow:
      break
    lines = tighter
  return lines


def _longest(draw, lines, font):
  return max(draw.textlength(line, font=font) for line in lines)


def _quotes(page, quotes, title, top, bottom):
  """What they told the press: small what they were asked, and big what they answered, next
  to each other."""
  draw = ImageDraw.Draw(page)
  text, font = _fit(draw, _caps(title), 'news', 40, INSIDE - 60, 28)
  draw.text((EDGE, top + 16), text, RED, font, 'lm')
  start = EDGE + draw.textlength(text, font=font) + 14
  draw.rectangle([start, top + 14, EDGE + INSIDE, top + 16], fill=RED)
  top += 46
  gap = 44
  wide = (INSIDE - gap * (len(quotes) - 1)) / len(quotes)
  # Both in the same size: nobody speaks louder.
  for size in range(50, 20, -2):
    font = _font('bold', size)
    said = [og_image._wrap(draw, quote['answer'], font, wide) for quote in quotes]
    high = max(map(len, said)) * size * 1.18
    if high <= bottom - top - 74 and _longest(draw, sum(said, []), font) <= wide:
      break
  for number, quote in enumerate(quotes):
    x = round(EDGE + number * (wide + gap))
    if number:
      draw.rectangle([x - gap / 2 - 1, top + 4, x - gap / 2, bottom - 10], fill=GRAY_4)
    face = og_image.avatar(58, quote.get('photo'), quote['name'], 11)
    page.paste(face, (x, top), face)
    for text, weight, big, at, ink in (
      (quote['name'], 'bold', 27, 15, DARK),
      (quote['question'], 'medium', 25, 45, GRAY_7),
    ):
      text, small = _fit(draw, text, weight, big, wide - 72, 17)
      draw.text((x + 72, top + at), text, ink, small, 'lm')
    for row, line in enumerate(_even(draw, quote['answer'], font, wide)):
      line = _fit(draw, line, 'bold', font.size, wide, font.size)[0]
      draw.text((x, top + 74 + row * font.size * 1.18), line, DARK, font, 'lt')


###############################################################################
# Its name, and what the match was for
###############################################################################
def _stamp(page, text, x, y, room):
  """A rubber stamp around that point, pressed by hand: a word on each line."""
  words, big = _caps(text).split(), _font('news', 138)
  # Three times as big first, for smooth lines.
  wide = round(max(big.getlength(word) for word in words)) + 108
  high = 126 * len(words) + 84
  ink = Image.new('L', (wide, high), 0)
  draw = ImageDraw.Draw(ink)
  draw.rounded_rectangle([6, 6, wide - 7, high - 7], 24, outline=255, width=13)
  for number, word in enumerate(words):
    draw.text((wide / 2, 45 + 126 * (number + 0.5)), word, 255, big, 'mm')
  ink = ink.rotate(7, Image.BICUBIC, True)
  scale = max(3, ink.width / room)
  ink = ink.resize((round(ink.width / scale), round(ink.height / scale)), Image.LANCZOS)
  # It doesn't leave as much of it everywhere.
  size = ink.width // 3 + 1, ink.height // 3 + 1
  worn = Image.frombytes('L', size, random.Random(3).randbytes(size[0] * size[1]))
  worn = worn.resize(ink.size, Image.BICUBIC).point(lambda v: 255 if v > 74 else 150)
  spot = round(x - ink.width / 2), round(y - ink.height / 2)
  page.paste(RED, spot, ImageChops.multiply(ink, worn))


def _masthead(page, name, motto, link, strip, special):
  """The name of the newspaper and the small line under it. Returns where it ends."""
  draw = ImageDraw.Draw(page)
  right, bold, small = EDGE + INSIDE, _font('bold', 32), _font('medium', 25)
  logo = og_image._logo(74)
  page.paste(logo, (EDGE, 28), logo)
  # The address may be a long one.
  room = min(INSIDE - 420, INSIDE - 116 - draw.textlength(link, font=bold))
  name, font = _fit(draw, _caps(name), 'news', 98, room, 60)
  draw.text((EDGE + 92, 66), name, DARK, font, 'lm')
  draw.text((right, 68 if special else 50), link, DARK, bold, 'rm')
  if not special:
    draw.text((right, 89), motto, GRAY_7, _font('medium', 24), 'rm')
  draw.rectangle([EDGE, 116, right, 121], fill=DARK)
  room = INSIDE - sum(draw.textlength(text, font=small) for text in strip)
  x = EDGE
  for text in strip:
    draw.text((x, 143), text, DARK, small, 'lm')
    x += draw.textlength(text, font=small) + room / max(1, len(strip) - 1)
  draw.rectangle([EDGE, 164, right, 165], fill=DARK)
  if special:
    # In what is left between the two.
    start = EDGE + 92 + draw.textlength(name, font=font)
    end = right - draw.textlength(link, font=bold)
    _stamp(page, special, (start + end) / 2, 68, end - start - 24)
  return 182


def _band(page, top, name, line, fill, ink):
  """The tournament: its trophy, its name, and what this match was in it."""
  draw = ImageDraw.Draw(page)
  right, middle = EDGE + INSIDE, top + BAND / 2 + 1
  draw.rectangle([EDGE, top, right, top + BAND], fill=fill)
  cup = slam_poster._trophy(38, ink)
  page.paste(cup, (EDGE + 16, top + 12), cup)
  line, font = _fit(draw, _caps(line), 'news', 44, INSIDE / 2 - 20, 26)
  draw.text((right - 18, middle), line, WHITE, font, 'rm')
  room = INSIDE - draw.textlength(line, font=font) - 110
  name, font = _fit(draw, _caps(name), 'news', 50, room, 26)
  draw.text((EDGE + 66, middle), name, ink, font, 'lm')
  return top + BAND


def _wager(page, top, bet, two):
  """The bet that the match counted for, in the night of its own page: the food and the sets
  that each of the two still needs. In gold once it is over, with whoever won it."""
  draw = ImageDraw.Draw(page)
  right, middle, over = EDGE + INSIDE, top + BET // 2, bet['winner'] is not None
  dark, light = og_image.BET_NIGHT[1], og_image.BET_GOLD
  if over:
    draw.rectangle([EDGE, top, right, top + BET], fill=light)
  else:
    sky = Image.linear_gradient('L').rotate(90).resize((INSIDE + 1, BET + 1))
    night = [Image.new('RGB', sky.size, colour) for colour in og_image.BET_NIGHT]
    page.paste(Image.composite(*reversed(night), sky), (EDGE, top))
  ink = dark if over else WHITE
  name, font = _caps(bet['name']), _font('news', 54)
  draw.text((EDGE + 18, middle + 1), name, ink if over else light, font, 'lm')
  start = EDGE + 36 + draw.textlength(name, font=font)

  # From the right end to the left: a face and what it has, the far one's the other way.
  x = right - 16
  for number in [bet['winner']] if over else (1, 0):
    player = two[number]
    face = og_image.avatar(60, player.get('photo'), player['name'], 12)
    if over:
      row = [face, _fit(draw, _caps(player['name']), 'news', 60, 300, 28)]
    else:
      food = og_image._food(bet['pieces'][number], 62)
      row = [face, (str(bet['left'][number]), _font('news', 62)), food]
    for thing in row if number or over else row[::-1]:
      if isinstance(thing, tuple):
        draw.text((x, middle + 1), thing[0], ink, thing[1], 'rm')
        x -= draw.textlength(thing[0], font=thing[1])
      else:
        x -= thing.width
        page.paste(thing, (round(x), middle - thing.height // 2), thing)
      x -= 11
    x -= 0 if over or not number else 11  # between the two

  # Both in the same size. Who won comes right after 'won by'.
  notes, room = (bet['prize'], bet['note']), x - start - 8
  size = min(25, max(17, int(25 * room / _longest(draw, notes, _font('medium', 25)))))
  at, anchor = (x - 4, 'rm') if over else (start, 'lm')
  for text, side in zip(notes, (-0.64, 0.64)):
    text, font = _fit(draw, text, 'medium', size, room, size)
    colour = QUIET if side > 0 and not over else ink
    draw.text((at, middle + side * size), text, colour, font, anchor)
  return top + BET


###############################################################################
# The whole of it
###############################################################################
def story(
  far,
  near,
  score,
  headline,
  star='',
  surface='hard',
  strip=(),
  rivalry='',
  comment='',
  sets=(),
  photos=(),
  credit='',
  quotes=(),
  press='',
  event=None,
  champion='',
  bet=None,
  special='',
  name='',
  motto='',
  link='',
):
  """JPEG bytes. Whatever isn't there leaves its room to the rest.

  far, near: the two, dicts of name, line (#2 · Elo +19), won and photo. score: their sets.
  headline, star: the name in it that gets the marker, '' for none.
  strip: what the small line under the name of the newspaper says, from left to right.
  rivalry: how they stand, 'Between them 5–3 sets'.
  comment: a line of whoever logged the match. sets: the games of each, [(6, 4), (7, 5)].
  photos: JPEGs. credit: who took them. quotes: dicts of name, photo, question and answer,
  two at most, and press the title over them.
  event: None, or the tournament it was in: dict(name, line, night), the line is the stage
  that it was, and at night they play a Slam. champion: what to call the winner of its final.
  bet: None, or dict(name, prize, note, left, pieces, winner). left: the sets that each of the
  two still needs, and pieces: their food, the far one's first. winner: 0 or 1, None while it
  is on. note: what the numbers are, or the name when somebody won.
  special: the words on the stamp of a special edition.
  name, motto: of the newspaper. link: where it comes from.
  """
  page = Image.new('RGB', PAGE, PAPER)
  draw = ImageDraw.Draw(page)
  night = bool(event and event['night'])
  right, accent = EDGE + INSIDE, GOLD if night else LIME
  photos = [Image.open(io.BytesIO(photo)).convert('RGB') for photo in photos]
  small = _font('medium', 32)
  said, *more = og_image._wrap(draw, comment, small, INSIDE) or ['']
  # With a press conference under it there is room for one line.
  lines = [comment] if quotes else [said, ' '.join(more)]
  notes = [_fit(draw, line, 'medium', 32, INSIDE, 32)[0] for line in lines if line]

  top = _masthead(page, name, motto, link, strip, special)
  if event:
    colours = (NIGHT, GOLD) if night else (DARK, LIME)
    top = _band(page, top, event['name'], event['line'], *colours) + (8 if bet else 20)
  if bet:
    top = _wager(page, top, bet, (far, near)) + 20
  bottom = FOOT - (PRESS + 14 if quotes else 18)
  # What the photos leave, the headline takes.
  room = bottom - top - 18 - 42 * len(notes)
  high = room - (250 if quotes else 280)
  if photos:
    shown, rows, over = _rows(photos, high - BOARD)
    beside = _beside(photos, high)[0] > shown
    high = high if beside else over + BOARD
  else:
    beside, high = False, high - (0 if quotes else 100)
  y = _head(draw, headline, top, room - high, star, accent) + 18
  for line in notes:
    draw.text((EDGE, y + 14), line, GRAY_7, small, 'lm')
    y += 42
  if beside:
    wide = _beside(photos, bottom - y)[1]
    _photos(page, photos, [[number] for number in range(len(photos))], wide, y, bottom)
    size = INSIDE - wide - GAP, bottom - y
    court = _from_above(size, far, near, score, surface, night)
    page.paste(court, (EDGE + wide + GAP, y))
  else:
    if photos:
      _photos(page, photos, rows, INSIDE, y, bottom - BOARD)
    else:
      two = _over_the_net((INSIDE, bottom - BOARD - y), far, near, surface, night)
      page.paste(two, (EDGE, y))
    _board(page, far, near, score, sets, champion, bottom - BOARD, accent)
  if quotes:
    _quotes(page, quotes, press, bottom + 18, FOOT - 8)

  draw.rectangle([EDGE, FOOT, right, FOOT + 1], fill=DARK)
  font = _font('bold', 26)
  draw.text((EDGE, FOOT + 28), rivalry, DARK, font, 'lm')
  # Up to where the ball is.
  room = INSIDE - 180 - draw.textlength(rivalry, font=font)
  text, font = _fit(draw, credit, 'medium', 25, room, 20)
  draw.text((right - 150, FOOT + 28), text, GRAY_7, font, 'rm')

  img = _ground(surface, night).copy()
  mask = _sheet().rotate(TURN, Image.BICUBIC, True)
  _lay(img, mask, page.rotate(TURN, Image.BICUBIC, True, fillcolor=PAPER), 3, 6, 70)
  img = img.convert('RGBA')
  x, y = WIDTH - 44 - BALL, BOTTOM - 80
  if bet:
    food = og_image._food(bet['pieces'][bet['winner'] or 0], FOOD)
    _drop(img, food.rotate(10, Image.BICUBIC, True), x - FOOD + 4, y + 26)
  _drop(img, _ball(BALL).rotate(-24, Image.BICUBIC), x, y)
  return og_image.jpeg(img)
