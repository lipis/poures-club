"""The family, /family/: a private page for the people its keeper picks, and
for nobody else. The admins are not in it either, so it is not in What's new
or in the activity, and in the admin only whoever is in it finds it, with the
hidden pages (control/hidden_page.py).

The family is not the club. Whoever is added here is a model.FamilyPerson and
not a member: in no club, on no list and with no page of their own. They have
one nickname, which is their username too, and what they are to the keeper.
They come in with Google like everyone, and land here (arrive()). A member of
the club can be in it as well: their account is linked and stays as it is.

They come in one by one, or many at once out of the contacts of the keeper
(family_contacts.py). Those wait at the door until the keeper says what each one is.

Nobody hears about it from the site. The keeper sends each of them an invitation
of their own, by hand: an envelope with their name (invitation()), and in it a
letter with a line that the keeper has written for them. The small ones get theirs
last (letters()). Whoever signs in from it first is them from then on, so nobody's
email has to be known, and after them it lets in nobody else. The first time in
they ring the bell, and show who it is with a selfie (control/family_bell.py). Behind the
door is a tour of the house (family_tour.py).

The page is a house to go down through the years: everyone is at the one they
were born in, each generation on its own floor. What everyone is to everyone
else is worked out in kin.py, and everyone sees the family from their own side. Which of
the generations with a name they are of, a Boomer or a Millennial, is on their card too
(family_cohorts.py).
What is coming to each of them is in family_clock.py. Under the house are the
photos in one stream, year by year, with the days worth remembering in each
(family_years.py). The keeper adds them, and whoever the keeper lets (adds_photos()):
of those they added they fix the year and take them out.

How small all of us are, and the rockets that may take us further, are on a page of their
own (family_space.py). In the last days of the year there are rockets all around the house
too, and Santa is on his way in one of them.

Until somebody is 16 the keeper does everything for them, in the clubs too, if
they are in any: they look around and change nothing (looked_after()). Their parents
have the card of their own kids as well, until those are 17 (runs()). And whoever is
under 18 has a room to do up, in place of a profile (family_room.py). Every morning their
phone rings with what is going on in the house, if they have tapped the bell for it
(family_morning.py), and every Sunday there is a box for their ideas, which only their uncles
and aunts read (family_box.py).

There can be more families, each in a house of its own with a keeper of its own
(family_homes.py). All that is of one says so (`home`), and whatever is shown, looked for
or changed is asked of one home, so nobody ever sees a thing of another family. Only the
sign-in looks in all of them, to know who somebody is. A member can be in more than one:
they are in one house at a time.

The pages are in control/family.py.
"""

from collections import namedtuple
from datetime import date
from datetime import datetime
import hashlib
import hmac
import re

from google.appengine.ext import ndb

import config
import family_clock
import family_midnight
import family_room
import i18n
import kin
import model
import my_runs
import panta_rhei
import util

# Whose the first family is. Until somebody is added it goes by the username;
# from then on by the account, so taking over the username opens nothing.
OWNER = my_runs.OWNER
KEEPER = model.family.KEEPER
ON_THEIR_OWN = 16  # from that birthday on (Lipis, 2026-12-27)
WITH_PARENTS = 17  # until that one their parents have their card too (the same day)
ALONE = 13  # who is younger than that has no account: a grown-up signs in for them
TINTS = 8
HOME = '/family/'
TOUR = HOME + 'tour/'
BELL = HOME + '@%s/bell/?to=%s'
FACE = HOME + 'faces/%d/%d.jpg'  # whose, and when they took it
INVITATION = re.compile(HOME + r'invitation/(\w+)/$')


class Person:
  """Somebody as the pages show them: a FamilyPerson, with the account of
  those who are in the club too."""

  def __init__(self, db, user_db=None):
    self.db = db
    self.home = db.home
    self.user_db = user_db if user_db and user_db.active else None
    self.id = db.key.id()
    self.is_keeper = db.is_keeper
    # Whoever is in this house with a key of theirs, and sees it as its keeper does.
    self.guest = None
    if self.is_keeper:
      self.relation = kin.KEEPER_F if db.relation == kin.KEEPER_F.key else kin.KEEPER
    else:
      self.relation = kin.BY_KEY.get(db.relation, kin.UNKNOWN)
    self.parent = db.parent
    self.spouse = db.spouse
    # What a member has on their profile. The rest is what the keeper wrote.
    shown = self.user_db or db
    self.nickname = shown.nickname
    self.username = shown.username
    # In the first house an admin has let them in. Another keeper only picks a name, so the
    # rest of a profile waits for whoever it is of to come in.
    shown = shown if self.is_keeper or db.home == KEEPER or db.came else db
    self.birthday = shown.birthday or db.birthday
    self.keeps_birthday = shown is not db and bool(shown.birthday)  # on their profile
    self.birth_time = shown.birth_time or db.birth_time
    self.email = db.email or shown.email or ''
    phone = shown.phone or db.phone
    self.chat_url = util.whatsapp_url(phone)  # '' without a number
    self.call_url = util.whatsapp_call_url(phone)

  @property
  def called(self):
    """What to call them, in the language of the moment."""
    greek = i18n.get_lang() == i18n.DEFAULT
    return kin.vocative(self.nickname, self.relation.sex) if greek else self.nickname

  @property
  def picture(self):
    """'' when there is none: the page writes their first letter."""
    if self.user_db:
      return self.user_db.avatar_url_size(192)
    if self.db.face:
      return FACE % (self.id, self.db.face)
    return model.user.google_photo_url(self.db.google_photo, 192)

  @property
  def tint(self):
    """The colour of that letter, always the same for them (family.css)."""
    return sum(map(ord, self.username)) % TINTS

  @property
  def drawing(self):
    """Which one of theirs is on the fridge, or '': the latest, and a card for the new year
    from the moment that this is here (family_midnight.py)."""
    now = datetime.utcnow()
    drawn = [one for one in (self.db.drawing, self.db.card) if one]
    hung = [one for one in drawn if not family_midnight.is_secret(one, now)]
    return max(hung, key=family_midnight.order, default='')

  def days_to_birthday(self, today):
    day = model.User.next_birthday(self, today)
    return (day - today).days if day else None


def persons(person_dbs):
  user_dbs = ndb.get_multi([db.user_key for db in person_dbs if db.user_key])
  by_key = {user_db.key: user_db for user_db in user_dbs if user_db}
  return [Person(db, by_key.get(db.user_key)) for db in person_dbs]


def _inside(person_dbs):
  return [db for db in person_dbs if not (db.gone or db.at_door)]


def everywhere():
  """The FamilyPerson of everybody in any family, only to find who somebody is."""
  return _inside(model.FamilyPerson.query())


def everyone(home):
  """Everybody who is in that family now."""
  return persons(_inside(model.FamilyPerson.of(home)))


def waiting(home):
  """Whoever waits at the door for the keeper to say what they are, in the order they
  came (family_contacts.py). Nobody else knows of them, and no invitation is theirs."""
  person_dbs = [db for db in model.FamilyPerson.of(home) if db.at_door and not db.gone]
  return persons(sorted(person_dbs, key=lambda db: db.created or datetime.max))


def keeper(people):
  return next(person for person in people if person.is_keeper)


def younger(person, age, today):
  """Whether somebody isn't that old yet. Of the small ones whoever has no birthday
  isn't either, until the keeper writes it."""
  if not person.birthday:
    return person.relation.row > 0
  return today < panta_rhei.anniversary(person.birthday, age)


def looked_after(person, today):
  """Whether somebody is too young to change anything."""
  return younger(person, ON_THEIR_OWN, today)


def runs(me, person, people, today):
  """Whether somebody writes the card of another and sends them their invitation: the
  keeper everybody's, and the parents that of their own kids."""
  if me.is_keeper or person.is_keeper:
    return not person.is_keeper
  parents = {one.id for one in kin.parents_of(person, people)}
  return me.id in parents and younger(person, WITH_PARENTS, today)


def is_theirs(me, person, people, today):
  """Whether what somebody has made is for another to change as well."""
  return me.id == person.id or runs(me, person, people, today)


def has_room(person, today):
  """Whether somebody is one of the small ones with a room to do up (family_room.py).
  Until their birthday is known they have no page to put it on."""
  return bool(person.birthday) and younger(person, family_clock.GROWN, today)


def does_up(me, person, people, today):
  """Whether somebody does up the room of another: it is theirs, and whoever runs their
  card gives a hand."""
  return has_room(person, today) and is_theirs(me, person, people, today)


def rings(me, person, people, today):
  """Whether somebody takes the selfie of another (control/family_bell.py). A member of
  the club has a picture on their profile."""
  return not person.user_db and is_theirs(me, person, people, today)


def signs_in(person):
  """Whether somebody has an account to come in with, or the keeper has written one."""
  return bool(person.db.came or person.email)


def wakes(person, people, today):
  """Whose good morning comes to the phone of somebody (family_morning.py): of a small one
  their own, and of a parent that of their kids who have no account."""
  if has_room(person, today):
    return [person]
  is_theirs = lambda kid: (
    (person.is_keeper and kid.relation.kind == 'child')
    or person.id in {one.id for one in kin.parents_of(kid, people)}
  )
  return [kid for kid in people if has_room(kid, today) and not signs_in(kid) and is_theirs(kid)]


def adds_photos(person, today):
  return person.is_keeper or (bool(person.db.adds_photos) and not looked_after(person, today))


def may_change(person, photo_db, today):
  """Whether somebody says which year a photo is of, and takes it out."""
  added_it = photo_db.by == person.id and adds_photos(person, today)
  return photo_db.home == person.home and (person.is_keeper or added_it)


def new_keeper(user_db):
  """The keeper before there is a family. Not saved yet."""
  return model.FamilyPerson(
    id=KEEPER, nickname=user_db.nickname, username=user_db.username, user_key=user_db.key
  )


def is_new(person_db):
  """Whether this is the keeper of a house that is still waiting for them."""
  return person_db.is_keeper and person_db.key.id() != KEEPER and not person_db.came


def is_waiting(person_db):
  """Whether the house they are in still waits for its keeper. Until then nobody else finds it
  either, so all can be ready before (family_homes.py)."""
  if person_db.is_keeper or person_db.home == KEEPER:
    return is_new(person_db)
  keeper_db = model.FamilyPerson.get_by_id(int(person_db.home))
  return bool(keeper_db) and is_new(keeper_db)


def everywhere_of(user_db, new=False):
  """Who this member of the club is in every family that they are in, the first one first. A
  new house is there once its keeper has come in, or with `new`."""
  if not user_db or not user_db.key or not user_db.active:
    return []
  theirs = model.FamilyPerson.user_key == user_db.key
  person_dbs = sorted(_inside(model.FamilyPerson.query(theirs)), key=lambda db: db.created)
  if person_dbs:
    return [Person(db, user_db) for db in person_dbs if new or not is_waiting(db)]
  if user_db.admin and user_db.known_as == OWNER and not model.FamilyPerson.get_by_id(KEEPER):
    return [Person(new_keeper(user_db), user_db)]
  return []


def of_member(user_db, home=None):
  """Who this member of the club is in their family, or None. home: in which of them, if they
  are in it."""
  people = everywhere_of(user_db)
  return next((one for one in people if one.home == home), next(iter(people), None))


def generations(people):
  """The floors of the house, the oldest first: on each everybody of that
  generation, by the day they were born. Last are those whose birthday isn't
  known, in the order they were added."""
  rows = {}
  for person in sorted(
    people, key=lambda p: (p.birthday or date.max, p.db.created or datetime.max)
  ):
    rows.setdefault(person.relation.row, []).append(person)
  return [rows[row] for row in sorted(rows)]


def settle(people):
  """Writes down whose husband or wife somebody is while there is only one it can
  be, so that adding another sister later leaves nobody in doubt."""
  for person in people:
    one = kin.married_to(person, people)
    if one and person.db.spouse != one.id:
      person.db.spouse = one.id
      person.db.put()


def give_children(person_db, people):
  """When somebody comes in who is married to the keeper, the children who were here before
  are of both: that couldn't be asked then. Of those who come after it is. people: everybody
  who was here before."""
  couple = kin.ASKS['child']
  if person_db.relation not in couple or any(one.relation.key in couple for one in people):
    return
  for one in people:
    if one.relation.kind == 'child' and not one.db.parent:
      one.db.parent = one.parent = person_db.key.id()
      one.db.put()


def lives(people, me, now):
  """{id: their family_clock.Life}, of those whose birthday is known. The hour a
  member was born is only for those who can see it on their Panta Rhei."""
  found = {}
  for person in people:
    if person.birthday:
      hidden = person.user_db and not panta_rhei.can_visit(me.user_db, person.user_db)
      hour = None if hidden else person.birth_time
      theirs = {'hue': person.db.hue, 'animal': person.db.animal}
      found[person.id] = family_clock.Life(person.birthday, hour, now, **theirs)
  return found


def life_of(person):
  """As they see it themselves. None while their birthday isn't known."""
  return lives([person], person, datetime.utcnow()).get(person.id)


def uncles(people, lives):
  """{the id of each of the small ones: their uncles and aunts}, for the buttons
  that call them."""
  return {
    person.id: kin.uncles_of(person, people)
    for person in people
    if person.id in lives and lives[person.id].toy
  }


def taken(people, username, but=None):
  return any(p.username == username and p.id != but for p in people)


def email_taken(people, email, but=None):
  return any(
    p.id != but and email in (p.db.email, p.user_db.email if p.user_db else '') for p in people
  )


# sheet: the id of a model.FamilyDrawing. age: how old they were, and surface: what they
# drew it on (family_room.py). since: the day that the others could see it.
Drawing = namedtuple('Drawing', 'sheet person day age surface since')


def drawing(person, sheet):
  """One of somebody's, as the pages show it."""
  day = panta_rhei.to_local(family_room.taken(sheet)).date()
  age = family_clock.age_on(person.birthday, day)
  since = panta_rhei.to_local(family_midnight.opened(sheet)).date()
  return Drawing(sheet, person, day, age, family_room.surface(age), since)


def fridge(people, today):
  """The latest drawing of each of the small ones, the newest first."""
  hung = [
    drawing(person, person.drawing)
    for person in people
    if person.drawing and has_room(person, today)
  ]
  return sorted(hung, key=lambda one: family_midnight.order(one.sheet), reverse=True)


###############################################################################
# The invitations
###############################################################################
def invitation(person_db):
  """The end of the address of somebody's invitation. It is worked out from the
  secret key of the site, so nobody can guess it and it is nowhere to be read."""
  text = 'family-invitation:%s:%d' % (person_db.key.id(), person_db.invitation or 0)
  return hmac.new(config.SECRET_KEY, text.encode(), hashlib.sha256).hexdigest()[:20]


def invited(person_dbs, token):
  """Whose invitation it is, or None."""
  for person_db in person_dbs:
    # The first keeper is in already, and never needs one.
    if person_db.key.id() != KEEPER and hmac.compare_digest(
      invitation(person_db).encode(), token.encode()
    ):
      return person_db
  return None


def unopened(person_db):
  """Whether an invitation still waits for somebody to be its own."""
  return not person_db.auth_id and not person_db.user_key


def letters(people, today):
  """Whoever hasn't come in yet, as the keeper goes through them to write to each:
  the oldest first, and after all the grown-ups the small ones (Lipis, 2026-12-27).
  By then their parents are in, and open it with them."""
  waiting = [
    person
    for row in generations(people)
    for person in row
    if not person.is_keeper and not person.db.came
  ]
  return sorted(waiting, key=lambda person: younger(person, family_clock.GROWN, today))


def goes_to(person, me, people, today):
  """Who gets somebody's letter from me: they do, and the parents of a small one with no
  number and no account of their own. A parent sends it to the other one."""
  if person.chat_url or person.email or not younger(person, family_clock.GROWN, today):
    return [person]
  parents = kin.parents_of(person, people)
  return [one for one in parents if one.id != me.id] or parents or [person]


###############################################################################
# Signing in with Google
###############################################################################
def _younger(person_db, age):
  return younger(Person(person_db), age, panta_rhei.to_local(datetime.utcnow()).date())


def _whose(person_dbs, auth_id, email, token):
  """The one of these that a Google account is, or None: the one who has come in
  with it before, the one the keeper has written it for, or the one whose
  invitation it holds."""
  known = next((db for db in person_dbs if db.auth_id == auth_id), None)
  asked = invited(person_dbs, token) if token else None
  # The invitation is good for whoever comes first.
  free = asked if asked and unopened(asked) else None
  if known:
    # A parent who opened the one of their child first, and now their own.
    if free and _younger(known, ALONE) and not _younger(free, family_clock.GROWN):
      known.auth_id = known.google_photo = known.email = ''
      known.came = None
      known.put()
      return free
    return known
  written = next((db for db in person_dbs if email and db.email == email and not db.auth_id), None)
  return written or free


def arrive(auth_id, email, verified, picture='', path=''):
  """A Google account comes in, on its way to that path. Returns (their
  FamilyPerson when they are only in the family, where they go now): the first
  time that is the bell of the house. Without a FamilyPerson it is on to the club's
  own sign-in, as for everyone, and '' is wherever they were going. The members of
  the club who are in the family too get linked on the way."""
  email = email.lower() if verified and email else ''
  user_db = model.User.get_by('auth_ids', auth_id)
  if not user_db and email:
    user_db = next(iter(model.User.with_email(email)), None)
  if user_db and (user_db.outsider or not user_db.active):
    user_db = None
  person_dbs = everywhere()
  # A member who is in it already is nobody else, whatever they have opened.
  if user_db and any(db.user_key == user_db.key for db in person_dbs):
    return None, ''
  person_dbs = [db for db in person_dbs if not db.is_keeper or db.auth_id or unopened(db)]
  opened = INVITATION.match(path)
  person_db = _whose(person_dbs, auth_id, email, opened and opened[1])
  if not person_db:
    return None, ''
  person_db.auth_id = auth_id
  person_db.google_photo = picture
  person_db.email = email or person_db.email
  if user_db:
    person_db.user_key = user_db.key
  # A member on their way to the clubs hasn't seen the family yet.
  first = not person_db.came and (not user_db or path.startswith(HOME))
  if first:
    person_db.came = datetime.utcnow()
  person_db.put()
  if user_db:
    return None, TOUR if first else ''
  if first:
    # In a new house there is nobody to show to its keeper yet.
    to, then = ('house', HOME) if person_db.is_keeper else ('tour', TOUR)
    return person_db, then if person_db.face else BELL % (person_db.username, to)
  # A grown-up with the envelope of a child: back to it, they open it together.
  together = opened and not _younger(person_db, family_clock.GROWN)
  return person_db, path if together else HOME


def username_of(nickname):
  """'' when there is no letter in it."""
  return util.to_username(nickname)
