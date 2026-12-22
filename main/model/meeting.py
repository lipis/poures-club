from google.appengine.ext import ndb

import model


class Meeting(model.Base):
  """A get-together of a club (meetings.py), the Agents first. They happen
  online: when, and maybe what about, the link of the call, and who leads it,
  its shaman. Only the club's members see them."""

  club = ndb.StringProperty(required=True)
  user_key = ndb.KeyProperty(kind=model.User)  # who added it
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  topic = ndb.StringProperty(default='')
  link = ndb.StringProperty(default='')  # of the call, a Meet; https only
  shaman_key = ndb.KeyProperty(kind=model.User)
