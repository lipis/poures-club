from google.appengine.ext import ndb

import model


class TvDesk(model.Base):
  """What somebody has changed by hand on Poures TV (tv_desk.py). There is one, 'tv', from the
  first change on. A 'tv-before' is how it was before they emptied it (control/tv_owner.py)."""

  # {'show': {name: turned}, 'spot': {name: turned}}: what is out. And one each of 'mood',
  # 'replay' and 'special'. Each has 'by', the id of whoever did it, and 'at'.
  changes = ndb.JsonProperty(default={})
  step = ndb.IntegerProperty(default=0)  # one more with every change
