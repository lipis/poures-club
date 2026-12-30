"""What becomes of a file from an Apple Watch or from Strava (main/watches.py). How it is
read is in watch_reader_test.py."""

import os
import sys
import unittest
from collections import namedtuple
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import garmin_club  # noqa: E402
import watches  # noqa: E402

TODAY = date(2026, 7, 1)
File = namedtuple('File', 'records total trails', defaults=(None,))


def outing(at, m, s, up=0, best=None, **more):
  best = {str(metres): seconds for metres, seconds in (best or {}).items()}
  return {'at': at, 'm': m, 's': s, 'up': up, 'best': best, **more}


def sent(*runs, rides=(), source='apple', total=0):
  return {'source': source, 'total': total, 'runs': list(runs), 'rides': list(rides)}


def clean(*runs, **more):
  return watches.clean(sent(*runs, **more), TODAY)


class WatchesTest(unittest.TestCase):
  def test_garmin_is_first_and_not_a_file(self):
    self.assertEqual([key for key, _, _ in watches.SOURCES], ['garmin', 'apple', 'strava'])
    self.assertNotIn(watches.GARMIN, watches.FILES)

  def test_only_what_we_asked_for_is_kept(self):
    late = outing('2026-05-02 08:00', 5000.0, 1500, 12.9, {5000: 1490}, hr=150, route='abc')
    early = outing('2026-05-01 08:00', 3000, 1000)
    log = clean(late, early, rides=[outing('2026-05-03 08:00', 40000, 5000)], total=60000)
    self.assertEqual(
      log,
      {
        'source': 'apple',
        'total': 60000,
        'runs': [early, outing('2026-05-02 08:00', 5000, 1500, 12, {5000: 1490})],
        'rides': [outing('2026-05-03 08:00', 40000, 5000)],
        'hikes': [],
      },
    )
    # The total has the rest of their sports in it, so it can't be less than these.
    self.assertEqual(clean(late, early)['total'], 8000)

  def test_what_cant_be_is_left_out(self):
    fine = outing('2026-05-01 08:00', 5000, 1500)
    for wrong in (
      outing('2026-07-03 08:00', 5000, 1500),  # not yet
      outing('1979-12-31 08:00', 5000, 1500),
      outing('2026-05-02 08:00', 0, 1500),
      outing('2026-05-02 08:00', 5000, 0),
      outing('2026-05-02 08:00', 5000, -1),
      outing('2026-05-02 08:00', 5000, 1500, up=-5),
      outing('2026-05-02 08:00', 9000000, 1500),
    ):
      self.assertEqual(clean(fine, wrong)['runs'], [fine], wrong)
    self.assertEqual(clean(outing('2026-07-02 01:00', 5000, 1500))['runs'][0]['m'], 5000)

    # Faster than anybody ever was, and a distance that has no record.
    fast = outing('2026-05-02 08:00', 12000, 3000, best={1000: 90, 5000: 1200, 7000: 1700})
    self.assertEqual(clean(fast)['runs'][0]['best'], {'5000': 1200})
    # On a treadmill: it counts in the total and not for a record.
    inside = outing('2026-05-02 08:00', 5000, 1500, best={5000: 1490}, off=1)
    self.assertEqual(
      clean(inside)['runs'], [outing('2026-05-02 08:00', 5000, 1500) | {'off': True}]
    )
    # The same one, twice.
    self.assertEqual(clean(fine, dict(fine, m=5001))['runs'], [dict(fine, m=5001)])

  def test_what_was_on_a_mountain(self):
    trail = outing('2026-05-01 08:00', 21000, 9000, 1200, trail=1, top=1764.9)
    hike = outing('2026-05-02 08:00', 14000, 18000, 1100, top=2918)
    log = watches.clean(sent(trail, total=5) | {'hikes': [hike]}, TODAY)
    self.assertEqual(log['runs'], [trail | {'trail': True, 'top': 1764}])
    self.assertEqual((log['hikes'], log['total']), ([hike], 35000))
    # There is nothing over Everest, and nothing to say of the beach.
    for top in (0, -4, 8850, None):
      (row,) = watches.clean(sent() | {'hikes': [hike | {'top': top}]}, TODAY)['hikes']
      self.assertNotIn('top', row)
    with self.assertRaises(ValueError):
      watches.clean(sent(trail) | {'hikes': None}, TODAY)

  def test_only_a_marathon_has_laps(self):
    laps = [[1000, 300]] * 42 + [[195, 60]]
    long = outing('2026-05-02 08:00', 42200, 12660, best={42195: 12658}, laps=laps)
    self.assertEqual(len(clean(long)['runs'][0]['laps']), 43)
    self.assertNotIn('laps', clean(dict(long, best={}))['runs'][0])
    self.assertNotIn('laps', clean(dict(long, laps=[[1000, 0]]))['runs'][0])

  def test_anything_else_is_refused(self):
    fine = outing('2026-05-01 08:00', 5000, 1500)
    for wrong in (
      None,
      [],
      'apple',
      {},
      sent(fine, source='garmin'),
      sent(fine, source='polar'),
      sent(fine, total=None),
      sent(fine, total=float('inf')),
      sent(),
      sent(None),
      sent({}),
      sent(dict(fine, at='yesterday')),
      sent(dict(fine, at=7)),
      sent(dict(fine, m='far')),
      sent(dict(fine, s=float('nan'))),
      sent(dict(fine, best=[1])),
      sent(dict(fine, best={'5000': None})),
      sent(dict(fine, laps=[7])),
      sent(*[fine] * (watches.MOST + 1)),
      dict(sent(fine), rides=None),
      # Nothing that counts is as if there was nothing.
      sent(outing('2036-05-01 08:00', 5000, 1500)),
    ):
      with self.assertRaises(ValueError):
        watches.clean(wrong, TODAY)

  def test_records(self):
    log = clean(
      outing('2026-05-01 08:00', 6000, 1800, 50, {1000: 290, 5000: 1490}),
      outing('2026-05-02 08:00', 5000, 1490, 90, {5000: 1490}),
      outing('2026-05-03 08:00', 30000, 9000, off=True),
      rides=[
        outing('2026-05-04 08:00', 41000, 5000, 200, {40000: 4900}),
        outing('2026-05-05 08:00', 60000, 9000, 900),
      ],
    )
    found = watches.records(log)
    self.assertEqual(sorted(found, key=int), ['1', '3', '7', '8', '9', '11'])
    # The first of two equal ones: nobody broke it since.
    self.assertEqual(
      found['3'],
      {
        'value': 1490,
        'date': '2026-05-01',
        'activity': None,
        'name': '',
        'race': False,
        'distance': 6000,
        'duration': 1800,
      },
    )
    self.assertEqual([found[key]['value'] for key in ('7', '8', '9')], [6000, 60000, 900])
    self.assertEqual(found['11']['value'], 4900)
    # A flat ride has no climb to show.
    flat = clean(rides=[outing('2026-05-04 08:00', 41000, 5000)])
    self.assertEqual(list(watches.records(flat)), ['8'])

  def test_side_by_side_with_garmin(self):
    data = {
      'people': {'ann': {'3': {'value': 1500.0, 'date': '2026-01-01', 'activity': 7}}},
      'totals': {'ann': {'lifetime': 4000000}},
    }
    log = clean(outing('2026-05-01 08:00', 5200, 1500, best={5000: 1400}), total=5500000)
    files = {2: File(watches.records(log), log['total'])}
    # The last one has a Garmin too, and only the file they picked counts.
    members = [(1, 'Ann', 'ann'), (3, '', 'carl'), (2, 'bob-on-garmin', 'bob')]
    linked, mixed = watches.mix(members, files, data)
    self.assertEqual(linked, [('Ann', 'ann'), ('file:2', 'bob')])
    self.assertEqual(list(data['people']), ['ann'])  # the pull itself stays as it is
    five = garmin_club.rankings(garmin_club.MARATHON, linked, mixed)[2]['rows']
    self.assertEqual(
      [(row['member'], row['shown']) for row in five],
      [('bob', '23:20'), ('ann', '25:00')],
    )
    total = garmin_club.total_board(linked, mixed)['rows']
    self.assertEqual(
      [(row['member'], row['value']) for row in total], [('bob', 5500), ('ann', 4000)]
    )
    self.assertEqual(garmin_club.pending(linked, mixed), [])
    self.assertEqual(garmin_club.hidden(garmin_club.CYCLING, linked, mixed), ['ann', 'bob'])
    # And next to the mountains of Garmin. One from before the hikes has none.
    self.assertEqual(mixed['trails'], {'file:2': {}})
    climb = {'climb': {'value': 900}}
    files = {2: files[2]._replace(trails=climb)}
    _, mixed = watches.mix(members, files, data | {'trails': {'ann': {}}})
    self.assertEqual(mixed['trails'], {'ann': {}, 'file:2': climb})

  def test_the_picture_has_a_new_address_with_a_new_record(self):
    boards = lambda shown: [{'rows': [{'shown': shown}, {'shown': '29:00'}]}, {'rows': []}]
    self.assertEqual(
      garmin_club.best_version(boards('25:00')), garmin_club.best_version(boards('25:00'))
    )
    self.assertNotEqual(
      garmin_club.best_version(boards('25:00')), garmin_club.best_version(boards('24:59'))
    )

  def test_a_page_of_theirs_goes_on_from_where_it_was(self):
    known = [
      dict(outing('2026-05-01 08:00', 5000, 1500), id=1, name='Mine', laps=[], path='abc'),
      dict(outing('2026-05-10 08:00', 5000, 1500), id=2, name='Mine', laps=[], path='abc'),
    ]
    page = {'until': '2026-05-10', 'runs': known, 'rides': [], 'goal': 7}
    log = clean(
      outing('2026-05-02 08:00', 4000, 1500),  # not on the page, and older
      outing('2026-05-10 08:01', 5010, 1500),  # the last one, on another clock
      outing('2026-05-10 19:00', 6000, 1800, 5, {5000: 1490}),
      outing('2026-05-20 08:00', 42300, 12000, best={42195: 11990}),
      rides=[outing('2026-05-21 08:00', 40000, 5000)],
    )
    now = watches.fresh(page, log, date(2026, 6, 1))
    self.assertEqual(now['runs'][:2], known)
    self.assertEqual(
      [run['at'] for run in now['runs'][2:]], ['2026-05-10 19:00', '2026-05-20 08:00']
    )
    self.assertEqual([ride['m'] for ride in now['rides']], [40000])
    self.assertEqual((now['until'], now['goal'], now['more']), ('2026-06-01', 7, '-2026-06-01-3'))
    self.assertEqual((page['runs'], page['rides']), (known, []))  # what is saved stays

    evening, marathon = now['runs'][2:]
    self.assertEqual(evening['id'], -202605101900)  # it isn't on Garmin
    self.assertEqual(
      (evening['name'], evening['path'], evening['hr'], evening['laps']), ('', '', 0, [])
    )
    self.assertEqual(marathon['laps'], [[42300, 12000, 12000, 0, 0, 0]])
    laps = watches.as_run(outing('2026-05-20 08:00', 42300, 12000, laps=[(1000, 300)]))['laps']
    self.assertEqual(laps, [[1000, 300, 300, 0, 0, 0]])
    self.assertFalse(evening['off'])
    self.assertTrue(watches.as_run(outing('2026-05-20 08:00', 5000, 1500, off=True))['off'])

    # An old file has nothing to add, and the page doesn't get older because of it.
    old = watches.fresh(page, clean(outing('2026-04-01 08:00', 4000, 1500)), date(2026, 4, 2))
    self.assertEqual(old, page | {'more': ''})


if __name__ == '__main__':
  unittest.main()
