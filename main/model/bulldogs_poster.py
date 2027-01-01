from google.appengine.ext import ndb


class BulldogsPoster(ndb.Model):
  """The poster on the page of the Bulldogs in one size, keyed '<its version>-<size>'. Which one
  hangs there is in Config (bulldogs.hang)."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
