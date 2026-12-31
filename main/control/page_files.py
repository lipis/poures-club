"""The files of the pages that are made of one. What such a page says is not in the repository:
it comes in a JSON file, and the form at the bottom of the page takes it.

Most of these files are made by Claude, and "can we make it somehow so I don't have to download
the JSON file and stuff?" (Lipis, 2026-12-30). So a file has one more way in:

1. bin/page_file.py brings it here with a signature (page_file.py). Whoever comes without one
   hears that there is nothing here.
2. It waits at the door, one for each page, and a newer one takes its place. Nothing on the site
   has changed.
3. In Admin > Hidden pages, whoever may add the file of that page reads what is new in it and
   puts it on with one tap. It gets the same check as with the form.

The file before stays aside, for the Undo. A page of this kind has @takes() on the function that
puts a file on it. One with a desk of its own only adds what is in a file to what is there, and
what has to go goes at the desk, so it has no Undo."""

import collections
import hashlib
import io
import json
import time
import uuid

import flask
from google.appengine.ext import ndb

import model
import page_file
import util

from main import app
from . import pieces
from .history import viewer
from .secret_page import TapForm

# may_add: who adds its file. most: the bytes of one. wrong: what they hear about a file of
# something else. adds: whether what was on the page stays. take: puts what is in a file on the
# page and returns what to say, or raises a ValueError and changes nothing.
Page = collections.namedtuple('Page', 'may_add most wrong adds take')
PAGES = {}  # by the key of the page (secret_pages.PAGES)


def takes(key, may_add, most, wrong, adds=False):
  def decorator(take):
    PAGES[key] = Page(may_add, most, wrong, adds, take)
    return take

  return decorator


###############################################################################
# On the page
###############################################################################
def files_of(key):
  return model.PageFile.get_by_id(key) or model.PageFile(id=key)


def store(raw, **more):
  version = uuid.uuid4().hex
  return dict(more, version=version, size=pieces.store(io.BytesIO(raw), version))


def drop(file):
  if file:
    pieces.drop(file['version'], file['size'])


def bytes_of(file):
  return b''.join(pieces.read(file['version'], 0, file['size']) or [])


def taken(key, raw):
  """Puts a file on its page. Returns what to say, or None if it is a file of something else,
  and then they have heard it."""
  page = PAGES[key]
  try:
    data = json.loads(raw)
    if len(raw) > page.most or not isinstance(data, dict):
      raise ValueError('Not a file of a page')
    return page.take(data)
  except ValueError:
    flask.flash(page.wrong, category='danger')
    return None


def put_on(key, raw, came=None):
  """The file that is on the page from now on. came: it, when it was here already."""
  said = taken(key, raw)
  if said is None:
    return
  files_db = files_of(key)
  old, files_db.before = files_db.before, files_db.on
  files_db.on = came or store(raw)
  files_db.waits = {} if came else files_db.waits
  files_db.put()
  drop(old)
  if files_db.before and not PAGES[key].adds:
    util.flash_undo(said, 'Undo', flask.url_for('page_file_undo', key=key))
  else:
    flask.flash(said, category='success')


def from_form(key):
  """The one that came with the form at the bottom of its page."""
  upload = flask.request.files.get(key)
  put_on(key, upload.read(PAGES[key].most + 1) if upload else b'')


###############################################################################
# At the door
###############################################################################
@app.route('/page-file/<key>/', methods=['POST'])
def page_file_leave(key):
  """Nobody reads a file before its signature, and none comes twice."""
  page = PAGES.get(key)
  signed = page and page_file.read(key, flask.request.headers, time.time())
  if not signed or not 0 < (flask.request.content_length or 0) <= page.most:
    flask.abort(404)
  (at, about, digest), files_db = signed, files_of(key)
  raw = flask.request.get_data()
  if at <= files_db.last or hashlib.sha256(raw).hexdigest() != digest:
    flask.abort(404)
  old, files_db.waits = files_db.waits, store(raw, at=at, about=about)
  files_db.last = at
  files_db.put()
  drop(old)
  return '', 204


def waiting(user_db):
  """{key: the file} of what waits for them."""
  keys = [key for key, page in PAGES.items() if page.may_add(user_db)]
  files_dbs = ndb.get_multi([ndb.Key(model.PageFile, key) for key in keys])
  return {key: db.waits for key, db in zip(keys, files_dbs) if db and db.waits}


@app.template_global()
def files_waiting():
  """How many wait for whoever is looking."""
  return len(waiting(viewer()))


def theirs_or_404(key):
  page = PAGES.get(key)
  if not page or not page.may_add(viewer()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  return files_of(key)


@app.route('/page-file/<key>/on/', methods=['POST'])
def page_file_on(key):
  """The one tap. The second one of two finds nothing to do."""
  waits = theirs_or_404(key).waits
  if waits:
    put_on(key, bytes_of(waits), waits)
  return flask.redirect(flask.url_for('admin_hidden'))


@app.route('/page-file/<key>/undo/', methods=['POST'])
def page_file_undo(key):
  """The one before it is on again, and the other one is the one before."""
  files_db = theirs_or_404(key)
  if files_db.before and taken(key, bytes_of(files_db.before)) is not None:
    files_db.on, files_db.before = files_db.before, files_db.on
    files_db.put()
    flask.flash('The file before it is on again.', category='success')
  return flask.redirect(flask.url_for('admin_hidden'))
