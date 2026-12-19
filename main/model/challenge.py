# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

import model


class Challenge(model.Base):
  """One ranked player challenges another to a normal Elo match. It's only a
  reminder: it's deleted when the two log a match, or when it expires
  (challenges.py), and leaves nothing behind."""
  challenger_key = ndb.KeyProperty(kind=model.User, required=True)
  challenged_key = ndb.KeyProperty(kind=model.User, required=True)
  # open -> accepted, or declined with one of challenges.REASONS.
  status = ndb.StringProperty(default='open', choices=['open', 'accepted', 'declined'])
  reason = ndb.StringProperty(default='')
  answered = ndb.DateTimeProperty()

  def involves(self, user_key):
    return user_key in (self.challenger_key, self.challenged_key)

  def other(self, user_key):
    return self.challenged_key if user_key == self.challenger_key else self.challenger_key
