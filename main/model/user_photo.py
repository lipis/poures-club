# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb


class UserPhoto(ndb.Model):
  """A player's uploaded photo: one per user, keyed by the user's id.

  Kept apart from User so that lists of players don't load the image bytes.
  """
  data = ndb.BlobProperty(required=True)
  created = ndb.DateTimeProperty(auto_now=True)
