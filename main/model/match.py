from google.appengine.ext import ndb

from api import fields
import model
import util


class Match(model.Base):
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  date = ndb.DateProperty(required=True, verbose_name='Ημερομηνία')
  player1_key = ndb.KeyProperty(kind=model.User, required=True, verbose_name='Παίχτης 1')
  player2_key = ndb.KeyProperty(kind=model.User, required=True, verbose_name='Παίχτης 2')
  surface = ndb.StringProperty(
    default='hard', required=True, choices=['hard', 'clay', 'grass'], verbose_name='Επιφάνεια'
  )
  player1_sets = ndb.IntegerProperty(default=0, verbose_name='Παίχτης 1 σετ')
  player2_sets = ndb.IntegerProperty(default=0, verbose_name='Παίχτης 2 σετ')
  elo1 = ndb.FloatProperty(default=0)
  elo2 = ndb.FloatProperty(default=0)
  elo1_diff = ndb.FloatProperty(default=0)
  elo2_diff = ndb.FloatProperty(default=0)
  comments = ndb.StringProperty(default='', verbose_name='Σχόλια')
  # The live match it was, if somebody kept the score of it (model.LiveMatch).
  live_key = ndb.KeyProperty(kind='LiveMatch')

  @classmethod
  def get_dbs(cls, order=None, **kwargs):
    return super().get_dbs(order=order or util.param('order') or '-date,-created', **kwargs)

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

    # Both players were seen on their latest match. A deleted member (no
    # User any more, see former.py) has no "seen" to keep.
    for player_key in (self.player1_key, self.player2_key):
      player_db = player_key.get()
      if not player_db:
        continue
      query = model.Match.query(
        ndb.OR(model.Match.player1_key == player_key, model.Match.player2_key == player_key)
      ).order(-model.Match.date)
      last_match_db = query.fetch(limit=1)
      player_db.seen = last_match_db[0].date if last_match_db else self.date
      player_db.put()

  def _post_put_hook(self, future):
    import match_cache

    match_cache.invalidate()

  @classmethod
  def _post_delete_hook(cls, key, future):
    import match_photos
    import press

    press.match_deleted(key)
    match_photos.match_deleted(key.id())  # match_cache.invalidate() too

  @ndb.ComputedProperty
  def player1_result(self):
    return (
      'win'
      if self.player1_sets > self.player2_sets
      else 'loss'
      if self.player1_sets < self.player2_sets
      else 'draw'
    )

  @ndb.ComputedProperty
  def player2_result(self):
    return (
      'loss'
      if self.player1_sets > self.player2_sets
      else 'win'
      if self.player1_sets < self.player2_sets
      else 'draw'
    )

  @property
  def is_on(self):
    """It was saved too early and they play on, live (live_store.restart()), so nobody hears
    how it went yet."""
    live_db = self.live_key.get() if self.live_key else None
    return bool(live_db and live_db.is_open)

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
