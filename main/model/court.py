# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model
import util


class Court(model.Base):
  name = ndb.StringProperty(required=True)
  phone = ndb.StringProperty(default='')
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

  FIELDS = {
    'name': fields.String,
    'phone': fields.String,
    'google_maps_link': fields.String,
    'clay': fields.Integer,
    'grass': fields.Integer,
    'hard': fields.Integer,
    'comments': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
