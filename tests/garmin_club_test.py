import os
import sys
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import garmin_club  # noqa: E402

TODAY = date(2026, 12, 19)


def pr(type_id, value, day='2024-10-08', activity=1, name='Run'):
  return {
    'typeId': type_id,
    'value': value,
    'activityId': activity,
    'activityName': name,
    'activityStartDateTimeLocalFormatted': day + 'T19:30:40.0',
    'access': 'public',
  }


class GarminClubTest(unittest.TestCase):
  def test_id_filter(self):
    self.assertEqual(
      garmin_club.id_filter(' https://connect.garmin.com/modern/profile/mcjojos '), 'mcjojos'
    )
    self.assertEqual(
      garmin_club.id_filter('connect.garmin.com/app/profile/0cccd7b1-ce44-4dea?x=1'),
      '0cccd7b1-ce44-4dea',
    )
    self.assertEqual(garmin_club.id_filter('@Lipis'), 'Lipis')
    self.assertTrue(garmin_club.is_valid_id('0cccd7b1-ce44-4dea-b1fb-1bb695f07e36'))
    self.assertFalse(garmin_club.is_valid_id('has space'))
    self.assertFalse(garmin_club.is_valid_id(''))

  def test_format(self):
    self.assertEqual(garmin_club.format_time(1198.9), '19:59')
    self.assertEqual(garmin_club.format_time(6426.85), '1:47:07')
    self.assertEqual(garmin_club.format_value(80744.3, garmin_club.DISTANCE), '80.74')
    self.assertEqual(garmin_club.format_value(1087.0, garmin_club.CLIMB), '1087')

  def test_snapshot_keeps_ranked_records(self):
    data = garmin_club.snapshot(
      {'MCJojos': [pr(3, 1198.89), pr(12, 100141.0), {'typeId': 4, 'value': None}]},
      TODAY,
    )
    self.assertEqual(data['updated'], '2026-12-19')
    self.assertEqual(list(data['people']), ['mcjojos'])
    self.assertEqual(
      data['people']['mcjojos'],
      {'3': {'value': 1198.9, 'date': '2024-10-08', 'activity': 1, 'name': 'Run', 'race': False}},
    )
    race = dict(pr(6, 10736.3), eventType='race')
    self.assertTrue(garmin_club.snapshot({'x': [race]}, TODAY)['people']['x']['6']['race'])

  def test_snapshot_leaves_out_private_activities(self):
    details = {'eventType': 'race', 'distance': 5010, 'duration': 1210, 'hr': 160}
    bare = {'value': 1200.0, 'date': '2024-10-08', 'activity': None, 'name': '', 'race': False}
    for access in ('subscribers', 'private', None):
      data = garmin_club.snapshot({'x': [dict(pr(3, 1200), access=access, **details)]}, TODAY)
      self.assertEqual(data['people']['x']['3'], bare)
    # The record still ranks.
    row = garmin_club.rankings(garmin_club.MARATHON, [('x', 'ann')], data)[2]['rows'][0]
    self.assertEqual((row['member'], row['name']), ('ann', ''))

  def test_missing(self):
    data = garmin_club.snapshot(
      {'All': [pr(3, 1200)], 'records-only': [pr(9, 500)], 'shut': []}, TODAY
    )
    data['totals'] = garmin_club.snapshot_totals({'All': {'lifetime': 5000}})
    missing = lambda garmin_id: garmin_club.missing(garmin_id, data)
    self.assertEqual(missing('ALL'), '')
    self.assertEqual(missing('records-only'), 'total')
    self.assertEqual(missing('shut'), 'records')
    self.assertEqual(missing('someone-new'), 'pull')
    self.assertEqual(missing(''), '')
    self.assertEqual(missing(None), '')

  def test_rankings(self):
    data = garmin_club.snapshot(
      {
        'a': [pr(3, 1300), pr(7, 21000), pr(9, 500)],
        'b': [pr(3, 1200, activity=5), pr(7, 42000)],
        'c': [pr(3, 1200, day='2020-01-01')],
      },
      TODAY,
    )
    members = [('A', 'ann'), ('b', 'bob'), ('c', 'cat'), ('d', 'dan')]
    boards = {
      board['key']: board for board in garmin_club.rankings(garmin_club.MARATHON, members, data)
    }
    # Faster is better; a tie goes to whoever set it first.
    self.assertEqual([row['member'] for row in boards['5k']['rows']], ['cat', 'bob', 'ann'])
    # Farther is better.
    self.assertEqual([row['member'] for row in boards['farthest']['rows']], ['bob', 'ann'])
    self.assertEqual(boards['farthest']['rows'][0]['shown'], '42.00')
    self.assertEqual(boards['marathon']['rows'], [])
    cycling = {
      board['key']: board for board in garmin_club.rankings(garmin_club.CYCLING, members, data)
    }
    self.assertEqual([row['member'] for row in cycling['climb']['rows']], ['ann'])
    # No public records: not in the ranking, listed as hidden.
    data['people']['d'] = {}
    members.append(('e', 'eve'))
    self.assertEqual(garmin_club.hidden(garmin_club.MARATHON, members, data), ['dan'])
    self.assertEqual(garmin_club.hidden(garmin_club.CYCLING, members, data), ['bob', 'cat', 'dan'])
    # Not pulled yet: waiting, not hidden.
    self.assertEqual(garmin_club.pending(members, data), ['eve'])

  def test_totals(self):
    totals = garmin_club.snapshot_totals(
      {'A': {'lifetime': 12376649.17, 'running': 5000}, 'b': {'lifetime': 15941916.7}, 'c': {}}
    )
    self.assertEqual(totals, {'a': {'lifetime': 12376649}, 'b': {'lifetime': 15941917}})
    members = [('A', 'ann'), ('b', 'bob'), ('c', 'cat'), ('', 'dan')]
    board = garmin_club.total_board(members, {'people': {}, 'totals': totals})
    self.assertEqual(
      [(row['member'], row['value']) for row in board['rows']], [('bob', 15942), ('ann', 12377)]
    )
    # A snapshot from before the totals has none.
    self.assertEqual(garmin_club.total_board(members, {})['rows'], [])

  def test_places(self):
    data = {
      'people': {
        'a': {'1': {'value': 250}, '3': {'value': 1500}},
        'b': {'3': {'value': 1400}, '7': {'value': 42000}},
      }
    }
    boards = garmin_club.rankings(garmin_club.MARATHON, [('a', 'ann'), ('b', 'bob')], data)
    ann = garmin_club.places(boards, 'ann', ('5k', '10k'))
    self.assertEqual([(row['place'], row['shown']) for row in ann], [(2, '25:00')])
    # None of the ones asked for: whatever they have.
    bob = garmin_club.places(boards, 'bob', ('half',))
    self.assertEqual([row['shown'] for row in bob], ['23:20', '42.00'])
    self.assertEqual(garmin_club.places(boards, 'cat', ('5k',)), [])

  def test_sub_3(self):
    people = {
      # They show as 2:59:59, 3:00:00 and 2:51:00.
      'a': {'6': {'value': 10799.4, 'date': '2025-05-11'}},
      'b': {'6': {'value': 10799.6, 'date': '2024-05-11'}},
      'c': {'6': {'value': 10260, 'date': '2026-11-08'}},
      'd': {'6': {'value': 10500}},
      'e': {'5': {'value': 5000, 'date': '2020-03-15'}},
    }
    members = [(name, name) for name in people]
    boards = garmin_club.rankings(garmin_club.MARATHON, members, {'people': people})
    # Whoever did it first is on top, and not the fastest.
    self.assertEqual([row['member'] for row in garmin_club.sub_3(boards)], ['a', 'c', 'd'])
    self.assertEqual([row['member'] for row in boards[5]['rows']], ['c', 'd', 'a', 'b'])
    cycling = garmin_club.rankings(garmin_club.CYCLING, members, {'people': people})
    self.assertEqual(garmin_club.sub_3(cycling), [])

  def test_stats(self):
    record = {'value': 10736.3, 'distance': 42239.7, 'duration': 10736.3, 'hr': 183}
    self.assertEqual(
      garmin_club.stats(6, record), [('stopwatch', '4:14/km'), ('heart-pulse', '183')]
    )
    # Farthest: the pace of the whole activity.
    self.assertEqual(
      garmin_club.stats(7, {'value': 84442, 'distance': 84442, 'duration': 30000})[0],
      ('stopwatch', '5:55/km'),
    )
    # Cycling: speed.
    self.assertEqual(garmin_club.stats(11, {'value': 4720})[0], ('speedometer2', '30.5 km/h'))
    self.assertEqual(garmin_club.stats(9, {'value': 609}), [])
    data = garmin_club.snapshot(
      {'x': [dict(pr(6, 10736.3), distance=42239.71, duration=10736.324, hr=183)]}, TODAY
    )
    self.assertEqual(data['people']['x']['6']['hr'], 183.0)

  def test_ids(self):
    self.assertEqual(garmin_club.ids([('B', 1), ('a', 2), ('', 3), ('b', 4)]), ['a', 'b'])


if __name__ == '__main__':
  unittest.main()
