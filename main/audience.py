"""Who has something of ours open right now: a channel of Poures TV, a match of chess. It is
for anything with a name of its own, like 'tv:cinema'. A live match counts its stand by
itself (live_store.here()).

A page says that it is there each time it asks for its news, every few seconds, and whoever
stops asking is gone a moment later. Nothing of it is saved: it is in memcache, for minutes.

How many they are is for everybody, and on a screen it is always there (Lipis, 2026-12-30: "it
always shows how many people are actually watching"). So it is the real one: nobody is in it
twice, no robot is, and somebody who watches alone reads 1.

Who they are is for the members of the club (Lipis, the same day), and that is everybody with
an account, also whoever is new and in no club yet: a page that counts them tells them so.
Whoever has no account is only one more."""

import collections
import re
import time

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import live_store
import model
import tv_guide

KEY = 'here:%s'
CHANNEL = 'tv:%s'  # the name of a channel of Poures TV, by its key
# What opens a page by itself is nobody. A Cubot is a phone, with somebody behind it.
ROBOTS = re.compile('(?<!cu)bot|crawl|spider|preview', re.IGNORECASE)
SECONDS = 40  # after so many without a sign they are gone: a page asks every 15
MOST = 1000  # counted at once
NAMES = 6  # in one line
KEPT = 300  # seconds in memcache

# count: how many they are. names: of the first of them, for a member, or None. more: how
# many there are without the ones in names.
Crowd = collections.namedtuple('Crowd', 'count names more')


def is_robot():
  return bool(ROBOTS.search(flask.request.user_agent.string))


def who_asks(user_db):
  """How the page that asks is counted: 'u' and the id of an account, 'f' and the number of
  a fan, or 'v:' and what the page calls itself (?v=). None without any of them."""
  if user_db:
    return 'u%d' % user_db.key.id()
  if is_robot():
    return None
  fan_db = live_store.my_fan(None)
  if fan_db:
    return 'f%d' % fan_db.number
  visitor = (flask.request.values.get('v') or '')[:16]
  return 'v:' + visitor if visitor else None


def _still(seen, now):
  return {who: at for who, at in (seen or {}).items() if now - at <= SECONDS}


def here(name, viewer=None, now=None):
  """Who has it open, as in who_asks(). With `viewer`, notes that they do."""
  now = now or time.time()
  seen = memcache.get(KEY % name) or {}
  if viewer and (viewer in seen or len(seen) < MOST):
    seen[viewer] = now
  seen = _still(seen, now)
  if viewer:
    memcache.set(KEY % name, seen, time=KEPT)
  return set(seen)


def leave(name, viewer):
  """They have turned to something else, and nobody waits for them to be forgotten."""
  seen = memcache.get(KEY % name) or {}
  if seen.pop(viewer, None):
    memcache.set(KEY % name, seen, time=KEPT)


def of_match(live_db, viewer=None):
  """Who watches a live match, wherever they are: its stand, and while it is the one on the first
  channel whoever has that on. Somebody with both open is one. With `viewer`, notes that they are
  in the stand."""
  found, shown_db = live_store.here(live_db, viewer), live_store.on_channel()
  if shown_db and shown_db.key == live_db.key:
    found |= here(CHANNEL % tv_guide.TENNIS)
  return found


def everybody(now=None):
  """Who watches any of what is for all to see, each of them once: the channels, and every live
  match."""
  now = now or time.time()
  names = [KEY % (CHANNEL % channel.key) for channel in tv_guide.CHANNELS]
  found = {who for seen in memcache.get_multi(names).values() for who in _still(seen, now)}
  return found.union(*(live_store.here(live_db) for live_db in live_store.on()))


def counts(names, now=None):
  """{name: how many have it open}, for many at once."""
  now = now or time.time()
  found = memcache.get_multi([KEY % name for name in names])
  return {name: len(_still(found.get(KEY % name), now)) for name in names}


def crowd(here, user_db, most=NAMES):
  """What somebody may know of the ones who are here()."""
  if not live_store.is_member(user_db):
    return Crowd(len(here), None, 0)
  keys = [ndb.Key(model.User, int(who[1:])) for who in sorted(here) if who[0] == 'u']
  user_dbs = [db for db in ndb.get_multi(keys) if db and db.active]
  names = sorted((db.nickname for db in user_dbs), key=str.casefold)[:most]
  return Crowd(len(here), names, len(here) - len(names))
