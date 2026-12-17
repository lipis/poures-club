# coding: utf-8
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


def square_jpeg(raw):
  """Returns the image in raw bytes as a SIZE x SIZE JPEG, centre cropped."""
  if not raw:
    raise PhotoError('empty')
  if len(raw) > MAX_UPLOAD:
    raise PhotoError('too big')
  try:
    image = Image.open(io.BytesIO(raw))
    image.load()
  except (Image.DecompressionBombError, Image.DecompressionBombWarning):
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

  side = min(image.size)
  if side < 1:
    raise PhotoError('not an image')
  image = ImageOps.fit(image, (min(side, SIZE),) * 2, Image.LANCZOS, centering=(0.5, 0.4))

  out = io.BytesIO()
  image.save(out, 'JPEG', quality=QUALITY, optimize=True, progressive=True)
  return out.getvalue()
