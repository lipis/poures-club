import os
import sys
import unittest
from datetime import date

os.environ['POURES_TESTING'] = '1'  # util reads it, before app_test can say so
sys.path.insert(
  0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
)

import google_contacts
import greek
from fake_google_contacts import person


def contact(*args, **values):
  return google_contacts.Contact('people/c1', person('c1', *args, **values))


class GreekTest(unittest.TestCase):
  def test_latin(self):
    for name, latin in (
      ('Δημήτρης', 'dimitris'),
      ('ΧΡΗΣΤΟΣ', 'christos'),
      ('Σταύρος Λευτέρης', 'stavros lefteris'),
      ('Ευάγγελος', 'evangelos'),
      ('Μπάμπης Χαράλαμπος', 'bampis charalampos'),
      ('Ζευς', 'zefs'),
      ('Søren', 'soren'),
      ('', ''),
    ):
      self.assertEqual(greek.latin(name), latin)

  def test_one_name_many_ways(self):
    for names in (
      ('Γιάννης', 'Giannis', 'Yannis', 'Yiannis'),
      ('Χρήστος', 'Christos', 'Hristos', 'Xristos'),
      ('Παναγιώτης', 'Panagiotis', 'Panayiotis'),
      ('Βασίλης', 'Vassilis', 'Basilis'),
      ('Μπάμπης', 'Mpampis', 'Babis'),
      ('Λάμπρος Κώστα', 'Lambros Costa', 'Kosta Lampros'),
    ):
      self.assertEqual(len({greek.sounds(name) for name in names}), 1, names)
    self.assertNotEqual(greek.sounds('Νίκος'), greek.sounds('Νίκη'))


class ContactTest(unittest.TestCase):
  def test_phone(self):
    phone = lambda *phones: contact('A B', phones=phones).phone
    self.assertEqual(phone('694 000 0001'), '+306940000001')
    self.assertEqual(phone('2310 123 456', '6940000001'), '+306940000001')
    self.assertEqual(phone(('6940000001', 'work'), ('6940000002', 'mobile')), '+306940000002')
    self.assertEqual(phone('+45 20 12 34 56'), '+4520123456')
    # A landline tells who they are, but it isn't one for WhatsApp.
    landline = contact('A B', phones=['2310 123 456'])
    self.assertEqual((landline.phone, landline.phones), ('', ['+302310123456']))
    self.assertEqual(phone('call me'), '')

  def test_birthday(self):
    born = lambda *when: contact('A B', birthday=when)
    self.assertEqual(born(1983, 3, 14).birthday, date(1983, 3, 14))
    # An iPhone writes 1604 for a year nobody gave.
    for year in (0, 1604, 2999):
      none = born(year, 2, 29)
      self.assertIsNone(none.birthday)
      self.assertEqual((none.day.month, none.day.day), (2, 29))
      self.assertEqual(none.born_in('1984'), date(1984, 2, 29))
      for typed in ('1983', '', None, 'x', '84', '2999'):
        self.assertIsNone(none.born_in(typed))
    # Only a year is no birthday.
    self.assertEqual((born(1983, 0, 0).birthday, born(1983, 0, 0).day), (None, None))
    self.assertIsNone(born(1983, 0, 0).born_in('1983'))

  def test_the_rest(self):
    emails = contact('A B', emails=['a@work.example', 'nonsense', 'A@Gmail.com']).emails
    self.assertEqual(emails, ['a@gmail.com', 'a@work.example'])
    self.assertEqual(contact('A B').country, 'gr')
    self.assertEqual(contact('A B', phones=['+4520123456']).country, 'dk')
    self.assertEqual(contact('A B', phones=['+4520123456'], country='ES').country, 'es')
    self.assertEqual(contact('A B', phones=['+12025550123']).country, 'gr')
    self.assertEqual(contact('A B').photo, '')
    self.assertEqual(contact('').name, '')


if __name__ == '__main__':
  unittest.main()
