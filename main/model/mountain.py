from google.appengine.ext import ndb

from .base import Base


class Mountain(Base):
  """What whoever runs Snow says of a mountain (mountains.py), keyed by its key. The rest of it is
  in the code."""

  state = ndb.StringProperty(default='', indexed=False)  # mountains.STATES, for the day of said_on
  line = ndb.StringProperty(default='', indexed=False)  # the same
  said_on = ndb.DateProperty(indexed=False)
  prices = ndb.JsonProperty()  # the ones of mountains.prices_of() that they have changed
  things = ndb.TextProperty(default='')  # mountains.thing_of(), '' for the ones in the code
  stays = ndb.TextProperty(default='')  # mountains.stay_of(), the same
