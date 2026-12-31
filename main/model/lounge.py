from google.appengine.ext import ndb

import model


class Lounge(model.Base):
  """The lobby of a special night (lounge.py): whoever comes for the evening and doesn't
  play. It is apart from the night itself, so nothing of it touches the table. Its id is
  the night's."""

  # In the order that they came on it: [{'id', 'name', 'user', 'said', 'sushi', 'off'}].
  guests = ndb.JsonProperty(default=[])
  # How many times the champagne was opened.
  toasts = ndb.IntegerProperty(default=0)
