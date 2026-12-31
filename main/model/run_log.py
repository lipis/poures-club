from google.appengine.ext import ndb

import model


class RunLog(model.Base):
  """Every run of whoever has the page /42195/ (my_runs.py). The id is the
  member's. One compressed entity: a few hundred bytes a run with its route.

  Those with an id that starts with 'road' are of the page of road.py, in parts
  (control/road.py), 'road-own' is what they added to it themselves (road_own.py), and
  those with 'duo' are of that of duo.py. 'rafters' has everything of that of rafters.py,
  'band' the words of that of band.py, 'champ' those of champ.py, and 'foodie', 'dj' and
  'radio' everything of foodie.py, dj.py and radio.py but their pictures. 'annex' and
  'annex-name' are of annex.py, 'annex-guests' and 'annex-demo' of annex_guests.py.
  'watch-<member id>' is what a member brought from their watch (control/watch.py), and 'flow'
  the last twelve months of everybody on Garmin (flow_store.py)."""

  _use_memcache = False
  data = ndb.JsonProperty(compressed=True, required=True)
