import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from my_runs_test import laps
from my_runs_test import run

import my_runs
import rafters
import secret_pages

WORDS = {lang: dict.fromkeys(rafters.WORDS, 'x') for lang in ('el', 'en')}


def marathon(id, day, pace):
  return run(id, day, 42200, pace=pace, laps=laps(42200, pace))


def clean(*runs, **more):
  return rafters.clean({'until': '2026-12-26', 'goal': 12600, 'runs': runs, 'words': WORDS, **more})


class RaftersTest(unittest.TestCase):
  def test_who_gets_in(self):
    class Member:
      def __init__(self, username, admin=False, active=True):
        self.username, self.admin, self.active = username, admin, active

    maker, rider = Member(my_runs.OWNER, admin=True), Member(rafters.RIDER)
    sees = lambda user_db: secret_pages.always_sees('rafters', user_db)
    self.assertTrue(sees(maker) and rafters.can_add(maker) and sees(rider))
    self.assertFalse(rafters.can_add(rider))
    for other in (None, Member('else', admin=True), Member(rafters.RIDER, active=False)):
      self.assertFalse(sees(other))

  def test_a_file_needs_a_marathon(self):
    self.assertEqual(len(clean(marathon(1, '2025-01-01', 300))['runs']), 1)
    for runs, more in (
      ([run(1, '2025-01-01', 5000)], {}),
      ([run(1, '2025-01-01', 42200)], {}),  # without its laps
      ([marathon(1, '2025-01-01', 300)], {'goal': 0}),
      ([marathon(1, '2025-01-01', 300)], {'words': {}}),
      ([marathon(1, '2025-01-01', 300)], {'others': [{'at': 'x'}]}),
    ):
      with self.assertRaises(ValueError):
        clean(*runs, **more)

  def test_lanes(self):
    first, second = rafters.lanes(
      clean(
        run(3, '2024-06-01', 9000),  # too long before the second
        marathon(1, '2024-05-01', 330),
        run(4, '2025-04-01', 10000),
        marathon(2, '2025-05-01', 300),
      )['runs']
    )
    self.assertEqual((first['place'], second['place']), (2, 1))
    self.assertEqual((first['gain'], second['gain']), (0, 42200 * 30 // 1000))
    self.assertAlmostEqual(first['left'], my_runs.MARATHON * (1 - 300 / 330), delta=1)
    self.assertAlmostEqual(second['left'], 0, delta=1)
    self.assertEqual((second['runs'], second['km'], first['runs']), (1, 10, 0))
    self.assertEqual(second['ends'][-1][1], 1)

  def test_turn(self):
    slow, fast = laps(42200, 310)[:30], laps(42200, 250)[30:]
    race = run(1, '2025-01-01', 42200, laps=slow + fast)
    goal = my_runs.against(race, 12600)
    turn = rafters.turn(goal)
    self.assertGreater(turn, 30)
    for point in goal['points']:
      if point['km'] >= turn:
        self.assertGreaterEqual(point['ahead'], 0)
    self.assertIsNone(rafters.turn(my_runs.against(race, 20000)))

  def test_timeline(self):
    rows = rafters.timeline(
      [run(1, '2020-01-01', 5000), run(2, '2024-12-31', 10000), run(3, '2025-06-01', 20000)]
    )
    self.assertEqual(
      [(row['year'], row['last'], row['tall']) for row in rows],
      [(2020, 2020, 0.25), (2021, 2023, 0), (2024, 2024, 0.5), (2025, 2025, 1)],
    )
    for row in rows:
      for mark in row['runs']:
        self.assertTrue(0 < mark['x'] < 100 and 0 < mark['tall'] <= 100)

  def test_duel(self):
    then = [
      run(1, '2010-01-01', 5000, pace=240, best={}),
      run(2, '2010-02-01', 1000, pace=230, best={}),
    ]
    now = [
      run(3, '2020-01-01', 5000, pace=250, best={}),
      run(4, '2020-02-01', 5000, pace=300, best={'1000': 220}),
    ]
    rows = rafters.duel(then + now)
    self.assertEqual(
      [(meters, one[0], two[0]) for meters, one, two in rows],
      [(1000, 230, 220), (5000, 1200, 1250)],
    )
    self.assertEqual(rafters.score(rows), (1, 1))
    self.assertEqual(rafters.duel(then[:1]), [])


if __name__ == '__main__':
  unittest.main()
