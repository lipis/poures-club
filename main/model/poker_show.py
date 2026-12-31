from google.appengine.ext import ndb

import model


class PokerShow(model.Base):
  """What the viewers of a poker night on Poures TV did (poker_tv.py), apart from the night
  itself: nothing of it touches the table. Its id is the night's."""

  # Everybody who watched, in the order that they came, and the most at once.
  people = ndb.JsonProperty(default=[])
  peak = ndb.IntegerProperty(default=0)
  # {member id: which hat they have on}, for whoever changed theirs.
  hats = ndb.JsonProperty(default={})
  # {round: {member id: 'da' or 'nyet'}} (poker_cookies.py).
  picks = ndb.JsonProperty(default={})
  # The ids of whoever opened their invitation before they said anything (tv_build_up.py).
  opened = ndb.JsonProperty(default=[])
