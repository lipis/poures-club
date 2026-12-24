from google.appengine.ext import ndb

import model


class RuleChange(model.Base):
  """A member's idea for changing one rule of a club (rule_changes.py), shown
  under the club's rules until two days after it is decided."""

  club = ndb.StringProperty(required=True)
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  text = ndb.TextProperty(default='')
  edited = ndb.BooleanProperty(default=False, indexed=False)
  # {member id: 1 for yes, -1 for no}
  votes = ndb.JsonProperty(default={})
  # One each: [{'user': member id, 'text', 'at', 'edited', 'votes'}]
  comments = ndb.JsonProperty(default=[])
  # When a founder first answered: from then on the other members can too.
  opened = ndb.DateTimeProperty(indexed=False)
  status = ndb.StringProperty(default='open', choices=['open', 'accepted', 'declined'])
  decided_key = ndb.KeyProperty(kind=model.User, indexed=False)
  decided = ndb.DateTimeProperty(indexed=False)
  # The edition of the rules it was decided under: the next one deletes it.
  edition = ndb.IntegerProperty(default=0, indexed=False)
