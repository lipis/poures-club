# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model
import util


class Day(model.Base):
  date = ndb.DateProperty(required=True)
  notes = ndb.StringProperty(default='')

  @classmethod
  def get_dbs(cls, order=None, **kwargs):
    return super(Day, cls).get_dbs(
      order=order or util.param('order') or '-date',
      **kwargs
    )

  def get_elo_dbs(self, **kwargs):
    return model.Elo.get_dbs(day_key=self.key, **kwargs)

  @classmethod
  def _pre_delete_hook(cls, key):
    elo_keys = model.Elo.query(model.Elo.day_key == key).fetch(keys_only=True)
    ndb.delete_multi(elo_keys)

  FIELDS = {
    'date': fields.DateTime,
    'notes': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
