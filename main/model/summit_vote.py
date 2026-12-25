from google.appengine.ext import ndb

import model


class SummitBallot(model.Base):
  """The cities the founders choose from for the next summit
  (control/summit_vote.py). There is one, with the id 'next'."""

  cities = ndb.StringProperty(repeated=True)  # summit_cities.CITIES


class SummitVote(model.Base):
  """A founder's vote. The id is the founder's, so each has one."""

  city = ndb.StringProperty(required=True)
