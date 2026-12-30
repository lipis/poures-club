from google.appengine.ext import ndb

import model


class Blackboard(ndb.Model):
  """What is on the blackboard of the Academy (blackboard.py). There is one."""

  line = ndb.TextProperty(default='')
  line_by = ndb.KeyProperty(kind=model.User, indexed=False)
  line_at = ndb.DateTimeProperty(indexed=False)  # UTC
  wiped = ndb.BooleanProperty(default=False, indexed=False)
  photo = ndb.StringProperty(default='', indexed=False)  # its version, '' without one
  photo_by = ndb.KeyProperty(kind=model.User, indexed=False)
  photo_day = ndb.DateProperty(indexed=False)
  width = ndb.IntegerProperty(indexed=False)
  height = ndb.IntegerProperty(indexed=False)


class BlackboardImage(ndb.Model):
  """Its photo in one size, keyed '<its version>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
