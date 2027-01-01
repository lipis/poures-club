"""Share images (Open Graph / Twitter cards) drawn on request from live data.

Every card is 1200x630, in Open Color: teal background (with court lines when it is
about tennis), the logo, a yellow kicker pill, a big title and up to four stat chips. Nothing is pre-rendered, so new
players, matches and Elo changes show up without a deploy. A club with a
scene of its own (og_scenes.py) gets that in place of the court.
"""

import collections
import functools
import io
import math
import os
import random
import re
import unicodedata

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps
from unidecode import unidecode

from greek import capitals as _caps
import og_scenes

WIDTH, HEIGHT = 1200, 630
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'og')

COURT_LIGHT = (12, 166, 120)  # oc-teal-7
COURT_DARK = (8, 127, 91)  # oc-teal-9
BALL = (169, 227, 75)  # oc-lime-4
WHITE = (255, 255, 255)  # oc-white
MUTED = (195, 250, 232)  # oc-teal-1
CHIP = (255, 255, 255, 28)
LINE = (255, 255, 255, 34)

PAD = 80


# hand: for what is written by hand. news: for a headline, in capitals. mono: for what a
# machine has printed, with all its letters as wide.
FONTS = {
  'bold': 'Inter-ExtraBold.ttf',
  'medium': 'Inter-Medium.ttf',
  'hand': 'Mansalva-Regular.ttf',
  'news': 'SofiaSansExtraCondensed-Black.ttf',
  'mono': 'JetBrainsMono-Bold.ttf',
  # The business cards (og_cards.py).
  'serif': 'EBGaramond-Medium.ttf',
  # The posters of the summits (summit_posters.py) and their T-shirts (summit_shirts.py).
  'peaks': 'BigShoulders-Black.ttf',
  'peaks-small': 'BigShoulders-Bold.ttf',
  'rock': 'NewRocker-Regular.ttf',
  'cards': 'Rye-Regular.ttf',
  'poster': 'Shrikhand-Regular.ttf',
}


@functools.lru_cache(None, typed=True)  # 76 and 76.0 aren't the same: rows go by font.size
def _font(weight, size):
  return ImageFont.truetype(os.path.join(ASSETS, FONTS[weight]), size)


@functools.cache
def _logo(size):
  return (
    Image.open(os.path.join(ASSETS, 'logo.png')).convert('RGBA').resize((size, size), Image.LANCZOS)
  )


@functools.cache
def _background(width=WIDTH, height=HEIGHT, court=True):
  # Diagonal green gradient, with faint court lines on the tennis cards.
  size = width, height
  mask = Image.linear_gradient('L').rotate(45, resample=Image.BICUBIC, expand=True)
  mask = mask.crop((mask.width // 4, mask.height // 4, mask.width * 3 // 4, mask.height * 3 // 4))
  mask = mask.resize(size, Image.BICUBIC)
  img = Image.composite(
    Image.new('RGB', size, COURT_DARK), Image.new('RGB', size, COURT_LIGHT), mask
  )
  if not court:
    return img.convert('RGBA')
  overlay = Image.new('RGBA', size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  for y in (int(height * 0.12), int(height * 0.88)):
    draw.rectangle([0, y, width, y + 3], fill=LINE)
  draw.rectangle([int(width * 0.74), 0, int(width * 0.74) + 3, height], fill=LINE)
  img = img.convert('RGBA')
  img.alpha_composite(overlay)
  return img


# What the fonts have no letters for: emojis, above all.
STRANGE = re.compile('[^ -~\u00a0-\u024f\u0370-\u03ff\u0400-\u045f\u2010-\u2027\u20ac\u2116]+')


def _plain(text):
  """Somebody's own words with only what can be drawn, on one line."""
  text = unicodedata.normalize('NFC', re.sub(r'\s+', ' ', text or ''))
  return re.sub(' +', ' ', STRANGE.sub(' ', text)).strip()


def wide(text, weight='bold'):
  """How wide it is, in heights of its letters: for a page that writes a name from one side to
  the other."""
  return _font(weight, 100).getlength(text) / 100


@functools.cache
def _has(weight, letter):
  """Whether the font has it: one that it hasn't comes out as an empty box."""
  font = _font(weight, 100)
  return bytes(font.getmask(letter)) != bytes(font.getmask('\uffff'))


def said(weight, text):
  """The same words with the letters that the font has: Ő is an O in one that has only O."""
  return ''.join(
    letter if letter == ' ' or _has(weight, letter) else unidecode(letter)
    for letter in _plain(text)
  )


def _fit(draw, text, weight, size, max_width, min_size=36):
  while size > min_size and draw.textlength(text, font=_font(weight, size)) > max_width:
    size -= 4
  font = _font(weight, size)
  while draw.textlength(text, font=font) > max_width and len(text) > 1:
    text = text[:-2] + '…'
  return text, font


def _wrap(draw, text, font, max_width):
  """Words into lines that fit max_width; the last line gets an ellipsis if cut."""
  lines, line = [], ''
  for word in text.split():
    test = (line + ' ' + word).strip()
    if line and draw.textlength(test, font=font) > max_width:
      lines.append(line)
      line = word
    else:
      line = test
  if line:
    lines.append(line)
  return lines


# Club icons (main/static/img/clubs/*.svg rendered to PNG in main/og/clubs/).
@functools.cache
def club_icon(icon, size):
  path = os.path.join(ASSETS, 'clubs', '%s.png' % icon)
  if not os.path.exists(path):
    return None
  return Image.open(path).convert('RGBA').resize((size, size), Image.LANCZOS)


def _framed_icon(img, icon, size, x, y):
  picture = club_icon(icon, size)
  if picture is None:
    return
  shadow = Image.new('RGBA', (size + 40, size + 40), (0, 0, 0, 0))
  ImageDraw.Draw(shadow).rounded_rectangle(
    [20, 26, size + 20, size + 26], radius=size // 4, fill=(0, 0, 0, 70)
  )
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(12)), (x - 20, y - 20))
  img.alpha_composite(picture, (x, y))


ICON_GRID = 4, 80, 14  # columns, icon size, gap


def _icon_grid(img, icons):
  """Club icons in a grid on the right: the first one (tennis) twice the size
  in the top-left corner, the rest around and under it."""
  cols, size, gap = ICON_GRID
  step = size + gap
  x0, y0 = WIDTH - PAD - (cols * step - gap), 150
  _framed_icon(img, icons[0], size * 2 + gap, x0, y0)
  spots = [(x0 + step * col, y0 + step * row) for row in range(2) for col in range(2, cols)]
  spots += [(x0 + step * col, y0 + step * row) for row in range(2, 4) for col in range(cols)]
  for icon, (x, y) in zip(icons[1:], spots):
    _framed_icon(img, icon, size, x, y)


CLUB_TILES = 580, 100, 136, 12  # left, top, a small tile, gap


def _club_tiles(img, keys):
  """A piece of each club's scene, the first one (tennis) twice the size. The rest go
  next to it, up to four, and up to five share the row under them, two there at least."""
  left, top, size, gap = CLUB_TILES
  step = size + gap
  tiles = [(keys[0], left, top, size * 2 + gap, size * 2 + gap)]
  beside, under = keys[1:5], keys[5:10]
  if len(under) == 1:
    beside, under = keys[1:4], keys[4:6]
  for index, key in enumerate(beside):
    wide = size * 2 + gap if index == 2 and len(beside) == 3 else size
    tiles.append((key, left + (2 + index % 2) * step, top + index // 2 * step, wide, size))
  for index, key in enumerate(under):
    wide = (step * 4 - gap * len(under)) // len(under)
    tiles.append((key, left + index * (wide + gap), top + 2 * step, wide, size))
  _paste_tiles(img, tiles)


ALL_CLUBS = 636, 65, 500, 13  # left, top, the whole square, gap


def _all_clubs(img, keys):
  """The potato in the middle and the clubs around it, all the same size. There is room for eight,
  and with more of them for twelve, around a bigger potato. While a few are missing the last one is
  twice as wide, and then the first one too and the one next to it, so there is no hole."""
  left, top, side, gap = ALL_CLUBS
  cells = 3 if len(keys) <= 8 else 4
  size = (side - gap * (cells - 1)) // cells
  step = size + gap
  middle = range(1, cells - 1)
  spots = [
    (col, row)
    for row in range(cells)
    for col in range(cells)
    if row not in middle or col not in middle
  ]
  keys = keys[: len(spots)]
  wides = [len(keys) - 1, 0, 1][: len(spots) - len(keys)]
  tiles = []
  for index, key in enumerate(keys):
    col, row = spots.pop(0)
    wide = size
    if index in wides:
      wide = size * 2 + gap
      spots.pop(0)
    tiles.append((key, left + col * step, top + row * step, wide, size))
  _paste_tiles(img, tiles)
  img.alpha_composite(_logo(step * len(middle) - gap), (left + step, top + step))


def _paste_tiles(img, tiles):
  """tiles: (club key, left, top, width, height), rounded and with a shadow."""
  shadow = Image.new('RGBA', img.size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(shadow)
  for _, x, y, wide, tall in tiles:
    draw.rounded_rectangle([x, y + 8, x + wide, y + tall + 8], radius=22, fill=(0, 0, 0, 90))
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)))
  for key, x, y, wide, tall in tiles:
    mask = Image.new('L', (wide * 4, tall * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, wide * 4 - 1, tall * 4 - 1], 88, fill=255)
    img.paste(og_scenes.tile(key, wide, tall), (x, y), mask.resize((wide, tall), Image.LANCZOS))


FACES = 636, 65, 500, 24  # left, top, the whole square, gap


def _faces(img, people):
  """Framed photos in a square on the right, a short last row in its middle."""
  left, top, side, gap = FACES
  cols = math.ceil(math.sqrt(len(people)))
  size = min(280, (side - gap * (cols - 1)) // cols)
  step = size + gap
  rows = [people[at : at + cols] for at in range(0, len(people), cols)]
  y = top + (side - len(rows) * step + gap) // 2
  for row in rows:
    x = left + (side - len(row) * step + gap) // 2
    for person in row:
      _framed(img, avatar(size, person['photo'], person['name']), x, y, border=5)
      x += step
    y += step


# The colours of the words on a card: the kicker pill and its text, the title
# and the quieter lines.
Palette = collections.namedtuple('Palette', 'accent accent_text title muted')
COURT = Palette(BALL, COURT_DARK, WHITE, MUTED)
SCENE_TEXT = 520  # how wide the words may run next to a club's scene


def has_look(theme):
  """Does this club have a look of its own, or the plain court like the rest?"""
  return theme in og_scenes.LOOKS


def _look(theme, quiet=False, court=True):
  """(a background to draw on, its Palette): a club's own scene (quiet keeps
  only a hint of its art), or the plain one, with or without court lines."""
  if theme in og_scenes.LOOKS:
    look = og_scenes.LOOKS[theme]
    palette = Palette(look.accent, look.accent_text, look.title, look.muted)
    return og_scenes.background(theme, quiet), palette
  return _background(court=court).copy(), COURT


def render(
  title,
  kicker='',
  subtitle='',
  stats=None,
  brand='Poures Club',
  icon=None,
  icons=None,
  theme=None,
  tiles=None,
  around=None,
  faces=None,
):
  """Returns PNG bytes. stats is a list of (label, value) pairs.

  icon: a club icon name (main/og/clubs/<icon>.png) drawn big on the right
  instead of the logo; icons: several, drawn as a grid there (first one is
  the main one). theme: a club key with a scene (og_scenes.LOOKS) puts that
  scene on the right in place of any icon. tiles: club keys, a piece of each
  one's scene together on the right. around: the same, but all of one size
  around the potato, for the cards of the whole site. faces: people to show
  there, dicts with name and photo (the name only gives the initials).
  """
  scene = theme in og_scenes.LOOKS
  img, (accent, accent_text, title_color, muted) = _look(theme, court=False)
  overlay = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)

  if scene:
    pass
  elif faces:
    _faces(img, faces)
  elif around:
    _all_clubs(img, around)
  elif tiles:
    _club_tiles(img, tiles)
  elif icons:
    _icon_grid(img, icons)
  elif icon:
    _framed_icon(img, icon, 300, WIDTH - PAD - 300, 160)
  else:
    # Big logo, its tile running off the bottom right corner and the potato whole.
    img.alpha_composite(_logo(420), (WIDTH - 380, HEIGHT - 380))
  img.alpha_composite(_logo(56), (PAD, 52))
  draw.text((PAD + 72, 80), brand, font=_font('bold', 30), fill=WHITE, anchor='lm')

  if scene:
    text_width = SCENE_TEXT
  elif around or faces:
    text_width = ALL_CLUBS[0] - PAD - 40
  elif tiles:
    text_width = CLUB_TILES[0] - PAD - 40
  elif icons:
    cols, size, gap = ICON_GRID
    text_width = WIDTH - PAD * 2 - (cols * (size + gap) - gap) - 40
  else:
    text_width = WIDTH - PAD - (440 if icon else 360)
  y = 168
  if kicker:
    font = _font('bold', 22)
    kicker = _caps(kicker)
    w = draw.textlength(kicker, font=font)
    draw.rounded_rectangle([PAD, y, PAD + w + 36, y + 44], radius=10, fill=accent)
    draw.text((PAD + 18, y + 22), kicker, font=font, fill=accent_text, anchor='lm')
    y += 72

  text, font = _fit(draw, title, 'bold', 88, text_width)
  draw.text((PAD, y), text, font=font, fill=title_color, anchor='lt')
  y += font.size + 22

  if subtitle:
    for line in _wrap(draw, subtitle, _font('medium', 32), text_width)[: 2 if stats else 3]:
      draw.text((PAD, y), line, font=_font('medium', 32), fill=muted, anchor='lt')
      y += 32 + 10

  if stats:
    _chips(draw, stats, muted, og_scenes.LOOKS[theme].room if scene else WIDTH - 40)

  img.alpha_composite(overlay)
  return _png(img)


def _chips(draw, stats, muted, room):
  """Up to four numbers at the bottom, as many as fit before room."""
  x, top = PAD, HEIGHT - 72 - 104
  for label, value in stats[:4]:
    value_font = _font('bold', 40)
    label_font = _font('medium', 22)
    w = max(draw.textlength(value, font=value_font), draw.textlength(label, font=label_font)) + 48
    if x + w > room:
      break
    draw.rounded_rectangle([x, top, x + w, top + 104], radius=16, fill=CHIP)
    draw.text((x + 24, top + 22), label, font=label_font, fill=muted, anchor='lt')
    draw.text((x + 24, top + 50), value, font=value_font, fill=WHITE, anchor='lt')
    x += w + 16


# Players: photo cards for profiles, head-to-heads and matches ---------------

LOSS = (255, 135, 135)  # oc-red-4
SHADOW = (0, 0, 0, 60)
# Tiles for players without a photo, picked by name (oc-*-6).
TILE_COLORS = [
  (76, 110, 245),  # indigo
  (190, 75, 219),  # grape
  (253, 126, 20),  # orange
  (21, 170, 191),  # cyan
  (230, 73, 128),  # pink
  (121, 80, 242),  # violet
  (250, 82, 82),  # red
  (34, 139, 230),  # blue
]


def initials(name):
  parts = [p for p in (name or '').split() if p]
  if not parts:
    return '?'
  if len(parts) == 1:
    return _caps(parts[0][:2])
  return _caps(parts[0][0] + parts[-1][0])


def _rounded_mask(size, radius):
  # Drawn at 4x and scaled down for smooth corners.
  big = Image.new('L', (size * 4, size * 4), 0)
  ImageDraw.Draw(big).rounded_rectangle(
    [0, 0, size * 4 - 1, size * 4 - 1], radius=radius * 4, fill=255
  )
  return big.resize((size, size), Image.LANCZOS)


def avatar(size, photo=None, name='', radius=None):
  """A rounded-square player picture: the photo given (avatars.py), else initials on a colour tile."""
  radius = radius if radius is not None else size // 6
  tile = None
  if photo:
    try:
      tile = Image.open(io.BytesIO(photo)).convert('RGB')
      tile = ImageOps.fit(tile, (size, size), Image.LANCZOS, centering=(0.5, 0.4))
    except Exception:
      tile = None
  if tile is None:
    color = TILE_COLORS[sum(ord(c) for c in (name or '?')) % len(TILE_COLORS)]
    tile = Image.new('RGB', (size, size), color)
    draw = ImageDraw.Draw(tile)
    draw.text(
      (size // 2, size // 2),
      initials(name),
      font=_font('bold', int(size * 0.38)),
      fill=WHITE,
      anchor='mm',
    )
  tile.putalpha(_rounded_mask(size, radius))
  return tile


def _framed(img, picture, x, y, border=8):
  """Pastes a rounded picture with a white frame and a soft shadow."""
  size = picture.width
  radius = size // 6 + border
  shadow = Image.new('RGBA', img.size, (0, 0, 0, 0))
  ImageDraw.Draw(shadow).rounded_rectangle(
    [x - border + 6, y - border + 14, x + size + border + 6, y + size + border + 14],
    radius=radius,
    fill=SHADOW,
  )
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(14)))
  frame = Image.new('RGBA', img.size, (0, 0, 0, 0))
  ImageDraw.Draw(frame).rounded_rectangle(
    [x - border, y - border, x + size + border, y + size + border], radius=radius, fill=WHITE
  )
  img.alpha_composite(frame)
  img.alpha_composite(picture, (x, y))


def _founder_mark(img, size, x, y):
  """The founder mark (static/img/founder-mark.svg), for the top left corner of
  a founder's photo, like on the site."""
  mark = Image.open(os.path.join(ASSETS, 'founder-mark.png')).convert('RGBA')
  img.alpha_composite(mark.resize((size, size), Image.LANCZOS), (x, y))


def _pill(draw, x, y, text, font, fill, color, anchor='l', height=None, pad=18):
  height = height or int(font.size * 1.9)
  w = draw.textlength(text, font=font) + pad * 2
  left = x if anchor == 'l' else (x - w if anchor == 'r' else x - w / 2)
  draw.rounded_rectangle([left, y, left + w, y + height], radius=height // 4, fill=fill)
  draw.text((left + w / 2, y + height / 2), text, font=font, fill=color, anchor='mm')
  return w


def _header(img, draw, brand, kicker='', palette=COURT, icons=None):
  """The logo and the name on the left, the kicker pill on the right, and
  before it the small icons of a player's other clubs."""
  img.alpha_composite(_logo(56), (PAD, 44))
  draw.text((PAD + 72, 72), brand, font=_font('bold', 30), fill=WHITE, anchor='lm')
  right = WIDTH - PAD
  if kicker:
    font = _font('bold', 22)
    right -= _pill(
      draw,
      right,
      50,
      _caps(kicker),
      font,
      palette.accent,
      palette.accent_text,
      anchor='r',
      height=44,
    )
    right -= 16
  size, gap = 44, 8
  for icon in reversed((icons or [])[:6]):
    picture = club_icon(icon, size)
    if picture is not None:
      right -= size
      img.alpha_composite(picture, (int(right), 50))
      right -= gap


def _png(img):
  out = io.BytesIO()
  img.convert('RGB').save(out, 'PNG', optimize=True)
  return out.getvalue()


def jpeg(img):
  """For the ones with photos: a quarter of the size of a PNG, and quicker to make."""
  out = io.BytesIO()
  img.convert('RGB').save(out, 'JPEG', quality=88, subsampling=0)
  return out.getvalue()


def player_card(
  name,
  nickname='',
  photo=None,
  rank=None,
  stats=None,
  form=None,
  subtitle='',
  kicker='',
  form_label='',
  brand='Poures Club',
  icons=None,
  founder=False,
  theme=None,
  court=True,
  flag=None,
):
  """Share image of a player's page: big framed photo with the rank on it, the
  name, stat chips and the recent form as win/loss tiles.

  form: newest first list of (won, score text), e.g. [(True, '2-1'), ...].
  icons: the member's other clubs. A card with tennis form shows them small,
  next to the kicker; without it they go bigger under the numbers.
  theme: the club whose look the card takes instead of the tennis court, for
  a member whose first club is another one. court: the lines of the court
  behind it, for the tennis players. flag: a picture of theirs, for the corner of
  the photo.
  """
  img, palette = _look(theme, quiet=True, court=court)
  overlay = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  _header(img, draw, brand, kicker, palette, icons if form else None)

  size = 380
  px, py = PAD, 150
  _framed(img, avatar(size, photo, name), px, py)
  if founder:
    _founder_mark(img, 92, px + 16, py + 16)
  if rank:
    _pill(
      draw,
      px + 24,
      py + size - 40,
      '#%d' % rank,
      _font('bold', 44),
      BALL,
      COURT_DARK,
      height=76,
      pad=22,
    )
  if flag:
    overlay.alpha_composite(flag, (px + size + 26 - flag.width, py + size + 26 - flag.height))

  x = px + size + 70
  text_width = WIDTH - x - PAD
  y = 160
  text, font = _fit(draw, name, 'bold', 76, text_width, min_size=40)
  draw.text((x, y), text, font=font, fill=palette.title, anchor='lt')
  y += font.size + 16
  line = ' · '.join(t for t in (nickname if nickname and nickname != name else '', subtitle) if t)
  if line:
    text, font = _fit(draw, line, 'medium', 30, text_width, min_size=22)
    draw.text((x, y), text, font=font, fill=palette.muted, anchor='lt')
    y += font.size + 30
  else:
    y += 14

  if stats:
    cx = x
    # As many as fit: up to three Elos (tennis, chess, poker), sets and form.
    for label, value in stats[:5]:
      value_font = _font('bold', 38)
      label_font = _font('medium', 20)
      w = max(draw.textlength(value, font=value_font), draw.textlength(label, font=label_font)) + 40
      if cx + w > WIDTH - PAD + 10:
        break
      draw.rounded_rectangle([cx, y, cx + w, y + 96], radius=16, fill=CHIP)
      draw.text((cx + 20, y + 20), label, font=label_font, fill=palette.muted, anchor='lt')
      draw.text((cx + 20, y + 46), value, font=value_font, fill=WHITE, anchor='lt')
      cx += w + 12
    y += 96 + 30

  if icons and not form:
    tile, gap = 72, 12
    for i, icon in enumerate(icons[: (text_width + gap) // (tile + gap)]):
      picture = club_icon(icon, tile)
      if picture is not None:
        img.alpha_composite(picture, (x + i * (tile + gap), y))

  if form:
    if form_label:
      draw.text((x, y), _caps(form_label), font=_font('bold', 18), fill=palette.muted, anchor='lt')
      y += 32
    tile, gap = 60, 10
    count = min(len(form), (text_width + gap) // (tile + gap))
    # Oldest on the left, so the newest match is the last tile, like reading a scoreline.
    for i, (won, score) in enumerate(reversed(form[:count])):
      left = x + i * (tile + gap)
      draw.rounded_rectangle(
        [left, y, left + tile, y + tile], radius=12, fill=BALL if won else LOSS
      )
      draw.text(
        (left + tile / 2, y + tile / 2),
        score,
        font=_font('bold', 22),
        fill=COURT_DARK if won else (201, 42, 42),
        anchor='mm',
      )

  img.alpha_composite(overlay)
  return _png(img)


def faceoff(
  left,
  right,
  middle,
  below='',
  tag='',
  kicker='',
  footer='',
  odds=None,
  odds_label='',
  brand='Poures Club',
  theme=None,
):
  """Two players face to face: framed photos, names under them and a big middle
  text (VS, or the set score). left/right are dicts with name, photo, line
  (rank and Elo), optional won (True/False) to dim the loser's name, and
  optional mark, the letters to draw in the place of a photo.

  odds: (left %, right %) of winning the next set, drawn as a split bar.
  theme: a club's own look (the chess board) instead of the tennis court.
  """
  img, palette = _look(theme, quiet=True)
  overlay = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  _header(img, draw, brand, kicker, palette)

  size = 250
  top = 138
  centers = (PAD + 160, WIDTH - PAD - 160)
  for player, cx in zip((left, right), centers):
    letters = player.get('mark') or player.get('name')
    _framed(img, avatar(size, player.get('photo'), letters), cx - size // 2, top)
    text, font = _fit(draw, player.get('name') or '?', 'bold', 44, 360, min_size=28)
    draw.text((cx, top + size + 28), text, font=font, fill=WHITE, anchor='mt')
    if player.get('line'):
      text, font = _fit(draw, player['line'], 'medium', 26, 360, min_size=20)
      draw.text((cx, top + size + 84), text, font=font, fill=palette.muted, anchor='mt')
    if player.get('won'):
      _pill(
        draw,
        cx + size // 2 - 8,
        top - 22,
        '\u2713',
        _font('bold', 30),
        palette.accent,
        palette.accent_text,
        anchor='r',
        height=48,
        pad=14,
      )

  mid = WIDTH // 2
  if tag:
    _pill(
      draw,
      mid,
      top - 4,
      tag,
      _font('bold', 30),
      palette.accent,
      palette.accent_text,
      anchor='c',
      height=52,
      pad=20,
    )
  font = _font('bold', 120 if len(middle) <= 5 else 92)
  draw.text((mid, top + size // 2 - 6), middle, font=font, fill=WHITE, anchor='mm')
  if below:
    text, font = _fit(draw, below, 'medium', 28, 380, min_size=20)
    draw.text((mid, top + size // 2 + 76), text, font=font, fill=palette.muted, anchor='mt')

  if odds:
    bar_left, bar_right = PAD, WIDTH - PAD
    y = HEIGHT - 88
    if odds_label:
      draw.text(
        (mid, y - 16), _caps(odds_label), font=_font('bold', 18), fill=palette.muted, anchor='mb'
      )
    split = bar_left + (bar_right - bar_left) * max(0.0, min(100.0, odds[0])) / 100.0
    draw.rounded_rectangle([bar_left, y, bar_right, y + 40], radius=10, fill=CHIP)
    lead_left = odds[0] >= odds[1]
    draw.rounded_rectangle(
      [bar_left, y, split, y + 40],
      radius=10,
      fill=palette.accent if lead_left else (255, 255, 255, 90),
    )
    draw.rounded_rectangle(
      [split, y, bar_right, y + 40],
      radius=10,
      fill=(255, 255, 255, 90) if lead_left else palette.accent,
    )
    draw.text(
      (bar_left + 16, y + 20),
      '%d%%' % round(odds[0]),
      font=_font('bold', 24),
      fill=palette.accent_text,
      anchor='lm',
    )
    draw.text(
      (bar_right - 16, y + 20),
      '%d%%' % round(odds[1]),
      font=_font('bold', 24),
      fill=palette.accent_text,
      anchor='rm',
    )
  elif footer:
    text, font = _fit(draw, footer, 'medium', 28, WIDTH - PAD * 2, min_size=20)
    draw.text((mid, HEIGHT - 60), text, font=font, fill=palette.muted, anchor='mm')

  img.alpha_composite(overlay)
  return _png(img)


# The bet ------------------------------------------------------------------------
BET_NIGHT = ((13, 20, 48), (52, 18, 62))  # the top and the bottom of the sky
BET_GOLD = (255, 224, 102)  # oc-yellow-3
BET_RICE = (248, 249, 250)  # oc-gray-0
BET_WOOD = ((255, 216, 168), (244, 199, 145), (110, 48, 18))  # oc-orange-2, its grain, its side
BET_BULBS = ((250, 82, 82), (252, 196, 25), (64, 192, 87), (51, 154, 240), (240, 101, 149))
# The fish and its lines: salmon, tuna, egg, prawn, like on the page.
BET_FISH = (
  ((253, 126, 20), (255, 216, 168)),
  ((224, 49, 49), (255, 107, 107)),
  ((255, 212, 59), None),
  ((255, 232, 204), (255, 107, 107)),
)


@functools.cache
def _nigiri(kind, width):
  """A piece of sushi, drawn four times as big for smooth lines."""
  unit = width * 4 / 120
  box = lambda *sides: [side * unit for side in sides]
  img = Image.new('RGBA', (width * 4, round(72 * unit)), (0, 0, 0, 0))
  draw = ImageDraw.Draw(img)
  fish, lines = BET_FISH[kind % len(BET_FISH)]
  draw.rounded_rectangle(box(13, 32, 107, 68), radius=15 * unit, fill=BET_RICE)
  # Over the rice in an arch: thick in the middle, down to the two ends.
  arch = lambda x, high: high + 25 * abs((x - 60) / 56) ** 2.4
  tops = [(x * unit, arch(x, 6) * unit) for x in range(5, 116)]
  draw.polygon(tops + [(x, y + 23 * unit) for x, y in reversed(tops)], fill=fish)
  for x in (24, 44, 64, 84) if lines else ():
    line = [((x + n) * unit, (arch(x + n, 9) + 2 * n) * unit) for n in range(9)]
    draw.line(line, fill=lines, width=round(4 * unit), joint='curve')
  if not lines:
    draw.rectangle(box(50, 6, 70, 68), fill=(18, 44, 26))
  return img.resize((width, round(img.height / 4)), Image.LANCZOS)


def _on_summit(x, y):
  """A point of the page's drawing of the summit (macro/bet.html), on the card."""
  return WIDTH / 2 + (x - 300) * 0.91, 212 + (y - 140) * 0.91


@functools.cache
def _bet_figure(name, width):
  """A house, a climber, something to eat or a flag: og/bet/ has the drawings of
  static/img/bet/ as png."""
  img = Image.open(os.path.join(ASSETS, 'bet', name + '.png')).convert('RGBA')
  return img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)


def _food(name, width, number=0):
  """A piece of what they play for. number: which one it is, for the four kinds of nigiri."""
  return _nigiri(number, width) if name == 'nigiri' else _bet_figure(name, width)


def garland(draw, width):
  """A string of lights along the top of a picture that is drawn twice as big."""
  hang = lambda x: 12 + 44 * math.sin(math.pi * (x % 400) / 400)
  draw.line([(x, hang(x)) for x in range(0, width + 1, 8)], fill=(43, 138, 62), width=5)
  for n, x in enumerate(range(40, width, 80)):
    y = hang(x)
    draw.rounded_rectangle([x - 7, y - 2, x + 7, y + 12], radius=3, fill=(43, 138, 62))
    bulb = BET_BULBS[n % len(BET_BULBS)]
    draw.rounded_rectangle([x - 12, y + 10, x + 12, y + 44], radius=11, fill=bulb)


@functools.cache
def _bet_scene(snow, lights):
  """The night behind the bet: the red of the dawn behind the mountain, in the holidays with
  snow, and a string of lights at Christmas. Drawn twice as big, for smooth lines."""
  size = WIDTH * 2, HEIGHT * 2
  img = Image.composite(
    Image.new('RGB', size, BET_NIGHT[1]),
    Image.new('RGB', size, BET_NIGHT[0]),
    Image.linear_gradient('L').resize(size),
  )
  # No edge that would cut through the title and the score.
  glow = Image.new('L', (WIDTH // 4, HEIGHT // 4), 0)
  ImageDraw.Draw(glow).ellipse([70, 15, 230, 120], fill=225)
  glow = glow.filter(ImageFilter.GaussianBlur(26)).resize(size, Image.BICUBIC)
  img.paste((224, 49, 49), mask=glow)
  draw = ImageDraw.Draw(img)
  # The mountain and its snow, on the drawing of the page (macro/bet.html).
  half = [(300, 140), (206, 140), (172, 146), (130, 172), (70, 212), (0, 250)]
  half += [(-95, 297), (-220, 345), (-400, 400)]
  other = lambda points: [(600 - x, y) for x, y in reversed(points)]
  twice = lambda points: [tuple(2 * side for side in _on_summit(*point)) for point in points]
  draw.polygon([*twice(half), (0, size[1]), size, *twice(other(half))], fill=(22, 24, 58))
  foot = [(494, 188), (460, 182), (430, 200), (396, 178), (360, 202), (328, 178)]
  foot += [(300, 200), (270, 178), (236, 202), (202, 180), (168, 204), (138, 182), (106, 188)]
  cap = [(172, 146), (206, 140), (394, 140), (428, 146), *foot]
  draw.polygon(twice(cap), fill=(145, 158, 214))
  flakes = random.Random(12)
  for _ in range(170 if snow else 0):
    x, y, wide = flakes.randrange(size[0]), flakes.randrange(size[1]), flakes.choice((5, 6, 8, 11))
    light = flakes.randrange(90, 230)
    shade = tuple(round(c + (255 - c) * light / 255) for c in img.getpixel((x, y)))
    draw.rounded_rectangle([x, y, x + wide, y + wide], radius=wide // 3, fill=shade)
  if lights:
    garland(draw, size[0])
  return img.resize((WIDTH, HEIGHT), Image.LANCZOS).convert('RGBA')


def _bet_board(img, x, y, width, pieces):
  """A wooden board on its two feet, with the pieces that are left on it."""
  draw = ImageDraw.Draw(img)
  wood, grain, edge = BET_WOOD
  for foot in (x + width // 8, x + width * 7 // 8 - 46):
    draw.rectangle([foot, y + 100, foot + 46, y + 118], fill=edge)
  draw.rounded_rectangle([x, y, x + width, y + 108], radius=12, fill=edge)
  draw.rounded_rectangle([x, y, x + width, y + 100], radius=12, fill=wood)
  for n in range(12, 96, 14):
    draw.line([(x + 6, y + n), (x + width - 6, y + n + 6)], fill=grain, width=2)
  if pieces:
    step = min(82, (width - 24) // len(pieces))
    wide = step - 6
    left = x + (width - step * len(pieces) + 6) // 2
    for n, name in enumerate(pieces):
      piece = _food(name, wide, n)
      img.alpha_composite(piece, (left + n * step, y + (98 - piece.height) // 2))


def bet_card(sides, house='shelter', kicker='', snow=False, lights=False, brand='Poures Club'):
  """A bet (bets.py): the two on their way to the house on the mountain, the score under
  it, and what each has left on their board. sides are dicts with name, photo, sets, left
  (in words), pieces (their names), climber, spot and flag."""
  img = _bet_scene(snow, lights).copy()
  draw = ImageDraw.Draw(img)
  _header(img, draw, brand, kicker, Palette(BET_GOLD, BET_NIGHT[0], WHITE, WHITE))
  mid, size, width = WIDTH // 2, 196, 490
  draw.text((mid, 70), 'The Bet', font=_font('bold', 44), fill=BET_GOLD, anchor='mm')
  house = _bet_figure(house, 204)
  img.alpha_composite(house, (mid - 102, 216 - house.height))
  for n, side in enumerate(sides):
    climber = _bet_figure(side['climber'], 72)
    x, y = _on_summit(*side['spot'])
    img.alpha_composite(climber, (round(x) - 36, round(y) - 75))
    x = (WIDTH - width - 120) * n + 60  # of the board
    center = x + width // 2 - 90 + 180 * n
    _framed(img, avatar(size, side['photo'], side['name']), center - size // 2, 124, border=6)
    flag = _bet_figure('flag-' + side['flag'], 60)
    img.alpha_composite(flag, (center + size // 2 - 44, 124 + size - 38))
    text, font = _fit(draw, side['name'], 'bold', 40, 320, min_size=26)
    draw.text((center, 338), text, font=font, fill=WHITE, anchor='mt')
    _bet_board(img, x, 404, width, side['pieces'])
    draw.text((x + width // 2, 566), side['left'], font=_font('bold', 30), fill=WHITE, anchor='mm')
  score = '%d–%d' % tuple(side['sets'] for side in sides)
  score, font = _fit(draw, score, 'bold', 116, 400)
  shadow = Image.new('RGBA', img.size, (0, 0, 0, 0))
  ImageDraw.Draw(shadow).text((mid, 342), score, font=font, fill=(0, 0, 0, 150), anchor='mm')
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(9)))
  draw.text((mid, 337), score, font=font, fill=WHITE, anchor='mm')
  return _png(img)


# Year in review ---------------------------------------------------------------


def year_card(year, podium, stats=None, subtitle='', kicker='', brand='Poures Club'):
  """Share image of a year in review: the year in big lime digits, the top
  three of the year on a podium and the club's numbers as chips."""
  return podium_card(str(year), podium, stats=stats, subtitle=subtitle, kicker=kicker, brand=brand)


def podium_card(big, podium, stats=None, subtitle='', kicker='', brand='Poures Club', theme=None):
  """A big lime word or number on the left (a year, 'No. 1', 'Σκάκι'), a top
  three on a podium on the right and up to three number chips.

  podium: up to three dicts with name, photo and line (e.g. 'Elo 1.612'),
  first place first. theme: a club's own look (the chess board) instead of
  the tennis court.
  """
  img, palette = _look(theme, quiet=True)
  overlay = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  _header(img, draw, brand, kicker, palette)

  text, font = _fit(draw, big, 'bold', 190, 520, min_size=96)
  draw.text(
    (PAD - 6, 118 + (190 - font.size) // 2), text, font=font, fill=palette.accent, anchor='lt'
  )
  y = 330
  if subtitle:
    for line in _wrap(draw, subtitle, _font('medium', 30), 520)[:2]:
      draw.text((PAD, y), line, font=_font('medium', 30), fill=WHITE, anchor='lt')
      y += 40

  if stats:
    x, top = PAD, HEIGHT - 72 - 100
    for label, value in stats[:3]:
      value_font = _font('bold', 38)
      label_font = _font('medium', 20)
      w = max(draw.textlength(value, font=value_font), draw.textlength(label, font=label_font)) + 40
      draw.rounded_rectangle([x, top, x + w, top + 100], radius=16, fill=CHIP)
      draw.text((x + 20, top + 20), label, font=label_font, fill=palette.muted, anchor='lt')
      draw.text((x + 20, top + 48), value, font=value_font, fill=WHITE, anchor='lt')
      x += w + 12

  # Podium: second on the left, first in the middle (bigger, higher), third on the right.
  places = [(1, 140, 712, 200), (0, 165, 892, 140), (2, 140, 1072, 230)]
  for index, size, cx, top in places:
    if index >= len(podium):
      continue
    player = podium[index]
    _framed(
      img, avatar(size, player.get('photo'), player.get('name')), cx - size // 2, top, border=6
    )
    _pill(
      draw,
      cx - size // 2 + 10,
      top + size - 28,
      '#%d' % (index + 1),
      _font('bold', 26),
      palette.accent,
      palette.accent_text,
      height=42,
      pad=12,
    )
    text, font = _fit(draw, player.get('name') or '?', 'bold', 28, 165, min_size=18)
    draw.text((cx, top + size + 22), text, font=font, fill=WHITE, anchor='mt')
    if player.get('line'):
      text, font = _fit(draw, player['line'], 'medium', 22, 165, min_size=16)
      draw.text((cx, top + size + 60), text, font=font, fill=palette.muted, anchor='mt')

  img.alpha_composite(overlay)
  return _png(img)


# iPhone launch screens -------------------------------------------------------
# (css width, css height, device pixel ratio), portrait. iOS only uses a launch
# image whose pixel size matches the device exactly.
SPLASH_DEVICES = [
  (440, 956, 3),  # 16/17 Pro Max
  (402, 874, 3),  # 16/17 Pro
  (420, 912, 3),  # Air
  (430, 932, 3),  # 14 Pro Max, 15/16 Plus
  (393, 852, 3),  # 14 Pro, 15, 16
  (428, 926, 3),  # 12-14 Pro Max / Plus
  (390, 844, 3),  # 12-14
  (375, 812, 3),  # X, XS, 11 Pro, 12/13 mini
  (414, 896, 3),  # XS Max, 11 Pro Max
  (414, 896, 2),  # XR, 11
  (414, 736, 3),  # 6-8 Plus
  (375, 667, 2),  # 6-8, SE 2/3
  (320, 568, 2),  # SE 1
]
SPLASH_SIZES = set((w * r, h * r) for w, h, r in SPLASH_DEVICES)

SURFACE = (241, 243, 245)  # oc-gray-1
TEXT = (33, 37, 41)  # oc-gray-9
TEXT_MUTED = (134, 142, 150)  # oc-gray-6


# The heroes of legends.css: the surface's colour with some oc-gray-8.
LEGEND_LOOKS = {
  'clay': (173, 68, 28),
  'grass': (46, 117, 64),
  'hard': (36, 97, 156),
  'fedal': (173, 68, 28),
  'big3': (52, 58, 64),  # oc-gray-8
  'night': (42, 57, 133),
  'red': (156, 49, 53),
  'felt': (27, 93, 77),
  'leaf': (81, 123, 27),
}
SHOUT = (255, 224, 102)  # oc-yellow-3
# The part of each photo that goes on the card of the three: left, top and width, so that
# their heads are as big and as high.
BIG3_PARTS = {
  'nole': (0.235, 0.045, 0.4),
  'rafa': (0.337, 0.098, 0.526),
  'roger': (0.23, 0.185, 0.58),
}


@functools.cache
def _legend_photo(key):
  """His photo (static/img/legends/README.md has the credits), its left side
  fading into the card; None while there isn't one."""
  path = os.path.join(ASSETS, 'legends', key + '.jpg')
  if not os.path.exists(path):
    return None
  photo = Image.open(path).convert('RGB')
  if key == 'fedal':
    # Both of them are in it, so it keeps its width and a slanted edge.
    mask = Image.new('L', photo.size, 0)
    ImageDraw.Draw(mask).polygon(
      [(0, 0), (photo.width, 0), (photo.width, HEIGHT), (140, HEIGHT)], fill=255
    )
    photo.putalpha(mask)
    return photo
  photo = ImageOps.fit(photo, (HEIGHT, HEIGHT), Image.LANCZOS)
  fade = Image.linear_gradient('L').rotate(90).resize((HEIGHT, HEIGHT))
  photo.putalpha(fade.point(lambda v: min(255, v * 2)))
  return photo


def legend_card(key, name, shout, look, brand='Poures Club'):
  """The share image of a hidden tribute (legends.py)."""
  img = Image.new('RGBA', (WIDTH, HEIGHT), LEGEND_LOOKS[look] + (255,))
  photo = _legend_photo(key)
  if photo:
    img.alpha_composite(photo, (WIDTH - photo.width, 0))
  draw = ImageDraw.Draw(img)
  _header(img, draw, brand)
  text, font = _fit(draw, name, 'bold', 84, WIDTH - HEIGHT + 60)
  draw.text((PAD, 250), text, font=font, fill=WHITE, anchor='lm')
  text, font = _fit(draw, shout, 'bold', 150, WIDTH - HEIGHT + 60)
  draw.text((PAD, 420), text, font=font, fill=SHOUT, anchor='lm')
  return jpeg(img)


def crossover_card(sides, brand='Poures Club'):
  """The share image of /crossover/: the two of them, half of it each.

  sides: list of (photo in og/legends, look, name).
  """
  half = WIDTH // 2
  img = Image.new('RGBA', (WIDTH, HEIGHT), LEGEND_LOOKS['big3'] + (255,))
  for index, (file, look, _) in enumerate(sides):
    draw = ImageDraw.Draw(img)
    draw.rectangle([index * half, 0, index * half + half, HEIGHT], fill=LEGEND_LOOKS[look])
    path = os.path.join(ASSETS, 'legends', file)
    if os.path.exists(path):
      photo = ImageOps.fit(Image.open(path).convert('RGB'), (half, HEIGHT), Image.LANCZOS)
      # It goes dark at the top for the club and at the bottom for the names.
      fade = Image.linear_gradient('L').resize((half, HEIGHT))
      photo.putalpha(fade.point(lambda v: max(0, 235 - int(abs(v - 105) * 1.7))))
      img.alpha_composite(photo, (index * half, 0))
  draw = ImageDraw.Draw(img)
  _header(img, draw, brand)
  for index, (_, _, name) in enumerate(sides):
    center = index * half + half // 2
    draw.text((center, 535), name, font=_font('bold', 104), fill=WHITE, anchor='mm')
  box = [half - 52, 330 - 52, half + 52, 330 + 52]
  draw.rounded_rectangle(box, radius=26, fill=SHOUT)
  draw.text((half, 326), '×', font=_font('bold', 92), fill=TEXT, anchor='mm')
  return jpeg(img)


def big3_card(rows, brand='Poures Club'):
  """The share image of /big3/: a third of it each, with their wins and losses.

  rows: list of (key, name, wins, losses).
  """
  img = Image.new('RGBA', (WIDTH, HEIGHT))
  wide, top = WIDTH // 3, 70
  size = wide, HEIGHT - top
  # Out of their own colour, which has the name of the club on top and theirs at the bottom.
  fade = Image.linear_gradient('L').resize(size)
  fade = fade.point(lambda v: max(0, min(255, v * 7, round((215 - v) * 3))))
  for index, (key, _, _, _) in enumerate(rows):
    look = {'rafa': 'clay', 'roger': 'grass', 'nole': 'hard'}[key]
    img.paste(LEGEND_LOOKS[look], (index * wide, 0, (index + 1) * wide, HEIGHT))
    photo = Image.open(os.path.join(ASSETS, 'legends', key + '.jpg')).convert('RGB')
    x, y, part = (value * photo.width for value in BIG3_PARTS[key])
    box = x, y, x + part, y + part * size[1] / size[0]
    photo = photo.resize(size, Image.LANCZOS, box=box)
    photo.putalpha(fade)
    img.alpha_composite(photo, (index * wide, top))
  draw = ImageDraw.Draw(img)
  _header(img, draw, brand)
  for index, (_, name, wins, losses) in enumerate(rows):
    middle = index * wide + wide // 2
    draw.text((middle, 474), name, WHITE, _font('bold', 46), 'mm')
    draw.text((middle, 556), '%d-%d' % (wins, losses), SHOUT, _font('bold', 92), 'mm')
  return jpeg(img)


# The card of every route: my-runs.css has the same colours for the map on the
# page.
EMBER = (73, 38, 41)  # oc-gray-9 with some oc-red-9, behind the map
NIGHT = (23, 26, 29)  # oc-gray-9 with some black, for the rest
ASH = (206, 212, 218)  # oc-gray-4
ROUTES = 440, 24, 736, 582  # left, top, width, height: where the box of the map goes


def routes_light(layers, box, size=(WIDTH, HEIGHT), place=ROUTES, pen=2):
  """The routes of routes_card() as light on black, in a picture of that size with
  the box in that place of it (left, top, width, height). pen: how wide a line is."""
  # Drawn at twice the size, for smooth lines.
  sharp = 2
  pen *= sharp
  size = size[0] * sharp, size[1] * sharp
  south, west, north, east = box
  left, top, wide, tall = (value * sharp for value in place)
  squeeze = math.cos(math.radians((south + north) / 2))
  zoom = min(wide / ((east - west) * squeeze or 1e-9), tall / (north - south or 1e-9))
  x0 = left + wide / 2 - (west + east) / 2 * squeeze * zoom
  y0 = top + tall / 2 + (south + north) / 2 * zoom

  light = [Image.new('L', size) for _ in 'RGB']
  for routes, colour, strength in layers:
    # How many of them pass from every spot.
    times = Image.new('L', size)
    for route in routes:
      spots = [(x0 + lon * squeeze * zoom, y0 - lat * zoom) for lat, lon in route]
      if len(spots) < 2:
        continue
      xs, ys = [x for x, _ in spots], [y for _, y in spots]
      # Only the part of the picture where this one is.
      x1, x2 = max(0, int(min(xs)) - pen), min(size[0], int(max(xs)) + pen)
      y1, y2 = max(0, int(min(ys)) - pen), min(size[1], int(max(ys)) + pen)
      if x1 >= x2 or y1 >= y2:
        continue
      line = Image.new('L', (x2 - x1, y2 - y1))
      ImageDraw.Draw(line).line(
        [(x - x1, y - y1) for x, y in spots], fill=1, width=pen, joint='curve'
      )
      part = x1, y1, x2, y2
      times.paste(ImageChops.add(times.crop(part), line), part)
    for index, value in enumerate(colour):
      add = times.point([min(255, round(count * strength * value)) for count in range(256)])
      light[index] = ImageChops.add(light[index], add)
  return Image.merge('RGB', [channel.reduce(sharp) for channel in light])


def routes_apart(layers):
  """As routes_light(), with each layer on a map of its own, one under the other: these
  are routes of different places."""
  light, top = Image.new('RGB', (WIDTH, HEIGHT)), 36
  tall = (HEIGHT - 2 * top) // len(layers)
  for index, (routes, colour, strength) in enumerate(layers):
    lats, lons = zip(*(spot for route in routes for spot in route))
    box = min(lats), min(lons), max(lats), max(lons)
    place = 690, top + tall * index + 16, WIDTH - 690 - 50, tall - 32
    line = routes_light([(routes, colour, strength)], box, place=place, pen=4)
    light = ImageChops.add(light, line)
  return light


def shine(img, light):
  """The light on top of a picture, with a halo around it."""
  halo = light.filter(ImageFilter.GaussianBlur(7)).point([round(v * 0.55) for v in range(256)] * 3)
  return ImageChops.add(ImageChops.add(img, halo), light)


def routes_card(
  layers,
  box,
  name,
  big,
  unit='',
  line='',
  stats=None,
  photo=None,
  founder=False,
  ground=EMBER,
  crowded=False,
  brand='Poures Club',
):
  """Share image of a page with every route of a member (control/my_runs.py): all
  of them on one map, whose they are and how far it is.

  layers: what is on the map, the lowest first, as (routes, colour, strength).
  A route is a list of (lat, lon), and the routes may come from a generator, as
  there can be a lot of them. Strength is how much of its colour one line has,
  0 to 1: where many of them pass they pile up and burn brighter. box: the
  (south, west, north, east) that has to be in sight, or None: then each layer has a
  map of its own.
  big and unit: the number of it all. line: a few words under it.
  ground: the colour behind the map. crowded: so many of them are behind the words
  that they have to step back more.
  """
  # Brighter behind the map: the gradient of the page.
  glow = Image.radial_gradient('L').resize((2200, 1260), Image.BICUBIC)
  x, y = 1100 - int(WIDTH * 0.65), 630 - int(HEIGHT * 0.4)
  glow = glow.crop((x, y, x + WIDTH, y + HEIGHT))
  img = Image.composite(
    Image.new('RGB', glow.size, NIGHT), Image.new('RGB', glow.size, ground), glow
  )
  light = routes_light(layers, box) if box else routes_apart(layers)
  # They step back behind the words.
  fade = Image.linear_gradient('L').rotate(90).resize(light.size)
  steps = (25 + 230 * (at / 160) ** 2 if crowded else 60 + at * 1.5 for at in range(256))
  fade = fade.point([min(255, round(step)) for step in steps])
  light = Image.composite(light, Image.new('RGB', light.size), fade)
  img = shine(img, light).convert('RGBA')

  overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  _header(img, draw, brand)
  face = 96
  img.alpha_composite(avatar(face, photo, name), (PAD, 134))
  if founder:
    _founder_mark(img, 32, PAD + 5, 139)
  text, font = _fit(draw, name, 'bold', 48, 440)
  draw.text((PAD + face + 24, 134 + face // 2), text, font=font, fill=WHITE, anchor='lm')
  text, font = _fit(draw, big, 'bold', 156, 520)
  draw.text((PAD - 6, 368), text, font=font, fill=WHITE, anchor='ls')
  if unit:
    after = PAD + draw.textlength(text, font=font) + 14
    draw.text((after, 368), unit, font=_font('medium', 56), fill=WHITE, anchor='ls')
  if line:
    text, font = _fit(draw, line, 'medium', 32, 600, min_size=22)
    draw.text((PAD, 396), text, font=font, fill=ASH, anchor='lt')
  if stats:
    _chips(draw, stats, ASH, WIDTH - 40)
  img.alpha_composite(overlay)
  return _png(img)


def splash(width, height, brand='Poures Club'):
  """Launch screen for the installed app on iPhone: logo and name on the app background."""
  img = Image.new('RGB', (width, height), SURFACE)
  draw = ImageDraw.Draw(img)
  size = int(min(width, height) * 0.36)
  logo = _logo(size)
  top = int(height * 0.40) - size // 2
  img.paste(logo, ((width - size) // 2, top), logo)
  font = _font('bold', max(24, int(width * 0.075)))
  draw.text((width // 2, top + size + int(width * 0.07)), brand, font=font, fill=TEXT, anchor='mt')
  out = io.BytesIO()
  img.save(out, 'PNG', optimize=True)
  return out.getvalue()


def club_screenshot(clubs, brand='Poures Club', kicker=''):
  """A phone-shaped picture of the whole club for the Android install dialog:
  the logo, the name and every club, the first one (tennis) on a wide tile.

  clubs: list of (icon, name).
  """
  width, height = 1080, 1920
  margin, gap, cols = 64, 24, 3
  center = width // 2
  img = _background(width, height, court=False).copy()
  overlay = Image.new('RGBA', img.size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  img.alpha_composite(_logo(300), (center - 150, 100))
  text, font = _fit(draw, brand, 'bold', 120, width - margin * 2)
  draw.text((center, 500), text, font=font, fill=WHITE, anchor='mm')
  if kicker:
    _pill(draw, center, 590, _caps(kicker), _font('bold', 40), BALL, COURT_DARK, 'c', 76, 30)

  # The main club
  top, tall = 730, 240
  icon, name = clubs[0]
  name_font = _font('bold', 88)
  icon_size = 180
  left = int(center - (icon_size + 40 + draw.textlength(name, font=name_font)) / 2)
  draw.rounded_rectangle([margin, top, width - margin, top + tall], radius=40, fill=CHIP)
  _framed_icon(img, icon, icon_size, left, top + (tall - icon_size) // 2)
  draw.text((left + icon_size + 40, top + tall // 2), name, font=name_font, fill=WHITE, anchor='lm')

  # The rest, three in a row
  top += tall + gap
  wide = (width - margin * 2 - gap * (cols - 1)) // cols
  tall, icon_size = 264, 150
  for index, (icon, name) in enumerate(clubs[1:10]):
    x = margin + (wide + gap) * (index % cols)
    y = top + (tall + gap) * (index // cols)
    draw.rounded_rectangle([x, y, x + wide, y + tall], radius=32, fill=CHIP)
    _framed_icon(img, icon, icon_size, x + (wide - icon_size) // 2, y + 26)
    text, font = _fit(draw, name, 'bold', 40, wide - 32, min_size=28)
    draw.text((x + wide // 2, y + tall - 44), text, font=font, fill=WHITE, anchor='mm')
  img.alpha_composite(overlay)
  return _png(img)
