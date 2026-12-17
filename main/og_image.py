# coding: utf-8
"""Share images (Open Graph / Twitter cards) drawn on request from live data.

Every card is 1200x630, in Open Color: teal court background, the logo, a yellow kicker
pill, a big title and up to four stat chips. Nothing is pre-rendered, so new
players, matches and Elo changes show up without a deploy.
"""

import functools
import io
import os
import unicodedata

from PIL import Image, ImageDraw, ImageFont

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


@functools.lru_cache(maxsize=None)
def _font(weight, size):
  name = 'Inter-ExtraBold.ttf' if weight == 'bold' else 'Inter-Medium.ttf'
  return ImageFont.truetype(os.path.join(ASSETS, name), size)


@functools.lru_cache(maxsize=None)
def _logo(size):
  return Image.open(os.path.join(ASSETS, 'logo.png')).convert('RGBA').resize((size, size), Image.LANCZOS)


@functools.lru_cache(maxsize=1)
def _background():
  # Diagonal court-green gradient with faint court lines.
  mask = Image.linear_gradient('L').rotate(45, resample=Image.BICUBIC, expand=True)
  mask = mask.crop((mask.width // 4, mask.height // 4, mask.width * 3 // 4, mask.height * 3 // 4))
  mask = mask.resize((WIDTH, HEIGHT), Image.BICUBIC)
  img = Image.composite(Image.new('RGB', (WIDTH, HEIGHT), COURT_DARK), Image.new('RGB', (WIDTH, HEIGHT), COURT_LIGHT), mask)
  overlay = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)
  for y in (int(HEIGHT * 0.12), int(HEIGHT * 0.88)):
    draw.rectangle([0, y, WIDTH, y + 3], fill=LINE)
  draw.rectangle([int(WIDTH * 0.74), 0, int(WIDTH * 0.74) + 3, HEIGHT], fill=LINE)
  img = img.convert('RGBA')
  img.alpha_composite(overlay)
  return img


def _caps(text):
  # Greek capitals drop the accents (Παίκτης -> ΠΑΙΚΤΗΣ).
  text = unicodedata.normalize('NFD', text)
  text = u''.join(c for c in text if unicodedata.category(c) != 'Mn')
  return text.upper()


def _fit(draw, text, weight, size, max_width, min_size=36):
  while size > min_size and draw.textlength(text, font=_font(weight, size)) > max_width:
    size -= 4
  font = _font(weight, size)
  while draw.textlength(text, font=font) > max_width and len(text) > 1:
    text = text[:-2] + u'…'
  return text, font


def render(title, kicker=u'', subtitle=u'', stats=None, brand=u'Poures Club'):
  """Returns PNG bytes. stats is a list of (label, value) pairs."""
  img = _background().copy()
  overlay = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(overlay)

  # Big logo bleeding off the right edge, mirrored so the potato half shows.
  big = _logo(460).transpose(Image.FLIP_LEFT_RIGHT)
  img.alpha_composite(big, (WIDTH - 350, HEIGHT - 430))
  img.alpha_composite(_logo(56), (PAD, 52))
  draw.text((PAD + 72, 80), brand, font=_font('bold', 30), fill=WHITE, anchor='lm')

  text_width = WIDTH - PAD - 360
  y = 168
  if kicker:
    font = _font('bold', 22)
    kicker = _caps(kicker)
    w = draw.textlength(kicker, font=font)
    draw.rounded_rectangle([PAD, y, PAD + w + 36, y + 44], radius=10, fill=BALL)
    draw.text((PAD + 18, y + 22), kicker, font=font, fill=COURT_DARK, anchor='lm')
    y += 72

  text, font = _fit(draw, title, 'bold', 88, text_width)
  draw.text((PAD, y), text, font=font, fill=WHITE, anchor='lt')
  y += font.size + 22

  if subtitle:
    text, font = _fit(draw, subtitle, 'medium', 34, text_width, min_size=26)
    draw.text((PAD, y), text, font=font, fill=MUTED, anchor='lt')
    y += font.size + 18

  if stats:
    x = PAD
    top = HEIGHT - 72 - 104
    for label, value in stats[:4]:
      value_font = _font('bold', 40)
      label_font = _font('medium', 22)
      w = max(draw.textlength(value, font=value_font), draw.textlength(label, font=label_font)) + 48
      if x + w > WIDTH - 40:
        break
      draw.rounded_rectangle([x, top, x + w, top + 104], radius=16, fill=CHIP)
      draw.text((x + 24, top + 22), label, font=label_font, fill=MUTED, anchor='lt')
      draw.text((x + 24, top + 50), value, font=value_font, fill=WHITE, anchor='lt')
      x += w + 16

  img.alpha_composite(overlay)
  out = io.BytesIO()
  img.convert('RGB').save(out, 'PNG', optimize=True)
  return out.getvalue()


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


def splash(width, height, brand=u'Poures Club'):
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


def ranking_screenshot(player_rows, brand=u'Poures Club', heading=u'Βαθμολογία'):
  """A phone-shaped picture of the live ranking for the Android install dialog.

  player_rows: list of (rank, name, elo_text).
  """
  width, height = 1080, 1920
  img = Image.new('RGB', (width, height), SURFACE)
  draw = ImageDraw.Draw(img)
  # Top bar
  draw.rectangle([0, 0, width, 180], fill=(255, 255, 255))
  draw.line([0, 180, width, 180], fill=(222, 226, 230), width=3)
  logo = _logo(96)
  img.paste(logo, (56, 42), logo)
  draw.text((176, 90), brand, font=_font('bold', 52), fill=TEXT, anchor='lm')
  draw.text((56, 250), heading, font=_font('bold', 72), fill=TEXT, anchor='lt')
  # Ranking card
  top = 370
  row = 132
  rows = player_rows[:11]
  draw.rounded_rectangle([40, top, width - 40, top + row * max(1, len(rows)) + 24], radius=36, fill=(255, 255, 255))
  y = top + 12
  for index, (rank, name, elo) in enumerate(rows):
    if index:
      draw.line([88, y, width - 88, y], fill=(233, 236, 239), width=3)
    badge = (8, 127, 91) if rank == 1 else (233, 236, 239)
    badge_text = (255, 255, 255) if rank == 1 else TEXT
    draw.rounded_rectangle([88, y + 30, 160, y + 102], radius=18, fill=badge)
    draw.text((124, y + 66), str(rank), font=_font('bold', 38), fill=badge_text, anchor='mm')
    text, font = _fit(draw, name, 'bold', 48, width - 560, min_size=32)
    draw.text((196, y + 66), text, font=font, fill=TEXT, anchor='lm')
    draw.text((width - 88, y + 66), elo, font=_font('bold', 48), fill=TEXT_MUTED, anchor='rm')
    y += row
  out = io.BytesIO()
  img.save(out, 'PNG', optimize=True)
  return out.getvalue()
