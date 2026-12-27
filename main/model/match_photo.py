from google.appengine.ext import ndb

import model


class MatchPhoto(ndb.Model):
  """A photo of a match (match_photos.py). Its id is '<id of the match>-<id of whoever
  added it>', so nobody has two. The picture itself is a MatchImage, so listing them
  doesn't load it."""

  match_key = ndb.KeyProperty(kind=model.Match, required=True)
  user_key = ndb.KeyProperty(kind=model.User, required=True)  # who added it
  version = ndb.StringProperty(required=True, indexed=False)
  width = ndb.IntegerProperty(indexed=False)
  height = ndb.IntegerProperty(indexed=False)
  created = ndb.DateTimeProperty(auto_now_add=True)


class MatchImage(ndb.Model):
  """That picture in one size, keyed '<id of the photo>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
