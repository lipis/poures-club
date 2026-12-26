from google.appengine.ext import ndb

import model


class RunLog(model.Base):
  """Every run of whoever has the page /42195/ (my_runs.py). The id is the
  member's. One compressed entity: a few hundred bytes a run with its route."""

  _use_memcache = False
  data = ndb.JsonProperty(compressed=True, required=True)
