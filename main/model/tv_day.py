from google.appengine.ext import ndb

import model


class TvDay(model.Base):
  """How much Poures TV was watched on one day in Greece (tv_ratings.py): its id is the date. There
  are only numbers in it, and nothing says whose they are."""

  people = ndb.IntegerProperty(default=0)
  seconds = ndb.IntegerProperty(default=0)
  peak = ndb.IntegerProperty(default=0)  # the most of them at the same time, and when
  peak_at = ndb.DateTimeProperty()
  hours = ndb.JsonProperty(default={})  # {'21': seconds}
  # {'channel': {key: numbers}, 'show': {name: numbers}, 'spot': {name: numbers}}. The numbers are
  # [people, seconds], and an ad has two more: how many opened it, and how many skipped it.
  rows = ndb.JsonProperty(default={})
