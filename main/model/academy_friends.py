from google.appengine.ext import ndb

import model


class AcademyFriends(model.Base):
  """The clubs that the Academy is friends with (academy_friends.py). There is one."""

  clubs = ndb.JsonProperty(default=[])  # as academy_friends.read() says
  # Whether the one that is there from the start is in them (metrisis.py), or was taken off.
  has_first = ndb.BooleanProperty(default=False)
