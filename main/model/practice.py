from google.appengine.ext import ndb

import model


class Practice(model.Base):
  """A training of a player (off_tour.py), from when it is on their schedule. Who was there and
  when is all there is: nobody can write anything else about it, so nothing that is between a
  player and their team ever gets out from here."""

  user_key = ndb.KeyProperty(kind=model.User, required=True)
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  # Whoever trains with them: of their box, another player, or a guest with only a name
  # (former.guest_key()). And what each of them was in the box by then (teams.ROLES), or ''.
  with_keys = ndb.KeyProperty(kind=model.User, repeated=True)
  roles = ndb.StringProperty(repeated=True, indexed=False)
  off = ndb.BooleanProperty(default=False)  # taken out, and one tap brings it back
