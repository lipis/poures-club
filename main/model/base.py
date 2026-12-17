# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb
import flask

from api import fields
import config
import util


class Base(ndb.Model):
  created = ndb.DateTimeProperty(auto_now_add=True)
  modified = ndb.DateTimeProperty(auto_now=True)
  version = ndb.IntegerProperty(default=config.CURRENT_VERSION_TIMESTAMP)

  @classmethod
  def get_by(cls, name, value):
    return cls.query(getattr(cls, name) == value).get()

  @classmethod
  def get_dbs(cls, query=None, ancestor=None, order=None, limit=None, cursor=None, **kwargs):
    limit = limit or util.param('limit', int)
    if limit is not None and limit < -1:
      flask.abort(422)
    return util.get_dbs(
      query or cls.query(ancestor=ancestor),
      limit=limit,
      cursor=cursor or util.param('cursor'),
      order=order or util.param('order'),
      **kwargs
    )

  FIELDS = {
    'created': fields.DateTime,
    'id': fields.Id,
    'key': fields.Key,
    'modified': fields.DateTime,
    'version': fields.Integer,
  }
