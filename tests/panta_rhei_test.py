from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
import os
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import i18n
import panta_rhei

BORN = date(1980, 3, 10)
NOW = datetime(2026, 12, 23, 21, 0)


def member(key='alice', **values):
  defaults = {
    'active': True,
    'admin': False,
    'prospect': False,
    'birthday': BORN,
    'birth_time': None,
    'world_open': False,
  }
  return SimpleNamespace(key=key, **{**defaults, **values})


class PantaRheiTest(unittest.TestCase):
  def test_the_clock_has_every_unit(self):
    start = panta_rhei.to_utc(panta_rhei.born(member()))
    self.assertEqual(start, datetime(1980, 3, 10, 10, 0))  # noon in Greece
    rows = {
      unit.key: (whole, digits) for unit, whole, digits, _part in panta_rhei.reading(start, NOW)
    }
    self.assertEqual(rows['days'], (17089, '45833'))
    self.assertEqual(rows['weeks'][0], 2441)
    self.assertEqual(rows['hours'], (410147, '0000'))
    self.assertEqual(rows['seconds'], (1476529200, '00'))
    self.assertEqual(rows['months'][0], 561)
    self.assertEqual(rows['years'][0], 46)

  def test_it_counts_from_noon_until_they_give_the_hour(self):
    self.assertEqual(panta_rhei.born(member()), datetime(1980, 3, 10, 12))
    self.assertEqual(
      panta_rhei.born(member(birth_time=time(14, 35))), datetime(1980, 3, 10, 14, 35)
    )
    # Midnight is an hour like any other.
    self.assertEqual(panta_rhei.born(member(birth_time=time())), datetime(1980, 3, 10))
    self.assertIsNone(panta_rhei.born(member(birthday=None)))

  def test_a_moment_in_words(self):
    at = datetime(2025, 2, 23, 1)
    for lang, words in (('el', '23 Φεβρουαρίου 2025, 03:00'), ('en', '23 February 2025, 03:00')):
      with mock.patch.object(i18n, 'get_lang', return_value=lang):
        self.assertEqual(panta_rhei.moment(at), words)
    self.assertEqual(panta_rhei.hour(at + timedelta(seconds=4)), '03:00:04')
    # What is left is cut and not rounded, and the days are said apart.
    left = timedelta(days=11, hours=2, minutes=46, seconds=45, milliseconds=900)
    self.assertEqual(panta_rhei.countdown(left), '02:46:45')
    self.assertEqual(panta_rhei.countdown(timedelta(seconds=9)), '00:00:09')

  def test_decimals_are_cut_not_rounded(self):
    start = datetime(2026, 1, 1)
    rows = panta_rhei.reading(start, datetime(2026, 1, 1, 0, 0, 59, 999999))
    self.assertEqual(rows[0][1:3], (59, '99'))
    self.assertEqual(rows[1][1:3], (0, '999'))
    # Born today, before noon: nothing yet, and nothing breaks.
    self.assertEqual(panta_rhei.reading(NOW, start)[0][1:3], (0, '00'))

  def test_a_number_of_days_falls_on_its_own_day_all_year(self):
    # The clocks change twice a year; noon keeps the day right.
    for born in (date(1982, 1, 15), date(1982, 7, 15), date(1982, 3, 28), date(1982, 9, 26)):
      start = panta_rhei.to_utc(datetime.combine(born, panta_rhei.NOON))
      for days in range(16000, 16400):
        day = panta_rhei.to_local(start + timedelta(days=days)).date()
        self.assertEqual((day - born).days, days)

  def test_a_greek_day_begins_at_midnight_there(self):
    self.assertEqual(panta_rhei.midnight(date(2026, 12, 24)), datetime(2026, 12, 23, 22, 0))
    self.assertEqual(panta_rhei.midnight(date(2026, 7, 1)), datetime(2026, 6, 30, 21, 0))

  def test_anniversaries(self):
    self.assertEqual(panta_rhei.anniversary(BORN, 40), date(2020, 3, 10))
    leap = date(1980, 2, 29)
    self.assertEqual(panta_rhei.anniversary(leap, 40), date(2020, 2, 29))
    self.assertEqual(panta_rhei.anniversary(leap, 41), date(2021, 3, 1))
    # The hour goes along.
    at = datetime(1980, 2, 29, 14, 35)
    self.assertEqual(panta_rhei.anniversary(at, 41), datetime(2021, 3, 1, 14, 35))

  def test_who_sees_the_page(self):
    self.assertTrue(panta_rhei.can_see(member()))
    self.assertTrue(panta_rhei.can_see(member(birthday=None)))
    self.assertFalse(panta_rhei.can_see(None))
    self.assertFalse(panta_rhei.can_see(member(key=None)))
    self.assertFalse(panta_rhei.can_see(member(prospect=True)))
    self.assertTrue(panta_rhei.can_see(member(prospect=True, admin=True)))
    self.assertFalse(panta_rhei.can_see(member(active=False)))

  def test_whose_page_opens_for_whom(self):
    alice, bob, admin = member(), member('bob'), member('admin', admin=True)
    prospect = member('prospect', prospect=True)
    self.assertTrue(panta_rhei.can_visit(alice, alice))
    # Closed: only the admins come in.
    self.assertFalse(panta_rhei.can_visit(alice, bob))
    self.assertFalse(panta_rhei.can_visit(None, bob))
    self.assertTrue(panta_rhei.can_visit(admin, bob))
    # Open: every member, and still no visitor and no Prospect.
    bob.world_open = True
    self.assertTrue(panta_rhei.can_visit(alice, bob))
    for viewer_db in (None, prospect, member(active=False)):
      self.assertFalse(panta_rhei.can_visit(viewer_db, bob))
    # Nothing to see: no birthday, a Prospect, or no longer a member.
    for user_db in (
      None,
      member('bob', world_open=True, birthday=None),
      member('bob', world_open=True, prospect=True),
      member('bob', world_open=True, active=False),
    ):
      self.assertFalse(panta_rhei.can_visit(alice, user_db))
      self.assertFalse(panta_rhei.can_visit(admin, user_db))


if __name__ == '__main__':
  unittest.main()
