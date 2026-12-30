"""The houses of the families, one by one: /family/homes/.

The first family has the first house, and its keeper opens the rest: one for each family,
with somebody of theirs as its keeper. That one gets an invitation as everybody does
(family.py), only what is in it is another letter, and finds an empty house to put their own
people in. Until they open it the house is nowhere to be seen, so all can be ready before.

Whoever opens the houses has a key to all of them, to help. They come in as its keeper
and may do what the keeper does, but for the invitations, which are from the keeper alone.
Everybody in a house reads on top of it who else has a key (keys()), and its keeper reads it
in their letter too, before they put anybody in.

The keeper of one of them can be the head of the families as well (FamilyPerson.heads): they
keep the same list, say who has a family and whose is next, open houses, pick how one looks,
and write down ideas. What is inside a house stays with whoever lives there, so the head goes
in only where the keeper has given them a key (lets_in). The first house has no other
way in either.

A house can look its own way (LOOKS). That is only drawings, colours and a few words of its
own, by a class on the page (control/family.private): what there is in it and who sees it is
the same in all of them. Only a theatre (family_stage.py) comes with some of them.

No page of the site says that any of this is there, but to those two.
"""

from collections import namedtuple

import family
import kin
import model

BOARD = 'board'

# class_name: of its pages. garden: what is around it when it is seen from the street
# (macro/family.html, front), from the biggest on the left. theatre: whether there is one in
# it (family_stage.py).
Look = namedtuple('Look', 'key icon name class_name garden theatre')
LOOKS = (
  Look('', '🏡', 'Το σπίτι με τον κήπο', '', '🌳 🌷 🌼 🐈'.split(), False),
  Look('crooked', '🦇', 'Το στραβό σπίτι', 'is-crooked', '🌲 🍄 🕯️ 🐈‍⬛'.split(), True),
)
LOOKS_BY_KEY = {look.key: look for look in LOOKS}


def look_by(key):
  return LOOKS_BY_KEY.get(key, LOOKS[0])


def keeper_db_of(home):
  if home != family.KEEPER and not home.isdigit():
    return None
  person_db = model.FamilyPerson.get_by_id(home if home == family.KEEPER else int(home))
  return person_db if person_db and not person_db.gone and person_db.is_keeper else None


def look_of(home):
  """How a house looks. home: '' for a page of no house."""
  keeper_db = keeper_db_of(home)
  return look_by(keeper_db.look if keeper_db else '')


def keeper_of(home):
  """The keeper of a house, as family.Person, or None when there is no such house."""
  keeper_db = keeper_db_of(home)
  return family.persons([keeper_db])[0] if keeper_db else None


def opener():
  """Who opens the houses: the keeper of the first."""
  return keeper_of(family.KEEPER)


def everyone():
  """The keeper of every house, the first house first."""
  person_dbs = [db for db in model.FamilyPerson.query() if db.is_keeper and not db.gone]
  person_dbs.sort(key=lambda db: (db.key.id() != family.KEEPER, db.created))
  return family.persons(person_dbs)


def opens(me):
  """Whether somebody is the one who opens the houses, and has all the keys."""
  return bool(me and me.id == family.KEEPER and me.user_db and me.user_db.admin)


def keeps_the_list(me):
  """Whether somebody sees the houses, and says whose is next."""
  return opens(me) or bool(me and me.is_keeper and me.db.heads and not family.is_new(me.db))


def head_dbs():
  """The head of the families as a member of the club, in a list: empty while there is none."""
  return [
    one.user_db for one in everyone() if one.user_db and keeps_the_list(one) and not opens(one)
  ]


def has_key(me, keeper):
  """Whether somebody may go into the house of that keeper, as they do. To the first house
  there is no key but the one its keeper gives."""
  if not me or not keeper or me.home == keeper.home:
    return False
  return opens(me) or (keeps_the_list(me) and bool(keeper.db.lets_in))


def keys(keeper, keepers):
  """Who can come into that house besides those who live in it. keepers: everyone()."""
  return [one for one in keepers if has_key(one, keeper)]


def heads(keeper, keepers):
  """Those a keeper can give a key to, or take it back from."""
  return [one for one in keepers if keeps_the_list(one) and not (opens(one) or one.id == keeper.id)]


def open_home(sender, sex, user_db=None, nickname='', look=''):
  """A new house, for a member of the club or for somebody that nobody here knows yet. It
  waits for them to open their invitation. Returns its keeper."""
  person_id = model.FamilyPerson.allocate_ids(size=1)[0]
  person_db = model.FamilyPerson(
    id=person_id,
    home=str(person_id),
    nickname=user_db.nickname or user_db.name if user_db else nickname,
    username=user_db.username if user_db else family.username_of(nickname),
    relation=kin.KEEPER_F.key if sex == 'f' else '',
    user_key=user_db.key if user_db else None,
    sender=sender_id(sender),
    look=look,
  )
  person_db.put()
  return person_db


def sender_id(person):
  """How a letter keeps who it is from: the first keeper is nobody."""
  return None if person.id == family.KEEPER else person.id


def sender_of(person):
  """Whose letter the keeper of a house has got."""
  return keeper_of(str(person.db.sender) if person.db.sender else family.KEEPER) or opener()


# state: 'ready' (not sent yet), 'sent' or 'in'. people: how many live there, came: how many
# of them have been in.
Home = namedtuple('Home', 'keeper state people came look')


def homes():
  """Every house and how far it is, for the list. Nothing of what is in it."""
  living = {}
  for person_db in model.FamilyPerson.query():
    if not (person_db.gone or person_db.at_door):
      living.setdefault(person_db.home, []).append(person_db)
  return [
    Home(
      keeper,
      'in' if not family.is_new(keeper.db) else 'sent' if keeper.db.sent else 'ready',
      len(living[keeper.home]),
      sum(bool(db.came or db.is_keeper and not family.is_new(db)) for db in living[keeper.home]),
      look_by(keeper.db.look),
    )
    for keeper in everyone()
  ]


def board():
  return model.FamilyBoard.get_by_id(BOARD) or model.FamilyBoard(id=BOARD)


def ideas():
  """The open ones first, and in each the latest first."""
  return sorted(model.FamilyIdea.query(), key=lambda db: (not db.done, db.created), reverse=True)
