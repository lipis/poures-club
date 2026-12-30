from google.appengine.ext import ndb


class Stream(ndb.Model):
  """A member as they are in somebody's Google Photos (streams.py). Its id is theirs."""

  name = ndb.StringProperty(default='', indexed=False)  # what they are called in there
  url = ndb.StringProperty(default='', indexed=False)  # of their album, when it is known
  photos = ndb.JsonProperty(default=[])  # what was picked from it, each a streams.as_one()


class StreamImage(ndb.Model):
  """One of those photos in one size, keyed '<id of the photo>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
