from google.appengine.ext import ndb

import model


class LegendPhoto(ndb.Model):
  """A member next to the legend of a hidden tribute (legends.py): one per page,
  the id is the page's key. It's here and not in the repository because the
  repository is public. The page shows it to everyone who opens it."""

  _use_memcache = False
  user_key = ndb.KeyProperty(kind=model.User, required=True)  # who is next to him
  version = ndb.StringProperty(required=True, indexed=False)
  data = ndb.BlobProperty(required=True)
  width = ndb.IntegerProperty(indexed=False)
  height = ndb.IntegerProperty(indexed=False)
  taken = ndb.DateProperty()  # none when the photo didn't say
  place = ndb.StringProperty(default='', indexed=False)
