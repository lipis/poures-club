from google.appengine.ext import ndb

import model


class PageFile(model.Base):
  """The files of a page that is made of one (control/page_files.py). The id is the key of the
  page. Each of the three is {'version', 'size'}, or empty, and the file itself is in pieces of
  model.RunFilmPart."""

  waits = ndb.JsonProperty(default={})  # at the door, with 'at' and 'about', what is new in it
  on = ndb.JsonProperty(default={})  # on the page
  before = ndb.JsonProperty(default={})  # on the page until then, for the Undo
  last = ndb.IntegerProperty(default=0, indexed=False)  # when the last one here was signed
