"""Ten thoughts in a week: what counts as one, how the week goes, and what the box asks."""

import os
import sys
import types
import unittest
from datetime import date
from datetime import datetime
from datetime import timedelta
from unittest import mock

sys.path.insert(
  0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
)

import i18n
import thoughts

ASKED = datetime(2026, 3, 4, 15, 30)  # a Wednesday, 17:30 in Greece


class ThoughtsTest(unittest.TestCase):
  def week(self, *lines, days=0, hours=0, **values):
    """As it stands so many days after they were asked. A line: (days after, text, its spark)."""
    said = [
      {'id': str(i), 'at': (ASKED + timedelta(days=at)).isoformat(), 'text': text, 'spark': spark}
      for i, (at, text, spark) in enumerate(lines)
    ]
    fields = {'stopped': False, 'seen': None, **values}
    key = types.SimpleNamespace(id=lambda: 7)
    thoughts_db = types.SimpleNamespace(key=key, asked=ASKED, lines=said, **fields)
    return thoughts.Week(thoughts_db, ASKED + timedelta(days=days, hours=hours))

  def test_a_list_is_as_many_as_it_has(self):
    for text, said in (
      ('Beers', ['Beers']),
      ('  Beers\nand\n\nmore of them ', ['Beers\nand\n\nmore of them']),
      ('- Beers\n- Fries', ['Beers', 'Fries']),
      ('-Beers\n\n– Fries\n• Rain\n* Sun', ['Beers', 'Fries', 'Rain', 'Sun']),
      ('1. Beers\n2) Fries\n10. Rain', ['Beers', 'Fries', 'Rain']),
      # It goes on in the next line.
      ('- Beers\nor wine\n- Fries', ['Beers\nor wine', 'Fries']),
      # One with a dash is one, and so is whatever only has numbers in it.
      ('- Beers', ['- Beers']),
      ('-\n-', ['-\n-']),
      ('3.5 stars\n4.5 with beers', ['3.5 stars\n4.5 with beers']),
      ('Two things:\n- Beers\n- Fries', ['Two things:\n- Beers\n- Fries']),
    ):
      with self.subTest(text):
        self.assertEqual(thoughts.split(text), said)

  def test_the_week(self):
    week = self.week()
    self.assertEqual((week.begins, week.until), (date(2026, 3, 4), date(2026, 3, 11)))
    # The day that they were asked on doesn't count.
    left = [(week.days, week.is_on) for week in (self.week(days=days) for days in range(10))]
    counts = [7, 7, 6, 5, 4, 3, 2, 1, 0, 0]
    self.assertEqual(left, [(days, days > 0) for days in counts])
    # Until midnight in Greece, not in UTC.
    self.assertTrue(self.week(days=7, hours=6).is_on)
    self.assertFalse(self.week(days=7, hours=7).is_on)
    self.assertFalse(self.week(stopped=True).is_on)

  def test_how_far_they_are(self):
    week = self.week((-9, 'Before', None), (0, 'Beers', 'missing'), (2, 'Fries', None), days=3)
    self.assertEqual([line.text for line in week.older], ['Before'])
    self.assertEqual(
      [(line.number, line.text) for line in week.lines], [(1, 'Beers'), (2, 'Fries')]
    )
    self.assertEqual((week.said, week.left, week.quiet), (2, 8, 1))
    self.assertEqual(week.lines[0].spark.text, 'Τι λείπει;')
    self.assertTrue(week.is_waiting)
    # Nothing waits on a day that has one, once there are ten, or when it is over.
    said = (2, 'Fries', None)
    self.assertFalse(self.week(said, days=2, hours=1).is_waiting)
    self.assertFalse(self.week(*[said] * 10, days=4).is_waiting)
    self.assertFalse(self.week(said, days=8).is_waiting)
    self.assertEqual(self.week(*[said] * 12, days=4).left, 0)

  def test_what_is_new(self):
    lines = ((1, 'Beers', None), (2, 'Fries', None))
    new = lambda **values: [line.text for line in self.week(*lines, days=2, **values).new]
    self.assertEqual(new(), ['Beers', 'Fries'])
    self.assertEqual(new(seen=ASKED + timedelta(days=1)), ['Fries'])
    self.assertEqual(new(seen=ASKED + timedelta(days=2)), [])
    # The potatoes of the last minute move.
    self.assertEqual([line.text for line in self.week(*lines, days=2).fresh], ['Fries'])
    self.assertEqual(self.week(*lines, days=2, hours=1).fresh, [])

  def test_the_box_never_asks_the_same_twice(self):
    keys = [spark.key for spark in thoughts.SPARKS]
    self.assertEqual(len(set(keys)), len(keys))
    self.assertGreater(len(keys), thoughts.TEN)
    # Something else on each day, also when nobody writes.
    self.assertEqual(len({self.week(days=days).spark for days in range(8)}), 8)
    # And nothing that they have written under.
    lines = []
    for at in range(thoughts.TEN):
      spark = self.week(*lines, days=at // 2).spark
      self.assertNotIn(spark.key, [key for _at, _text, key in lines])
      lines.append((at // 2, 'Beers', spark.key))
    # They have said everything there is to ask: from the beginning.
    everything = [(1, 'Beers', key) for key in keys]
    self.assertIn(self.week(*everything, days=2).spark, thoughts.SPARKS)

  def test_what_their_phone_says(self):
    beers = lambda at: (at, 'Beers', None)
    first = 'Τι σου άρεσε από την πρώτη στιγμή;'
    with mock.patch.object(i18n, 'get_lang', return_value='el'):
      for week, title, start in (
        (self.week(days=1), 'Ο πρόεδρος ακούει', 'Μένουν 10 σκέψεις και 7 μέρες. '),
        (self.week(days=2), '2 μέρες χωρίς σκέψη', 'Μένουν 10 σκέψεις και 6 μέρες. '),
        (self.week(beers(2), days=3), 'Ο πρόεδρος ακούει', 'Μένουν 9 σκέψεις και 5 μέρες. '),
        (self.week(beers(2), days=5), '3 μέρες χωρίς σκέψη', 'Μένουν 9 σκέψεις και 3 μέρες. '),
        (self.week(*[beers(2)] * 9, days=3), 'Ο πρόεδρος ακούει', 'Μένει μόνο μία! '),
        (
          self.week(beers(2), days=7),
          'Τελευταία μέρα',
          'Μένουν 9, και σήμερα είναι η τελευταία μέρα. ',
        ),
      ):
        said, body = thoughts.reminder(week)
        self.assertEqual((said, body), (title, start + week.spark.text))
      self.assertEqual(self.week().spark.text, first)


if __name__ == '__main__':
  unittest.main()
