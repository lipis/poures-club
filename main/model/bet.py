from google.appengine.ext import ndb

import model


class Bet(model.Base):
  """A bet between two players: their sets against each other, for a dinner for two
  (bets.py). Who won it isn't saved: the matches say it, today and after a correction."""

  challenger_key = ndb.KeyProperty(kind=model.User, required=True)
  challenged_key = ndb.KeyProperty(kind=model.User, required=True)
  # open: turn_key has to answer it. agreed: it waits for whoever sets the bets. on: the
  # sets count. chicken: turn_key didn't dare. retired: turn_key left the ranking while it
  # was on. The last two happened when it was answered.
  status = ndb.StringProperty(
    default='open', choices=['open', 'agreed', 'on', 'chicken', 'retired']
  )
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
  """The dinner of a bet: when it is, who else comes, what they order, the bill, and its
  picture, the last thing of a bet. One for each: the id is the ref of the bet (bets.py).
  The picture itself is a BetImage, so listing them doesn't load it."""

  at = ndb.DateTimeProperty(indexed=False)
  told = ndb.BooleanProperty(default=False, indexed=False)  # every member has heard of it
  heard = ndb.DateTimeProperty(indexed=False)  # the time that whoever comes heard last
  # Whoever the two invited, or asked to come: where they are now, and for somebody who isn't
  # on the site also a name, the key of their link and a phone (bet_guests.py).
  guests = ndb.JsonProperty(default={})
  # Of the order: what everybody drinks, and what the two did to the dishes (bet_order.py).
  changes = ndb.JsonProperty(default=[])
  # The table at the restaurant, as it was booked: [for how many, for when].
  booked = ndb.JsonProperty()
  # What the members at the table said to the paparazzi: {their id: yes or no}.
  press = ndb.JsonProperty(default={})
  bill = ndb.IntegerProperty(indexed=False)  # the number of the waiter, in cents
  tip = ndb.IntegerProperty(indexed=False)  # in %, once whoever lost has picked it
  treat = ndb.StringProperty(indexed=False)  # the id of whoever took the whole bill
  # Of the picture, once there is one: who added it, and when the first one came.
  user_key = ndb.KeyProperty(kind=model.User)
  version = ndb.StringProperty(indexed=False)
  width = ndb.IntegerProperty(indexed=False)
  height = ndb.IntegerProperty(indexed=False)
  created = ndb.DateTimeProperty()


class BetImage(ndb.Model):
  """That picture in one size, keyed '<ref>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
