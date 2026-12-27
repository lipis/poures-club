from google.appengine.ext import ndb

import model


class Period(ndb.Model):
  """From the day a coach was hired to the day they left: None while they are there."""

  since = ndb.DateProperty(required=True, indexed=False)
  until = ndb.DateProperty(indexed=False)


class Coaching(model.Base):
  """What one coach is to one member in one sport (coaches.py). Until somebody says yes
  it is only the invitation, and the id of it is the secret end of its address."""

  user_key = ndb.KeyProperty(kind=model.User, required=True)  # who hires
  sport = ndb.StringProperty(required=True)  # coaches.SPORTS, a key of clubs.CLUBS
  kind = ndb.StringProperty(required=True)  # coaches.KINDS
  coach_key = ndb.KeyProperty(kind=model.User)  # nobody yet, while it is an invitation
  refused = ndb.BooleanProperty(default=False)  # they said no to it
  periods = ndb.LocalStructuredProperty(Period, repeated=True)  # the oldest first
  gone = ndb.BooleanProperty(default=False)  # taken off, for as long as there is an undo
  # When the last of all this happened, and what whoever had to hear of it knows.
  changed = ndb.DateTimeProperty(indexed=False)
  told = ndb.StringProperty(default='', indexed=False)
