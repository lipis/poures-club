from google.appengine.ext import ndb

import model


class DeletedNight(model.Base):
  """A deleted poker night, whole, in a kind of its own: nothing that lists or
  counts the nights can find it here. `created` is when it was deleted, and
  poker_store.restore() puts it back for KEEP_DAYS from then."""

  night = ndb.LocalStructuredProperty(model.PokerNight, keep_keys=True)
  user_key = ndb.KeyProperty(kind=model.User)  # who deleted it; None: the site, as nobody played
  # The people on the list of a special night heard that it is off
  # (poker_notify.send_off()).
  told = ndb.BooleanProperty(default=False)
