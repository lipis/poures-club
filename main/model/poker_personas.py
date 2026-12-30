from google.appengine.ext import ndb

import model


class PokerPersonas(model.Base):
  """Which character of the Poker club each of its players is (poker_persona.py), all of them
  in one, because no two of them are the same."""

  dealt = ndb.JsonProperty(default={})  # {member id: the key of a poker_cast.Persona}
