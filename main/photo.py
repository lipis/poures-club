"""Player photos: resized once on upload, stored in the datastore.

The largest avatar on the site is the player page photo, 168 CSS pixels wide
on desktop. At 2x (retina laptops, 4K monitors at 200%) that is 336 device
pixels; on phones the same photo is 88px, so 3x needs only 264. Every other
avatar is smaller, so one 336px square serves them all sharply.
"""

import io
import re
from datetime import datetime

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


# The camera writes when a photo was taken near the start of the file.
HEAD = 256 * 1024
EXIF_IFD, DATE_TAKEN, DATE_DIGITIZED = 0x8769, 0x9003, 0x9004
DESCRIPTION = 0x010E
# What phones call their photos: PXL_20240713_184502123.jpg, 20240713_184502.jpg,
# IMG-20240713-WA0004.jpg (WhatsApp takes the camera's date out of the photo).
NAMED = re.compile(
  r'(?<!\d)(20\d{2})-?([01]\d)-?([0-3]\d)(?:[-_ ]([0-2]\d)([0-5]\d)([0-5]\d))?(?!\d{4})'
)


def _exif_date(raw):
  at = raw.find(b'Exif\0\0', 0, HEAD)
  if at < 0:
    return None
  exif = Image.Exif()
  try:
    exif.load(raw[at : at + HEAD])
    tags = exif.get_ifd(EXIF_IFD)
    text = str(tags.get(DATE_TAKEN) or tags.get(DATE_DIGITIZED) or '')
    return datetime.strptime(text.strip('\0 ')[:19], '%Y:%m:%d %H:%M:%S')
  except Exception:  # written by every camera there is, so anything can be in it
    return None


def taken(raw, filename=''):
  """(when a photo was taken, whether the hour is known too), by the clock of
  whoever took it. From what the camera wrote, or else from the name of the
  file; (None, False) when neither says. `raw` can be only the start of it."""
  at = _exif_date(raw)
  if at:
    return at, True
  found = NAMED.search(filename or '')
  if found:
    parts = [int(part) for part in found.groups() if part]
    try:
      return datetime(*parts), len(parts) > 3
    except ValueError:
      pass
  return None, False


def described(raw):
  """What is written in a photo about itself: the description in its EXIF, or ''."""
  try:
    with Image.open(io.BytesIO(raw)) as image:
      return str(image.getexif().get(DESCRIPTION) or '').strip('\0 ')[:100]
  except Exception:  # as in _exif_date
    return ''


def square_jpeg(raw, size=SIZE):
  """Returns the image in raw bytes as a square JPEG of so many pixels, centre cropped."""
  image = _open(raw)
  side = min(image.size)
  if side < 1:
    raise PhotoError('not an image')
  image = ImageOps.fit(image, (min(side, size),) * 2, Image.LANCZOS, centering=(0.5, 0.4))
  return _jpeg(image)


# The photos of a summit keep their shape: one size to look at, one for the
# cards and the grid. An entity holds 1 MB, so a busy photo gets a lower quality.
FULL = 1800
THUMB = 720
MOST = 950 * 1000


def _to_keep(image, size):
  """That image with so many pixels on its long side, as good a JPEG as one entity holds."""
  image.thumbnail((size, size), Image.LANCZOS)
  for quality in (QUALITY, 75, 60, 40):
    jpeg = _jpeg(image, quality)
    if len(jpeg) <= MOST:
      return jpeg
  raise PhotoError('too big')


def full_and_thumb(raw):
  """(full JPEG, thumb JPEG, (width, height) of the full one)."""
  image = _open(raw)
  full = _to_keep(image, FULL)
  thumb = image.copy()
  thumb.thumbnail((THUMB, THUMB), Image.LANCZOS)
  return full, _jpeg(thumb), image.size


def one_size(raw, size):
  """(JPEG, (width, height)) for a page that shows it only as big as that."""
  image = _open(raw)
  return _to_keep(image, size), image.size


def smaller(raw, size):
  """The same photo as a JPEG of so many pixels, on its long side."""
  image = _open(raw)
  image.thumbnail((size, size), Image.LANCZOS)
  return _jpeg(image)


def dots(raw, most):
  """(PNG, (width, height)) of a photo for a wall of lamps: a dot for each, so many of them
  on its long side, and only how bright it is."""
  image = _open(raw).convert('L')
  image.thumbnail((most, most), Image.LANCZOS)
  # From the dark to the light, whatever the hour was. A lamp has no more than 32 steps, and
  # that makes half a file.
  image = ImageOps.autocontrast(image, cutoff=1).point(lambda value: value // 8 * 255 // 31)
  image.info = {}
  out = io.BytesIO()
  image.save(out, 'PNG', optimize=True)
  return out.getvalue(), image.size


SPOTS = 16  # across a photo and down it, for its look


def look(raw):
  """What a photo looks like, in a few letters: where it gets lighter from one spot
  to the next. A copy of it in another size or quality has the same, but for a few."""
  row = SPOTS + 1
  spots = _open(raw).convert('L').resize((row, SPOTS), Image.LANCZOS).tobytes()
  lighter = [spots[n + 1] - spots[n] > 3 for n in range(len(spots) - 1) if (n + 1) % row]
  return '%064x' % sum(bit << n for n, bit in enumerate(lighter))


def alike(look, other):
  """Whether these are of one photo, and not of two that were taken in a row."""
  return (int(look, 16) ^ int(other, 16)).bit_count() <= 5


def copy_among(photo_dbs, look, taken, taken_hour, look_of):
  """The one of them that is the same photo, or None: more than one of us may have it, and for
  Google those are not the same. look_of(one of them): the first ones came in without it."""
  for photo_db in photo_dbs:
    # Two that say the second they were taken are one only if it is the same.
    if taken_hour and photo_db.taken_hour and photo_db.taken != taken:
      continue
    if alike(look, look_of(photo_db)):
      return photo_db
  return None
