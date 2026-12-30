"""What whoever rides added to the page of road.py by themselves (road_own.py), in the
datastore: one entity knows all of it, and each photo has its own."""

from google.appengine.ext import ndb

import model
import road_own

OWN = 'road-own'  # the model.RunLog, and how the id of each model.RunFilmPart begins


def photo_key(photo_id):
  return ndb.Key(model.RunFilmPart, '%s-%s' % (OWN, photo_id))


def saved():
  own_db = model.RunLog.get_by_id(OWN)
  return own_db.data if own_db else {}


@ndb.transactional()
def change(how, *args):
  """how(what there is, *args) gives what takes its place."""
  own_db = model.RunLog.get_by_id(OWN) or model.RunLog(id=OWN, data={})
  own_db.data = how(own_db.data, *args)
  own_db.put()


def add_photo(photo, jpeg):
  # The photo first: one that is known can always be shown.
  model.RunFilmPart(key=photo_key(photo['id']), data=jpeg).put()
  change(road_own.add_photo, photo)


def take_back(what):
  change(road_own.take_back, what)
  photo_key(what).delete()
