"""The summits (main/summits.py): what is said of when, and the map."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import summits  # noqa: E402


def say(text, **values):
  return text.format(**values)


def seed(ref):
  return next(s for s in summits.SEEDS if s.id == ref)


class SummitsTest(unittest.TestCase):
  def test_when(self):
    for ref, everyone, members in [
      ('paros', '2001', '2001'),
      ('arachova', '2002–03', 'Χειμώνας 2002–03'),
      ('mykonos', '2003', 'Καλοκαίρι 2003'),
      ('copenhagen', 'Από το 2006', 'Από το 2006'),
      ('support-greece-2012', '2012', 'Ιούλιος 2012'),
      ('google-io', '2014–2017', '2014–2017'),
    ]:
      self.assertEqual(summits.years(seed(ref), say), everyone)
      self.assertEqual(summits.when(seed(ref), say), members)
    self.assertEqual(summits.years(seed('arachova')._replace(year=1999), say), '1999–00')

  def test_seeds_are_in_order_and_whole(self):
    self.assertEqual(sorted(summits.SEEDS, key=summits.sort_key), summits.SEEDS)
    self.assertEqual(len({s.id for s in summits.SEEDS}), 13)
    countries = dict(summits.COUNTRIES)
    for s in summits.SEEDS:
      self.assertIn(s.country, countries)
      self.assertIn(s.period, ('', *dict(summits.PERIODS)))

  def test_chart(self):
    chart = summits.chart(summits.SEEDS, [s.name for s in summits.SEEDS])
    self.assertEqual([s.id for s in chart['far']], ['google-io'])
    pins = {pin['summit'].id: pin for pin in chart['pins']}
    self.assertEqual(len(pins), 12)
    for pin in pins.values():
      self.assertTrue(0 < pin['x'] < 100 and 0 < pin['y'] < 100, pin)
    self.assertLess(pins['amsterdam']['x'], pins['berlin']['x'])
    self.assertLess(pins['copenhagen']['y'], pins['paros']['y'])
    self.assertTrue(summits.NARROWEST - 0.01 <= chart['ratio'] <= summits.WIDEST + 0.01)
    # The drawing covers the frame on every side.
    self.assertLessEqual(chart['left'], 0)
    self.assertLessEqual(chart['top'], 0)
    self.assertGreaterEqual(chart['left'] + chart['width'], 99.9)

  def test_chart_at_the_edges(self):
    self.assertIsNone(summits.chart([], []))
    nowhere = seed('paros')._replace(lat=None, lon=None)
    self.assertIsNone(summits.chart([nowhere], ['x']))
    for lat, lon in [(34, 44), (70, -24), (38.72, -9.14)]:
      one = seed('paros')._replace(lat=lat, lon=lon)
      chart = summits.chart([one], ['Λισαβόνα'])
      self.assertTrue(0 <= chart['pins'][0]['x'] <= 100 and 0 <= chart['pins'][0]['y'] <= 100)
      self.assertLessEqual(chart['left'], 0)
      self.assertGreaterEqual(chart['left'] + chart['width'], 99.9)


if __name__ == '__main__':
  unittest.main()
