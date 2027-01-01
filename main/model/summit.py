from google.appengine.ext import ndb

import model


class Summit(model.Base):
  """A trip of the crew (summits.py): when, where, who, and a tagline. The key
  is what its address says (/summits/prague/). Only for whoever is in the summits
  (summit_crew.py)."""

  name = ndb.StringProperty(required=True)
  place = ndb.StringProperty(default='')  # when the name doesn't say where
  country = ndb.StringProperty(default='')  # summits.COUNTRIES
  lat = ndb.FloatProperty()
  lon = ndb.FloatProperty()
  year = ndb.IntegerProperty(required=True)
  period = ndb.StringProperty(default='')  # summits.PERIODS: a month or a season
  year_end = ndb.IntegerProperty()  # one entry for several years
  ongoing = ndb.BooleanProperty(default=False)  # "since" its year
  founding = ndb.BooleanProperty(default=False)  # where the Poures Club was established
  days = ndb.StringProperty(repeated=True)  # each time it was held (summits.days)
  # Not one of the summits: only for who was there (control/summit.py).
  apart = ndb.BooleanProperty(default=False)
  user_key = ndb.KeyProperty(kind=model.User)  # who added it; none for the first ones
  user_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # who was there, or comes
  tagline = ndb.StringProperty(default='')  # what it was about, in a few words
  # The first and the last day, for one that somebody wrote with its days. Until the last one it
  # is ahead of us (summits.is_ahead): whoever isn't coming says so, and there is a plan.
  starts = ndb.DateProperty()
  ends = ndb.DateProperty()
  # Until it has its days they vote for them (control/summit_days.py): the Thursdays to choose
  # from, 2030-02-07, and who can on which, 2030-02-07/<the id of the member>.
  weekends = ndb.StringProperty(repeated=True, indexed=False)
  could = ndb.StringProperty(repeated=True, indexed=False)
  out_keys = ndb.KeyProperty(kind=model.User, repeated=True)  # not this time
  plan = ndb.TextProperty(default='')
  asked = ndb.DateProperty()  # the day that whoever hadn't said was asked on the phone
  # The photo on its card (a SummitPhoto id); only ever set by hand.
  cover = ndb.IntegerProperty()
  # The photos of everybody that somebody has chosen for a year (summits.together), and of two
  # for the same one the last counts.
  groups = ndb.IntegerProperty(repeated=True)


class SummitPhoto(ndb.Model):
  """A photo of a summit. The images themselves are SummitImage, so listing
  the photos doesn't load them."""

  summit = ndb.StringProperty(required=True)  # the summit's key id
  user_key = ndb.KeyProperty(kind=model.User)  # who added it
  width = ndb.IntegerProperty()
  height = ndb.IntegerProperty()
  google_id = ndb.StringProperty()  # what Google Photos calls it, when picked there
  # When it was taken, by the clock of whoever took it; none when it didn't say.
  taken = ndb.DateTimeProperty()
  taken_hour = ndb.BooleanProperty(default=False)  # `taken` has the hour too
  year = ndb.IntegerProperty()  # of one that doesn't say, from somebody who knows it
  look = ndb.StringProperty(indexed=False)  # photo.look, to know a copy of it
  created = ndb.DateTimeProperty(auto_now_add=True)


class SummitImage(ndb.Model):
  """A photo's JPEG in one size, keyed '<photo id>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
