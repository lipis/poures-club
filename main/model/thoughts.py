from google.appengine.ext import ndb

import model


class Thoughts(model.Base):
  """What somebody has told the one who listens, who asked for ten thoughts in a week
  (thoughts.py). The id is that of the member."""

  asked = ndb.DateTimeProperty(required=True, indexed=False)  # when the last of their weeks began
  stopped = ndb.BooleanProperty(default=False, indexed=False)  # before it was over
  # In the order they came: {'id', 'at', 'text'}, with the 'spark' that it was written under, and
  # with an 'answer' and the time it was 'answered' once there is one.
  lines = ndb.JsonProperty(default=[], compressed=True)
  # Up to when the phones have said everything: what they wrote, and what they heard back.
  rung = ndb.DateTimeProperty(indexed=False)
  heard = ndb.DateTimeProperty(indexed=False)
  seen = ndb.DateTimeProperty(indexed=False)  # up to when the one who listens has read them
  hidden = ndb.DateProperty(indexed=False)  # the last day that they said "later"
  reminded = ndb.DateProperty(indexed=False)  # and the last one that their phone reminded them
