"""A file that is too big for one entity. It is kept in pieces of 1 MB (model.RunFilmPart) and
sent from any byte of it up to any other, as a player asks for it: the film of my_runs.py and
the songs of tracks.py."""

import functools
import itertools

import flask
from google.appengine.ext import ndb

import model

PART = 1000 * 1000
# A player that asks for all the rest gets the next few seconds, and asks again.
SIP = 4 * PART


def keys(version, first, end):
  """Where the bytes from first up to end of a file are."""
  numbers = range(first // PART, (end - 1) // PART + 1)
  return [ndb.Key(model.RunFilmPart, '%s-%d' % (version, number)) for number in numbers]


def store(file, version):
  """Saves a file in its pieces, and returns how many bytes it has."""
  size = 0
  for number, data in enumerate(iter(functools.partial(file.read, PART), b'')):
    model.RunFilmPart(id='%s-%d' % (version, number), data=data).put()
    size += len(data)
  return size


def drop(version, size):
  ndb.delete_multi(keys(version, 0, size))


def read(version, first, end):
  """The bytes from first up to end of a file, or None if they are gone. A few pieces at a time,
  as Safari asks for the whole film at once and the server doesn't have the memory to hold it
  many times over."""
  data = []
  for some in itertools.batched(keys(version, first, end), SIP // PART, strict=False):
    parts = ndb.get_multi(some)
    if not all(parts):
      return None
    data += [part.data for part in parts]
  data[-1] = data[-1][: (end - 1) % PART + 1]
  data[0] = data[0][first % PART :]
  return data


def answer(version, first, end, mimetype):
  """The bytes from first up to end as a file of their own, or the part of it that was asked
  for."""
  size, asked = end - first, flask.request.range
  span = asked.range_for_length(size) if asked else (0, size)
  if not span:
    flask.abort(416)
  start, stop = span
  if asked and asked.ranges[0][1] is None:
    stop = min(stop, start + SIP)
  data = read(version, first + start, first + stop)
  if not data:  # a new one is just taking its place
    flask.abort(404)
  response = flask.Response(data, 206 if asked else 200, mimetype=mimetype)
  response.content_length = stop - start
  response.headers['Accept-Ranges'] = 'bytes'
  if asked:
    response.headers['Content-Range'] = 'bytes %d-%d/%d' % (start, stop - 1, size)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.set_etag('%s-%d' % (version, first))
  # The browser may keep it also when their cookies change. Flask would say no to that.
  flask.session.accessed = False
  return response
