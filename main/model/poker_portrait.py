from google.appengine.ext import ndb


class PokerPortrait(ndb.Model):
  """The photo that the chairman of the casino has on the wall of their office, in place of
  the one of their profile (control/poker_chairman.py). The id is the member's: it goes with
  them, and whoever has the chair after them starts with their own. Only the club sees it."""

  _use_memcache = False
  version = ndb.StringProperty(required=True, indexed=False)
  data = ndb.BlobProperty(required=True)
  width = ndb.IntegerProperty(indexed=False)
  height = ndb.IntegerProperty(indexed=False)
