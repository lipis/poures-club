from google.appengine.ext import ndb

import model


class SecretPage(model.Base):
  """Whether a personal page (secret_pages.py) is open, which is what the site calls
  public, and since when, the words an admin gave its address, or None for the two it
  starts with, and whoever it is about, for a page that doesn't have them in the code. The
  id is the key of the page; without one it is private.

  The rest is only of one that somebody was picked for (athlete_pages.py): since when, by whom,
  what for (deeds.py) and how much of it there was on that day, and in what words, if they wrote
  any."""

  open = ndb.BooleanProperty(default=False, indexed=False)
  opened = ndb.DateTimeProperty(indexed=False)
  words = ndb.StringProperty(indexed=False)
  user_key = ndb.KeyProperty(kind=model.User, indexed=False)
  given = ndb.DateTimeProperty(indexed=False)
  by_key = ndb.KeyProperty(kind=model.User, indexed=False)
  deed = ndb.StringProperty(indexed=False)
  was = ndb.FloatProperty(indexed=False)  # seconds or metres
  said = ndb.StringProperty(indexed=False)
