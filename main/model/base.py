# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb
import flask

from api import fields
import config
import util


# gae-init's base for every model: timestamps, a deploy stamp and list helpers.
class Base(ndb.Model):
  created = ndb.DateTimeProperty(auto_now_add=True)
  modified = ndb.DateTimeProperty(auto_now=True)
  # Deploy that first saved the entity: handy to spot data from old versions.
  version = ndb.IntegerProperty(default=config.CURRENT_VERSION_TIMESTAMP)

  @classmethod
  def get_by(cls, name, value):
    return cls.query(getattr(cls, name) == value).get()

  @classmethod
  # ?limit, ?order and ?cursor come from the URL, so one call serves pages and API.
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

  # flask-restful marshal table: what the API may show. Private fields stay out.
  FIELDS = {
    'created': fields.DateTime,
    'id': fields.Id,
    'key': fields.Key,
    'modified': fields.DateTime,
    'version': fields.Integer,
  }
