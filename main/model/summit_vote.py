from google.appengine.ext import ndb

import model


class SummitBallot(model.Base):
  """The cities to choose from for the next summit, whoever holds the veto and what
  was decided in the end (control/summit_vote.py). There is one, with the id
  'next'."""

  cities = ndb.StringProperty(repeated=True)  # summit_cities.CITIES
  star_key = ndb.KeyProperty(kind=model.User)  # the guest star
  invited = ndb.DateTimeProperty()  # when the guest star was
  declined_key = ndb.KeyProperty(kind=model.User)  # who said no, until there is another
  city = ndb.StringProperty()  # the final one
  weekend = ndb.StringProperty()  # the final one's Thursday, 2030-05-02
  summit = ndb.StringProperty()  # the id of the Summit that came out of it
  nudged = ndb.DateProperty()  # the day that whoever hadn't voted heard it on the phone


class SummitVote(model.Base):
  """The cities and the weekends somebody voted for. The id is theirs."""

  # Saved as 'city': the first votes had only one, and read as a list of one.
  cities = ndb.StringProperty('city', repeated=True)
  weekends = ndb.StringProperty(repeated=True)  # their Thursdays, 2030-05-02
  vetoes = ndb.StringProperty(repeated=True)  # of both, and only from the guest star
