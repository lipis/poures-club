"""The posters of the summits (summit_posters.py), as pictures: the poster itself, one to print, and
the two that stand in for the photo of a summit that has none, on its card and on top of its page.

They say where it was, when and how many were there, so whoever can't open the page of a summit gets
none of them (find_about()), and what is on its way to a phone is kept only there. A drawing
takes a second or two, and memcache has it until something on it changes, with the ground of the
place next to it: neither of them is another one after a deploy."""

import collections
import hashlib
import logging

import flask
from google.appengine.api import memcache
import requests

import auth
import clubs
import i18n
import model
import summit_posters
import summit_shirt_store
import summits
import terrain
import util

from main import app
from .og import DRAWING
from .og import drawing_alone
from .og import jpg
from .summit import all_summits
from .summit import can_read
from .summit import show
from .summit import users_of
from .summit import when_of
from .summit_vote import ahead
from .summit_vote import can_see
from .summit_vote import next_year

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
SOON = 'Coming soon'


def clubs_of(user_dbs):
  """The clubs that most of them are in, first. Not a closed one: that is not for a poster."""
  count = collections.Counter(key for db in user_dbs for key in db.public_club_keys)
  return tuple(sorted(count, key=lambda key: (-count[key], clubs.KEYS.index(key))))


def spot(summit_db):
  """Where it was, None when it doesn't say."""
  if summit_db.lat is None or summit_db.lon is None:
    return None
  return summit_db.lat, summit_db.lon


def about(row):
  """What the poster of a summit says, in English like its name. row: from summit.show(), with its
  number."""
  db = row['db']
  with i18n.speaking('en'):
    when = when_of(db)
  return summit_posters.About(
    row['id'],
    row['number'],
    row['name'],
    when,
    row['tagline'] or (SOON if row['ahead'] else ''),
    len(row['people']),
    clubs_of(row['people']),
    '' if summits.goes_on(db) else summit_posters.season_of(db.period),
    *(spot(db) or OLYMPUS),
    bool(db.founding),
  )


def next_about():
  """The same for the next summit, with the city and the days that are ahead in the vote. None
  before there is a city."""
  city, _start, when, _final, voters = ahead()
  if not city:
    return None
  return summit_posters.About(
    '%s-%d' % (city.key, next_year()),
    max(summits.numbers(all_summits()).values(), default=0) + 1,
    city.name,
    when,
    SOON,
    len(voters),
    clubs_of(voters),
    'spring',
    city.lat,
    city.lon,
    False,
  )


def mark(said):
  """Another one whenever the poster has to be another one."""
  told = repr((summit_posters.VERSION, tuple(said)))
  return hashlib.sha256(told.encode('utf-8')).hexdigest()[:16]


@app.template_global()
def summit_poster_url(row, kind):
  return flask.url_for('summit_poster', ref=row['id'], kind=kind, v=mark(about(row)))


@app.template_global()
def next_poster_url(kind):
  said = next_about()
  ref = summit_shirt_store.next_ref(next_year())
  return flask.url_for('summit_poster', ref=ref, kind=kind, v=mark(said)) if said else None


def kept(key, draw):
  """What was drawn before, or else what draw() makes now. Not for one to print: that is too big
  to keep, and nobody asks twice."""
  data = memcache.get(key)
  if data is None:
    data = draw()
    memcache.set(key, data, time=KEEP)
  return data


def ground_of(lat, lon):
  key = 'summit:ground:%.4f:%.4f' % (lat, lon)
  return terrain.unpacked(kept(key, lambda: terrain.packed(terrain.ground(lat, lon))))


def drawn(kind, said):
  draw, wide = KINDS[kind]

  def now():
    ground = ground_of(said.lat, said.lon)
    with drawing_alone() if kind == 'print' else DRAWING:
      return draw(said, ground, wide)

  return now() if kind == 'print' else kept('summit:poster:%s:%s' % (kind, mark(said)), now)


def find_about(ref):
  """What the poster of a summit says to whoever may open its page. That of the next one is on the
  page of the vote."""
  me = auth.current_user_db()
  if ref == summit_shirt_store.next_ref(next_year()):
    return next_about() if can_see(me) else None
  summit_db = model.Summit.get_by_id(ref) if can_read(me) else None
  # One apart isn't a summit, and has no number among them.
  if not summit_db or summit_db.apart:
    return None
  return about(show(summit_db, users_of([summit_db]), summits.numbers(all_summits())))


@app.route('/summits/<ref>/<kind>.jpg')
@auth.login_required
def summit_poster(ref, kind):
  said = find_about(ref) if kind in KINDS else None
  if not said:
    flask.abort(404)
  try:
    data = drawn(kind, said)
  except requests.RequestException as error:
    # The page has something else to show there, and the next one who comes asks again.
    logging.warning('No ground for a poster: %s', type(error).__name__)
    flask.abort(503)
  # Whoever has an old address gets what there is now, and asks again soon.
  response = jpg(data, YEAR if util.param('v') == mark(said) else 60, private=True)
  if kind == 'print':
    response.headers['Content-Disposition'] = 'attachment; filename="poures-%s.jpg"' % said.ref
  return response
