# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

import model


class PushSubscription(model.Base):
  """One phone or computer where a member turned on notifications (push.py).
  The id is a hash of the endpoint, so the same device is saved once. It's
  deleted when they turn them off, or when the browser says it's gone."""
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  endpoint = ndb.StringProperty(required=True, indexed=False)
  p256dh = ndb.StringProperty(required=True, indexed=False)
  auth = ndb.StringProperty(required=True, indexed=False)

  @classmethod
  def of(cls, user_key):
    return cls.query(cls.user_key == user_key).fetch()
