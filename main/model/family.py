from datetime import datetime

from google.appengine.ext import ndb

import family_midnight
import model
import util

# The id of whoever keeps the first family. All that was saved before there was a `home`
# is in it.
KEEPER = 'keeper'


class AtHome:
  """What is of one family, and of no other: whatever shows some of it asks here."""

  @classmethod
  def of(cls, home, *filters):
    """What was saved before there was a home isn't in the index of it, so it is looked
    at here."""
    return [db for db in cls.query(*filters) if db.home == home]


class FamilyPerson(AtHome, model.Base):
  """Somebody in a family (family.py). Not a member of the club: nothing that
  lists the members can ever find them, because they are not a model.User."""

  # Whose family they are in: the id of its keeper, who has their own here.
  home = ndb.StringProperty(default=KEEPER)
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
  line = ndb.StringProperty(default='', indexed=False)  # in it, by hand
  sender = ndb.IntegerProperty(indexed=False)  # who it is from, none for the keeper
  sent = ndb.DateTimeProperty(indexed=False)  # the last time it was
  adds_photos = ndb.BooleanProperty(default=False, indexed=False)  # the keeper lets them
  # The room of a small one (family_room.py): their colour and their animal, and which of
  # their drawings is on the fridge, by id.
  hue = ndb.StringProperty(default='', indexed=False)
  animal = ndb.StringProperty(default='', indexed=False)
  drawing = ndb.StringProperty(default='', indexed=False)
  # And their latest card for a new year, that nobody sees before it is here
  # (family_midnight.py).
  card = ndb.StringProperty(default='', indexed=False)
  # Their part in the theatre (family_stage.py): what they wear, and what it is called.
  costume = ndb.StringProperty(default='', indexed=False)
  part = ndb.StringProperty(default='', indexed=False)
  # When they took the selfie that is in their window, in ms (FamilyFace), or 0.
  face = ndb.IntegerProperty(default=0, indexed=False)
  # Taken out. Kept only so that it can be undone, until the next one.
  gone = ndb.BooleanProperty(default=False)
  # Of a keeper (family_homes.py): whether they are the head of all the families, how their
  # house looks, and whether the head may come into it.
  heads = ndb.BooleanProperty(default=False, indexed=False)
  look = ndb.StringProperty(default='', indexed=False)  # of the house, family_homes.LOOKS
  lets_in = ndb.BooleanProperty(default=False, indexed=False)

  @property
  def is_keeper(self):
    return str(self.key.id()) == self.home

  def _pre_put_hook(self):
    self.phone = util.phone_filter(self.phone)  # as a member's


class FamilyBoard(ndb.Model):
  """What whoever opens the houses of the families keeps in mind (family_homes.py). There is
  only one."""

  have = ndb.IntegerProperty(repeated=True, indexed=False)  # the members with a family
  coming = ndb.IntegerProperty(indexed=False)  # whose is the next one


class FamilyIdea(ndb.Model):
  """An idea for the families, or something to put right, on the same board."""

  text = ndb.TextProperty(required=True)
  by = ndb.KeyProperty(kind=FamilyPerson)
  done = ndb.BooleanProperty(default=False)
  created = ndb.DateTimeProperty(auto_now_add=True)


class FamilyDrawing(AtHome, ndb.Model):
  """Something a small one has drawn (family_room.py). The id is that of the sheet of paper
  (family_room.name_of)."""

  home = ndb.StringProperty(default=KEEPER)
  person = ndb.IntegerProperty()
  lines = ndb.TextProperty()  # as family_room.read() has them
  created = ndb.DateTimeProperty(auto_now_add=True)
  # Taken down. Kept only so that it can be undone, until the next one.
  gone = ndb.BooleanProperty(default=False)

  @classmethod
  def sheets(cls, person_id, gone=False):
    """The ids of all that somebody has drawn, the latest first. Not of a card that is
    still a secret."""
    query, now = cls.query(cls.person == person_id, cls.gone == gone), datetime.utcnow()
    ids = [key.id() for key in query.fetch(keys_only=True)]
    shown = [one for one in ids if not family_midnight.is_secret(one, now)]
    return sorted(shown, key=family_midnight.order, reverse=True)

  @property
  def is_secret(self):
    return family_midnight.is_secret(self.key.id(), datetime.utcnow())


class FamilyPlay(ndb.Model):
  """What they play in the theatre of a house (family_stage.py), by the home of its family."""

  data = ndb.TextProperty(required=True)  # as family_stage.read() has it
  changed = ndb.DateTimeProperty(auto_now=True)


class FamilyFace(ndb.Model):
  """Somebody's selfie (control/family_bell.py), by their id. Apart from them, so that
  whoever lists the family doesn't load it."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)


class FamilyDevice(ndb.Model):
  """A phone that rings with the good morning of the small ones (family_morning.py). The id
  is that of its subscription (push.subscription_id), so it is saved once, for whoever was
  the last to tap the bell on it. Not one of the club's (model.PushSubscription): nothing that
  is for the members ever gets here."""

  person = ndb.KeyProperty(kind=FamilyPerson, required=True)
  lang = ndb.StringProperty(default='', indexed=False)  # as the page was when they did
  endpoint = ndb.StringProperty(required=True, indexed=False)
  p256dh = ndb.StringProperty(required=True, indexed=False)
  auth = ndb.StringProperty(required=True, indexed=False)
  created = ndb.DateTimeProperty(auto_now_add=True, indexed=False)


class FamilyNote(AtHome, ndb.Model):
  """An idea of a small one, out of the box of a Sunday (family_box.py). Only their uncles and
  aunts read it."""

  home = ndb.StringProperty(default=KEEPER)
  person = ndb.IntegerProperty(required=True)
  day = ndb.DateProperty(required=True)
  spark = ndb.StringProperty(required=True, indexed=False)  # what the paper asked, by key
  text = ndb.StringProperty(required=True, indexed=False)
  created = ndb.DateTimeProperty(auto_now_add=True)


class FamilyStitch(AtHome, ndb.Model):
  """What one of the small ones has found on a mission (family_patch.py): a stitch of their
  patch. The id is '<who>-<what>', so everything is there once."""

  home = ndb.StringProperty(default=KEEPER)
  person = ndb.IntegerProperty(required=True)
  what = ndb.StringProperty(required=True)  # family_patch.Task.key
  created = ndb.DateTimeProperty(auto_now_add=True)

  @classmethod
  def key_of(cls, person_id, what):
    return ndb.Key(cls, '%s-%s' % (person_id, what))

  @classmethod
  def by_person(cls, home):
    """{who: {what they have found: when}}."""
    found = {}
    for stitch_db in cls.of(home, cls.home == home):
      found.setdefault(stitch_db.person, {})[stitch_db.what] = stitch_db.created
    return found


class FamilyPhoto(AtHome, ndb.Model):
  """A photo of the family's timeline. The images are apart (FamilyImage), so
  listing the photos doesn't load them."""

  home = ndb.StringProperty(default=KEEPER)
  # By the clock of whoever took it; none when nobody knows.
  taken = ndb.DateTimeProperty()
  taken_hour = ndb.BooleanProperty(default=False)  # `taken` has the hour too
  year_only = ndb.BooleanProperty(default=False)  # somebody wrote the year
  google_id = ndb.StringProperty()  # what Google Photos calls it
  by = ndb.IntegerProperty(indexed=False)  # who added it, none for the keeper
  look = ndb.StringProperty(indexed=False)  # photo.look, to know a copy of it
  created = ndb.DateTimeProperty(auto_now_add=True)


class FamilyDay(AtHome, ndb.Model):
  """A big day among the years of a family (family_years.py)."""

  home = ndb.StringProperty(default=KEEPER)
  day = ndb.DateProperty(required=True)
  text = ndb.StringProperty(required=True, indexed=False)  # what happened
  # The id of whoever it happened to, or family_years.EVERYBODY.
  whose = ndb.StringProperty(required=True, indexed=False)
  created = ndb.DateTimeProperty(auto_now_add=True)
  # Taken out. Kept only so that it can be undone, until the next one.
  gone = ndb.BooleanProperty(default=False)


class FamilyImage(ndb.Model):
  """A photo's JPEG in one size, keyed '<photo id>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
