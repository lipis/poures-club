from google.appengine.ext import ndb

import model


class Lobby(model.Base):
  """Who sits on the sofa of the lobby (sofa.py). There is one, and its id is ONE."""

  ONE = 'lobby'

  # {user id: {'at': when they sat down, 'new': whether they were in no club then}}
  sits = ndb.JsonProperty(default={})
