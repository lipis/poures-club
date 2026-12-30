from google.appengine.ext import ndb

import model


class TvFollower(model.Base):
  """A phone or a computer that rings for something on Poures TV (tv_follows.py), with an
  account or without one. The id is that of its subscription (push.subscription_id), so it is
  saved once. It is deleted when it follows nothing any more, or when the browser says that it
  is gone. Not one of the club's (model.PushSubscription): nothing that is for the members gets
  here."""

  follows = ndb.StringProperty(repeated=True)  # as in tv_follows.py
  # {what it follows: [the marks of the last news that it heard]}, so that it never hears the
  # same thing again.
  told = ndb.JsonProperty(default={}, indexed=False)
  lang = ndb.StringProperty(default='', indexed=False)  # of the page, the last time that it was on
  zone = ndb.StringProperty(default='', indexed=False)  # and the clock of whoever has it
  seat = ndb.StringProperty(default='', indexed=False)  # how they are counted (audience.who_asks)
  user_key = ndb.KeyProperty(kind=model.User)
  endpoint = ndb.StringProperty(required=True, indexed=False)
  p256dh = ndb.StringProperty(required=True, indexed=False)
  auth = ndb.StringProperty(required=True, indexed=False)
