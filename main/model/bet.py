from google.appengine.ext import ndb

import model


class Bet(model.Base):
  """A bet between two players: their sets against each other, for a dinner for two
  (bets.py). Who won it isn't saved: the matches say it, today and after a correction."""

  challenger_key = ndb.KeyProperty(kind=model.User, required=True)
  challenged_key = ndb.KeyProperty(kind=model.User, required=True)
  # open: turn_key has to answer it. agreed: it waits for whoever sets the bets. on: the
  # sets count. chicken: turn_key didn't dare.
  status = ndb.StringProperty(default='open', choices=['open', 'agreed', 'on', 'chicken'])
  turn_key = ndb.KeyProperty(kind=model.User, required=True)
  # Of the challenger and of the challenged: how many more sets each has to win and,
  # once it is on, how many against the other in all.
  sets = ndb.IntegerProperty(repeated=True)
  goals = ndb.IntegerProperty(repeated=True)
  place = ndb.StringProperty(required=True)  # bet_places.PLACES
  offered = ndb.DateTimeProperty(required=True)  # the last offer
  answered = ndb.DateTimeProperty()
  put_on = ndb.DateTimeProperty()

  def involves(self, user_key):
    return user_key in (self.challenger_key, self.challenged_key)

  def other(self, user_key):
    return self.challenged_key if user_key == self.challenger_key else self.challenger_key


class BetDinner(ndb.Model):
  """The picture of the dinner, the last thing of a bet. One for each: the id is the ref
  of the bet (bets.py). The picture itself is a BetImage, so listing them doesn't load it."""

  user_key = ndb.KeyProperty(kind=model.User)  # who added it
  version = ndb.StringProperty(required=True, indexed=False)
  width = ndb.IntegerProperty(indexed=False)
  height = ndb.IntegerProperty(indexed=False)
  created = ndb.DateTimeProperty(auto_now_add=True)


class BetImage(ndb.Model):
  """That picture in one size, keyed '<ref>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
