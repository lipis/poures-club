"""Whoever comes into the family (family.py) out of the Google Contacts of its keeper
(google_contacts.py), as many as they want at once (Lipis, 2026-12-27): who of them looks
like family, what the name they are saved with says they are, and who is in it already.
The pages are in control/family_contacts.py.

None of them goes straight into the house. They wait at the door (FamilyPerson.at_door)
until the keeper says what each one is, all on one page: whose child somebody is can be
one who waits next to them. Until then only the keeper sees them, and they have no
invitation. What is guessed is only there to be picked faster: it is the keeper who
says so.

A member of the club who is picked stays one. But whoever is a member only on paper
(on_paper(): an admin wrote them down, and they have never been here) was meant for the
family, so they leave the members as they go in.
"""

from datetime import datetime
import re

import config
import family
import greek
import model
import panta_rhei

LONGEST = 30  # letters of a nickname

# How we save our own in our phone, and what that makes them: the keys of kin.BY_KEY.
SAVED_AS = {
  'mother': 'μαμά μάνα μητέρα mom mum mother',
  'father': 'μπαμπάς πατέρας dad papa father',
  'sister': 'αδερφή αδελφή sister',
  'brother': 'αδερφός αδελφός brother',
  'sister-husband': 'γαμπρός',
  'brother-wife': 'νύφη',
  'daughter': 'κόρη daughter',
  'son': 'γιος son',
  'niece': 'ανιψιά ανηψιά niece',
  'nephew': 'ανιψιός ανηψιός nephew',
  'wife': 'γυναίκα wife',
  'husband': 'άντρας husband',
  'grandmother': 'γιαγιά grandma grandmother',
  'grandfather': 'παππούς grandpa grandfather',
  'aunt': 'θεία aunt',
  'uncle': 'θείος uncle',
  'cousin-f': 'ξαδέρφη ξαδέλφη',
  'cousin-m': 'ξάδερφος ξάδελφος',
  'mother-in-law': 'πεθερά',
  'father-in-law': 'πεθερός',
  'sister-in-law': 'κουνιάδα',
  'brother-in-law': 'κουνιάδος',
}
RELATIONS = {
  sound: relation for relation, words in SAVED_AS.items() for sound in greek.sounds(words)
}
# Of these there are many, so they have a name too: Θεία Ρένα. Μαμά Νίκου is his mother.
WITH_A_NAME = {'aunt', 'uncle', 'grandmother', 'grandfather', 'cousin-f', 'cousin-m'}
REST = greek.sounds('η ο μου my κινητό σπίτι mobile home')  # Μαμά σπίτι
# A label at Google with all of them. It has one of its own too.
LABEL = greek.sounds('οικογένεια family')


def _today():
  return panta_rhei.to_local(datetime.utcnow()).date()


def saved_as(name):
  """(what the name somebody is saved with says they are, their name without it):
  ('aunt', 'Ρένα') for Θεία Ρένα, and ('', the name) when it says nothing."""
  relation, word, rest = '', '', []
  for part in name.split():
    sounds = greek.sounds(part)
    said = next((RELATIONS[sound] for sound in sounds if sound in RELATIONS), '')
    if said and not relation:
      relation, word = said, part
    elif any(not sound.isdigit() for sound in sounds - REST):
      rest.append(part)
  if not relation or (rest and relation not in WITH_A_NAME):
    return '', name
  return relation, ' '.join(rest) or word


def _stem(word):
  """Of a surname as greek.sounds has it: his and hers are the same."""
  return re.sub('[aeiou]+s?$', '', word)


def family_labels(labels):
  """Those of the keeper's labels (google_contacts.labels) that are for the family."""
  return {id for id, name in labels.items() if greek.sounds(name) & LABEL}


def looks_like_family(contact, surname, labels):
  """By their label, by what they are saved as, or by the surname of the keeper."""
  names = {_stem(word) for word in greek.sounds(contact.name)}
  stems = {_stem(word) for word in greek.sounds(surname)}
  return bool(
    contact.labels & labels
    or saved_as(contact.name)[0]
    or any(len(stem) > 2 for stem in stems & names)
  )


def nickname_for(contact, taken):
  """What to call them in here: how the keeper does, or else their first name. taken:
  the usernames that are somebody else's."""
  relation, name = saved_as(contact.name)
  first = name.split(' ')[0] if relation else contact.first_name
  for nickname in (contact.nickname, first, contact.name):
    nickname = nickname[:LONGEST].strip()
    username = family.username_of(nickname)
    if username and username not in taken:
      return nickname
  # Not a letter in it, or somebody else is called exactly that.
  n = 2
  while True:
    nickname = '%s %d' % (contact.name[: LONGEST - 4].strip(), n)
    if family.username_of(nickname) not in taken:
      return nickname
    n += 1


def written_down(user_db):
  """A member who is in no club and has never signed in: an admin wrote them down."""
  return not (
    user_db.auth_ids
    or user_db.clubs
    or user_db.owns
    or user_db.outsider
    or user_db.admin
    or user_db.founder
    or user_db.named_poures
    or user_db.owns_smash
    or user_db.academy
    or user_db.branches
    or user_db.summits
    or user_db.mentor
    or user_db.photo
    or user_db.plays_tennis
    or user_db.last_match
  )


def on_paper(user_dbs):
  """The keys of those of these members that nobody has ever been: written down, and in
  nothing of ours that somebody else can have put them in."""
  keys = {
    user_db.key
    for user_db in user_dbs
    if written_down(user_db) and round(user_db.elo or config.START_ELO) == config.START_ELO
  }
  if keys:
    been = {key.id() for summit_db in model.Summit.query() for key in summit_db.user_keys}
    for night_db in model.PokerNight.query():
      been.update(player.get('user') for player in night_db.players or [])
      been.update(int(user_id) for user_id in night_db.invited or {})
    keys = {key for key in keys if key.id() not in been}
  return keys


def waiting(me):
  """(whoever is at the door of the keeper (family.waiting), {the id of those who are
  members only on paper: their key}). These are shown as what they are here for, and not
  as members. Only an admin takes somebody off that list."""
  people = family.waiting(me.home)
  is_admin = me.user_db and me.user_db.admin
  keys = on_paper([one.user_db for one in people if one.user_db]) if is_admin else set()
  leaving = {one.id: one.db.user_key for one in people if one.db.user_key in keys}
  return [family.Person(one.db) if one.id in leaving else one for one in people], leaving


def from_member(user_db, home, taken):
  """A member of the club, for the door of a home. What their profile says stays there. It
  is copied only for whoever leaves the members as they go in, and in the house of an
  admin. taken: as above."""
  person_db = model.FamilyPerson(
    home=home,
    nickname=user_db.nickname or user_db.name,
    username=user_db.username,
    user_key=user_db.key,
    # For the day they are not in the club any more.
    email=user_db.email if user_db.email_locked and home == family.KEEPER else '',
    at_door=True,
  )
  if home == family.KEEPER and written_down(user_db):
    person_db.birthday, person_db.phone = user_db.birthday, user_db.phone
    person_db.email = user_db.email
    username = family.username_of(person_db.nickname)
    if username and username not in taken:
      person_db.username = username
  return person_db


def from_contact(contact, home, taken):
  """Somebody new, for the door of a home, called what they are saved as."""
  nickname = nickname_for(contact, taken)
  return model.FamilyPerson(
    home=home,
    nickname=nickname,
    username=family.username_of(nickname),
    relation=saved_as(contact.name)[0],
    at_door=True,
  )


def missing_from(person):
  """What we don't know of somebody who is in already, and a contact might. The rest of
  a member of the club is on their own profile."""
  if person.user_db:
    return []
  names = ['birthday', 'phone'] + ([] if person.db.auth_id else ['email'])
  return [name for name in names if not getattr(person.db, name)]


class Family:
  """Everybody who is in it already or waits at its door, to tell which contact is one
  of them. members: google_contacts.Members, for those who are in the club too.

  An email or a phone isn't enough, as it is in the club: small ones have those of
  their parents. The first name has to be the same as well.

  is_first: whether it is the house of the first keeper, an admin. In the others a member is
  known only by their name, and nothing says which email or phone a member has."""

  def __init__(self, people, members, is_first=True):
    self.people = list(people)
    self.members = members
    self.is_first = is_first

  def member(self, contact):
    """The member of the club that a contact is, or None."""
    user_db = self.members.who(contact) if self.is_first else self.members.called(contact)
    if not user_db or user_db.outsider or not user_db.active:
      return None
    known = {'google_' + id for id in contact.accounts} & set(user_db.auth_ids)
    names = '%s %s' % (user_db.nickname, user_db.name.split(' ')[0])
    return user_db if known or self._called(contact) & greek.sounds(names) else None

  def who(self, contact):
    """The one of them that a contact is, or None."""
    user_db = self.member(contact)
    accounts = {'google_' + id for id in contact.accounts}
    for person in self.people:
      if (
        person.db.contact == contact.id
        or person.db.auth_id in accounts
        or (user_db and person.db.user_key == user_db.key)
      ):
        return person
    called = self._called(contact)
    for person in self.people:
      same = person.db.email in contact.emails or person.db.phone in contact.phones
      if same and called & greek.sounds(person.nickname):
        return person
    return None

  def _called(self, contact):
    names = contact.first_name, contact.nickname, saved_as(contact.name)[1].split(' ')[0]
    return greek.sounds(' '.join(names))

  def news(self, contact, person=None, year=''):
    """{'birthday': …, 'phone': …, 'email': …}: all that the contact says, or of somebody
    who is in already only what we don't have. A birthday without its year is None until
    the keeper has written that."""
    says = {}
    if contact.birthday or contact.day:
      says['birthday'] = contact.birthday or contact.born_in(year)
    if contact.phone:
      says['phone'] = contact.phone
    born = says.get('birthday') or (person and person.birthday)
    # A small one has the email of a parent, who comes in with it.
    small = born and _today() < panta_rhei.anniversary(born, family.ALONE)
    if not small and (email := self._email_for(contact)):
      says['email'] = email
    names = missing_from(person) if person else says
    return {name: says[name] for name in names if name in says}

  def _email_for(self, contact):
    """Where their invitation can go: an email that isn't somebody else's."""
    ours = {person.db.email for person in self.people}
    if not self.is_first:
      return next((email for email in contact.emails if email not in ours), '')
    user_db = self.member(contact)
    if user_db and user_db.email and user_db.email not in ours:
      return user_db.email
    return next((email for email in self.members.free_emails(contact) if email not in ours), '')
