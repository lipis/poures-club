"""Who has the Poures Academy (main/academy.py). Its pages are in app_test.py."""

import os
import sys
import unittest

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import academy  # noqa: E402
import i18n  # noqa: E402


class Member:
  """As much of a model.User as it asks for."""

  def __init__(self, number, place='', tennis=False, active=True, admin=False):
    self.key = self
    self.number = number
    self.academy, self.academy_tennis = place, tennis
    self.active, self.admin = active, admin

  def id(self):
    return self.number

  def in_training(self, key):
    return False


def has(user_db):
  return user_db.academy, user_db.academy_tennis


class AcademyTest(unittest.TestCase):
  def setUp(self):
    self.owner = Member(1, 'Hilltown')
    self.partner = Member(2, 'Hilltown', tennis=True)
    self.both = [self.owner, self.partner]

  def test_what_an_admin_types(self):
    self.assertEqual(academy.clean('  Hill \n town '), 'Hill town')
    self.assertEqual(academy.clean(None), '')
    self.assertEqual(len(academy.clean('x' * 100)), academy.LONGEST)
    self.assertTrue(academy.is_same(' HILLTOWN', 'Hilltown '))

  def test_a_branch_has_an_owner(self):
    self.assertEqual(academy.branches([]), [])
    self.assertEqual(academy.branches([self.owner]), [('Hilltown', self.owner, None)])
    self.assertEqual(
      academy.branches(reversed(self.both)), [('Hilltown', self.owner, self.partner)]
    )
    # Nobody co-owns nothing, and whoever is not here any more has none.
    self.assertEqual(academy.branches([self.partner]), [])
    self.owner.active = False
    self.assertEqual(academy.branches(self.both), [])
    self.owner.active, self.partner.active = True, False
    self.assertEqual(academy.branches(self.both), [('Hilltown', self.owner, None)])

  def test_it_works_for_more_of_them(self):
    other, their = Member(3, 'Bay'), Member(4, 'bay', tennis=True)
    found = academy.branches([*self.both, their, other])
    self.assertEqual(found, [('Bay', other, their), ('Hilltown', self.owner, self.partner)])

  def change(self, user_db, place, tennis=False):
    """What the form does with what an admin typed."""
    was = academy.owned_place(user_db)
    user_db.academy, user_db.academy_tennis = place, tennis
    everybody = [db for db in (*self.both, self.new) if db.academy or db is user_db]
    return academy.tidy(user_db, was, everybody)

  def test_nobody_types_a_place_twice(self):
    self.new = Member(3)
    self.partner.academy, self.partner.academy_tennis = '', False
    self.assertEqual(self.change(self.partner, '', tennis=True), [])
    self.assertEqual(has(self.partner), ('Hilltown', True))
    # The co-owner goes wherever the owner takes it.
    self.assertEqual(self.change(self.owner, ' Seaside '), [self.partner])
    self.assertEqual((has(self.owner), has(self.partner)), (('Seaside', False), ('Seaside', True)))
    # Another way to write it is the same place.
    self.assertEqual(self.change(self.owner, 'SEASIDE'), [self.partner])
    self.assertEqual(has(self.partner), ('SEASIDE', True))

  def test_a_seat_moves_and_never_doubles(self):
    self.new = Member(3)
    self.assertEqual(self.change(self.new, 'hilltown'), [self.owner])
    self.assertEqual((has(self.owner), has(self.new)), (('', False), ('hilltown', False)))
    self.assertEqual(has(self.partner), ('Hilltown', True))
    self.assertEqual(
      academy.branches([self.partner, self.new]), [('hilltown', self.new, self.partner)]
    )
    self.assertEqual(self.change(self.owner, '', tennis=True), [self.partner])
    self.assertEqual((has(self.owner), has(self.partner)), (('hilltown', True), ('', False)))

  def test_without_an_owner_it_closes(self):
    self.new = Member(3)
    self.assertEqual(self.change(self.owner, ''), [self.partner])
    self.assertEqual((has(self.owner), has(self.partner)), (('', False), ('', False)))
    # And a co-owner of nothing is nobody.
    self.assertEqual(self.change(self.new, '', tennis=True), [])
    self.assertEqual(has(self.new), ('', False))

  def test_who_runs_what(self):
    nobody, admin, gone = Member(3), Member(4, admin=True), Member(5, 'Bay', active=False)
    for user_db, garmin, tennis in (
      (None, False, False),
      (nobody, False, False),
      (gone, False, False),
      (self.owner, True, False),
      (self.partner, False, True),
      (admin, True, True),
    ):
      self.assertEqual(
        (academy.runs_garmin(user_db), academy.runs_tennis(user_db)), (garmin, tennis)
      )

  def test_nobody_runs_it_before_the_end_of_the_training(self):
    keys = []
    for user_db in self.both:
      user_db.in_training = lambda key: bool(keys.append(key) or True)
      self.assertFalse(academy.runs_garmin(user_db) or academy.runs_tennis(user_db))
    self.assertEqual(keys, ['academy', 'academy-tennis'])

  def test_their_titles(self):
    titles = [academy.title(user_db) for user_db in self.both]
    self.assertEqual(titles, ['Ιδιοκτήτης', 'Συνιδιοκτήτης'])
    for words in i18n.WORDS.values():
      self.assertEqual([title for title in titles if title not in words], [])


if __name__ == '__main__':
  unittest.main()
