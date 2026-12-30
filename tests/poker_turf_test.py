"""Tests for main/poker_turf.py: where the poker places are in the New York of the club."""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import i18n  # noqa: E402
import poker_turf  # noqa: E402

JERSEY, MANHATTAN, BROOKLYN = poker_turf.AREAS


class PokerTurfTest(unittest.TestCase):
  def test_every_turf_has_one_gang(self):
    gangs = [gang for area in poker_turf.AREAS for gang in area.gangs]
    self.assertEqual(len(set(gangs)), len(gangs))
    # Nor do two of them have the same word of the table.
    self.assertEqual(len({gang.split()[-1] for gang in gangs}), len(gangs))
    self.assertEqual([area.like for area in poker_turf.AREAS if area.like not in i18n.EN], [])

  def test_the_area_is_what_is_said_or_a_luck_that_stays(self):
    lucks = [poker_turf.area_of(user_id) for user_id in range(1, 200)]
    self.assertEqual(set(lucks), set(poker_turf.AREAS))
    self.assertEqual([poker_turf.area_of(user_id) for user_id in range(1, 200)], lucks)
    self.assertEqual({poker_turf.area_of(n, 'jersey') for n in range(1, 20)}, {JERSEY})
    self.assertEqual(poker_turf.area_of(1, 'queens'), lucks[0])

  def test_nobody_who_comes_later_takes_the_turf_of_another(self):
    turfs = {}
    before = {}
    for user_id in range(1, len(BROOKLYN.gangs) + 1):
      turfs[user_id] = (BROOKLYN, None)
      now = poker_turf.gangs(turfs)
      self.assertEqual({one: now[one] for one in before}, before)
      before = now
    self.assertEqual(set(before.values()), set(BROOKLYN.gangs))
    # Then two of them share one, and another area has its own.
    turfs.update({90: (BROOKLYN, None), 91: (MANHATTAN, None)})
    now = poker_turf.gangs(turfs)
    self.assertIn(now[90], before.values())
    self.assertIn(now[91], MANHATTAN.gangs)

  def test_a_turf_is_kept_for_as_long_as_they_are_there(self):
    luck = poker_turf.gangs({5: (BROOKLYN, None)})[5]
    # Whoever has it keeps it, also from somebody who came before them.
    turfs = {5: (BROOKLYN, None), 6: (BROOKLYN, luck)}
    now = poker_turf.gangs(turfs)
    self.assertEqual(now[6], luck)
    self.assertNotEqual(now[5], luck)
    # It isn't lost when the one with the same luck goes, and it is free after a move.
    self.assertEqual(poker_turf.gangs({5: (BROOKLYN, now[5])}), {5: now[5]})
    moved = poker_turf.gangs({5: (BROOKLYN, None), 6: (JERSEY, luck)})
    self.assertEqual(moved[5], luck)
    self.assertIn(moved[6], JERSEY.gangs)
    # Two can't have the same one, whatever is said.
    now = poker_turf.gangs({5: (BROOKLYN, luck), 6: (BROOKLYN, luck)})
    self.assertEqual(now[5], luck)
    self.assertNotEqual(now[6], luck)

  def test_the_street_goes_from_west_to_east(self):
    def house(area, turf=None):
      return SimpleNamespace(area=area, gang='' if turf is None else area.gangs[turf])

    far, near = house(BROOKLYN, 11), house(BROOKLYN, 0)
    first, last = house(JERSEY, 2), house(JERSEY, 10)
    # One that isn't set up yet is after the others of its area.
    closed = house(JERSEY)
    self.assertEqual(
      poker_turf.street([closed, last, far, near, first]),
      [(JERSEY, [first, last, closed]), (MANHATTAN, []), (BROOKLYN, [near, far])],
    )


if __name__ == '__main__':
  unittest.main()
