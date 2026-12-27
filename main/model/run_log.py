from google.appengine.ext import ndb

import model


class RunLog(model.Base):
  """Every run of whoever has the page /42195/ (my_runs.py). The id is the
  member's. One compressed entity: a few hundred bytes a run with its route.

  Those with an id that starts with 'road' are of the page /1/, in parts
  (control/road.py), and with 'duo' of the page /2/ (control/duo.py). 'rafters'
  has everything of the page /3/ (control/rafters.py) and 'band' the words of the
  page /4/ (control/band.py)."""

  _use_memcache = False
  data = ndb.JsonProperty(compressed=True, required=True)
