"""The family, /family/: a private page for the people its keeper picks, and
for nobody else. The admins are not in it either, so it is
not in the admin, in the hidden pages, in What's new or in the activity.

The family is not the club. Whoever is added here is a model.FamilyPerson and
not a member: in no club, on no list and with no page of their own. They have
one nickname, which is their username too, and what they are to the keeper.
They come in with Google like everyone, and land here (arrive()). A member of
the club can be in it as well: their account is linked and stays as it is.

The pages are in control/family.py.
"""

from collections import namedtuple
from datetime import datetime

from google.appengine.ext import ndb

import model
import my_runs
import util

# Whose family it is. Until the first person is added it goes by the username;
# from then on by the account, so taking over the username opens nothing.
OWNER = my_runs.OWNER
KEEPER = 'keeper'

# What somebody is to the keeper. row: the generation, the oldest on top.
Relation = namedtuple('Relation', 'key name row')
RELATIONS = (
  Relation('mother', 'Μαμά', -1),
  Relation('father', 'Μπαμπάς', -1),
  Relation('sister', 'Αδερφή', 0),
  Relation('brother', 'Αδερφός', 0),
  Relation('partner', 'Σύντροφος', 0),
  Relation('spouse', 'Σύζυγος', 0),
  Relation('daughter', 'Κόρη', 1),
  Relation('son', 'Γιος', 1),
  Relation('grandmother', 'Γιαγιά', -2),
  Relation('grandfather', 'Παππούς', -2),
  Relation('aunt', 'Θεία', -1),
  Relation('uncle', 'Θείος', -1),
  Relation('cousin-f', 'Ξαδέρφη', 0),
  Relation('cousin-m', 'Ξάδερφος', 0),
  Relation('niece', 'Ανιψιά', 1),
  Relation('nephew', 'Ανιψιός', 1),
  Relation('mother-in-law', 'Πεθερά', -1),
  Relation('father-in-law', 'Πεθερός', -1),
  Relation('sister-in-law', 'Κουνιάδα', 0),
  Relation('brother-in-law', 'Κουνιάδος', 0),
)
BY_KEY = {relation.key: relation for relation in RELATIONS}


class Person:
  """Somebody as the pages show them: a FamilyPerson, with the account of
  those who are in the club too."""

  def __init__(self, db, user_db=None):
    self.db = db
    self.user_db = user_db if user_db and user_db.active else None
    self.id = db.key.id()
    self.is_keeper = self.id == KEEPER
    self.relation = BY_KEY.get(db.relation)
    shown = self.user_db or db
    self.nickname = shown.nickname
    self.username = shown.username
    self.birthday = shown.birthday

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
  """The rows of the tree, the oldest first. In the keeper's own row they come
  first and the rest follow in the order they were added."""
  rows = {}
  for person in sorted(people, key=lambda p: (not p.is_keeper, p.db.created or datetime.max)):
    rows.setdefault(person.relation.row if person.relation else 0, []).append(person)
  return [rows[row] for row in sorted(rows)]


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
