# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb


class ClubLogo(ndb.Model):
  """The club's own logo from Admin > Config: one entity, id 'logo', a 512px
  square PNG (club_logo.square_png). Kept apart from Config so the config
  doesn't carry the image bytes. Config.logo_version says which one is live."""
  data = ndb.BlobProperty(required=True)
  created = ndb.DateTimeProperty(auto_now=True)

  ID = 'logo'

  @classmethod
  def get_png(cls):
    logo_db = cls.get_by_id(cls.ID)
    return logo_db.data if logo_db else None
