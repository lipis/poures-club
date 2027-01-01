from google.appengine.ext import ndb

import model


class Fan(model.Base):
  """Somebody in the Poures Fan Club (fans.py): whoever joined it, or came to watch a live match.
  They get a number, in the order they came. No name and nothing else about them, unless they sign
  in to keep it."""

  number = ndb.IntegerProperty(required=True)  # and its id
  user_key = ndb.KeyProperty(kind=model.User)  # once they sign in
  # {section: the day that they came in, or None once they have left}. Whoever watched a match
  # before there were sections has none of this, and is in the one of the tennis.
  joined = ndb.JsonProperty()
  idol = ndb.KeyProperty(kind=model.User)  # whoever they came for, one of those behind their gates
  bands = ndb.KeyProperty(kind='MtvBand', repeated=True)  # and the bands of the Studio
  matches = ndb.JsonProperty(default=[])  # the ids of the live matches they watched
  seen = ndb.DateTimeProperty()  # the last time they came
