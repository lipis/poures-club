# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model
import util


class Match(model.Base):
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  date = ndb.DateProperty(required=True, verbose_name=u'Ημερομηνία')
  player1_key = ndb.KeyProperty(kind=model.User, required=True, verbose_name=u'Παίχτης 1')
  player2_key = ndb.KeyProperty(kind=model.User, required=True, verbose_name=u'Παίχτης 2')
  surface = ndb.StringProperty(default='hard', required=True, choices=['hard', 'clay', 'grass'], verbose_name=u'Επιφάνεια')
  player1_sets = ndb.IntegerProperty(default=0, verbose_name=u'Παίχτης 1 σετ')
  player2_sets = ndb.IntegerProperty(default=0, verbose_name=u'Παίχτης 2 σετ')
  elo1 = ndb.FloatProperty(default=0)
  elo2 = ndb.FloatProperty(default=0)
  elo1_diff = ndb.FloatProperty(default=0)
  elo2_diff = ndb.FloatProperty(default=0)
  comments = ndb.StringProperty(default='', verbose_name=u'Σχόλια')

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

    if self.player1_sets < self.player2_sets:
      sets = self.player1_sets
      self.player1_sets = self.player2_sets
      self.player2_sets = sets
      key = self.player1_key
      self.player1_key = self.player2_key
      self.player2_key = key
      elo = self.elo1
      self.elo1 = self.elo2
      self.elo2 = elo
      elo_diff = self.elo1_diff
      self.elo1_diff = self.elo2_diff
      self.elo2_diff = elo_diff

    # Player 1 seen
    query = model.Match.query(ndb.OR(model.Match.player1_key == self.player1_key, model.Match.player2_key == self.player1_key)).order(-model.Match.date)
    last_match_db = query.fetch(limit=1)
    player1_db = self.player1_key.get()
    if last_match_db:
      player1_db.seen = last_match_db[0].date
    else:
      player1_db.seen = self.date
    player1_db.put()

    # Player 2 seen
    query = model.Match.query(ndb.OR(model.Match.player1_key == self.player2_key, model.Match.player2_key == self.player2_key)).order(-model.Match.date)
    last_match_db = query.fetch(limit=1)
    player2_db = self.player2_key.get()
    if last_match_db:
      player2_db.seen = last_match_db[0].date
    else:
      player2_db.seen = self.date

    player2_db.put()

  def _post_put_hook(self, future):
    import match_cache
    match_cache.invalidate()

  @classmethod
  def _post_delete_hook(cls, key, future):
    import match_cache
    match_cache.invalidate()

  @ndb.ComputedProperty
  def player1_result(self):
    return 'win' if self.player1_sets > self.player2_sets else 'loss' if self.player1_sets < self.player2_sets else 'draw'

  @ndb.ComputedProperty
  def player2_result(self):
    return 'loss' if self.player1_sets > self.player2_sets else 'win' if self.player1_sets < self.player2_sets else 'draw'

  FIELDS = {
    'user_key': fields.Key,
    'date': fields.DateTime,
    'player1_key': fields.Key,
    'player2_key': fields.Key,
    'surface': fields.String,
    'player1_sets': fields.Integer,
    'player2_sets': fields.Integer,
    'elo1': fields.Float,
    'elo2': fields.Float,
    'elo1_diff': fields.Float,
    'elo2_diff': fields.Float,
    'comments': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
