# coding: utf-8
"""The club's own logo, set in Admin > Config, and every icon made from it.

The upload is kept once as a 512px square PNG (transparent padding keeps its
shape). The app icons, favicon, launch screens and share images are drawn
from it on request. With no upload the site keeps the Poures logo: the
static files in static/img and their copy in og/logo.png.

Plain Pillow, no App Engine imports, so it is tested in tests/.
"""

import hashlib
import io
import os

from PIL import Image
from PIL import ImageOps

SIZE = 512
MAX_UPLOAD = 10 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 50 * 1000 * 1000

# The installed app's icon: the logo on a full square, as the Poures icons.
ICON_BACKGROUND = (8, 127, 91)  # oc-teal-9
# How much of a maskable icon the logo may use: Android crops to a circle
# (the safe zone is the middle 80%), so keep a margin.
ICON_SCALE = 0.72

# Sizes the site asks for: (kind, size). 'logo' is the transparent logo, 'icon'
# the full-square app icon (apple-touch-icon and maskable).
SIZES = {
  'logo': (32, 64, 192, 512),
  'icon': (180, 192, 512),
}

DEFAULT_PNG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'og', 'logo.png')


class LogoError(ValueError):
  pass


def square_png(raw):
  """Any image in raw bytes -> SIZE x SIZE RGBA PNG, the whole logo fitted in
  the middle with transparent padding (never cropped)."""
  if not raw:
    raise LogoError('empty')
  if len(raw) > MAX_UPLOAD:
    raise LogoError('too big')
  try:
    image = Image.open(io.BytesIO(raw))
    image.load()
  except (Image.DecompressionBombError, Image.DecompressionBombWarning):
    raise LogoError('too big')
  except Exception:
    raise LogoError('not an image')
  if getattr(image, 'is_animated', False):
    image.seek(0)
  image = ImageOps.exif_transpose(image).convert('RGBA')
  if min(image.size) < 1:
    raise LogoError('not an image')
  image = _trim(image)
  scale = float(SIZE) / max(image.size)
  image = image.resize((max(1, round(image.width * scale)), max(1, round(image.height * scale))), Image.LANCZOS)
  out = Image.new('RGBA', (SIZE, SIZE), (0, 0, 0, 0))
  out.alpha_composite(image, ((SIZE - image.width) // 2, (SIZE - image.height) // 2))
  return _png(out)


def version(png):
  """Short id of a logo, for cache-busting URLs."""
  return hashlib.sha1(png).hexdigest()[:10]


def opaque(image):
  """True when the logo fills its square with no see-through edges (a photo or
  a ready-made app icon)."""
  alpha = image.getchannel('A')
  return alpha.getextrema()[0] == 255


def tile_colour(image):
  """The colour of a logo that is a filled tile with rounded corners (most
  of the square opaque, solid at the middle of each edge), else None."""
  alpha = image.getchannel('A')
  w, h = image.size
  inset = max(1, w // 25)
  points = [(w // 2, inset), (w // 2, h - 1 - inset), (inset, h // 2), (w - 1 - inset, h // 2)]
  pixels = [image.getpixel(p) for p in points]
  if any(p[3] < 255 for p in pixels):
    return None
  coverage = sum(alpha.histogram()[255:]) / float(w * h)
  return pixels[0][:3] if coverage > 0.8 else None


def logo(png, size):
  """The transparent logo at size x size."""
  return _png(_open(png).resize((size, size), Image.LANCZOS))


def icon(png, size):
  """The app icon at size x size, opaque, safe to mask to any shape: a logo
  that already fills its square is used as is, any other sits on teal."""
  image = _open(png)
  if opaque(image):
    return _png(image.convert('RGB').resize((size, size), Image.LANCZOS))
  tile = tile_colour(image)
  if tile:
    # Already an app-icon tile with rounded corners: fill the square with its
    # own colour, so it doesn't end up as a tile on teal.
    out = Image.new('RGB', (size, size), tile)
    full = image.resize((size, size), Image.LANCZOS)
    out.paste(full, (0, 0), full)
    return _png(out)
  out = Image.new('RGB', (size, size), ICON_BACKGROUND)
  inner = max(1, int(size * ICON_SCALE))
  small = image.resize((inner, inner), Image.LANCZOS)
  out.paste(small, ((size - inner) // 2, (size - inner) // 2), small)
  return _png(out)


def favicon(png):
  """favicon.ico with 16, 32 and 48px images."""
  out = io.BytesIO()
  _open(png).save(out, 'ICO', sizes=[(16, 16), (32, 32), (48, 48)])
  return out.getvalue()


def default_png():
  with open(DEFAULT_PNG, 'rb') as f:
    return f.read()


def _open(png):
  return Image.open(io.BytesIO(png)).convert('RGBA')


def _trim(image):
  """Drop fully transparent borders so a small logo on a big canvas fills the icon."""
  box = image.getchannel('A').getbbox()
  return image.crop(box) if box else image


def _png(image):
  out = io.BytesIO()
  image.save(out, 'PNG', optimize=True)
  return out.getvalue()
