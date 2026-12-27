"""The photos of a match (Lipis, 2026-12-27: "maximum one photo from each player or the
spectator, but only one for each") and the reminder for a player who forgot theirs.

1. Whoever played in a match or was there to watch it has room for one photo of it, from
   Google Photos. Another one takes the place of their one before. There is no deadline:
   the old matches can have theirs too.
2. Nobody checks who was there: a member of the club who says so may add one. Somebody who
   only signed in may not (User.is_club_member), unless the match was live and they watched
   it (live_store.watched).
3. Everybody who sees the match sees them: as Polaroids on its page, the two players'
   first, and small next to the score in the lists.
4. Until their own is there, each of the two has a dark Polaroid on the match's page and,
   for as long as the match is recent (match_my.edit_since), on their homepage.
5. Their phone says it once, on the day after the match was logged (push.photos_missing):
   by then what the camera took is in Google Photos too. Nobody reminds the spectators.

They are no part of their model.Match: a match is saved again every time the Elo is worked
out, and a photo that came in at that moment would be lost."""

from datetime import timedelta
import uuid

from google.appengine.api import memcache
from google.appengine.ext import ndb

import live_store
import match_cache
import model
import slam_store

SIZES = ('full', 'thumb', 'small')
SMALL = 240  # pixels, for the lists
OLD_DAYS = 7  # a match that was logged this long after it was played stays quiet
PHOTOS_KEY = 'match_photos:%s'


def by_ref(ref):
  """The match with this id, as it is written in an address, or None."""
  return next((db for db in match_cache.matches() if str(db.key.id()) == ref), None)


def played(match_db, user_key):
  return user_key in (match_db.player1_key, match_db.player2_key)


def may_add(match_db, user_db):
  """Whether they may have a photo there, the first or another in its place."""
  return bool(
    match_db
    and user_db
    and (
      played(match_db, user_db.key)
      or user_db.is_club_member()
      or live_store.watched(match_db, user_db)
    )
  )


def may_delete(photo_db, user_db):
  return bool(photo_db and user_db and (user_db.admin or user_db.key == photo_db.user_key))


###############################################################################
# The photos there are
###############################################################################
def _load(gen):
  photos = memcache.get(PHOTOS_KEY % gen)
  if photos is None:
    photos = {}
    for photo_db in sorted(model.MatchPhoto.query(), key=lambda photo_db: photo_db.created):
      photos.setdefault(photo_db.match_key.id(), []).append(photo_db)
    try:
      memcache.set(PHOTOS_KEY % gen, photos, time=7 * 24 * 3600)
    except ValueError:  # too big for one memcache value: every instance keeps its own
      pass
  return photos


def everything():
  """{the id of a match: its photos, in the order they came}, kept the way the matches are."""
  gen = match_cache.generation()
  return match_cache.cached('photos', lambda: _load(gen), gen=gen)


def of(match_db):
  """The photos of a match: the two players' first, in the order of the scoreboard."""
  order = [match_db.player1_key, match_db.player2_key]
  photos = everything().get(match_db.key.id(), [])
  return sorted(photos, key=lambda db: (order + [db.user_key]).index(db.user_key))


def by(match_db, user_key):
  """Their own photo of a match, or None."""
  photos = everything().get(match_db.key.id(), [])
  return next((photo_db for photo_db in photos if photo_db.user_key == user_key), None)


def with_version(match_id, version):
  photos = everything().get(match_id, [])
  return next((photo_db for photo_db in photos if photo_db.version == version), None)


def image_keys(photo_id):
  return [ndb.Key(model.MatchImage, '%s-%s' % (photo_id, size)) for size in SIZES]


def save(match_id, user_key, images, size):
  """In the place of their one before. images: the JPEGs of SIZES."""
  photo_id = '%s-%s' % (match_id, user_key.id())
  # The images first: a photo that is there can always be shown.
  ndb.put_multi(
    [model.MatchImage(key=key, data=data) for key, data in zip(image_keys(photo_id), images)]
  )
  model.MatchPhoto(
    id=photo_id,
    match_key=ndb.Key(model.Match, match_id),
    user_key=user_key,
    version=uuid.uuid4().hex,
    width=size[0],
    height=size[1],
  ).put()
  match_cache.invalidate()


def delete(photo_dbs):
  ndb.delete_multi(
    [key for photo_db in photo_dbs for key in [photo_db.key, *image_keys(photo_db.key.id())]]
  )
  match_cache.invalidate()


def match_deleted(match_id):
  delete(everything().get(match_id, []))


def forget(user_keys):
  """A deleted member's matches stay, but not with their face on them: every photo of the
  matches they played in goes, and so do the ones they added to others."""
  theirs = {match_db.key.id() for key in user_keys for match_db in match_cache.player_matches(key)}
  delete(
    [
      photo_db
      for match_id, photo_dbs in everything().items()
      for photo_db in photo_dbs
      if match_id in theirs or photo_db.user_key in user_keys
    ]
  )


###############################################################################
# The ones that are missing
###############################################################################
def missing(match_dbs, user_db):
  """The first of these matches that user_db played in and has no photo of, or None."""
  for match_db in match_dbs:
    if played(match_db, user_db.key) and not by(match_db, user_db.key):
      return match_db
  return None


def forgotten(today):
  """{the key of a player: their matches that were logged yesterday and have no photo from
  them, the last one first}."""
  found = {}
  for match_db in reversed(match_cache.matches()):
    if match_db.date < today - timedelta(OLD_DAYS):
      break
    if slam_store.local_date(match_db.created) == today - timedelta(1):
      for player_key in (match_db.player1_key, match_db.player2_key):
        if not by(match_db, player_key):
          found.setdefault(player_key, []).append(match_db)
  return found
