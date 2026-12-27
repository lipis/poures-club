from google.appengine.ext import ndb

import model


class SecretPage(model.Base):
  """Whether a personal page (secret_pages.py) is open, which is what the site calls
  public, and since when, and the words an admin gave its address, or None for the two it
  starts with. The id is the key of the page; without one it is private."""

  open = ndb.BooleanProperty(default=False, indexed=False)
  opened = ndb.DateTimeProperty(indexed=False)
  words = ndb.StringProperty(indexed=False)
