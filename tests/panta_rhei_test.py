from datetime import date
from datetime import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import panta_rhei

BORN = date(1980, 3, 10)
NOW = datetime(2026, 12, 23, 21, 0)


class PantaRheiTest(unittest.TestCase):
  def test_the_counter_has_every_unit(self):
    start = panta_rhei.born(BORN)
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

  def test_decimals_are_cut_not_rounded(self):
    start = datetime(2026, 1, 1)
    rows = panta_rhei.reading(start, datetime(2026, 1, 1, 0, 0, 59, 999999))
    self.assertEqual(rows[0][1:3], (59, '99'))
    self.assertEqual(rows[1][1:3], (0, '999'))
    # Born today, before noon: nothing yet, and nothing breaks.
    self.assertEqual(panta_rhei.reading(NOW, start)[0][1:3], (0, '00'))

  def test_what_comes_next_soonest_first(self):
    found = panta_rhei.milestones(BORN, NOW)
    self.assertEqual([m.at for m in found], sorted(m.at for m in found))
    self.assertTrue(all(m.at > NOW for m in found))
    self.assertEqual(
      {m.unit: m.number for m in found},
      {
        'years': 47,
        'days': 18000,
        'weeks': 2500,
        'hours': 420000,
        'minutes': 25000000,
        'seconds': 1500000000,
      },
    )
    days = next(m for m in found if m.unit == 'days')
    self.assertEqual(panta_rhei.to_local(days.at).date(), date(2029, 6, 21))
    self.assertEqual((date(2029, 6, 21) - BORN).days, 18000)

  def test_a_round_number_falls_on_its_own_day_all_year(self):
    # The clocks change twice a year; noon keeps the day right.
    for born in (date(1982, 1, 15), date(1982, 7, 15), date(1982, 3, 28)):
      for m in panta_rhei.milestones(born, NOW):
        if m.unit == 'days':
          self.assertEqual((panta_rhei.to_local(m.at).date() - born).days, m.number)

  def test_birthdays(self):
    def after(birthday, now):
      found = panta_rhei.next_birthday(birthday, now)
      return found.number, panta_rhei.to_local(found.at).date()

    self.assertEqual(after(BORN, NOW), (47, date(2027, 3, 10)))
    self.assertEqual(after(BORN, datetime(2026, 3, 1)), (46, date(2026, 3, 10)))
    self.assertEqual(after(date(1980, 2, 29), NOW), (47, date(2027, 3, 1)))
    self.assertEqual(after(date(1980, 2, 29), datetime(2027, 12, 1)), (48, date(2028, 2, 29)))
    self.assertEqual(after(date(2026, 12, 23), NOW), (1, date(2027, 12, 23)))
    self.assertEqual(after(date(2026, 12, 23), datetime(2026, 12, 23, 5)), (1, date(2027, 12, 23)))

  def test_reminders_a_week_before_and_on_the_day(self):
    def due(day):
      return [(m.number, m.unit, left) for m, left in panta_rhei.due(BORN, day)]

    self.assertEqual(due(date(2029, 6, 14)), [(18000, 'days', 7)])
    self.assertEqual(due(date(2029, 6, 21)), [(18000, 'days', 0)])
    for day in (date(2029, 6, 13), date(2029, 6, 15), date(2029, 6, 20), date(2029, 6, 22)):
      self.assertEqual(due(day), [])
    # A birthday is told on the day only.
    self.assertEqual(due(date(2027, 3, 3)), [])
    self.assertEqual(due(date(2027, 3, 10)), [(47, 'years', 0)])

  def test_a_few_a_year_not_more(self):
    from datetime import timedelta

    days = [date(2027, 1, 1) + timedelta(days=n) for n in range(3650)]
    told = [(m.unit, left) for day in days for m, left in panta_rhei.due(BORN, day)]
    rounds = [unit for unit, left in told if unit != 'years' and not left]
    self.assertEqual(told.count(('years', 0)), 10)
    self.assertTrue(20 <= len(rounds) <= 30, len(rounds))


if __name__ == '__main__':
  unittest.main()
