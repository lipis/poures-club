from google.appengine.ext import ndb

import model


class Evening(model.Base):
  """A get-together of the Bulldogs at their pub (bulldogs.py). There is one a day at most, so
  its id is the day: 2027-01-08. What they do at the door next to
  it is another one each: 2027-01-08-food, and so on for the rest of bulldogs.DOORS.
  Only the members of the club see them."""

  user_key = ndb.KeyProperty(kind=model.User)  # who called it
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  what = ndb.StringProperty(default='', indexed=False)  # one of bulldogs.WHAT, '' as it comes
  why = ndb.StringProperty(default='', indexed=False)  # in their own words, '' as it comes
  note = ndb.StringProperty(default='', indexed=False)  # on the back of its beer mat
  going_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who is in, in that order
  pack_keys = ndb.KeyProperty(kind='Pack', repeated=True)  # the groups whose night it is (packs.py)
  off_key = ndb.KeyProperty(kind=model.User)  # who called it off: until they take that back
  off_at = ndb.DateTimeProperty(indexed=False)  # and when that was
