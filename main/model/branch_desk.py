from google.appengine.ext import ndb

import model


class BranchDesk(model.Base):
  """What of the things that wait for whoever runs a branch was seen to, and what of the rest
  they have heard of (branch_desk.py). Its id is the key of the branch."""

  seen_to = ndb.JsonProperty(default={})  # {what: the day}
  told = ndb.JsonProperty(default=[])  # [what]
