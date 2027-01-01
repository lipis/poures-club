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
  # The Academy itself hires them, for its own team, whoever else they work for (user_key is None).
  for_academy = ndb.BooleanProperty(default=False)
  sport = ndb.StringProperty(required=True)  # teams.SPORTS, a key of clubs.CLUBS
  role = ndb.StringProperty(required=True)  # a key of teams.ROLES
  # Who it is for, as somebody typed it, for as long as it is an offer. Whoever signs in
  # with that email finds it.
  name = ndb.StringProperty(default='', indexed=False)
  country = ndb.StringProperty(default='', indexed=False)  # flags.WORLD
  email = ndb.StringProperty(default='')
  # Whoever signed it, or is asked to and has an account already: another member, or
  # somebody from outside. The datastore has its first name, from when it was only those.
  worker_key = ndb.KeyProperty('outsider_key', kind=model.User)
  # It was their own idea: they asked for the seat, and the player says yes or no.
  applied = ndb.BooleanProperty(default=False)
  refused = ndb.BooleanProperty(default=False)  # whoever was asked said no to it
  # When whoever was asked said yes, for as long as it waits for their diploma (diplomas.py).
  agreed = ndb.DateTimeProperty(indexed=False)
  # The oldest first, and none before they sign.
  periods = ndb.LocalStructuredProperty(Period, repeated=True)
  gone = ndb.BooleanProperty(default=False)  # taken off, for as long as there is an undo
  # When the last of all this happened, and what whoever had to hear of it knows.
  changed = ndb.DateTimeProperty(indexed=False)
  told = ndb.StringProperty(default='', indexed=False)
  # The member's personal records that they know of, and the `watch` those came from.
  seen = ndb.JsonProperty(default={})

  def _post_put_hook(self, future):
    import teams

    # Until a transaction is over, everybody else still reads what was there.
    ndb.get_context().call_on_commit(teams.forget_waits)

  @classmethod
  def _post_delete_hook(cls, key, future):
    import teams

    teams.forget_waits()
