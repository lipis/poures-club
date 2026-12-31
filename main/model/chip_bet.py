from google.appengine.ext import ndb

import model


class ChipBet(model.Base):
  """Free chips of one person on a live match, against the house (chips.py). As with a Slip,
  the matches say who won it."""

  # 'u12' for the account with that id, or 'g…' for a visitor, by what their browser
  # remembers. It's in the key too, with the match: somebody has one on a match.
  who = ndb.StringProperty(required=True)
  live_key = ndb.KeyProperty(kind=model.LiveMatch, required=True)
  pick_key = ndb.KeyProperty(kind=model.User, required=True)
  other_key = ndb.KeyProperty(kind=model.User, required=True)
  percent = ndb.IntegerProperty(required=True)  # the chance of the pick at that moment
  chips = ndb.IntegerProperty(required=True)
  house = ndb.IntegerProperty(required=True)  # what the house puts in
  at = ndb.DateTimeProperty(required=True)

  @classmethod
  def keys_of(cls, user_key):
    """Their own, and the ones on a match of theirs."""
    queries = (
      cls.query(cls.who == 'u%d' % user_key.id()),
      cls.query(cls.pick_key == user_key),
      cls.query(cls.other_key == user_key),
    )
    return {key for query in queries for key in query.fetch(keys_only=True)}


class DemoChipBet(ChipBet):
  """One on a demo, apart from the real ones as a DemoSlip is: nobody's chips change."""
