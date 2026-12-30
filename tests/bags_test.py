"""What everybody has in their bag (bags.py), run without the App Engine SDK:

python tests/bags_test.py"""

from datetime import date
import os
import sys
import unittest

sys.path.insert(
  0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
)

import bags  # noqa: E402
import i18n  # noqa: E402
import i18n_da  # noqa: E402
import i18n_es  # noqa: E402


class BagsTest(unittest.TestCase):
  def test_three_bottles_of_each_kind_from_the_cheapest(self):
    self.assertEqual(len(bags.BOTTLES), 9)
    for kind in bags.KINDS:
      shelf = [bottle for bottle in bags.BOTTLES.values() if bottle.kind == kind]
      self.assertEqual([bottle.level for bottle in shelf], list(bags.LEVELS), kind)
      self.assertEqual(shelf, sorted(shelf, key=lambda bottle: bottle.cents), kind)
    self.assertEqual(bags.BOTTLES[bags.FAVOURITE].kind, 'rum')

  def test_every_word_of_the_shelf_is_in_the_other_languages(self):
    words = [*bags.KINDS.values(), *bags.LEVELS, 'Τάμπλετ']
    words += [bottle.name for bottle in bags.BOTTLES.values()]
    for word in words:
      if any('α' <= letter <= 'ω' for letter in word.lower()):
        for texts in (i18n.EN, i18n_es.ES, i18n_da.DA):
          self.assertIn(word, texts)

  def test_a_tap_puts_it_in_and_the_next_takes_it_out(self):
    packed = bags.pack(None, 'u1', bags.TABLET, True)
    packed = bags.pack(packed, 'u1', 'jameson', True)
    packed = bags.pack(packed, 'u2', 'jameson', True)
    self.assertEqual(packed, {'u1': ['jameson', 'tablet'], 'u2': ['jameson']})
    # Twice is once, and nobody has an empty bag.
    self.assertEqual(bags.pack(packed, 'u1', 'jameson', True), packed)
    self.assertEqual(bags.pack(packed, 'u2', 'jameson', False), {'u1': ['jameson', 'tablet']})
    self.assertEqual(bags.pack({}, 'u3', 'jameson', False), {})
    # The one it came from stays as it was.
    self.assertEqual(packed['u2'], ['jameson'])

  def test_who_brings_what(self):
    packed = {
      'u1': ['tablet', 'jameson', 'gone-from-the-shop'],
      'u2': ['tablet'],
      'u9': ['jameson'],
    }
    views = {'u1': 'Alice', 'u2': 'Bob'}
    self.assertEqual(bags.who_brings(packed, bags.TABLET, views), ['Alice', 'Bob'])
    self.assertEqual(bags.who_brings(packed, 'jameson', views), ['Alice'])
    self.assertEqual(bags.who_brings(None, 'jameson', views), [])
    self.assertEqual(bags.names(packed['u1']), ['Jameson', 'Τάμπλετ'])
    self.assertEqual(bags.names(None), [])

  def test_until_when_the_shops_are_open(self):
    self.assertEqual(bags.closing(date(2026, 12, 31)), (22, (18, 20)))
    self.assertEqual(bags.closing(date(2027, 12, 31)), (23, None))  # a Friday, and nobody said

  def test_only_what_is_on_the_shelf_goes_in(self):
    self.assertTrue(all(bags.known(key) for key in (*bags.BOTTLES, bags.TABLET)))
    for thing in ('', None, 'vodka', 'rum'):
      self.assertFalse(bags.known(thing))


if __name__ == '__main__':
  unittest.main()
