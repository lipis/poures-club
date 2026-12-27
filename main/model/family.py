from google.appengine.ext import ndb

import model
import util


class FamilyPerson(model.Base):
  """Somebody in the family (family.py). Not a member of the club: nothing that
  lists the members can ever find them, because they are not a model.User. The
  one whose family it is has the id family.KEEPER."""

  nickname = ndb.StringProperty(required=True)
  username = ndb.StringProperty(required=True)  # made from the nickname
  relation = ndb.StringProperty(default='')  # kin.RELATIONS; none for the keeper
  # Not in the house yet: the keeper hasn't said what they are. Until then the one
  # above is what their name says (family_contacts.py).
  at_door = ndb.BooleanProperty(default=False, indexed=False)
  contact = ndb.StringProperty(default='', indexed=False)  # their id at Google Contacts
  # Through whom they are family, by id (kin.ASKS): of a child the parent, when
  # it isn't only the keeper, and of a sibling's husband or wife that sibling.
  parent = ndb.IntegerProperty()
  spouse = ndb.IntegerProperty()
  # Where their invitation goes, and then the Google account they come in with.
  email = ndb.StringProperty(default='')
  birthday = ndb.DateProperty()
  # In Greek time. Only for the clocks; without it they count from noon.
  birth_time = ndb.TimeProperty(indexed=False)
  # Their WhatsApp, for the small ones to call (kin.uncles_of).
  phone = ndb.StringProperty(default='', indexed=False)
  # Those who are members of the club too: the rest comes from there.
  user_key = ndb.KeyProperty(kind=model.User)
  # From Google, on every sign-in ('google_123').
  auth_id = ndb.StringProperty(default='')
  google_photo = ndb.StringProperty(default='', indexed=False)
  came = ndb.DateTimeProperty()  # the first time
  # Goes up when the invitation they were sent shouldn't open any more.
  invitation = ndb.IntegerProperty(default=0, indexed=False)
  line = ndb.StringProperty(default='', indexed=False)  # in it, from the keeper
  sent = ndb.DateTimeProperty(indexed=False)  # the last time it was
  adds_photos = ndb.BooleanProperty(default=False, indexed=False)  # the keeper lets them
  # Taken out. Kept only so that it can be undone, until the next one.
  gone = ndb.BooleanProperty(default=False)

  def _pre_put_hook(self):
    self.phone = util.phone_filter(self.phone)  # as a member's


class FamilyPhoto(ndb.Model):
  """A photo of the family's timeline. The images are apart (FamilyImage), so
  listing the photos doesn't load them."""

  # By the clock of whoever took it; none when nobody knows.
  taken = ndb.DateTimeProperty()
  taken_hour = ndb.BooleanProperty(default=False)  # `taken` has the hour too
  year_only = ndb.BooleanProperty(default=False)  # somebody wrote the year
  google_id = ndb.StringProperty()  # what Google Photos calls it
  by = ndb.IntegerProperty(indexed=False)  # who added it, none for the keeper
  look = ndb.StringProperty(indexed=False)  # photo.look, to know a copy of it
  created = ndb.DateTimeProperty(auto_now_add=True)


class FamilyImage(ndb.Model):
  """A photo's JPEG in one size, keyed '<photo id>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
