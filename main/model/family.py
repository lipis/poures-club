from google.appengine.ext import ndb

import model


class FamilyPerson(model.Base):
  """Somebody in the family (family.py). Not a member of the club: nothing that
  lists the members can ever find them, because they are not a model.User. The
  one whose family it is has the id family.KEEPER."""

  nickname = ndb.StringProperty(required=True)
  username = ndb.StringProperty(required=True)  # made from the nickname
  relation = ndb.StringProperty(default='')  # kin.RELATIONS; none for the keeper
  # Of a child: the id of their parent, when that is somebody else in the family
  # than the keeper (kin.py).
  parent = ndb.IntegerProperty()
  # Of a sibling's husband or wife: the id of that sibling, when there are many.
  spouse = ndb.IntegerProperty()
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


class FamilyPhoto(ndb.Model):
  """A photo of the family's timeline. The images are apart (FamilyImage), so
  listing the photos doesn't load them."""

  # By the clock of whoever took it; none when nobody knows.
  taken = ndb.DateTimeProperty()
  taken_hour = ndb.BooleanProperty(default=False)  # `taken` has the hour too
  year_only = ndb.BooleanProperty(default=False)  # the keeper said the year
  created = ndb.DateTimeProperty(auto_now_add=True)


class FamilyImage(ndb.Model):
  """A photo's JPEG in one size, keyed '<photo id>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
