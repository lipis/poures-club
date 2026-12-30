from google.appengine.ext import ndb

import model


class DeletedLive(model.Base):
  """A deleted live match, whole, in a kind of its own: nothing that shows or counts the live
  ones can find it here. Its id is the number of the match, which stays taken in the meantime.
  `created` is when it was deleted, and live_store.restore() puts it back for live_store.KEPT
  from then."""

  live = ndb.LocalStructuredProperty(model.LiveMatch, keep_keys=True)
  crowd = ndb.LocalStructuredProperty(model.LiveCrowd, keep_keys=True)  # None: nobody watched
  match = ndb.LocalStructuredProperty(model.Match, keep_keys=True)  # what was saved of it
  # That one is still there, without its broadcast: it was there before it went live.
  stays = ndb.BooleanProperty(default=False)
  slam_id = ndb.IntegerProperty()  # and the Slam that it counted for
  fans = ndb.IntegerProperty(repeated=True)  # the numbers of those who have it on their ticket
  user_key = ndb.KeyProperty(kind=model.User)  # who deleted it, None without an account
