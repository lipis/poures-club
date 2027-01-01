from google.appengine.ext import ndb

import model


class Pack(model.Base):
  """A group of the Bulldogs with a night of its own every week (packs.py). Only the members of
  the club see them."""

  user_key = ndb.KeyProperty(kind=model.User)  # who started it
  name = ndb.StringProperty(required=True, indexed=False)
  weekday = ndb.IntegerProperty(required=True, indexed=False)  # Monday is 0
  at = ndb.TimeProperty(required=True, indexed=False)  # the hour in Greece
  crew_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who has signed up
  crew_since = ndb.DateProperty(repeated=True, indexed=False)  # and when, in the same order
  # What somebody suggests, {field: value} of only what changes, and who has said what to it.
  idea = ndb.JsonProperty()
  idea_key = ndb.KeyProperty(kind=model.User)
  idea_at = ndb.DateTimeProperty(indexed=False)
  yes_keys = ndb.KeyProperty(kind=model.User, repeated=True)
  no_keys = ndb.KeyProperty(kind=model.User, repeated=True)
