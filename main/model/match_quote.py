from google.appengine.ext import ndb

import model


class MatchQuote(model.Base):
  """What one of the two said after their match (press.py). Its id is '<id of the
  match>-<id of the player>', so nobody has two."""

  match_key = ndb.KeyProperty(kind=model.Match, required=True)
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  question = ndb.StringProperty(required=True, indexed=False)  # in Greek, as in press.py
  answer = ndb.StringProperty(required=True, indexed=False)
