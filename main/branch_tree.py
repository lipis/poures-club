"""Who is who, where, what they do and why: the branches as one tree (Lipis, 2026-12-31: "the
staff structure in a nice tree"). The admins have it with a contract on every seat
(control/branch.py), and everybody else to see who runs what (control/organization.py: "show
everyone the structure").

1. Over all of it are the statutes. Then comes the CEO (branches.LISTENS), with the admins and the
   founders on both sides, who can do more than one thing, and under them there is a seat for
   every branch, with whoever has it.
2. The seats hang from the limbs (LIMBS), which say where they are. One that is a part of another
   branch hangs from that (Branch.under), like the tennis of the Academy from the Academy.
3. Nobody keeps a list for it. It is made out of the branches every time, so whoever signs is on
   it at once. A new branch is on it too, behind the scenes unless LIMBS says something else.
4. It has the branches that are for the eyes of whoever is looking, and it looks whole: a part of
   one that isn't there goes straight on its limb, a limb with nothing on it isn't there either,
   and nothing is counted."""

import collections

import branches
import clubs

# of: the keys of the branches on it, in their order. The last limb has all the others.
Limb = collections.namedtuple('Limb', 'name of')
LIMBS = (
  Limb('Στα γήπεδα', (clubs.TENNIS, 'padel', 'beach-volley', '3on3')),
  Limb('Στους δρόμους', (clubs.MARATHON, clubs.CYCLING, clubs.TRAILS, clubs.SNOW, 'academy')),
  Limb('Στα τραπέζια', (clubs.POKER, clubs.CHESS, clubs.AGENTS, clubs.WARCRAFT, clubs.BULLDOGS)),
  Limb('Στα παρασκήνια', (clubs.STUDIO,)),
)

# A branch on the tree. row: with whoever has it, and what the page has to say about it. seats:
# its own parts.
Seat = collections.namedtuple('Seat', 'row seats')

# All of it. boss: the CEO, or None. tops: the rows on top, by key. limbs: [(a Limb, the Seats on
# it)]. apart: the Seats that stand next to the tree.
Tree = collections.namedtuple('Tree', 'boss admins founders tops limbs apart')


def limb_of(branch):
  """The one it is on, together with the branch that it is a part of."""
  while branch.under:
    branch = branches.BRANCHES[branch.under]
  return next((limb for limb in LIMBS if branch.key in limb.of), LIMBS[-1])


def grow(rows, user_dbs):
  """rows: of the branches that may be seen, each with its branch. user_dbs: everybody, in the
  order that their names go."""
  tops = {row.branch.key: row for row in rows if row.branch.top}
  rows = [row for row in rows if not row.branch.top]
  keys = {row.branch.key for row in rows}

  def seat(row):
    return Seat(row, [seat(part) for part in rows if part.branch.under == row.branch.key])

  def turn(seat):
    """What everybody may hear of comes before the rest."""
    key, of = seat.row.branch.key, limb_of(seat.row.branch).of
    return of.index(key) if key in of else len(of), not seat.row.branch.known

  seats = sorted((seat(row) for row in rows if row.branch.under not in keys), key=turn)
  limbs = [(limb, [one for one in seats if is_on(one, limb)]) for limb in LIMBS]
  return Tree(
    branches.BRANCHES['ceo'].holder(user_dbs),
    branches.BRANCHES['admin'].holders(user_dbs),
    [db for db in user_dbs if db.active and db.founder],
    tops,
    [(limb, on) for limb, on in limbs if on],
    [one for one in seats if one.row.branch.apart],
  )


def is_on(seat, limb):
  return not seat.row.branch.apart and limb_of(seat.row.branch) is limb
