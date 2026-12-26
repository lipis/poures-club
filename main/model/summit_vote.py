from google.appengine.ext import ndb

import model


class SummitBallot(model.Base):
  """The cities the founders choose from for the next summit
  (control/summit_vote.py). There is one, with the id 'next'."""

  cities = ndb.StringProperty(repeated=True)  # summit_cities.CITIES
  first_hand_at = ndb.DateTimeProperty()  # UTC, once they settled on a day


class SummitVote(model.Base):
  """The cities a founder voted for. The id is the founder's."""

  # Saved as 'city': the first votes had only one, and read as a list of one.
  cities = ndb.StringProperty('city', repeated=True)
