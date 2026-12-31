"""Who is who, where, what they do and why: the branches as one tree (Lipis, 2026-12-31: "the
staff structure in a nice tree"). It is the page of Admin > Branches (control/branch.py).

1. On top is the CEO (branches.LISTENS), next to them are the admins and the founders, who can do
   more than one thing, and under them there is a seat for every branch, with whoever has it.
2. The seats hang from the limbs (LIMBS), which say where they are. One that is a part of another
   branch hangs from that (Branch.under), like the tennis of the Academy from the Academy.
3. Nobody keeps a list for it. It is made out of the branches every time, so whoever signs is on
   it at once. A new branch is on it too, behind the scenes unless LIMBS says something else.
4. It has the branches that are for the eyes of whoever is looking (Branch.shows_to), and it
   looks whole: a part of one that isn't there goes straight on its limb, a limb with nothing on
   it isn't there either, and nothing is counted."""

import collections

import branches
import clubs

# of: the keys of the branches on it, in their order. The last limb has all the others.
Limb = collections.namedtuple('Limb', 'name of')
LIMBS = (
  Limb('On the court', (clubs.TENNIS, 'padel', 'beach-volley', '3on3')),
  Limb('On the road', (clubs.MARATHON, clubs.CYCLING, clubs.TRAILS, 'academy')),
  Limb('At the table', (clubs.POKER, clubs.CHESS, clubs.AGENTS, clubs.WARCRAFT, clubs.BULLDOGS)),
  Limb('Behind the scenes', ()),
)

# A branch on the tree. row: with whoever has it (control/branch.py). seats: its own parts.
Seat = collections.namedtuple('Seat', 'row seats')


def limb_of(branch):
  """The one it is on, together with the branch that it is a part of."""
  while branch.under:
    branch = branches.BRANCHES[branch.under]
  return next((limb for limb in LIMBS if branch.key in limb.of), LIMBS[-1])


def grow(rows):
  """([(a limb, the Seats on it)], the Seats that stand next to the tree), out of the rows of the
  branches that may be seen."""
  keys = {row.branch.key for row in rows}

  def seat(row):
    return Seat(row, [seat(part) for part in rows if part.branch.under == row.branch.key])

  def turn(seat):
    """What everybody may hear of comes before the rest."""
    key, of = seat.row.branch.key, limb_of(seat.row.branch).of
    return of.index(key) if key in of else len(of), not seat.row.branch.known

  seats = sorted((seat(row) for row in rows if row.branch.under not in keys), key=turn)
  tree = [(limb, [one for one in seats if is_on(one, limb)]) for limb in LIMBS]
  return [(limb, on) for limb, on in tree if on], [one for one in seats if one.row.branch.apart]


def is_on(seat, limb):
  return not seat.row.branch.apart and limb_of(seat.row.branch) is limb
