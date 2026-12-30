"""What is saved of the streams (streams.py): one entity for each member who has one, which knows
all of it but the pictures themselves."""

from google.appengine.ext import ndb

import model
import streams

SIZES = ('full', 'thumb')


def image_key(photo_id, size):
  return ndb.Key(model.StreamImage, '%s-%s' % (photo_id, size))


def image_keys(photos):
  return [image_key(one['id'], size) for one in photos for size in SIZES]


def of(user_ids):
  """The one of each of these members, also of those who have nothing yet."""
  found = ndb.get_multi([ndb.Key(model.Stream, user_id) for user_id in user_ids])
  return [db or model.Stream(id=user_id) for db, user_id in zip(found, user_ids)]


@ndb.transactional()
def _change(user_id, how):
  """how(their model.Stream) changes it, also when two of these come at once."""
  [stream_db] = of([user_id])
  how(stream_db)
  stream_db.put()
  return stream_db


def call(user_id, name, url):
  """What they are called in there, and where their album is."""
  return _change(user_id, lambda stream_db: stream_db.populate(name=name, url=url))


def add(user_id, one, images):
  """images: its JPEG in each of the SIZES."""
  # The images first: a photo that is listed can always be shown.
  ndb.put_multi(
    [
      model.StreamImage(key=image_key(one['id'], size), data=data)
      for size, data in zip(SIZES, images)
    ]
  )
  stream_db = _change(user_id, lambda db: db.populate(photos=streams.with_more(db.photos, [one])))
  if one not in stream_db.photos:  # somebody was faster
    ndb.delete_multi(image_keys([one]))


def drop(user_id, photo_id):
  """Whether it was there."""
  gone = [one for one in of([user_id])[0].photos if one['id'] == photo_id]
  if gone:
    _change(user_id, lambda db: db.populate(photos=streams.without(db.photos, photo_id)))
    ndb.delete_multi(image_keys(gone))
  return bool(gone)


def forget(user_ids, kept=None):
  """These members are on their way out. What there was of them goes too, or to `kept`, when they
  are going to be part of that one."""
  gone = [db for db in ndb.get_multi([ndb.Key(model.Stream, one) for one in user_ids]) if db]
  photos = [one for db in gone for one in db.photos]

  def take(stream_db):
    for db in gone:
      if not stream_db.name and not stream_db.url:
        stream_db.populate(name=db.name, url=db.url)
    stream_db.photos = streams.with_more(stream_db.photos, photos)

  if gone and kept:
    stay = _change(kept, take).photos
    photos = [one for one in photos if one not in stay]
  ndb.delete_multi(image_keys(photos) + [db.key for db in gone])
