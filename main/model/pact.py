from google.appengine.ext import ndb

import model


class Pact(model.Base):
  """The contract of two members, with a word that stops everything between them (pacts.py). In
  what is kept for each of them the key is their id, as text."""

  who = ndb.IntegerProperty(repeated=True, indexed=False)  # the two, whoever began it first
  # The word that holds, as its prints and never as itself. Nothing until both have signed.
  word = ndb.JsonProperty(default=[])
  salt = ndb.StringProperty(default='', indexed=False)  # of the prints
  # The prints of what only one of them has typed: a signature that waits for the other one, or a
  # new word.
  typed = ndb.JsonProperty(default={})
  signed = ndb.JsonProperty(default={})  # the day that they did, 'YYYY-MM-DD'
  said = ndb.JsonProperty(default={})  # when they said it, until they go on
  heard = ndb.JsonProperty(default=[])  # the ids of those who have heard the other one say it
