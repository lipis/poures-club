"""Photos of an evening on Poures TV, between the ads of a big night of the Poker club (Lipis,
2026-12-31: "I'll be giving you photos here and you will incorporate them only for tv purposes").
They are on no page of the site.

1. They come in one file, by the door of page_files.py: a tap puts all of them on, and the Undo
   brings back the ones that were on before. In the control room of the channel they have a switch
   like every other ad.
2. A photo stays as it came. What is around it is ours: the paper, a sign in English, as everything
   that the city says, and a line in the language of whoever watches.
3. Whoever may watch that night sees them (poker_store.can_watch), before it as one of the ads
   and then in its own programme, and so does a screen in its room. Nobody else hears of them, so
   of a night by invitation only they are on no other screen. Such a screen has nobody signed in, so
   what opens a photo is its address, which nobody can guess, and it is gone when the photo is.
4. In the programme of the night a photo takes the place of an ad, for as long as that would have
   been on, so every screen still has the same thing at the same second (poker_press.py)."""

import base64
import io
import random

import flask
from google.appengine.ext import ndb
from PIL import Image

import clubs
from i18n import get_lang
from i18n import gettext as _
import model
import poker_store
import tv_desk

from main import app
from . import page_files
from . import pieces
from .tv_spots import NIGHT
from .tv_spots import spot

KEY = 'tv-photos'  # of its file
NAME = 'snapshot'
MOST_BYTES = 24 * 1024 * 1024
MOST = 40
LONGEST = 120  # letters
LANGUAGES = ('el', 'en')  # of a line. Whoever reads neither gets the English.


###############################################################################
# The file
###############################################################################
def _photos_db():
  key = ndb.Key(model.TvPhotos, 'tv')
  return key.get() or model.TvPhotos(key=key)


def read(photo):
  """One of the file: (the JPEG, what there is to know about it). A ValueError if it isn't one."""
  try:
    raw = base64.b64decode(photo['picture'], validate=True)
    with Image.open(io.BytesIO(raw), formats=['JPEG']) as image:
      wide, high = image.size
    said = [photo['sign'], *(photo['line'][lang] for lang in LANGUAGES)]
  except (KeyError, TypeError, OSError) as error:
    raise ValueError('Not a photo') from error
  if not all(isinstance(text, str) and len(text) <= LONGEST for text in said):
    raise ValueError('Too much to say')
  sign, *lines = said
  return raw, dict(wide=wide, high=high, sign=sign, line=dict(zip(LANGUAGES, lines, strict=True)))


@page_files.takes(
  KEY,
  may_add=lambda user_db: bool(user_db and user_db.admin),
  most=MOST_BYTES,
  wrong='This is not a file with photos for the TV.',
)
def put_photos(data):
  photos = data.get('photos')
  if not isinstance(photos, list) or len(photos) > MOST:
    raise ValueError('Not a list of photos')
  found = [read(photo) for photo in photos]
  photos_db = _photos_db()
  old = photos_db.photos
  photos_db.photos = [page_files.store(raw, **about) for raw, about in found]
  photos_db.put()
  for photo in old:
    page_files.drop(photo)
  return 'The photos are on Poures TV.'


###############################################################################
# On the air
###############################################################################
def on_air():
  """All of them, the first one first, as tv/spot/snapshot.html asks for them, or none when whoever
  runs the channel has taken them off."""
  if not tv_desk.is_on(tv_desk.SPOT, NAME):
    return []
  lang = get_lang() if get_lang() in LANGUAGES else 'en'
  return [
    dict(
      photo, line=photo['line'][lang], url=flask.url_for('tv_photo', version=photo['version'])
    )
    for photo in _photos_db().photos
  ]  # fmt: skip


@spot(NAME, clubs.POKER, 'TONIGHT', 'Απόψε', seconds=12)
def snapshot(viewer):
  """One of them, by lot."""
  night_db = poker_store.special_night() if viewer.user_db else None
  if not night_db or not poker_store.can_watch(viewer.user_db, night_db):
    return None
  photos = on_air()
  return photos and dict(
    near=NIGHT,
    url='',
    why=_('Το βλέπεις γιατί σήμερα όλα είναι πόκερ.'),
    news='',
    photo=random.choice(photos),
  )


@app.route('/tv/photo/<version>.jpg')
def tv_photo(version):
  photo = next((one for one in _photos_db().photos if one['version'] == version), None)
  if not photo:
    flask.abort(404)
  response = pieces.answer(version, 0, photo['size'], 'image/jpeg')
  response.cache_control.private = True
  response.cache_control.max_age = 24 * 60 * 60
  return response
