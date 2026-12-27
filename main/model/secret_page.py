from google.appengine.ext import ndb

import model


class SecretPage(model.Base):
  """Whether a personal page (secret_pages.py) is open to whoever has its address.
  The id is the key of the page; without one it is closed."""

  open = ndb.BooleanProperty(default=False, indexed=False)
