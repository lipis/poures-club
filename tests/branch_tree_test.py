import os
import sys
import unittest
from collections import namedtuple
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import branch_tree  # noqa: E402
import branches  # noqa: E402

User = namedtuple('User', 'name has founder active', defaults=('', False, True))
Row = namedtuple('Row', 'branch')

COURT, ROAD, TABLE, REST = [limb.name for limb in branch_tree.LIMBS]


class Branch(namedtuple('Branch', 'key under apart known top', defaults=('', False, True, False))):
  def holders(self, user_dbs):
    return [user_db for user_db in user_dbs if user_db.has == self.key]

  def holder(self, user_dbs):
    return next(iter(self.holders(user_dbs)), None)


TOPS = [Branch(key, top=True) for key in ('ceo', 'admin')]


class BranchTreeTest(unittest.TestCase):
  def grow(self, *made, hidden=()):
    """What is on each limb and what stands next to the tree, by key, with the parts of a seat
    after it in a list. hidden: the ones that aren't for whoever is looking."""

    def keys(seats):
      found = []
      for seat in seats:
        found += [seat.row.branch.key, *([keys(seat.seats)] if seat.seats else [])]
      return found

    made = [*TOPS, *made]
    with mock.patch.dict(branches.BRANCHES, {one.key: one for one in made}, clear=True):
      tree = branch_tree.grow([Row(one) for one in made if one.key not in hidden], [])
    return {limb.name: keys(seats) for limb, seats in tree.limbs}, keys(tree.apart)

  def test_every_seat_is_on_its_limb(self):
    """In the order of the limb, whoever came first. A limb with nothing on it isn't there."""
    made = [Branch(key) for key in ('poker', 'padel', 'marathon', 'tennis')]
    tree = {COURT: ['tennis', 'padel'], ROAD: ['marathon'], TABLE: ['poker']}
    self.assertEqual(self.grow(*made), (tree, []))
    self.assertEqual(self.grow(Branch('chess')), ({TABLE: ['chess']}, []))
    self.assertEqual(self.grow(), ({}, []))

  def test_a_new_one_has_a_place_at_once(self):
    """Behind the scenes, and after whatever everybody may hear of."""
    made = [Branch('cafe', known=False), Branch('shop'), Branch('radio', known=False)]
    self.assertEqual(self.grow(*made), ({REST: ['shop', 'cafe', 'radio']}, []))

  def test_a_part_hangs_from_the_whole(self):
    made = [Branch('cup', 'chess'), Branch('poker'), Branch('chess'), Branch('final', 'cup')]
    self.assertEqual(self.grow(*made), ({TABLE: ['poker', 'chess', ['cup', ['final']]]}, []))
    # Without the whole it is on the same limb, and looks like any other.
    self.assertEqual(self.grow(*made, hidden=['cup']), ({TABLE: ['poker', 'chess', 'final']}, []))
    self.assertEqual(self.grow(*made, hidden=['chess']), ({TABLE: ['poker', 'cup', ['final']]}, []))

  def test_some_stand_next_to_the_tree(self):
    made = [Branch('choir', apart=True), Branch('tennis'), Branch('organ', 'choir')]
    self.assertEqual(self.grow(*made), ({COURT: ['tennis']}, ['choir', ['organ']]))

  def test_who_is_on_top_of_it(self):
    """Whoever is more than one thing is on it more than once."""
    ada, bea, cleo = User('Ada', 'admin', True), User('Bea', 'admin'), User('Cleo', 'ceo', True)
    gone = User('Dora', '', True, active=False)
    with mock.patch.dict(branches.BRANCHES, {one.key: one for one in TOPS}, clear=True):
      tree = branch_tree.grow([Row(one) for one in TOPS], [ada, bea, cleo, gone])
      self.assertEqual((tree.boss, tree.admins), (cleo, [ada, bea]))
      self.assertEqual(tree.founders, [ada, cleo])
      self.assertEqual(
        {key: row.branch for key, row in tree.tops.items()}, dict(zip(['ceo', 'admin'], TOPS))
      )
      self.assertIsNone(branch_tree.grow([], [ada]).boss)


if __name__ == '__main__':
  unittest.main()
