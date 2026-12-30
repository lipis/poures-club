from google.appengine.ext import ndb

import model


class Watch(model.Base):
  """What a member brought from their Apple Watch or from Strava, for the rankings
  (watches.py). The id is the member's, and a new file takes the place of the last.
  The runs, the rides and the hikes themselves are in a RunLog next to it."""

  source = ndb.StringProperty(required=True, choices=['apple', 'strava'], indexed=False)
  # In the shape of garmin/records.json. Without trails it is from before we read hikes.
  records = ndb.JsonProperty(default={}, indexed=False)
  trails = ndb.JsonProperty(indexed=False)
  total = ndb.IntegerProperty(default=0, indexed=False)  # metres, of all their sports
  runs = ndb.IntegerProperty(default=0, indexed=False)
  rides = ndb.IntegerProperty(default=0, indexed=False)
  hikes = ndb.IntegerProperty(default=0, indexed=False)
  brought = ndb.DateProperty(required=True, indexed=False)

  @classmethod
  def keys_of(cls, member_id):
    """Both of theirs: this one and all that is in it."""
    return ndb.Key(cls, member_id), ndb.Key(model.RunLog, 'watch-%s' % member_id)
