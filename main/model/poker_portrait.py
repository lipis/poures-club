from google.appengine.ext import ndb


class PokerPortrait(ndb.Model):
  """The photo that the owner of the Poker club has on the wall of their office, in place of
  the one of their profile (control/poker_office.py). The id is the member's: it goes with
  them, and whoever has it after them starts with their own. Only the club sees it."""

  _use_memcache = False
  version = ndb.StringProperty(required=True, indexed=False)
  data = ndb.BlobProperty(required=True)
  width = ndb.IntegerProperty(indexed=False)
  height = ndb.IntegerProperty(indexed=False)
