"""The two pictures of a hand against Gus Hansen (poker_gus.py), drawn on request like the
other share images and with their tools (og_image.py). link() goes with the link of its
story, 1200x630: who sat down, with which cards, and the two moves they could make.
story() is tall, for a story on Instagram, 1080x1920 (match_story.py has where nothing
gets in the way there): how it went. The words come in the reader's language from
control/gus_story.py. The licence of Gus's photo asks for its credit on both."""

import functools
import os

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFilter

import match_story
import og_image
import og_scenes

WHITE = (255, 255, 255)  # oc-white
INK = (33, 37, 41)  # oc-gray-9
QUIET = (173, 181, 189)  # oc-gray-5
PLAIN = (73, 80, 87)  # oc-gray-7
RED, STRIPE = (240, 62, 62), (250, 82, 82)  # oc-red-7, oc-red-6
GOLD = (252, 196, 25)  # oc-yellow-5
FELT, LIGHT, SLOT = (43, 138, 62), (55, 178, 77), (105, 219, 124)  # oc-green-9, 7, 4
NIGHT = og_scenes.mix(INK, FELT, 0.26)
BIG = 2  # everything that is turned a little is drawn this many times bigger, for its edges
SUITS = {'spade': 's', 'heart': 'h', 'diamond': 'd', 'club': 'c'}
PHOTO = os.path.join(
  os.path.dirname(os.path.abspath(__file__)), 'static', 'img', 'legends', 'gus-face.jpg'
)


###############################################################################
# The pieces
###############################################################################
def _plate(img, box, radius, fill):
  """A rounded box with smooth corners."""
  left, top, right, bottom = map(round, box)
  size = right - left, bottom - top
  mask = Image.new('L', (size[0] * BIG, size[1] * BIG), 0)
  ImageDraw.Draw(mask).rounded_rectangle(
    [0, 0, mask.width - 1, mask.height - 1], radius=radius * BIG, fill=255
  )
  img.paste(fill, (left, top, right, bottom), mask.resize(size, Image.LANCZOS))


def _card(one, width):
  """A card as on the page, its rank over its suit, or its back (None), BIG times as
  wide. What nobody wrote down is a question mark."""
  wide, tall = width * BIG, width * BIG * 7 // 5
  card = Image.new('RGBA', (wide, tall), (0, 0, 0, 0))
  _plate(card, (0, 0, wide, tall), wide * 0.15, WHITE + (255,))
  if one is None:
    edge = round(wide * 0.055)
    size = wide - edge * 2, tall - edge * 2
    inside = Image.new('RGB', size, RED)
    draw = ImageDraw.Draw(inside)
    for x in range(-tall, wide, 28):
      draw.line([(x, tall), (x + tall, 0)], fill=STRIPE, width=10)
    mask = Image.new('L', size, 0)
    ImageDraw.Draw(mask).rounded_rectangle(
      [0, 0, size[0] - 1, size[1] - 1], radius=wide * 0.1, fill=255
    )
    card.paste(inside, (edge, edge), mask)
    return card
  draw = ImageDraw.Draw(card)
  rank, suit = one
  colour = RED if suit in ('heart', 'diamond') else INK
  font = og_image._font('bold', int(wide * 0.52))
  high = tall * (0.34 if rank else 0.5)
  draw.text((wide / 2, high), rank or '?', font=font, fill=colour, anchor='mm')
  if suit:
    og_scenes._suit(draw, SUITS[suit], wide / 2, tall * 0.7, wide * 0.36, colour)
  elif rank:
    font = og_image._font('bold', int(wide * 0.34))
    draw.text((wide / 2, tall * 0.7), '?', font=font, fill=QUIET, anchor='mm')
  return card


def _face(size, photo, name):
  """A face in a white frame, BIG times its size."""
  size *= BIG
  edge = size // 24
  whole = size + edge * 2
  frame = Image.new('RGBA', (whole, whole), (0, 0, 0, 0))
  _plate(frame, (0, 0, whole, whole), size // 5 + edge, WHITE + (255,))
  frame.alpha_composite(og_image.avatar(size, photo, name, radius=size // 5), (edge, edge))
  return frame


def _put(img, picture, x, y, turn=0):
  """A card or a face with its centre at x, y, a little turned, over its shadow."""
  picture = picture.rotate(turn, Image.BICUBIC, expand=True)
  picture = picture.resize((picture.width // BIG, picture.height // BIG), Image.LANCZOS)
  left, top = round(x - picture.width / 2), round(y - picture.height / 2)
  room = 30
  shade = Image.new('L', (picture.width + room * 2, picture.height + room * 2), 0)
  shade.paste(picture.getchannel('A').point(lambda v: v * 0.45), (room, room))
  shadow = Image.new('RGBA', shade.size, (0, 0, 0, 0))
  shadow.putalpha(shade.filter(ImageFilter.GaussianBlur(10)))
  img.alpha_composite(shadow, (left - room, top - room + 10))
  img.alpha_composite(picture, (left, top))


def _pair(img, cards, x, y, width):
  for one, side in zip(cards, (-1, 1), strict=True):
    _put(img, _card(one, width), x + side * width * 0.43, y, turn=-side * 5)


@functools.cache
def _gus():
  with open(PHOTO, 'rb') as file:
    return file.read()


@functools.cache
def _room(size, box, radius):
  """The dark room, and the table in it with the light on."""
  img = og_scenes._radial(size, og_scenes.mix(INK, FELT, 0.62), NIGHT, center=(0.5, 0.0))
  img = img.convert('RGBA')
  left, top, right, bottom = box
  _plate(img, (left - 12, top - 12, right + 12, bottom + 12), radius + 12, INK + (255,))
  _plate(img, box, radius, og_scenes.mix(INK, GOLD, 0.6) + (255,))
  left, top, right, bottom = left + 2, top + 2, right - 2, bottom - 2
  felt = og_scenes._radial((right - left, bottom - top), LIGHT, FELT)
  mask = Image.new('L', (felt.width * BIG, felt.height * BIG), 0)
  ImageDraw.Draw(mask).rounded_rectangle(
    [0, 0, mask.width - 1, mask.height - 1], radius=(radius - 2) * BIG, fill=255
  )
  img.paste(felt, (left, top), mask.resize(felt.size, Image.LANCZOS))
  return img


def _pill(img, x, y, text, more, size, fill, colour, width=0):
  """What somebody did, with how many chips, from x on, or in the middle of x when it's
  given a width."""
  draw = ImageDraw.Draw(img)
  bold, plain = og_image._font('bold', size), og_image._font('medium', size)
  gap = size * 0.3 if more else 0
  long = draw.textlength(text, bold) + gap + draw.textlength(more, plain)
  room = (width - long) / 2 if width else size * 0.7
  left = x - width / 2 if width else x
  high = size * 0.85
  _plate(img, (left, y - high, left + long + room * 2, y + high), size * 0.5, fill + (255,))
  draw.text((left + room, y), text, font=bold, fill=colour, anchor='lm')
  if more:
    draw.text((left + room + long, y), more, font=plain, fill=colour, anchor='rm')


def _credit(img, x, y, credit, anchor):
  font = og_image._font('medium', 18)
  ImageDraw.Draw(img).text((x, y), credit, font=font, fill=QUIET, anchor=anchor)


###############################################################################
# The picture of the link
###############################################################################
def link(name, photo, title, event, yours, board, moves, credit, brand):
  """board: what of it was out by then. moves: the two things they could do."""
  size = og_image.WIDTH, og_image.HEIGHT
  img = _room(size, (60, 238, 1140, 566), 150).copy()
  draw = ImageDraw.Draw(img)
  og_image._header(img, draw, brand, event, og_image.Palette(GOLD, INK, WHITE, QUIET))
  text, font = og_image._fit(draw, title, 'bold', 66, size[0] - og_image.PAD * 2)
  draw.text((600, 168), text, font=font, fill=WHITE, anchor='mm')
  _put(img, _face(180, _gus(), 'Gus'), 196, 392, turn=3)
  _put(img, _face(180, photo, name), 1004, 392, turn=-3)
  if board:
    _pair(img, (None, None), 394, 376, 84)
    _pair(img, yours, 806, 376, 84)
    wide = min(74, 230 // len(board))
    for place, one in enumerate(board):
      x = 600 + (place - (len(board) - 1) / 2) * (wide + 8)
      _put(img, _card(one, wide), x, 376)
  else:
    _pair(img, (None, None), 450, 376, 112)
    _pair(img, yours, 750, 376, 112)
  stay, go = moves
  _pill(img, 490, 508, stay, '', 38, PLAIN, WHITE, width=196)
  _pill(img, 710, 508, go, '', 38, GOLD, INK, width=196)
  _credit(img, 600, 604, credit, 'mm')
  return og_image.jpeg(img)


###############################################################################
# The picture for a story
###############################################################################
def story(name, photo, words, his, yours, board, credit, address):
  """words: a dict with title and won, event, crowd, and what the two of them did, move
  and answer, each (what, how many chips)."""
  wide, pad = match_story.WIDTH, match_story.PAD
  size, middle = (wide, match_story.HEIGHT), wide / 2
  img = _room(size, (pad, 600, wide - pad, 1480), 110).copy()
  draw = ImageDraw.Draw(img)
  small = og_image._font('bold', 34)
  draw.text((middle, 282), og_image._caps(words['event']), font=small, fill=GOLD, anchor='mm')
  for high in (84, 66):
    font = og_image._font('bold', high)
    lines = og_image._wrap(draw, words['title'], font, wide - pad * 2)
    if len(lines) < 3:
      break
  y = 440 - high * 1.12 * (len(lines) - 1) / 2
  for line in lines:
    draw.text((middle, y), line, font=font, fill=GOLD if words['won'] else WHITE, anchor='mm')
    y += high * 1.12

  for y, face, who, cards, turn, (what, chips), fill in (
    (750, _face(190, _gus(), 'Gus'), 'Gus Hansen', his, 3, words['answer'], WHITE),
    (1330, _face(190, photo, name), name, yours, -3, words['move'], GOLD),
  ):
    _put(img, face, pad + 166, y, turn=turn)
    text, font = og_image._fit(draw, who, 'bold', 46, 330)
    draw.text((pad + 292, y - 36), text, font=font, fill=WHITE, anchor='lm')
    _pill(img, pad + 290, y + 38, what, chips, 36, fill, INK)
    _pair(img, cards, wide - pad - 184, y, 150)
  card, gap = 158, 14
  for place in range(5):
    x, y = middle + (place - 2) * (card + gap), 1040
    if place < len(board):
      _put(img, _card(board[place], card), x, y)
    else:
      # Nobody dealt it.
      box = [x - card / 2, y - card * 0.7, x + card / 2, y + card * 0.7]
      draw.rounded_rectangle(box, radius=card * 0.15, outline=SLOT, width=3)

  font = og_image._font('medium', 40)
  y = 1556
  for line in og_image._wrap(draw, words['crowd'], font, wide - pad * 2)[:2]:
    draw.text((middle, y), line, font=font, fill=WHITE, anchor='mm')
    y += 54
  left = middle - (56 + 14 + draw.textlength(address, small)) / 2
  img.alpha_composite(og_image._logo(56), (round(left), 1664))
  draw.text((left + 70, 1692), address, font=small, fill=GOLD, anchor='lm')
  _credit(img, middle, 1760, credit, 'mm')
  return og_image.jpeg(img)
