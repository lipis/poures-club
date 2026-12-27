"""The picture the site shows for a member, as bytes for the share images.

An uploaded photo is in the datastore. The rest (Google's picture, Gravatar
or its robot) live on other sites, so they are fetched once, resized and kept
in memcache. When one can't be fetched the image draws initials instead, and
it's tried again a few minutes later.
"""

import concurrent.futures
import hashlib
import logging
import zlib

from google.appengine.api import memcache
from google.appengine.ext import ndb
import requests

import model
import photo

SIZE = 512  # asked for; photo.square_jpeg brings it down
TIMEOUT = 3  # seconds: chat apps don't wait long for a picture
KEEP = 24 * 3600
KEEP_MISSING = 10 * 60
WORKERS = 8


def _remote_url(user_db):
  """Where the picture is when it isn't an upload; None for a former member."""
  if not user_db or getattr(user_db, 'former', False):
    return None
  return user_db.fallback_avatar_url(SIZE)


def _cache_key(url):
  return 'avatar:%s' % hashlib.sha256(url.encode('utf-8')).hexdigest()


def fetch(url):
  """The picture at url as a square JPEG, or b'' if there is none to be had."""
  try:
    response = requests.get(url, timeout=TIMEOUT, headers={'User-Agent': 'poures.club'})
    if response.status_code == 200:
      return photo.square_jpeg(response.content)
    reason = response.status_code
  except (requests.RequestException, photo.PhotoError) as error:
    reason = type(error).__name__
  # Not the address: a Gravatar one is made from the member's email.
  logging.warning('avatar.fetch_failed reason=%s', reason)
  return b''


def at(urls):
  """{url: JPEG bytes} of pictures on other sites, b'' for the ones there is none of."""
  if not urls:
    return {}
  cached = memcache.get_multi([_cache_key(url) for url in urls])
  missing = sorted({url for url in urls if _cache_key(url) not in cached})
  if missing:
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
      for url, data in zip(missing, pool.map(fetch, missing)):
        cached[_cache_key(url)] = data
        memcache.set(_cache_key(url), data, time=KEEP if data else KEEP_MISSING)
  return {url: cached[_cache_key(url)] for url in urls}


def many(user_dbs):
  """{user id: JPEG bytes} for the members whose picture could be found."""
  user_dbs = [db for db in user_dbs if db and db.key]
  uploaded = [ndb.Key(model.UserPhoto, db.key.id()) for db in user_dbs if db.photo]
  found = {db.key.id(): db.data for db in ndb.get_multi(uploaded) if db}

  urls = {db.key.id(): _remote_url(db) for db in user_dbs if db.key.id() not in found}
  pictures = at([url for url in urls.values() if url])
  found.update((user_id, pictures[url]) for user_id, url in urls.items() if pictures.get(url))
  return found


def one(user_db):
  """The member's picture as JPEG bytes, or None (the image draws initials)."""
  return many([user_db]).get(user_db.key.id()) if user_db and user_db.key else None


def version(user_db):
  """A number that changes with the member's picture."""
  if user_db.photo:
    return user_db.photo % 100000
  return zlib.crc32((_remote_url(user_db) or '').encode('utf-8')) % 100000
