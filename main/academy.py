"""The Poures Academy (Lipis, 2026-12-30): running, riding, tennis and the snow under one roof,
with a page of its own and somebody who runs it.

1. It has branches, and a branch is a place. An admin types the place when they give it to its
   owner (Admin > Departments, branches.py), and it opens once the owner has signed for it: the
   logo draws itself from its name (macro/academy.html). It is one spelling for all the
   languages, and it is nowhere in the code.
2. The owner has everybody who runs and rides: they are the general manager of all that, with a
   badge that says so. A branch may have a co-owner too, who has the tennis, and until then the
   admins have it. Both have the badge of the Academy next to their other titles, whatever else
   they are in the clubs.
3. The page of the Academy is for everybody (control/academy.py). It says who the two of them
   are, and of the others only how many they are and how far they have been: their names are
   on the pages of the clubs, where they said yes to that.
4. What they run it from is for them and for the admins, and there is no such page for anybody
   else. They fill in the everyday details of their athletes there (control/athlete_details.py),
   say where we go (outings.py), and have what is about themselves (control/academy_own.py). On
   the page of the Academy they have a blackboard (blackboard.py).
5. The snow has no sheets and no records. What the owner does for it is to say when we go
   (outings.py), and who is in its club is up to its captain.
6. Whoever wants to run or to ride with us gets in with the owner's yes, and the owner calls
   whoever is new on the site (newcomers.py) and whoever isn't there yet (academy_calls.py).

The site opens with one branch, so there is no list of them yet. No App Engine here: the
members come from academy_store.py."""

import collections

import clubs

LONGEST = 40  # letters of a place
# Whoever is in one of these is an athlete of it.
CLUBS = (clubs.MARATHON, clubs.CYCLING)

# owner: who has it. tennis: who runs the tennis of it, or None.
Branch = collections.namedtuple('Branch', 'place owner tennis')


def clean(place):
  """What an admin typed, on one line."""
  return ' '.join((place or '').split())[:LONGEST].strip()


def is_same(one, other):
  return clean(one).casefold() == clean(other).casefold()


def branches(user_dbs):
  """Those with an owner. user_dbs: whoever has a User.academy."""
  runs = [db for db in user_dbs if db.active and db.academy]
  found = []
  for db in sorted(runs, key=lambda db: (db.academy.casefold(), db.key.id())):
    if not db.academy_tennis and not any(is_same(db.academy, one.place) for one in found):
      partner = (u for u in runs if u.academy_tennis and is_same(u.academy, db.academy))
      found.append(Branch(db.academy, db, next(partner, None)))
  return found


def owned_place(user_db):
  """The place of the branch that is theirs, '' for a co-owner too."""
  return '' if user_db.academy_tennis else user_db.academy


def tidy(user_db, was, user_dbs):
  """What an admin just said about a member, made to agree with the rest. was: the
  owned_place() of theirs until now. user_dbs: as in branches(). Returns the others that
  change with it.

  Nobody types a place twice: a co-owner without one goes to the branch that is open, and
  goes wherever its owner takes it. A seat moves and never doubles."""
  others = [db for db in user_dbs if db.key != user_db.key]
  user_db.academy = clean(user_db.academy)
  if user_db.academy_tennis and not user_db.academy:
    user_db.academy = next((one.place for one in branches(others)), '')
  user_db.academy_tennis = bool(user_db.academy and user_db.academy_tennis)

  changed = []
  for db in others:
    same_seat = user_db.academy and db.academy_tennis == user_db.academy_tennis
    if same_seat and is_same(db.academy, user_db.academy):
      db.academy, db.academy_tennis = '', False
      changed.append(db)
    elif was and db.academy_tennis and is_same(db.academy, was):
      db.academy = owned_place(user_db)
      db.academy_tennis = bool(db.academy)
      changed.append(db)
  return changed


def sit(user_db, place, tennis, user_dbs):
  """Somebody gets a seat of a branch, and with no place they leave theirs. user_dbs: everybody.
  Returns the others that change with it, as tidy() does."""
  was = owned_place(user_db)
  user_db.academy, user_db.academy_tennis = place, tennis
  return tidy(user_db, was, [db for db in user_dbs if db.academy])


###############################################################################
# Who runs what
###############################################################################
def runs_garmin(user_db):
  """Whether they have the runners and the riders: a new owner after their training
  (training.py), like the co-owner."""
  if not user_db or not user_db.active:
    return False
  return bool(user_db.admin or (owned_place(user_db) and not user_db.in_training('academy')))


def manages(user_db):
  """Whether they are the general manager of whoever runs and rides. An admin only stands in."""
  return bool(owned_place(user_db) and runs_garmin(user_db))


def keeps(user_db, club):
  """Whether this club is one of the two whose doors are theirs (invites.py)."""
  return bool(club in CLUBS and user_db and manages(user_db))


def runs_tennis(user_db):
  if not user_db or not user_db.active:
    return False
  has_it = user_db.academy and user_db.academy_tennis
  return bool(user_db.admin or (has_it and not user_db.in_training('academy-tennis')))


def has_signed(user_db):
  """Whether they have a part of it, and everybody may know: once they have signed for it."""
  part = 'academy-tennis' if user_db.academy_tennis else 'academy'
  return bool(user_db.academy) and not user_db.in_training(part)


def title(user_db):
  """What they are there, next to the place on their badge."""
  return 'Συνιδιοκτήτης' if user_db.academy_tennis else 'Ιδιοκτήτης'
