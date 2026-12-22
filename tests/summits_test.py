"""The summits (main/summits.py): what is said of when, and the map."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import summits  # noqa: E402
from summit_samples import SAMPLES  # noqa: E402


def say(text, **values):
  return text.format(**values)


def sample(ref):
  return next(s for s in SAMPLES if s.id == ref)


class SummitsTest(unittest.TestCase):
  def test_when(self):
    for ref, everyone, members in [
      ('davos', '2010–11', 'Χειμώνας 2010–11'),
      ('malta', '2011', 'Καλοκαίρι 2011'),
      ('stockholm', 'Από το 2013', 'Από το 2013'),
      ('camp-2014', '2014', 'Ιούλιος 2014'),
      ('tokyo', '2015–2018', '2015–2018'),
    ]:
      self.assertEqual(summits.years(sample(ref), say), everyone)
      self.assertEqual(summits.when(sample(ref), say), members)
    self.assertEqual(summits.years(sample('davos')._replace(year=1999), say), '1999–00')

  def test_order(self):
    self.assertEqual(sorted(reversed(SAMPLES), key=summits.sort_key), SAMPLES)
    # In the same year the month or the season decides.
    year = [sample('malta')._replace(year=2019, period=p) for p in ('2', '', 'winter')]
    self.assertEqual(sorted(reversed(year), key=summits.sort_key), year)

  def test_chart(self):
    chart = summits.chart(SAMPLES, [s.name for s in SAMPLES])
    self.assertEqual([s.id for s in chart['far']], ['tokyo'])
    pins = {pin['summit'].id: pin for pin in chart['pins']}
    self.assertEqual(len(pins), 7)
    for pin in pins.values():
      self.assertTrue(0 < pin['x'] < 100 and 0 < pin['y'] < 100, pin)
    self.assertLess(pins['madrid']['x'], pins['vienna']['x'])
    self.assertLess(pins['stockholm']['y'], pins['malta']['y'])
    self.assertTrue(summits.NARROWEST - 0.01 <= chart['ratio'] <= summits.WIDEST + 0.01)
    # The drawing covers the frame on every side.
    self.assertLessEqual(chart['left'], 0)
    self.assertLessEqual(chart['top'], 0)
    self.assertGreaterEqual(chart['left'] + chart['width'], 99.9)

  def test_chart_at_the_edges(self):
    self.assertIsNone(summits.chart([], []))
    nowhere = sample('malta')._replace(lat=None, lon=None)
    self.assertIsNone(summits.chart([nowhere], ['x']))
    for lat, lon in [(34, 44), (70, -24), (38.72, -9.14)]:
      one = sample('malta')._replace(lat=lat, lon=lon)
      chart = summits.chart([one], ['Λισαβόνα'])
      self.assertTrue(0 <= chart['pins'][0]['x'] <= 100 and 0 <= chart['pins'][0]['y'] <= 100)
      self.assertLessEqual(chart['left'], 0)
      self.assertGreaterEqual(chart['left'] + chart['width'], 99.9)


if __name__ == '__main__':
  unittest.main()
