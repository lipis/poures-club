# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model
import util


class Match(model.Base):
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  date = ndb.DateProperty(required=True)
  court_key = ndb.KeyProperty(kind=model.Court, required=True, verbose_name=u'Court')
  player1_key = ndb.KeyProperty(kind=model.User, required=True, verbose_name=u'Player 1')
  player2_key = ndb.KeyProperty(kind=model.User, required=True, verbose_name=u'Player 2')
  surface = ndb.StringProperty(default='hard', required=True, choices=['hard', 'clay', 'grass'])
  player1_sets = ndb.IntegerProperty(default=0, verbose_name=u'Player 1 Sets')
  player2_sets = ndb.IntegerProperty(default=0, verbose_name=u'Player 2 Sets')
  practice = ndb.BooleanProperty(default=False)
  comments = ndb.StringProperty(default='')

  @classmethod
  def get_dbs(cls, order=None, **kwargs):
    return super(Match, cls).get_dbs(
      order=order or util.param('order') or '-date,-created',
      **kwargs
    )

  def _pre_put_hook(self):
    if self.player1_sets is None or self.player1_sets < 0:
      self.player1_sets = 0
    if self.player2_sets is None or self.player2_sets < 0:
      self.player2_sets = 0

  FIELDS = {
    'user_key': fields.Key,
    'date': fields.DateTime,
    'court_key': fields.Key,
    'player1_key': fields.Key,
    'player2_key': fields.Key,
    'surface': fields.String,
    'player1_sets': fields.Integer,
    'player2_sets': fields.Integer,
    'practice': fields.Boolean,
    'comments': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
