from google.appengine.ext import ndb

import model


class Sauna(model.Base):
  """The sauna of the Academy (sauna.py): who has a place in it, and the one time that it is hot
  next. There is one, with the id 'sauna'."""

  member_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # picked, in that order
  starts_at = ndb.DateTimeProperty(indexed=False)  # UTC
  seats = ndb.IntegerProperty(default=6, indexed=False)
  line = ndb.StringProperty(default='', indexed=False)  # whatever else there is to say
  off = ndb.BooleanProperty(default=False, indexed=False)
  who_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who is in, in that order
  changed_at = ndb.DateTimeProperty(indexed=False)  # UTC, by whoever runs it
  asked = ndb.BooleanProperty(default=False, indexed=False)  # whether the others have heard of it
  told = ndb.TextProperty(default='')  # what the phones said of it last
