from google.appengine.ext import ndb

import model


class Meetup(model.Base):
  """A last-minute one of the Bulldogs, by invitation (meetups.py). Only whoever is in it sees
  it, whoever runs the club and the admins don't."""

  user_key = ndb.KeyProperty(kind=model.User)  # who invites
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  why = ndb.StringProperty(default='', indexed=False)
  invited_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # without whoever invites
  here_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who has checked in
  off_at = ndb.DateTimeProperty(indexed=False)  # when it was called off, until they take it back
