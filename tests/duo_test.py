import json
import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from my_runs_test import run

import duo
from my_runs import encode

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
  def test_who_adds_to_it(self):
    class Member:
      def __init__(self, username, admin=False, active=True):
        self.username, self.admin, self.active = username, admin, active

    maker, rider = Member('lipis', admin=True), Member(duo.RIDER, admin=True)
    self.assertTrue(duo.can_add(maker))
    for other in (None, rider, Member('else', admin=True), Member('lipis')):
      self.assertFalse(duo.can_add(other))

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

  def test_no_door_on_the_maps(self):
    # The ride comes back to where it began. The marathon begins somewhere else.
    out = track(65000, 10000)
    back = [[20000 - row[0], 130000 - row[1], *row[2:]] for row in out[::-1]]
    around = out + back[1:]
    far = [[*row[:4], row[4] + 1] for row in track(42490, 15100)]
    path = lambda track: encode([row[3:] for row in track])
    runs, rides, rest = clean(
      [run(1, '2025-05-04', 42490, track=far, path=path(far))],
      [run(2, '2026-05-04', 130000, track=around, path=path(around))],
    )
    before = json.loads(json.dumps(rest))
    duo.hide_doors(runs, rides, rest, b'made up')
    marathon, ride = (rest['stages'][id] for id in ('1', '2'))
    was = before['stages']['2']
    self.assertEqual(json.loads(json.dumps(marathon)), before['stages']['1'])
    self.assertEqual(ride['exact'], {'whole': was['whole'], 'lines': was['lines']})
    spots = lambda path: path[1:].split()
    self.assertEqual(spots(ride['whole']), spots(was['whole'])[1:-1])
    self.assertEqual(spots(ride['lines'][0]), spots(was['lines'][0])[1:])
    self.assertEqual(ride['lines'][1:-1], was['lines'][1:-1])
    self.assertEqual(spots(ride['lines'][-1]), spots(was['lines'][-1])[:-1])
    # The page knows which of the two it was.
    records = duo.records_of('them', data(**{'6': BEST, '7': RUN, '8': RIDE}))[0]
    days = duo.two_days(records, runs, rides, rest['stages'])
    self.assertEqual([bool(day['exact']) for day in days], [False, True])
    once = json.dumps([runs, rides, rest])
    duo.hide_doors(runs, rides, rest, b'made up')
    self.assertEqual(json.dumps([runs, rides, rest]), once)

  def test_the_way_to_the_marathon(self):
    day = lambda number, when, meters, **more: run(number, when, meters, **more)
    runs, _, rest = clean(
      [
        day(1, '2024-05-01', 5000),
        day(2, '2025-01-01', 5000),
        day(3, '2025-02-01', 20000),
        day(4, '2025-03-01', 42490, track=track(42490, 15100)),
        day(5, '2025-03-05', 6000),
      ]
    )
    way = duo.way_to(runs, rest['stages'])
    self.assertEqual((way['earlier'], way['days'], way['km']), (1, 59, 25))
    self.assertEqual([one['day'] for one in way['runs']], [0, 31, 59])
    self.assertEqual((way['first']['id'], way['after']['days']), (2, 4))
    self.assertIsNotNone(way['fastest'])
    # Without the road of the day there is less to say.
    self.assertIsNone(duo.way_to(runs, {})['stops'])
    # No marathon, or one out of the blue.
    self.assertIsNone(duo.way_to(runs[:3], {}))
    self.assertIsNone(duo.way_to([runs[0], runs[3]], {}))

  def test_a_story(self):
    words = dict.fromkeys(duo.WORDS, 'Made up')
    story = lambda *shape: {'shapes': [shape], 'dial': [9, 1.5], 'el': words, 'en': words}
    good = story('skin', 'M0 0 L1.5 -2 Z', 'M1 1 L3 4 Z')
    self.assertEqual(duo.clean_story(good)['dial'], [9, 1.5])
    self.assertEqual(set(duo.clean_story(good)['words']), {'el', 'en'})
    self.assertIsNone(clean([run(1, '2026-01-01', 5000)])[2]['story'])
    for wrong in (
      story('skin', 'M0 0 L1 1', 'M0 0 Q1 1'),
      story('else', 'M0 0', 'M0 0'),
      story('skin', 'M0 0"', 'M0 0"'),
      story('skin', 'M0 0'),
      dict(good, en={}),
      dict(good, dial=['nan', 1]),
    ):
      with self.assertRaises(ValueError, msg=wrong):
        clean([run(1, '2026-01-01', 5000)], story=wrong)

  def test_the_other_thing_to_say(self):
    words = dict.fromkeys(duo.OTHER, 'Made up') | {'steps': [['First', 'one'], ['Then', 'two']]}
    other = {'el': words, 'en': words, 'da': dict(words, word='Opdigtet')}
    said = clean([run(1, '2026-01-01', 5000)], other=other)[2]['other']
    self.assertEqual(said['en'], words)
    # A language without its words has the English ones.
    self.assertEqual(duo.said_in(said, 'da')['word'], 'Opdigtet')
    self.assertEqual(duo.said_in(said, 'es')['word'], 'Made up')
    motto = {lang: dict.fromkeys(duo.MOTTO, 'Made up') for lang in ('el', 'en')}
    self.assertEqual(clean([run(1, '2026-01-01', 5000)], motto=motto)[2]['motto'], motto)
    for wrong in ({'el': words}, dict(other, en=dict(words, steps=[['one']])), dict(other, da={})):
      with self.assertRaises(ValueError, msg=wrong):
        clean([run(1, '2026-01-01', 5000)], other=wrong)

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
