# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model
import util


class Elo(model.Base):
  day_key = ndb.KeyProperty(kind=model.Day, required=True, verbose_name=u'Day')
  user_key = ndb.KeyProperty(kind=model.User, required=True, verbose_name=u'User')
  elo = ndb.FloatProperty(required=True)

  FIELDS = {
    'day_key': fields.Key,
    'user_key': fields.Key,
    'elo': fields.Float,
  }

  FIELDS.update(model.Base.FIELDS)
