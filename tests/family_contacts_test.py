"""Who of the Google Contacts looks like family, and what their name says they are
(main/family_contacts.py)."""

from collections import namedtuple
from datetime import date
import os
import sys
import unittest

os.environ['POURES_TESTING'] = '1'  # util reads it, before app_test can say so
sys.path.insert(
  0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
)

import family_contacts
import google_contacts
import kin
from fake_google_contacts import person

Db = namedtuple('Db', 'contact auth_id user_key email phone birthday')
One = namedtuple('One', 'nickname db user_db birthday')


def contact(name, *args, **values):
  return google_contacts.Contact('people/c1', person('c1', name, *args, **values))


def one(nickname, contact='', auth_id='', email='', phone='', birthday=None):
  """Somebody who is in the family already."""
  return One(nickname, Db(contact, auth_id, None, email, phone, birthday), None, birthday)


def the_family(*people):
  return family_contacts.Family(people, google_contacts.Members([]))


class FamilyContactsTest(unittest.TestCase):
  def test_what_the_name_says_they_are(self):
    for name, says in {
      'Μαμά': ('mother', 'Μαμά'),
      'Η ΜΑΜΑ μου': ('mother', 'ΜΑΜΑ'),
      'Mama σπίτι': ('mother', 'Mama'),
      'Mum 2': ('mother', 'Mum'),
      'Μπαμπάς κινητό': ('father', 'Μπαμπάς'),
      'Θεία Ρένα': ('aunt', 'Ρένα'),
      'Ρένα θεία': ('aunt', 'Ρένα'),
      'Theia Rena': ('aunt', 'Rena'),
      'Uncle Bob Marley': ('uncle', 'Bob Marley'),
      'Παππούς Άγγελος': ('grandfather', 'Άγγελος'),
      'Γιαγιά': ('grandmother', 'Γιαγιά'),
      'Ξάδερφος Τέλης': ('cousin-m', 'Τέλης'),
      # Somebody else's, or nobody's.
      'Μαμά Τέλη': ('', 'Μαμά Τέλη'),
      'Αδερφός Ρένας': ('', 'Αδερφός Ρένας'),
      'Τέλης Παππάς': ('', 'Τέλης Παππάς'),
      'Pizza Mamalia': ('', 'Pizza Mamalia'),
    }.items():
      self.assertEqual(family_contacts.saved_as(name), says, name)

  def test_it_says_only_what_there_is_in_the_family(self):
    self.assertLessEqual(set(family_contacts.SAVED_AS), set(kin.BY_KEY))
    self.assertLessEqual(family_contacts.WITH_A_NAME, set(family_contacts.SAVED_AS))

  def test_who_looks_like_family(self):
    labels = family_contacts.family_labels(
      {'g1': 'Οικογένεια', 'g2': 'Δουλειά', 'contactGroups/family': 'family', 'g3': 'Γάμος'}
    )
    self.assertEqual(labels, {'g1', 'contactGroups/family'})
    looks = lambda name, **values: family_contacts.looks_like_family(
      contact(name, **values), 'Κερασιάς', labels
    )
    for name in ('Τέλης Κερασιάς', 'ΡΕΝΑ ΚΕΡΑΣΙΑ', 'Rena Kerasia', 'Μαμά', 'Θείος Τέλης'):
      self.assertTrue(looks(name), name)
    for name in ('Τέλης Πλάτανος', 'Κεραμιδάς', 'Μαμά Τέλη', 'Κέρασμα'):
      self.assertFalse(looks(name), name)
    self.assertTrue(looks('Τέλης Πλάτανος', labels=['g2', 'g1']))
    self.assertFalse(looks('Τέλης Πλάτανος', labels=['g2']))
    # No surname, or one of nothing but vowels, is nobody's.
    for surname in ('', 'Αη'):
      self.assertFalse(family_contacts.looks_like_family(contact('Αη'), surname, set()))

  def test_what_to_call_them(self):
    called = lambda contact, *taken: family_contacts.nickname_for(contact, set(taken))
    self.assertEqual(called(contact('Θεία Ρένα')), 'Ρένα')
    self.assertEqual(called(contact('Μαμά σπίτι')), 'Μαμά')
    self.assertEqual(called(contact('Τέλης Κερασιάς')), 'Τέλης')
    self.assertEqual(called(contact('Τέλης Κερασιάς', nickname='Τελάκος')), 'Τελάκος')
    # Another one is called that.
    self.assertEqual(called(contact('Τέλης Κερασιάς'), 'teles'), 'Τέλης Κερασιάς')
    self.assertEqual(called(contact('Τέλης'), 'teles'), 'Τέλης 2')
    self.assertEqual(called(contact('Τέλης'), 'teles', 'teles.2'), 'Τέλης 3')
    self.assertEqual(called(contact('❤️')), '❤️ 2')
    self.assertLessEqual(len(called(contact('Α' * 50), 'a' * 30)), family_contacts.LONGEST)

  def test_who_is_in_it_already(self):
    rena = one('Ρένα', email='rena@example.com', phone='+306940000001')
    google = one('Τέλης', auth_id='google_77')
    saved = one('Κλειώ', contact='people/c1')
    family = the_family(rena, google)
    self.assertIs(family.who(contact('Θεία Ρένα', emails=['Rena@example.com'])), rena)
    self.assertIs(family.who(contact('Rena K', phones=['6940000001'])), rena)
    self.assertIs(family.who(contact('Whoever', account='77')), google)
    self.assertIs(the_family(saved).who(contact('Another name')), saved)
    self.assertIsNone(family.who(contact('Ρένα')))
    # The small one has the phone and the email of a parent.
    child = contact('Μίλτος', emails=['rena@example.com'], phones=['6940000001'])
    self.assertIsNone(family.who(child))

  def test_what_comes_in(self):
    rena = one('Ρένα', email='rena@example.com')
    family = the_family(rena)
    small = {'emails': ['m@example.com'], 'phones': ['6940000001'], 'birthday': (2020, 1, 2)}
    # A small one has no email of their own.
    self.assertEqual(
      family.news(contact('Μίλτος', **small)),
      {'birthday': date(2020, 1, 2), 'phone': '+306940000001'},
    )
    grown = contact('Μίλτος', **{**small, 'birthday': (1990, 1, 2)})
    self.assertEqual(family.news(grown)['email'], 'm@example.com')
    # The day of whoever has no year stays out until somebody writes it.
    telis = contact('Τέλης', birthday=(0, 1, 2), emails=['rena@example.com', 't@example.com'])
    self.assertEqual(family.news(telis), {'birthday': None, 'email': 't@example.com'})
    self.assertEqual(family.news(telis, year='1950')['birthday'], date(1950, 1, 2))
    self.assertEqual(family.news(telis, year='2020'), {'birthday': date(2020, 1, 2)})
    self.assertEqual(family.news(telis, year='50')['birthday'], None)
    # Of somebody who is in, only what isn't there.
    again = contact('Ρένα', birthday=(1950, 3, 4), emails=['other@example.com'])
    self.assertEqual(family.news(again, rena), {'birthday': date(1950, 3, 4)})
    signed_in = one('Ρένα', auth_id='google_1', birthday=date(1950, 3, 4), phone='+306940000001')
    self.assertEqual(family.news(again, signed_in), {})


if __name__ == '__main__':
  unittest.main()
