from google.appengine.ext import ndb

import model


class PokerAddress(model.Base):
  """Where a member's poker place really is (poker_address.py), by their id. It is apart from
  the rest of the place (PokerHouses), which goes to many pages, and nothing can look for one
  by what is in it."""

  street = ndb.StringProperty(default='', indexed=False)  # as it was typed
  bell = ndb.StringProperty(default='', indexed=False)  # which one, and the floor
  by_key = ndb.KeyProperty(kind=model.User, indexed=False)  # whoever typed it
