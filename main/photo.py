"""Player photos: resized once on upload, stored in the datastore.

The largest avatar on the site is the player page photo, 168 CSS pixels wide
on desktop. At 2x (retina laptops, 4K monitors at 200%) that is 336 device
pixels; on phones the same photo is 88px, so 3x needs only 264. Every other
avatar is smaller, so one 336px square serves them all sharply.
"""

import io

from PIL import Image
from PIL import ImageOps

SIZE = 336
QUALITY = 85
MAX_UPLOAD = 20 * 1024 * 1024
# Refuse decompression bombs early: 50 megapixels covers any phone camera.
Image.MAX_IMAGE_PIXELS = 50 * 1000 * 1000


class PhotoError(ValueError):
  pass


def _open(raw):
  """The image in raw bytes, upright and in RGB."""
  if not raw:
    raise PhotoError('empty')
  if len(raw) > MAX_UPLOAD:
    raise PhotoError('too big')
  try:
    image = Image.open(io.BytesIO(raw))
    image.load()
  except Image.DecompressionBombError, Image.DecompressionBombWarning:
    raise PhotoError('too big')
  except Exception:
    raise PhotoError('not an image')

  if getattr(image, 'is_animated', False):
    image.seek(0)
  # Phones store photos sideways and say how to turn them in EXIF.
  image = ImageOps.exif_transpose(image)
  if image.mode in ('RGBA', 'LA') or 'transparency' in image.info:
    image = image.convert('RGBA')
    background = Image.new('RGB', image.size, (255, 255, 255))
    background.paste(image, mask=image.getchannel('A'))
    image = background
  else:
    image = image.convert('RGB')
  return image


def _jpeg(image, quality=QUALITY):
  """As a JPEG with nothing but the picture in it: what the camera wrote
  next to it, the place included, is left out."""
  image.info = {}
  out = io.BytesIO()
  image.save(out, 'JPEG', quality=quality, optimize=True, progressive=True)
  return out.getvalue()


def square_jpeg(raw):
  """Returns the image in raw bytes as a SIZE x SIZE JPEG, centre cropped."""
  image = _open(raw)
  side = min(image.size)
  if side < 1:
    raise PhotoError('not an image')
  image = ImageOps.fit(image, (min(side, SIZE),) * 2, Image.LANCZOS, centering=(0.5, 0.4))
  return _jpeg(image)


# The photos of a summit keep their shape: one size to look at, one for the
# cards and the grid. An entity holds 1 MB, so a busy photo gets a lower quality.
FULL = 1800
THUMB = 720
MOST = 950 * 1000


def full_and_thumb(raw):
  """(full JPEG, thumb JPEG, (width, height) of the full one)."""
  image = _open(raw)
  image.thumbnail((FULL, FULL), Image.LANCZOS)
  for quality in (QUALITY, 75, 60, 40):
    full = _jpeg(image, quality)
    if len(full) <= MOST:
      break
  else:
    raise PhotoError('too big')
  thumb = image.copy()
  thumb.thumbnail((THUMB, THUMB), Image.LANCZOS)
  return full, _jpeg(thumb), image.size
