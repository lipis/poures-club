"""Tests for who is on tilt in the Poker club (tilt.py)."""

import os
import sys
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import tilt  # noqa: E402
from tilt import Played  # noqa: E402

TODAY = date(2026, 12, 30)


def report(*results):
  """Of (days ago, club, won) and maybe the buy-ins."""
  played = [Played(TODAY - timedelta(days), *what) for days, *what in results]
  return tilt.report(played, TODAY)


class TiltTest(unittest.TestCase):
  def test_nothing_to_go_by(self):
    self.assertEqual(report(), ('gone', 0, 0, {}, None, 0))
    # Months later nobody knows any more, but when it was.
    old = report((61, 'tennis', False), (62, 'tennis', False), (63, 'tennis', False))
    self.assertEqual((old.state, old.tilt, old.day), ('gone', 0, TODAY - timedelta(61)))
    self.assertEqual(report((1, 'chess', None)).state, 'raw')

  def test_the_more_they_lose_in_a_row(self):
    lost = [(n, 'tennis', False) for n in range(6)]
    found = [report(*lost[:n]) for n in range(1, 7)]
    self.assertEqual([one.tilt for one in found], [22, 44, 66, 88, 100, 100])
    self.assertEqual(
      [one.state for one in found], ['raw', 'boiling', 'boiling', 'mash', 'mash', 'mash']
    )
    self.assertEqual(found[3].run, -4)
    # In whatever it was, in any order, and a draw changes nothing.
    mixed = report((9, 'tennis', True), (3, 'chess', False), (1, 'tennis', False), (2, 'chess', None), (4, 'chess', False))  # fmt: skip
    self.assertEqual((mixed.run, mixed.where), (-3, {'chess': 2, 'tennis': 1}))
    self.assertEqual(list(mixed.where), ['chess', 'tennis'])

  def test_time_heals(self):
    tilts = [report(*[(days + n, 'tennis', False) for n in range(4)]).tilt for days in (7, 8, 15, 31, 60, 61)]  # fmt: skip
    self.assertEqual(tilts, [88, 75, 53, 31, 31, 0])

  def test_whoever_wins_is_no_mash(self):
    won = [(n, 'poker', True) for n in range(4)]
    self.assertEqual([report(*won[:n]).state for n in range(1, 5)], ['raw', 'raw', 'hot', 'hot'])
    self.assertEqual((report(*won).run, report(*won).tilt), (4, 0))
    # One win after many losses, and it is all forgotten.
    self.assertEqual(
      report((1, 'tennis', True), *[(n, 'chess', False) for n in range(2, 9)]).tilt, 0
    )

  def test_too_many_buy_ins(self):
    self.assertEqual(
      report((1, 'poker', False, 2)), ('raw', 22, -1, {'poker': 1}, TODAY - timedelta(1), 0)
    )
    angry = report((1, 'poker', False, 4))
    self.assertEqual((angry.state, angry.tilt, angry.buys), ('boiling', 37, 4))
    self.assertEqual(report((1, 'poker', True, 4)).buys, 0)

  def test_whoever_is_closest_to_mash_comes_first(self):
    reports = {
      'mash': report(*[(n, 'tennis', False) for n in range(5)]),
      'nearly': report(*[(n, 'tennis', False) for n in range(4)]),
      'boiling': report(*[(n, 'tennis', False) for n in range(2)]),
      'five': report(*[(n, 'tennis', True) for n in range(5)]),
      'three': report(*[(n, 'tennis', True) for n in range(3)]),
      'lost': report((1, 'tennis', False)),
      'won': report((1, 'tennis', True)),
      'gone': report(),
    }
    names = sorted(reversed(list(reports)), key=lambda name: tilt.order(reports[name]))
    self.assertEqual(names, list(reports))


if __name__ == '__main__':
  unittest.main()
