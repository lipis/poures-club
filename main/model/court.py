# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model
import util


class Court(model.Base):
  name = ndb.StringProperty(required=True, verbose_name=u'Όνομα')
  phone = ndb.StringProperty(default='', verbose_name=u'Τηλέφωνο')
  google_maps_link = ndb.StringProperty(required=True)
  clay = ndb.IntegerProperty(default=0, verbose_name=u'Χώμα')
  grass = ndb.IntegerProperty(default=0, verbose_name=u'Γρασίδι')
  hard = ndb.IntegerProperty(default=0, verbose_name=u'Σκληρό')
  comments = ndb.StringProperty(default='', verbose_name=u'Σχόλια')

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
