"""The members who have the Poures Academy (academy.py), from the datastore."""

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import academy
import model

WHO = 'academy:who'  # in memcache: whoever has something of it
KEEP = 3600  # seconds


def everybody():
  """Whoever has a branch, or the tennis of one."""
  return model.User.query(model.User.academy > '').fetch()


def _read():
  ids = memcache.get(WHO)
  if ids is None:
    ids = [db.key.id() for db in everybody()]
    memcache.set(WHO, ids, time=KEEP)
  user_dbs = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids])
  signed = [db for db in user_dbs if db and academy.has_signed(db)]
  return next(iter(academy.branches(signed)), None)


def branch():
  """The one that is open, or None. It opens once its owner has signed for it (training.py), and
  its co-owner is in it once they have. Every page asks, for its footer, so memcache has the ids
  until an admin changes something (forget)."""
  if not flask.has_app_context():
    return _read()  # a task
  if 'academy_branch' not in flask.g:
    flask.g.academy_branch = _read()
  return flask.g.academy_branch


def forget():
  memcache.delete(WHO)
  flask.g.pop('academy_branch', None)
