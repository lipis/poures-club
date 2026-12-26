from google.appengine.ext import ndb

import model


class RunFilm(model.Base):
  """The film of the photos on /42195/ (my_runs.py). The id is the member's.
  Files has the version and the bytes of what it is made of, the mp4 and its
  pictures: those are in RunFilmPart."""

  _use_memcache = False
  data = ndb.JsonProperty(compressed=True)  # my_runs.clean_film()
  files = ndb.JsonProperty(default={})  # {name: [version, bytes]}


class RunFilmPart(ndb.Model):
  """A piece of a file of the film, as one entity takes up to 1 MB. The id is
  '<version>-<number>' and every upload is a new version."""

  _use_cache = False
  _use_memcache = False
  data = ndb.BlobProperty(required=True)
