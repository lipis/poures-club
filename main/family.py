"""The family, /family/: a private page for the people its keeper picks, and
for nobody else. The admins are not in it either, so it is
not in the admin, in the hidden pages, in What's new or in the activity.

The family is not the club. Whoever is added here is a model.FamilyPerson and
not a member: in no club, on no list and with no page of their own. They have
one nickname, which is their username too, and what they are to the keeper.
They come in with Google like everyone, and land here (arrive()). A member of
the club can be in it as well: their account is linked and stays as it is.

What everyone is to everyone else is worked out in kin.py, and everyone sees the
family from their own side. What is coming to each of them is in family_clock.py.
Under it are the years behind, with whoever was born in each and the photos in
one stream. For now only the keeper adds them.

The pages are in control/family.py.
"""

from collections import namedtuple
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import family_clock
import kin
import model
import my_runs
import panta_rhei
import util

# Whose family it is. Until the first person is added it goes by the username;
# from then on by the account, so taking over the username opens nothing.
OWNER = my_runs.OWNER
KEEPER = 'keeper'

Year = namedtuple('Year', 'year photos born')


class Person:
  """Somebody as the pages show them: a FamilyPerson, with the account of
  those who are in the club too."""

  def __init__(self, db, user_db=None):
    self.db = db
    self.user_db = user_db if user_db and user_db.active else None
    self.id = db.key.id()
    self.is_keeper = self.id == KEEPER
    self.relation = kin.KEEPER if self.is_keeper else kin.BY_KEY[db.relation]
    self.parent = db.parent
    self.spouse = db.spouse
    shown = self.user_db or db
    self.nickname = shown.nickname
    self.username = shown.username
    self.birthday = shown.birthday
    self.birth_time = shown.birth_time

  @property
  def picture(self):
    """'' when there is none: the page writes their first letter."""
    if self.user_db:
      return self.user_db.avatar_url_size(192)
    return model.user.google_photo_url(self.db.google_photo, 192)

  def days_to_birthday(self, today):
    day = model.User.next_birthday(self, today)
    return (day - today).days if day else None


def everyone():
  """Everybody who is in it now."""
  person_dbs = [db for db in model.FamilyPerson.query().fetch() if not db.gone]
  user_dbs = ndb.get_multi([db.user_key for db in person_dbs if db.user_key])
  by_key = {user_db.key: user_db for user_db in user_dbs if user_db}
  return [Person(db, by_key.get(db.user_key)) for db in person_dbs]


def new_keeper(user_db):
  """The keeper before there is a family. Not saved yet."""
  return model.FamilyPerson(
    id=KEEPER, nickname=user_db.nickname, username=user_db.username, user_key=user_db.key
  )


def of_member(people, user_db):
  """Who this member of the club is in the family, or None."""
  if not user_db or not user_db.key or not user_db.active:
    return None
  for person in people:
    if person.user_db and person.user_db.key == user_db.key:
      return person
  if user_db.admin and user_db.username == OWNER and not any(p.is_keeper for p in people):
    return Person(new_keeper(user_db), user_db)
  return None


def generations(people):
  """The rows of the tree, the oldest first: in each, the groups that stand
  together, one person or a couple. In the keeper's own row they come first. The
  rest follow in the order they were added, the couples last: on a phone a couple
  takes the whole width, and this way the others fill theirs."""
  people = sorted(people, key=lambda p: (not p.is_keeper, p.db.created or datetime.max))
  beside = {}  # {the id of somebody: whoever stands next to them}
  for person in people:
    one = kin.beside(person, people)
    if one:
      beside.setdefault(one.id, []).append(person)
  placed = {person.id for group in beside.values() for person in group}
  rows = {}
  for person in people:
    if person.id not in placed:
      rows.setdefault(person.relation.row, []).append([person, *beside.get(person.id, [])])
  for row in rows.values():
    row.sort(key=lambda group: (not group[0].is_keeper, len(group)))
  return [rows[row] for row in sorted(rows)]


def settle(people):
  """Writes down whose husband or wife somebody is while there is only one it can
  be, so that adding another sister later leaves nobody in doubt."""
  for person in people:
    one = kin.married_to(person, people)
    if one and person.db.spouse != one.id:
      person.db.spouse = one.id
      person.db.put()


def lives(people, me, now):
  """{id: their family_clock.Life}, of those whose birthday is known. The hour a
  member was born is only for those who can see it on their Panta Rhei."""
  found = {}
  for person in people:
    if person.birthday:
      hidden = person.user_db and not panta_rhei.can_visit(me.user_db, person.user_db)
      hour = None if hidden else person.birth_time
      found[person.id] = family_clock.Life(person.birthday, hour, now)
  return found


def years(photo_dbs, people, now):
  """The years behind, the latest first, each with its photos and whoever was
  born in it. The photos nobody knows the year of are last, under None. A camera
  with its clock in the future doesn't know."""
  photos, born = {}, {}
  for db in photo_dbs:
    known = db.taken and db.taken <= now + timedelta(days=1)
    photos.setdefault(db.taken.year if known else None, []).append(db)
  for dbs in photos.values():
    # Of one with only its year nobody knows the day: after the rest of it.
    dbs.sort(key=lambda db: (not db.year_only, db.taken or db.created), reverse=True)
  for person in sorted((p for p in people if p.birthday), key=lambda p: p.birthday, reverse=True):
    born.setdefault(person.birthday.year, []).append(person)
  return [
    Year(year, photos.get(year, []), born.get(year, []))
    for year in sorted(photos.keys() | born.keys(), key=lambda year: year or 0, reverse=True)
  ]


def taken(people, username, but=None):
  return any(p.username == username and p.id != but for p in people)


def email_taken(people, email, but=None):
  return any(
    p.id != but and email in (p.db.email, p.user_db.email if p.user_db else '') for p in people
  )


###############################################################################
# Signing in with Google
###############################################################################
def arrive(auth_id, email, verified, picture=''):
  """A Google account comes in. Returns their FamilyPerson when they are only in
  the family; None sends them on to the club's own sign-in, as for everyone. The
  members of the club who are in the family too get linked on the way."""
  email = email.lower() if verified and email else ''
  person_dbs = [
    db for db in model.FamilyPerson.query().fetch() if not db.gone and db.key.id() != KEEPER
  ]
  person_db = next((db for db in person_dbs if db.auth_id == auth_id), None) or next(
    (db for db in person_dbs if email and db.email == email and not db.auth_id), None
  )
  if not person_db:
    return None
  user_db = model.User.get_by('auth_ids', auth_id)
  if not user_db and email:
    user_db = next(iter(model.User.with_email(email)), None)
  person_db.auth_id = auth_id
  person_db.google_photo = picture
  person_db.came = person_db.came or datetime.utcnow()
  if user_db and user_db.active:
    person_db.user_key = user_db.key
  person_db.put()
  return None if user_db and user_db.active else person_db


def username_of(nickname):
  """'' when there is no letter in it."""
  return util.to_username(nickname)
