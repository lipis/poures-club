from google.appengine.ext import ndb

import model


class Outing(model.Base):
  """A run, a ride or a day on a mountain that the crew goes out for together (outings.py)."""

  by_key = ndb.KeyProperty(kind=model.User, required=True)
  kind = ndb.StringProperty(required=True, indexed=False)
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  where = ndb.StringProperty(required=True, indexed=False)
  line = ndb.StringProperty(default='', indexed=False)  # whatever else there is to say
  off = ndb.BooleanProperty(default=False, indexed=False)
  who_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who is in, in that order
  changed_at = ndb.DateTimeProperty(indexed=False)  # UTC, by whoever runs it
  told = ndb.TextProperty(default='')  # what the phones said of it last
  asked = ndb.StringProperty(repeated=True, indexed=False)  # the clubs that have heard of it
