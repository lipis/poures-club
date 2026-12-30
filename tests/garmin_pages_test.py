"""What bin/garmin_pages.js finds in a made-up Garmin Connect, and that the pages can read it."""

from datetime import date
from datetime import datetime
from datetime import timedelta
import json
import os
import shutil
import subprocess
import sys
import unittest
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

from my_runs_test import line

import my_runs
import road

RUN, RIDE, SWIM = 1, 2, 26
TRAIL, ROAD_BIKE = (6, RUN), (10, RIDE)  # (its own type, the one that it is a kind of)


def activity(id, day, meters, kind=(RUN, 17), access='public', **more):
  """One in the list of somebody there."""
  own, parent = kind
  return {
    'activityId': id,
    'activityName': ' Number %d ' % id,
    'startTimeLocal': '%s 07:30:15' % day,
    'distance': meters + 0.4,
    'duration': meters / 3,
    'elevationGain': 12.6,
    'averageHR': 150.0,
    'calories': None,
    'activityType': {'typeId': own, 'parentTypeId': parent},
    'privacy': {'typeKey': access},
    'hasPolyline': True,
    **more,
  }


def spots(count, bad=()):
  return [
    {'lat': lat, 'lon': lon, 'valid': index not in bad}
    for index, (lat, lon) in enumerate(line(count))
  ]


def garmin(people, runs_of):
  """{the address: what Garmin Connect says there} for {somebody: their activities}, the last
  one first. runs_of: {the id of an activity: how it asks for its route}."""
  answers = {}
  for who, some in people.items():
    for start in range(0, len(some) + 1, 200):
      url = 'activitylist-service/activities/%s?start=%d&limit=200' % (who, start)
      answers['/gc-api/' + url] = {'activityList': some[start : start + 200]}
  for id, (points, *more) in runs_of.items():
    url = '/gc-api/activity-service/activity/%d/' % id
    route = {'geoPolylineDTO': {'polyline': spots(9, bad=(3,))}}
    answers[url + 'details?maxChartSize=1&maxPolylineSize=%d' % points] = route
    if 'laps' in more:
      lap = {'distance': 1000.04, 'duration': 299.96, 'elapsedDuration': 310, 'averageHR': 151.2}
      laps = [lap | {'elevationGain': 3, 'elevationLoss': None}, lap | {'distance': 0}]
      answers[url + 'splits'] = {'lapDTOs': laps}
    if 'heights' in more:
      keys = 'directElevation', 'sumDistance'
      answers[url + 'details?maxChartSize=160&maxPolylineSize=1'] = {
        'metricDescriptors': [{'key': key, 'metricsIndex': n} for n, key in enumerate(keys)],
        'activityDetailMetrics': [
          {'metrics': spot} for spot in ([99.6, 0], [None, 1500], [820.2, 3100.4])
        ],
      }
  return answers


@unittest.skipUnless(shutil.which('node'), 'needs node')
class GarminPagesTest(unittest.TestCase):
  def ask(self, pages, answers, down=(), to='https://the.site/pull/'):
    job = {'pass': 'a pass', 'to': to, 'pages': pages}
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'garmin_pages.js')],
      input=json.dumps({'job': job, 'answers': answers, 'down': list(down)}),
      capture_output=True,
      check=True,
      text=True,
      env=os.environ | {'TZ': 'Europe/Athens'},
    )
    told = json.loads(done.stdout)
    self.assertEqual(told['strangers'], [])  # it asked for nothing else
    return told

  def test_what_is_new_goes_to_its_page(self):
    some = [
      activity(9, '2026-06-09', 9000, kind=(SWIM, 17)),
      activity(8, '2026-06-08', 8000, access='private'),
      activity(7, '2026-06-07', 45000, kind=TRAIL, elevationGain=900.4, fastestSplit_1000=240.6),
      activity(6, '2026-06-06', 200000, kind=ROAD_BIKE),
      activity(5, '2026-06-05', 60000, kind=ROAD_BIKE),
      activity(4, '2026-06-04', 5000),
      activity(3, '2026-06-03', 5000, hasPolyline=False),
      activity(2, '2026-05-31', 5000),
    ]
    routes = {7: (600, 'laps', 'heights'), 6: (1500,), 5: (160,), 4: (110,)}
    answers = garmin({'them': some, 'me': some[-1:]}, routes)
    pages = [
      {'page': 'road', 'id': 'them', 'since': '2026-06-01', 'sports': {'runs': 1, 'rides': 2}},
      {'page': 'runs', 'id': 'me', 'since': '2026-06-01', 'sports': {'runs': 1}},
    ]
    told = self.ask(pages, answers, down=[min(answers)])
    self.assertEqual(told['told'], {'road': {'new': 1}, 'runs': {'new': 2}})
    first, second = told['brought']
    self.assertEqual(
      [first[key] for key in ('address', 'pass', 'page')],
      ['https://the.site/pull/', 'a pass', 'road'],
    )
    self.assertEqual((second['page'], second['file']['runs']), ('runs', []))
    self.assertNotIn('rides', second['file'])

    file = first['file']
    self.assertEqual(file['since'], '2026-06-01')
    today = datetime.now(ZoneInfo('Europe/Athens')).date()  # or it was, a moment ago
    self.assertIn(date.fromisoformat(file['until']), (today, today - timedelta(days=1)))
    self.assertEqual([run['id'] for run in file['runs']], [7, 4, 3])
    self.assertEqual([ride['id'] for ride in file['rides']], [6, 5])
    far, near, inside = file['runs']
    self.assertEqual(
      {key: near[key] for key in ('at', 'm', 's', 'up', 'hr', 'kcal', 'name', 'place')},
      {
        'at': '2026-06-04 07:30',
        'm': 5000,
        's': 1667,
        'up': 13,
        'hr': 150,
        'kcal': 0,
        'name': 'Number 4',
        'place': '',
      },
    )
    # The route, but for the spot that the watch was not sure about.
    route = [spot for index, spot in enumerate(line(9)) if index != 3]
    for (lat, lon), (north, east) in zip(my_runs.decode(near['path']), route, strict=True):
      self.assertAlmostEqual(lat, north, 4)
      self.assertAlmostEqual(lon, east, 4)
    self.assertEqual((inside['path'], near['laps']), ('', []))
    self.assertEqual(far['laps'], [[1000, 300, 310, 151, 3, 0]])
    self.assertEqual((far['best'], far['heights']), ({'1000': 241}, [[0, 100], [3100, 820]]))

    # And the page can read it.
    old = {'runs': [], 'rides': [], 'trips': [], 'heights': {}, 'until': '2026-06-01'}
    runs, rides, rest = road.add(old, file)
    self.assertEqual([row['id'] for row in runs + rides], [3, 4, 7, 5, 6])
    self.assertEqual(list(rest['heights']), ['7'])

  def test_everything_there_is(self):
    """More than what Garmin gives at once, and nothing to bring them to."""
    first = date(2024, 1, 1)
    days = [(first + timedelta(days=n)).isoformat() for n in range(430)]
    rows = [activity(n, day, 5000, hasPolyline=False) for n, day in enumerate(days, 1)][::-1]
    page = {'page': 'runs', 'id': 'me', 'since': '', 'sports': {'runs': 1}}
    told = self.ask([page], garmin({'me': rows}, {}), to='')
    self.assertEqual(told['brought'], [])
    self.assertEqual(len(my_runs.clean(told['told']['runs'])['runs']), 430)
    # Of the last month only the first of the lists is needed.
    answers = garmin({'me': rows}, {})
    for address in list(answers):
      if 'start=0' not in address and 'start=200' not in address:
        del answers[address]
    told = self.ask([page | {'since': days[-30]}], answers, to='')
    self.assertEqual(len(told['told']['runs']['runs']), 30)


if __name__ == '__main__':
  unittest.main()
