from google.appengine.ext import ndb

import model


class Meeting(model.Base):
  """A get-together of a club (meetings.py), the Agents first. They happen
  online: when, and maybe what about, the link of the call, and who leads it,
  its shaman. Members say that they are in. Only the club's members see
  them."""

  club = ndb.StringProperty(required=True)
  user_key = ndb.KeyProperty(kind=model.User)  # who added it
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  topic = ndb.StringProperty(default='')
  link = ndb.StringProperty(default='')  # of the call, a Meet; https only
  shaman_key = ndb.KeyProperty(kind=model.User)
  named_by = ndb.KeyProperty(kind=model.User)  # who nominated the shaman, until they say yes
  named_at = ndb.DateTimeProperty()  # UTC
  passed_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who said no to the seat
  going_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who said "I'm in", in that order
