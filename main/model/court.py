# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model
import util


class Court(model.Base):
  name = ndb.StringProperty(required=True)
  phone = ndb.StringProperty(default='')
  address = ndb.StringProperty(required=True)
  google_maps_link = ndb.StringProperty(required=True)
  clay = ndb.IntegerProperty(default=0)
  grass = ndb.IntegerProperty(default=0)
  hard = ndb.IntegerProperty(default=0)
  comments = ndb.StringProperty(default='')

  @classmethod
  def get_dbs(cls, order=None, **kwargs):
    return super(Court, cls).get_dbs(
      order=order or util.param('order') or 'name',
      **kwargs
    )

  def get_match_dbs(self, **kwargs):
    return model.Match.get_dbs(court_key=self.key, **kwargs)

  @classmethod
  def _pre_delete_hook(cls, key):
    court_db = key.get()
    match_keys = court_db.get_match_dbs(keys_only=True, limit=-1)[0]
    ndb.delete_multi(match_keys)

  FIELDS = {
    'name': fields.String,
    'phone': fields.String,
    'address': fields.String,
    'google_maps_link': fields.String,
    'clay': fields.Integer,
    'grass': fields.Integer,
    'hard': fields.Integer,
    'comments': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
