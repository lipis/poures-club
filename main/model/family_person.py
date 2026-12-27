from google.appengine.ext import ndb

import model


class FamilyPerson(model.Base):
  """Somebody in the family (family.py). Not a member of the club: nothing that
  lists the members can ever find them, because they are not a model.User. The
  one whose family it is has the id family.KEEPER."""

  nickname = ndb.StringProperty(required=True)
  username = ndb.StringProperty(required=True)  # made from the nickname
  relation = ndb.StringProperty(default='')  # family.RELATIONS; none for the keeper
  email = ndb.StringProperty(default='')  # the Google account they come in with
  birthday = ndb.DateProperty()
  # Those who are members of the club too: the rest comes from there.
  user_key = ndb.KeyProperty(kind=model.User)
  # From Google, on every sign-in ('google_123').
  auth_id = ndb.StringProperty(default='')
  google_photo = ndb.StringProperty(default='', indexed=False)
  came = ndb.DateTimeProperty()  # the first time
  # Taken out. Kept only so that it can be undone, until the next one.
  gone = ndb.BooleanProperty(default=False)
