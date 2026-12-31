from google.appengine.ext import ndb

import model


class Diploma(model.Base):
  """What somebody who sits in a box, or would like to, has with the Academy (diplomas.py), with
  the id of their account. It starts as a contract, and with both signatures on it it is the
  diploma."""

  # What they do there: teams.SPORTS and a key of teams.ROLES.
  sport = ndb.StringProperty(required=True, indexed=False)
  role = ndb.StringProperty(required=True, indexed=False)
  # The day that each of the two signed, and whoever did for the Academy.
  signed = ndb.DateProperty(indexed=False)
  given = ndb.DateProperty(indexed=False)
  by_key = ndb.KeyProperty(kind=model.User)
  number = ndb.IntegerProperty(indexed=False)  # theirs for good, once both have signed
  refused = ndb.BooleanProperty(default=False)  # the Academy said no, or took it back
  # When the last of all this happened, and what of it they have heard.
  changed = ndb.DateTimeProperty(indexed=False)
  told = ndb.StringProperty(default='', indexed=False)

  def _post_put_hook(self, future):
    import diplomas

    # Until a transaction is over, everybody else still reads what was there.
    ndb.get_context().call_on_commit(diplomas.forget_all)

  @classmethod
  def _post_delete_hook(cls, key, future):
    import diplomas

    diplomas.forget_all()
