"""All matches, read from the datastore once and then kept in memory.

The homepage, player pages, Progress and History all look at every match
(Elo history, achievements, the club story). Reading ~500 matches from the
datastore on each request was most of their time, so they share one cached
copy here.

A generation number in memcache says which copy is current. Every write or
delete of a Match bumps it (see Match._post_put_hook), so the next request
reads the matches again. Each instance keeps its copy, and what it computes
from it, in memory for the current generation; memcache holds the copy too,
so a new instance doesn't have to go to the datastore.

The cached Match entities are shared between requests: read them, never
change them. To edit a match, get it by its key.
"""

import collections
from datetime import datetime
import logging
import threading
import time
import zlib

import flask
from google.appengine.api import memcache

import config

GENERATION_KEY = 'matches:generation'
MATCHES_KEY = 'matches:%s'

_lock = threading.Lock()
_local = {}  # name -> (generation, extra, value)


def generation():
  """The current generation. A page asks many times (once per cached
  value), so memcache is asked once per request."""
  in_request = flask.has_request_context()
  if in_request and 'match_generation' in flask.g:
    return flask.g.match_generation
  gen = memcache.get(GENERATION_KEY)
  if gen is None:
    # Evicted or never set: start a new number that can't repeat an old one.
    memcache.add(GENERATION_KEY, int(time.time() * 1000))
    gen = memcache.get(GENERATION_KEY) or 0
  if in_request:
    flask.g.match_generation = gen
  return gen


def invalidate():
  """Call after any change to matches."""
  if memcache.incr(GENERATION_KEY) is None:
    memcache.set(GENERATION_KEY, int(time.time() * 1000))
  if flask.has_request_context():
    flask.g.pop('match_generation', None)
  with _lock:
    _local.clear()


def match_order(match_db):
  return (match_db.date, match_db.created or datetime.min)


def _load(gen):
  import model

  match_dbs = memcache.get(MATCHES_KEY % gen)
  if match_dbs is None:
    match_dbs = sorted(model.Match.query().fetch(), key=match_order)
    try:
      stored = memcache.set(MATCHES_KEY % gen, match_dbs, time=7 * 24 * 3600)
    except Exception:
      stored = False
    if not stored:  # Too big for one memcache value: keep it per instance.
      logging.warning('cache.memcache_skip key=matches count=%d reason=too_big', len(match_dbs))
  return match_dbs


def cached(name, compute, extra=None, gen=None):
  """compute() once per generation (and `extra`, e.g. today's date)."""
  gen = generation() if gen is None else gen
  with _lock:
    hit = _local.get(name)
  if hit and hit[0] == gen and hit[1] == extra:
    return hit[2]
  value = compute()
  with _lock:
    _local[name] = (gen, extra, value)
  return value


def cached_text(name, write, extra=None):
  """cached() for a long text that takes a while to write. memcache holds it
  too: with few visitors nearly each one meets a new instance, with nothing
  in its memory. The version is in the key, so a deploy writes it again."""
  gen = generation()

  def load():
    key = 'matches:%s:%s:%s' % (gen, config.CURRENT_VERSION_ID, name)
    kept = memcache.get(key)
    if kept and kept[0] == extra:
      return zlib.decompress(kept[1]).decode('utf-8')
    text = write()
    memcache.set(key, (extra, zlib.compress(text.encode('utf-8'))), time=7 * 24 * 3600)
    return text

  return cached(name, load, extra=extra, gen=gen)


def matches():
  """Every match, oldest first (date, then when it was logged)."""
  gen = generation()
  return cached('matches', lambda: _load(gen), gen=gen)


def rows():
  """Every match as a tuple, oldest first, for achievements and history:
  (date, player1_key, player2_key, player1_sets, player2_sets,
   elo1, elo2, elo1_diff, elo2_diff)."""
  return cached(
    'rows',
    lambda: [
      (
        m.date,
        m.player1_key,
        m.player2_key,
        m.player1_sets or 0,
        m.player2_sets or 0,
        m.elo1 or 0,
        m.elo2 or 0,
        m.elo1_diff or 0,
        m.elo2_diff or 0,
      )
      for m in matches()
    ],
  )


def _by_player():
  """{the id of a player: their matches, newest first}. All the players in one go, by id: with
  one at a time every match is looked at again for each, and comparing keys is slow."""
  found = collections.defaultdict(list)
  for match_db in reversed(matches()):
    for player_id in {key.id() for key in (match_db.player1_key, match_db.player2_key) if key}:
      found[player_id].append(match_db)
  return dict(found)


def player_matches(player_key):
  """A player's matches, newest first. Shared like matches(): read the
  list, never change it."""
  return cached('by_player', _by_player).get(player_key.id(), [])
