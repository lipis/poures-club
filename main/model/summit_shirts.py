from google.appengine.ext import ndb

import model


class SummitShirts(model.Base):
  """The T-shirts of the summits that a member wants, and the size that they wear
  (summit_shirt_store.py). The id is theirs."""

  size = ndb.StringProperty(indexed=False)  # summit_shirts.SIZES
  wants = ndb.StringProperty(repeated=True, indexed=False)  # porto-2027/rock
