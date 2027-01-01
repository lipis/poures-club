"""A member who was deleted but still has matches.

Deleting a member (Admin > Members) removes the User only: their matches,
Elo and records stay, so the other players' history is untouched. Wherever
those matches show a name, `member(key)` hands back this stand-in instead of
None: "Former member", a gray avatar, and no page to link to (username is
None, so templates leave the link out).

Somebody who plays off the tour without being on the site (off_tour.py) is a stand-in too, a
`Guest`. There is nothing of them in the datastore but their first name, which is their key.
"""

import i18n


AVATAR = '/p/img/member-gone.svg'


class FormerMember:
  former = True
  username = known_as = None
  founder = False
  admin = False
  active = False
  verified = False
  photo = 0
  google_photo = None
  clubs = ()
  elo = 0
  rank = 10**9  # never ranked: no "#N" next to them
  place = None
  sets_won = 0
  sets_lost = 0
  sets_total = 0
  streak = 0
  seen = None
  country = ''  # no flag next to them
  chess_flag = ''  # and in chess the one of the club
  instagram = ''  # and nobody tags them

  def __init__(self, key=None):
    self.key = key

  @property
  def name(self):
    return i18n.gettext('Πρώην μέλος')

  nickname = name

  def avatar_url_size(self, size=None):
    return AVATAR

  avatar_url = property(avatar_url_size)

  def fallback_avatar_url(self, size=None):
    return None  # the share pictures draw the initials

  def has_photo(self):
    return False

  def has_permission(self, perm):
    return False

  def __bool__(self):
    # Still "something" in templates (`if player_db`), never a real member.
    return True

  def __eq__(self, other):
    return isinstance(other, FormerMember) and other.key == self.key

  def __hash__(self):
    return hash(('former', self.key))


GUEST = 'guest:'  # what the id of their key starts with. That of a member is a number


class Guest(FormerMember):
  """Somebody from outside who came to play. They have no account, and no page."""

  former = False

  @property
  def name(self):
    return self.key.id()[len(GUEST) :]

  nickname = name


def guest_key(name):
  from google.appengine.ext import ndb

  return ndb.Key('User', GUEST + name)


def is_guest(key):
  return isinstance(key.id(), str) and key.id().startswith(GUEST)


def there(keys):
  """Like ndb.get_multi, where a deleted member is None, but a guest is somebody."""
  from google.appengine.ext import ndb

  keys = list(keys)
  return [
    db or (Guest(key) if is_guest(key) else None) for key, db in zip(keys, ndb.get_multi(keys))
  ]


def stand_in(key):
  """For a key that has nobody behind it."""
  return Guest(key) if is_guest(key) else FormerMember(key)


def member(key):
  """The member for a key, or the "Former member" stand-in if they're gone.
  None stays None (no key, nobody)."""
  if key is None:
    return None
  return key.get() or stand_in(key)


def members(keys):
  """Like ndb.get_multi, but deleted members come back as FormerMember."""
  from google.appengine.ext import ndb

  keys = list(keys)
  return [db or stand_in(key) for key, db in zip(keys, ndb.get_multi(keys))]
