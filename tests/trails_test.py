"""The records of the Trails club, from outings that nobody made (main/trails.py)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import trails  # noqa: E402

DAY = '2026-06-%02d 07:30'


def outing(day, m, s, up=0, top=0, sport=trails.HIKE, **more):
  return {'at': DAY % day, 'sport': sport, 'm': m, 's': s, 'up': up, 'top': top, **more}


def activity(day=1, kind='hiking', privacy='public', event='other', **more):
  """One of Garmin's, with a few of all the things that it says."""
  return {
    'activityId': 7,
    'activityName': 'The name of the mountain they live under',
    'startTimeLocal': (DAY % day) + ':12',
    'activityType': {'typeId': 3, 'typeKey': kind},
    'eventType': {'typeKey': event},
    'privacy': {'typeKey': privacy},
    'distance': 14000.4,
    'duration': 18000.7,
    'elevationGain': 1100.2,
    'maxElevation': 2917.7,
    **more,
  }


def log(runs=(), hikes=()):
  """What watches.clean() says of a file."""
  return {
    'runs': [{key: row[key] for key in row if key != 'sport'} for row in runs],
    'hikes': [{key: row[key] for key in row if key != 'sport'} for row in hikes],
  }


def garmin_of(one):
  """The numbers of an outing, as Garmin calls them."""
  return {'distance': one['m'], 'duration': one['s'], 'elevationGain': one['up']}


def picks(found):
  return {key: record['value'] for key, record in found.items()}


class TrailsTest(unittest.TestCase):
  def test_the_best_of_each(self):
    found = trails.best_of(
      [
        outing(3, 14000, 18000, 1100, 2918),
        outing(1, 21000, 9000, 1200, 1765, trails.RUN, race=True),
        outing(2, 25000, 30000, 1200, 900),
        outing(4, 21000, 8000, 700, 1000, trails.RUN),
      ]
    )
    self.assertEqual(
      picks(found), {'climb': 1200, 'top': 2918, 'run': 21000, 'hike': 25000, 'total': 4200}
    )
    # The first of two equal ones: nobody broke it since.
    self.assertEqual(
      found['climb'],
      {
        'value': 1200,
        'date': '2026-06-01',
        'sport': 'run',
        'distance': 21000,
        'duration': 9000,
        'climb': 1200,
        'race': True,
      },
    )
    self.assertEqual(found['run']['date'], '2026-06-01')
    self.assertEqual(found['total'], {'value': 4200, 'outings': 4})
    self.assertEqual(trails.best_of([]), {})
    # The beach has no climb and no height, and it is still the longest one.
    self.assertEqual(picks(trails.best_of([outing(1, 9000, 7000)])), {'hike': 9000})

  def test_what_cant_be_is_no_record(self):
    for wrong in (
      outing(1, 0, 3600, 500),
      outing(1, 5000, 0, 500),
      outing(1, 30000, 3600, 500),  # a bus
      outing(1, 5000, 3600, 2600),  # a lift
      outing(1, 5000, 3600, 500, 8850),  # a plane
    ):
      self.assertEqual(trails.best_of([wrong]), {}, wrong)
    self.assertIn('top', trails.best_of([outing(1, 5000, 3600, 500, 8849)]))

  def test_what_counts_in_a_file(self):
    road = outing(1, 10000, 3000, 80)
    hills = outing(2, 10000, 3600, 299)  # a city with stairs
    steep = outing(3, 10000, 4200, 300)
    short = outing(4, 1000, 400, 140)
    said = outing(5, 12000, 4300, 60, trail=True)
    inside = outing(6, 9000, 4000, 900, trail=True, off=True)
    beach = outing(7, 6000, 7000)
    typed = outing(8, 90000, 80000, 5000, off=True)
    found = trails.of_file(log([road, hills, steep, short, said, inside], [beach, typed]))
    self.assertEqual(picks(found), {'climb': 300, 'run': 12000, 'hike': 6000, 'total': 360})
    self.assertEqual(found['total']['outings'], 3)
    self.assertEqual(trails.of_file(log([road])), {})

  def test_a_watch_that_goes_up_by_itself(self):
    # The weather changed on the way, and the watch took it for a mountain.
    town = outing(1, 21100, 6240, 1290)
    lift = outing(2, 900, 720, 164)
    self.assertEqual(trails.of_file(log([town])), {})
    self.assertIsNone(trails.garmin_outing(activity(kind='walking', **garmin_of(lift))))
    # Somebody took their time up there. And what is said to be a trail is one.
    self.assertIn('run', trails.of_file(log([outing(1, 5100, 2520, 231)])))
    self.assertIn('run', trails.of_file(log([town | {'trail': True}])))
    self.assertIn(
      'hike', trails.of_garmin([activity(kind='walking', **garmin_of(lift | {'s': 1200}))])
    )

  def test_what_counts_on_garmin(self):
    kept = trails.garmin_outing(activity(event='race'))
    self.assertEqual(
      kept,
      outing(1, 14000, 18001, 1100, 2918, race=True),
    )
    self.assertEqual(trails.garmin_outing(activity(kind='mountaineering'))['sport'], 'hike')
    self.assertEqual(trails.garmin_outing(activity(kind='trail_running'))['sport'], 'run')
    flat = {'elevationGain': 100}
    self.assertEqual(trails.garmin_outing(activity(kind='trail_running', **flat))['up'], 100)
    # A small watch has no word for it: it is what it climbs.
    self.assertEqual(trails.garmin_outing(activity(kind='running'))['sport'], 'run')
    self.assertEqual(trails.garmin_outing(activity(kind='walking'))['sport'], 'hike')
    for other in (
      activity(kind='running', **flat),
      activity(kind='walking', **flat),
      activity(kind='cycling'),
      activity(kind='treadmill_running'),
      activity(privacy='subscribers'),
      activity(privacy='private'),
      activity(privacy=None),
      activity(startTimeLocal=None),
      {},
    ):
      self.assertIsNone(trails.garmin_outing(other) or None, other)
    # Nothing of it says where it was.
    self.assertNotIn('mountain they live', str(trails.of_garmin([activity()])))
    self.assertEqual(trails.of_garmin(None), {})

  def test_the_pull(self):
    data = trails.snapshot({'Ann-G': [activity(), activity(2, distance=9000)], 'shut': []})
    self.assertEqual(sorted(data), ['ann-g', 'shut'])
    self.assertEqual(picks(data['ann-g'])['hike'], 14000)
    self.assertEqual(data['ann-g']['total']['outings'], 2)
    self.assertEqual(data['shut'], {})
    self.assertEqual(trails.snapshot(None), {})

    data = {'trails': data}
    self.assertEqual(trails.missing('ANN-G', data), '')
    self.assertEqual(trails.missing('shut', data), 'outings')
    self.assertEqual(trails.missing('new', data), 'pull')
    self.assertEqual(trails.missing('', data), '')
    self.assertEqual(trails.missing('new', {}), 'pull')
    members = [('Ann-G', 'ann'), ('shut', 'bob'), ('new', 'cat')]
    self.assertEqual(trails.hidden(trails.TRAILS, members, data), ['bob'])
    self.assertEqual(trails.pending(members, data), ['cat'])
    self.assertEqual(trails.records_of('ann-g', data)['top']['value'], 2918)
    self.assertEqual(trails.records_of('new', data), {})

  def test_rankings(self):
    data = {
      'trails': {
        'ann': trails.best_of([outing(2, 14000, 18000, 1100, 2918)]),
        'bob': trails.best_of([outing(1, 21000, 9000, 1100, 1765, trails.RUN, race=True)]),
        'cat': {},
      }
    }
    members = [('ann', 'Ann'), ('BOB', 'Bob'), ('cat', 'Cat'), ('new', 'New')]
    boards = {board['key']: board for board in trails.rankings(trails.TRAILS, members, data)}
    self.assertEqual(list(boards), ['climb', 'top', 'run', 'hike'])
    who = lambda key: [(row['member'], row['shown'], row['unit']) for row in boards[key]['rows']]
    # Whoever was there first.
    self.assertEqual(who('climb'), [('Bob', '1.100', 'm'), ('Ann', '1.100', 'm')])
    self.assertEqual(who('top'), [('Ann', '2.918', 'm'), ('Bob', '1.765', 'm')])
    self.assertEqual(who('run'), [('Bob', '21,00', 'km')])
    self.assertEqual(who('hike'), [('Ann', '14,00', 'km')])
    bob, ann = boards['climb']['rows']
    self.assertEqual((bob['race'], bob['date'].day), (True, 1))
    self.assertEqual((ann['race'], ann['date'].day), (False, 2))
    texts = lambda row: [text for _, text in row['stats']]
    self.assertEqual(texts(bob), ['Trail', '21,0 km', '2:30:00', '52 m/km'])
    self.assertEqual(
      texts(boards['top']['rows'][0]), ['Πεζοπορία', '+1.100 m', '14,0 km', '5:00:00']
    )
    self.assertEqual(texts(boards['run']['rows'][0]), ['+1.100 m', '7:09/km'])
    self.assertEqual(texts(boards['hike']['rows'][0]), ['+1.100 m', '5:00:00'])

    total = trails.total_board(members, data)
    self.assertEqual([(row['member'], row['shown']) for row in total['rows']][0], ('Ann', '1.100'))
    self.assertEqual(total['rows'][0]['everest'], '0,1')
    self.assertEqual(trails.total_board(members, {})['rows'], [])

  def test_the_next_mountain(self):
    name = lambda highest: (trails.goal_of(highest) or (0, None))[1]
    self.assertEqual(name(0), 'Όλυμπος')
    self.assertEqual(name(2892), 'Όλυμπος')
    self.assertEqual(name(2893), 'Mont Blanc')  # a watch is never right to the metre
    self.assertEqual(name(5000), 'Κιλιμάντζαρο')
    self.assertIsNone(name(8849))

  def test_everybody_is_a_mountain(self):
    heights = (2431, 2030, 1201, 890, 640)
    line = trails.skyline([{'value': value} for value in heights])
    self.assertEqual(line['goal'], {'name': 'Όλυμπος', 'left': 487})
    self.assertEqual([mark['name'] for mark in line['marks'] if mark['goal']], ['Όλυμπος'])
    # The highest one in the middle and at the back, the next ones on both sides of it.
    self.assertEqual([round(peak['x']) for peak in line['peaks']], [50, 70, 30, 90, 10])
    self.assertEqual([peak['tone'] for peak in line['peaks']], [0, 1, 2, 4, 5])
    ys = [peak['y'] for peak in line['peaks']]
    self.assertEqual(ys, sorted(ys, reverse=True))
    self.assertLess(ys[0], 100)
    # Snow only up there.
    self.assertEqual([bool(peak['snow']) for peak in line['peaks']], [True, True] + [False] * 3)
    for many in range(1, 15):
      line = trails.skyline([{'value': 3000 - 50 * i} for i in range(many)])
      xs = {round(peak['x'], 3) for peak in line['peaks']}
      self.assertEqual(len(xs), min(many, trails.MOST))
      self.assertTrue(all(0 < x < 100 for x in xs))
      self.assertEqual(line['goal']['name'], 'Mont Blanc')
    # Nobody has been anywhere yet, and the mountains wait.
    empty = trails.skyline([])
    self.assertEqual((empty['marks'], empty['goal']['left']), ([], 2918))
    self.assertEqual([peak['name'] for peak in empty['peaks']], ['Όλυμπος', 'Άθως', 'Χορτιάτης'])
    # Somebody has been everywhere.
    top = trails.skyline([{'value': 8849}])
    self.assertIsNone(top['goal'])
    self.assertLess(top['peaks'][0]['y'], 100)


if __name__ == '__main__':
  unittest.main()
