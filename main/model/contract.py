from google.appengine.ext import ndb

import model


class Period(ndb.Model):
  """From the day somebody was hired to the day they left: None while they are there."""

  since = ndb.DateProperty(required=True, indexed=False)
  until = ndb.DateProperty(indexed=False)


class Contract(model.Base):
  """What somebody in a team is to its member, in one sport (teams.py). Until they sign
  it is only an offer, and the id of it is the secret end of its address."""

  # Whose team it is. None for as long as it only puts them in the list that everybody
  # hires from: by_key made it then, and career is what they say about them.
  user_key = ndb.KeyProperty(kind=model.User)
  by_key = ndb.KeyProperty(kind=model.User)
  career = ndb.LocalStructuredProperty(model.Career)
  sport = ndb.StringProperty(required=True)  # teams.SPORTS, a key of clubs.CLUBS
  role = ndb.StringProperty(required=True)  # a key of teams.ROLES
  # Who it is for, as somebody typed it, for as long as it is an offer. Whoever signs in
  # with that email finds it.
  name = ndb.StringProperty(default='', indexed=False)
  country = ndb.StringProperty(default='', indexed=False)  # flags.WORLD
  email = ndb.StringProperty(default='')
  # Whoever signed it, or is asked to and has an account already.
  outsider_key = ndb.KeyProperty(kind=model.User)
  refused = ndb.BooleanProperty(default=False)  # they said no to it
  # The oldest first, and none before they sign.
  periods = ndb.LocalStructuredProperty(Period, repeated=True)
  gone = ndb.BooleanProperty(default=False)  # taken off, for as long as there is an undo
  # When the last of all this happened, and what whoever had to hear of it knows.
  changed = ndb.DateTimeProperty(indexed=False)
  told = ndb.StringProperty(default='', indexed=False)
  # The member's personal records that they know of, and the `watch` those came from.
  seen = ndb.JsonProperty(default={})
