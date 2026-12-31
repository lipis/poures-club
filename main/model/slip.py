from google.appengine.ext import ndb

import model


class SlipGo(ndb.Model):
  """What the two of a slip put in."""

  # The moment of the yes, or of the offer while it waits for one.
  at = ndb.DateTimeProperty(required=True)
  pick_key = ndb.KeyProperty(kind=model.User, required=True)  # whom the starter is with
  percent = ndb.IntegerProperty()  # the chance that this one had to win at that moment
  starter_euros = ndb.IntegerProperty(required=True)
  taker_euros = ndb.IntegerProperty(required=True)
  # The live match that they are on. The ones from before 30 December 2026 have none, and wait
  # for the next match of the two.
  live_key = ndb.KeyProperty(kind=model.LiveMatch)
  # bets.ref_of() on the ones from before 29 December 2026, which wait for the end of a bet.
  bet = ndb.StringProperty()


class Slip(model.Base):
  """Money on a live match of two players, between two other people (slips.py). As with a
  Bet, the matches say who won it."""

  starter_key = ndb.KeyProperty(kind=model.User, required=True)
  asked_key = ndb.KeyProperty(kind=model.User)  # who has to say yes
  taker_key = ndb.KeyProperty(kind=model.User)  # and the same one again, once they did
  refused = ndb.DateTimeProperty()  # or when they said no
  player1_key = ndb.KeyProperty(kind=model.User, required=True)
  player2_key = ndb.KeyProperty(kind=model.User, required=True)
  # One, and only the last one matters on those from before: they had comebacks.
  goes = ndb.LocalStructuredProperty(SlipGo, repeated=True)
  over = ndb.BooleanProperty(default=False)  # long enough ago to be off the pages

  def user_keys(self):
    """Everybody on it: the two people and the two players."""
    keys = (self.starter_key, self.asked_key, self.taker_key, self.player1_key, self.player2_key)
    return {key for key in keys if key}

  @classmethod
  def keys_of(cls, user_key):
    """Of the slips that somebody is on."""
    fields = (cls.starter_key, cls.asked_key, cls.taker_key, cls.player1_key, cls.player2_key)
    return {key for field in fields for key in cls.query(field == user_key).fetch(keys_only=True)}


class DemoSlip(Slip):
  """One on a demo (LiveMatch.demo). They have a kind of their own, so nothing that reads the
  real ones ever finds them, and they go away with their match (live_store.erase())."""
