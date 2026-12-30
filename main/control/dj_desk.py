"""The desk at the end of the page of a DJ (control/dj.py, control/radio.py): a link, a night, a
photo or some words go on at once, and what they take off is still there for an hour, with the
one tap that puts it back. All of it is in the model.RunLog with the key of the page, and each
photo is a model.RunPicture."""

from datetime import datetime

import flask
from google.appengine.ext import ndb

import dj
import model
import secret_pages
import slam_store

from .history import viewer
from .secret_page import TapForm


def tonight():
  return dj.tonight(slam_store.to_local(datetime.utcnow()).replace(tzinfo=None))


class Desk:
  """key: of the page. empty: what is on it at first."""

  def __init__(self, key, empty):
    self.key, self.empty = key, empty

  def is_at(self, user_db):
    """Whoever puts things on the page: the one it is about, and the one who made it."""
    return bool(user_db) and secret_pages.has_switch(self.key, user_db)

  def checked(self):
    """What somebody at the desk has sent."""
    if not self.is_at(viewer()):
      flask.abort(404)
    if not TapForm().validate_on_submit():
      flask.abort(400)
    return flask.request.form

  def saved(self):
    log_db = model.RunLog.get_by_id(self.key)
    return self.empty | (log_db.data if log_db else {})

  def change(self, how, *args):
    """how(what there is, *args) gives what takes its place. A photo that nobody can put back
    any more goes for good."""
    gone = self._change(how, *args)
    ndb.delete_multi([self.picture_key(id) for id in gone])

  @ndb.transactional()
  def _change(self, how, *args):
    log_db = model.RunLog.get_by_id(self.key) or model.RunLog(id=self.key, data={})
    before = self.empty | log_db.data
    log_db.data = dj.swept(how(before, *args), tonight(), datetime.utcnow())
    log_db.put()
    kept = {one['id'] for one in log_db.data['photos']}
    return [one['id'] for one in before['photos'] if one['id'] not in kept]

  def picture_key(self, id):
    return ndb.Key(model.RunPicture, '%s-%s' % (self.key, id))

  def name(self, data):
    """What they are called: the name that they picked for the page, or the one they have
    here."""
    user_db = None if data['name'] else secret_pages.person_of(self.key)
    return data['name'] or (user_db.nickname if user_db else 'DJ')
