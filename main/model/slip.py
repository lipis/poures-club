from google.appengine.ext import ndb

import model


class SlipGo(ndb.Model):
  """One match of a slip: the first one, or a comeback."""

  at = ndb.DateTimeProperty(required=True)  # only what is played after this counts
  pick_key = ndb.KeyProperty(kind=model.User, required=True)  # whom the starter is with
  # What each of the two loses with their player.
  starter_euros = ndb.IntegerProperty(required=True)
  taker_euros = ndb.IntegerProperty(required=True)


class Slip(model.Base):
  """Money on the next match of two players, between two people who are each with a
  different one (slips.py). As with a Bet, the matches say who won it."""

  starter_key = ndb.KeyProperty(kind=model.User, required=True)
  taker_key = ndb.KeyProperty(kind=model.User)  # None while it waits for somebody
  player1_key = ndb.KeyProperty(kind=model.User, required=True)  # whom the starter picked
  player2_key = ndb.KeyProperty(kind=model.User, required=True)
  goes = ndb.LocalStructuredProperty(SlipGo, repeated=True)
  fan_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # with whoever is behind
  eaten = ndb.DateTimeProperty()  # when they'd had the dinner
  over = ndb.BooleanProperty(default=False)  # and long enough ago to be off the pages

  def user_keys(self):
    """Everybody on it: the two people and the two players."""
    keys = (self.starter_key, self.taker_key, self.player1_key, self.player2_key)
    return {key for key in keys if key}

  @classmethod
  def keys_of(cls, user_key):
    """Of the slips that somebody is on."""
    fields = (cls.starter_key, cls.taker_key, cls.player1_key, cls.player2_key)
    return {key for field in fields for key in cls.query(field == user_key).fetch(keys_only=True)}
