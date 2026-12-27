"""The photo of a match (Lipis, 2026-12-27: "only one photo of the match. Okay, keep it
simple") and the reminder for the two players who forgot it.

1. Every match has one, from Google Photos. Everybody who sees the match sees it: as a
   Polaroid on the match's page, and small next to the score in the lists.
2. The two players add it, or whoever logged the match, or an admin. There is no deadline:
   the old matches can have theirs too. Another one takes the place of the one before.
3. Until it is there the two have a dark Polaroid on the match's page and, for as long as
   the match is recent (match_my.edit_since), on their homepage.
4. Their phones say it once, on the day after the match was logged (push.photos_missing):
   by then the camera of the phone is in Google Photos too.

It isn't a part of its model.Match: a match is saved again every time the Elo is worked
out, and a photo that came in at that moment would be lost."""

from datetime import timedelta
import uuid

from google.appengine.api import memcache
from google.appengine.ext import ndb

import match_cache
import model
import slam_store

SIZES = ('full', 'small')
SMALL = 240  # pixels, for the lists
OLD_DAYS = 7  # a match that was logged this long after it was played stays quiet
PHOTOS_KEY = 'match_photos:%s'


def by_ref(ref):
  """The match with this id, as it is written in an address, or None."""
  return next((db for db in match_cache.matches() if str(db.key.id()) == ref), None)


def may_add(match_db, user_db):
  return bool(
    match_db
    and user_db
    and (
      user_db.admin
      or user_db.key in (match_db.player1_key, match_db.player2_key, match_db.user_key)
    )
  )


###############################################################################
# The photos there are
###############################################################################
def _load(gen):
  photos = memcache.get(PHOTOS_KEY % gen)
  if photos is None:
    photos = {photo_db.key.id(): photo_db for photo_db in model.MatchPhoto.query()}
    memcache.set(PHOTOS_KEY % gen, photos, time=7 * 24 * 3600)
  return photos


def everything():
  """{the id of a match: its model.MatchPhoto}, kept the way the matches are."""
  gen = match_cache.generation()
  return match_cache.cached('photos', lambda: _load(gen), gen=gen)


def of(match_db):
  return everything().get(match_db.key.id())


def keys(match_id):
  return [ndb.Key(model.MatchImage, '%s-%s' % (match_id, size)) for size in SIZES] + [
    ndb.Key(model.MatchPhoto, match_id)
  ]


def save(match_id, user_key, images, size):
  """In the place of the one before. images: the JPEGs of SIZES."""
  # The images first: a photo that is there can always be shown.
  *image_keys, photo_key = keys(match_id)
  ndb.put_multi([model.MatchImage(key=key, data=data) for key, data in zip(image_keys, images)])
  model.MatchPhoto(
    key=photo_key,
    user_key=user_key,
    version=uuid.uuid4().hex,
    width=size[0],
    height=size[1],
  ).put()
  match_cache.invalidate()


def delete(match_ids):
  ndb.delete_multi([key for match_id in match_ids for key in keys(match_id)])
  match_cache.invalidate()


def forget(user_keys):
  """A deleted member's matches stay, but not with their face on them: the photos of the
  matches they played in go, and so do the ones they added."""
  photos = everything()
  gone = {match_id for match_id, photo_db in photos.items() if photo_db.user_key in user_keys}
  for user_key in user_keys:
    gone |= {match_db.key.id() for match_db in match_cache.player_matches(user_key)} & set(photos)
  delete(gone)


###############################################################################
# The ones that are missing
###############################################################################
def missing(match_dbs, user_db):
  """The first of these matches that has no photo yet, of the ones user_db played."""
  photos = everything()
  for match_db in match_dbs:
    if user_db.key in (match_db.player1_key, match_db.player2_key):
      if match_db.key.id() not in photos:
        return match_db
  return None


def forgotten(today):
  """{the key of a player: their matches that were logged yesterday and have no photo yet,
  the last one first}."""
  photos, found = everything(), {}
  for match_db in reversed(match_cache.matches()):
    if match_db.date < today - timedelta(OLD_DAYS):
      break
    logged = slam_store.local_date(match_db.created)
    if logged == today - timedelta(1) and match_db.key.id() not in photos:
      for player_key in (match_db.player1_key, match_db.player2_key):
        found.setdefault(player_key, []).append(match_db)
  return found
