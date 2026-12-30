"""The posters of the summits (summit_posters.py), as pictures: the poster itself, one to print, and
the two that stand in for the photo of a summit that has none, on its card and on top of its page.

They say where it was, when and how many were there, so whoever can't open the page of a summit gets
none of them (summit.can_open), and what is on its way to a phone is kept only there. A drawing
takes a second or two, and memcache has it until something on it changes, with the ground of the
place next to it: neither of them is another one after a deploy."""

import collections
import hashlib
import logging

import flask
from google.appengine.api import memcache
import requests

import clubs
import i18n
import summit_posters
import summits
import terrain
import util

from main import app
from .og import DRAWING
from .og import jpg
from .summit import all_summits
from .summit import get_summit
from .summit import readers_only
from .summit import show
from .summit import users_of

KEEP = 30 * 24 * 3600  # seconds in memcache, and no more than that
YEAR = 365 * 24 * 3600  # seconds on a phone: another poster has another address
# What is drawn, and how wide: the last one is 40 by 56 centimetres at 150 dots to the inch.
KINDS = {
  'poster': (summit_posters.poster, 1000),
  'card': (summit_posters.card, 720),
  'hero': (summit_posters.hero, 1600),
  'print': (summit_posters.poster, 2400),
}
# A summit that says nowhere where it was is under the home of the gods.
OLYMPUS = 40.103, 22.502


def clubs_of(user_dbs):
  """The clubs that most of them are in, first. Not a closed one: that is not for a poster."""
  count = collections.Counter(key for db in user_dbs for key in db.public_club_keys)
  return tuple(sorted(count, key=lambda key: (-count[key], clubs.KEYS.index(key))))


def about(row):
  """What the poster of a summit says, in English like its name. row: from summit.show(), with its
  number."""
  db = row['db']
  here = (db.lat, db.lon) if db.lat is not None and db.lon is not None else OLYMPUS
  with i18n.speaking('en'):
    when = summits.when(db, i18n.gettext)
  return summit_posters.About(
    row['id'],
    row['number'],
    row['name'],
    when,
    row['tagline'],
    len(row['people']),
    clubs_of(row['people']),
    '' if summits.goes_on(db) else summit_posters.season_of(db.period),
    *here,
    bool(db.founding),
  )


def mark(said):
  """Another one whenever the poster has to be another one."""
  told = repr((summit_posters.VERSION, tuple(said)))
  return hashlib.sha256(told.encode('utf-8')).hexdigest()[:16]


@app.template_global()
def summit_poster_url(row, kind):
  return flask.url_for('summit_poster', ref=row['id'], kind=kind, v=mark(about(row)))


def ground_of(lat, lon):
  key = 'summit:ground:%.4f:%.4f' % (lat, lon)
  data = memcache.get(key)
  if data is None:
    data = terrain.packed(terrain.ground(lat, lon))
    memcache.set(key, data, time=KEEP)
  return terrain.unpacked(data)


def drawn(kind, said):
  draw, wide = KINDS[kind]
  key = 'summit:poster:%s:%s' % (kind, mark(said))
  data = memcache.get(key)
  if data is None:
    ground = ground_of(said.lat, said.lon)
    with DRAWING:
      data = draw(said, ground, wide)
    # One to print is too big for it, and nobody asks twice.
    if kind != 'print':
      memcache.set(key, data, time=KEEP)
  return data


@app.route('/summits/<ref>/<kind>.jpg')
@readers_only
def summit_poster(ref, kind):
  summit_db = get_summit(ref)
  # One apart isn't a summit, and has no number among them.
  if kind not in KINDS or summit_db.apart:
    flask.abort(404)
  numbers = summits.numbers(all_summits())
  said = about(show(summit_db, users_of([summit_db]), numbers))
  try:
    data = drawn(kind, said)
  except requests.RequestException as error:
    # The page has something else to show there, and the next one who comes asks again.
    logging.warning('No ground for a poster: %s', type(error).__name__)
    flask.abort(503)
  # Whoever has an old address gets what there is now, and asks again soon.
  response = jpg(data, YEAR if util.param('v') == mark(said) else 60, private=True)
  if kind == 'print':
    response.headers['Content-Disposition'] = 'attachment; filename="poures-%s.jpg"' % ref
  return response
