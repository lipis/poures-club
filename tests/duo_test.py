import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from my_runs_test import run

import duo

RUN = {'value': 42500.0, 'date': '2025-05-04', 'activity': 7, 'name': 'Race', 'duration': 15100.0}
BEST = {'value': 15000.0, 'date': '2025-05-04'}
RIDE = {'value': 130000.0, 'date': '2026-05-04'}


def data(**records):
  return {'people': {'them': records}, 'totals': {'them': {'lifetime': 9000}}}


def track(meters, seconds, steps=20):
  """A straight and even road, up all the way."""
  return [
    [seconds * n / steps, meters * n / steps, 10 * n, 36.5 + n / 100, 18.5]
    for n in range(steps + 1)
  ]


def clean(runs, rides=(), **more):
  return duo.clean({'until': '2026-12-26', 'runs': runs, 'rides': list(rides), **more})


class DuoTest(unittest.TestCase):
  def test_who_opens_it(self):
    class Member:
      def __init__(self, username, admin=False, active=True):
        self.username, self.admin, self.active = username, admin, active

    maker, rider = Member('lipis', admin=True), Member(duo.RIDER, admin=True)
    self.assertTrue(duo.can_see(maker) and duo.can_see(rider) and duo.can_add(maker))
    self.assertFalse(duo.can_add(rider))
    for other in (None, Member('else', admin=True), Member(duo.RIDER, active=False)):
      self.assertFalse(duo.can_see(other))

  def test_the_days_of_the_records(self):
    records, total = duo.records_of('Them', data(**{'6': BEST, '7': RUN, '8': RIDE, '5': BEST}))
    marathon, ride = duo.two_days(records)
    self.assertEqual((total, marathon['time'], marathon['m']), (9000, 15000, 42500))
    self.assertEqual((ride['m'], ride['up'], ride['s'], ride['stage']), (130000, None, None, None))
    self.assertEqual([row[1] for row in duo.bests(records)], [15000])
    # No marathon in them, and nobody at all.
    short = duo.records_of('them', data(**{'7': dict(RUN, value=30000)}))[0]
    self.assertEqual(duo.two_days(short), (None, None))
    self.assertEqual(duo.records_of('', data()), ({}, 0))

  def test_the_days_of_the_file(self):
    records = duo.records_of('them', data(**{'6': BEST, '7': RUN, '8': RIDE}))[0]
    runs, rides, rest = clean(
      [run(1, '2025-05-04', 42490, track=track(42490, 15100))],
      [run(2, '2026-05-04', 90000, track=track(90000, 12000))],
    )
    marathon, ride = duo.two_days(records, runs, rides, rest['stages'])
    self.assertEqual((marathon['id'], marathon['time']), (1, 15000))
    self.assertEqual(len(marathon['stage']['parts']), 9)
    # The longest ride isn't public, so another one doesn't take its place.
    self.assertEqual((ride['m'], ride['id'], ride['stage']), (130000, None, None))
    self.assertEqual(duo.two_days({}, runs, rides, rest['stages'])[1]['id'], 2)

  def test_parts(self):
    stage = duo.stage(track(12400, 3720), 5000)
    self.assertEqual([part['length'] for part in stage['parts']], [5000, 5000, 2400])
    self.assertAlmostEqual(stage['parts'][0]['s'], 1500)
    self.assertAlmostEqual(sum(part['s'] for part in stage['parts']), 3720)
    self.assertEqual(len(stage['lines']), 3)
    # A short end goes with the part before it, and a short day is one part.
    ends = lambda meters: [part['to'] for part in duo.stage(track(meters, 900), 5000)['parts']]
    self.assertEqual(ends(10300), [5000, 10300])
    self.assertEqual(ends(3000), [3000])
    # Standing still doesn't break it.
    still = [*track(10000, 3000), [3600, 10000, 5, 36.7, 18.5]]
    self.assertEqual(duo.stage(still, 5000)['elapsed'], 3600)

  def test_a_file_that_is_not_one(self):
    good = track(5000, 1500)
    for wrong in ([[0, 0, 0, 0, 0]], good[::-1], [['a'] * 5] * 2, [row[:3] for row in good]):
      with self.assertRaises(ValueError, msg=wrong):
        clean([run(1, '2026-01-01', 5000, track=wrong)])
    with self.assertRaises(ValueError):
      clean([run(1, '2026-01-01', 5000)], ['ride'])
    with self.assertRaises(ValueError):
      duo.clean({'until': '2026-01-01', 'runs': [run(1, '2026-01-01', 5000)]})


if __name__ == '__main__':
  unittest.main()
