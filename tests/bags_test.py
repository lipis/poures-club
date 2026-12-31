"""What everybody has in their bag (bags.py), run without the App Engine SDK:

python tests/bags_test.py"""

from datetime import date, datetime, timedelta
import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
sys.path.insert(0, MAIN)

import bags  # noqa: E402
import i18n  # noqa: E402


class BagsTest(unittest.TestCase):
  def test_three_bottles_of_each_kind_from_the_cheapest(self):
    self.assertEqual(list(bags.KINDS), ['rum', 'whiskey', 'vodka', 'wine'])
    self.assertEqual(len(bags.BOTTLES), 12)
    for kind in bags.KINDS:
      shelf = [bottle for bottle in bags.BOTTLES.values() if bottle.kind == kind]
      self.assertEqual([bottle.level for bottle in shelf], list(bags.LEVELS), kind)
      self.assertEqual(shelf, sorted(shelf, key=lambda bottle: bottle.cents), kind)
    self.assertEqual(bags.BOTTLES[bags.FAVOURITE].kind, 'rum')

  def test_every_kind_opens(self):
    # Which bottles show is up to the styles: a kind that isn't in there opens nothing.
    with open(os.path.join(MAIN, 'static', 'src', 'style', 'poker-bags.css')) as css:
      styles = css.read()
    for kind in (*bags.KINDS, 'own'):
      self.assertIn('.bag-shelf:has(#bag-%s:checked) > &.bag-row-%s' % (kind, kind), styles)
    self.assertIn('repeat(%d, minmax(0, 1fr))' % len(bags.KINDS), styles)

  def test_every_word_of_the_shelf_is_in_the_other_languages(self):
    words = [*bags.KINDS.values(), *bags.OTHERS.values(), *bags.LEVELS, 'Τάμπλετ']
    words += [bottle.name for bottle in bags.BOTTLES.values()]
    for word in words:
      if any('α' <= letter <= 'ω' for letter in word.lower()):
        for texts in i18n.WORDS.values():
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

  def test_a_glass_in_front_of_everybody(self):
    glass = lambda *args: tuple(bags.glass(*args) or ())  # noqa: E731
    # What comes out of their first bottle, as they stand on the shelf.
    self.assertEqual(glass(['tablet', 'jameson']), ('whiskey', 'yellow-6', 'Ουίσκι'))
    self.assertEqual(glass(['paranga', 'havana-3']), ('rum', 'yellow-2', 'Ρούμι'))
    # What they said that they drink counts more than what they bring.
    self.assertEqual(glass(['jameson'], 'water'), ('water', 'cyan-2', 'Νερό'))
    self.assertEqual(glass(None, 'wine'), ('wine', 'red-9', 'Κρασί'))
    # And an empty one: a tablet is nothing to drink, and neither is what isn't there any more.
    for bag, said in ((None, ''), ([], None), (['tablet'], ''), (['gone-from-the-shop'], 'milk')):
      self.assertIsNone(bags.glass(bag, said))

  def test_of_their_own_they_only_say_what_it_is(self):
    self.assertEqual(set(bags.KINDS) & set(bags.OTHERS), set())
    self.assertEqual(
      [bottle.kind for bottle in bags.OWN_BOTTLES.values()], [*bags.KINDS, *bags.OTHERS]
    )
    # After those of the shop and before the tablet, with the name of its kind and no price.
    packed = bags.pack({'u1': ['tablet', 'jameson']}, 'u1', 'own-gin', True)
    self.assertEqual(packed, {'u1': ['jameson', 'own-gin', 'tablet']})
    self.assertEqual(bags.names(packed['u1']), ['Jameson', 'Τζιν', 'Τάμπλετ'])
    self.assertEqual(bags.OWN_BOTTLES['own-gin'].cents, 0)
    # It is what goes in their glass, whatever they said before, until it stays at home.
    said = bags.poured({'u1': 'water', 'u2': 'rum'}, 'u1', 'own-gin', True)
    self.assertEqual(said, {'u1': 'gin', 'u2': 'rum'})
    self.assertEqual(bags.glass(packed['u1'], said['u1']).kind, 'gin')
    self.assertEqual(bags.poured(said, 'u1', 'own-beer', False), said)
    self.assertEqual(bags.poured(said, 'u1', 'own-gin', False), {'u2': 'rum'})
    self.assertEqual(bags.poured(said, 'u1', 'jameson', True), said)
    self.assertEqual(bags.poured(None, 'u1', 'tablet', True), {})

  def test_they_can_drink_what_is_there(self):
    usual = [*bags.KINDS, 'water']
    self.assertEqual(bags.pours(None), usual)
    self.assertEqual(bags.pours({'u1': ['jameson', 'tablet'], 'u2': ['own-rum']}), usual)
    self.assertEqual(bags.pours({'u1': ['own-beer', 'gone']}), [*bags.KINDS, 'beer', 'water'])

  def test_every_drink_has_its_glass_its_colour_and_its_word(self):
    for name in ('macro', 'poker_glasses.html'), ('poker', 'night_glasses.html'):
      with open(os.path.join(MAIN, 'templates', *name)) as page:
        self.assertNotIn('<circle', page.read())
    for key in (*bags.DRINKS, *bags.COLOURS):
      self.assertRegex(bags.COLOURS[key], r'^(orange|yellow|blue|red|grape|cyan)-\d$')
      self.assertTrue(key in bags.DRINKS or key in bags.BOTTLES, key)
    for word in bags.DRINKS.values():
      for texts in i18n.WORDS.values():
        self.assertIn(word, texts)

  def test_the_cigar_gets_shorter_through_the_night(self):
    dealt = datetime(2026, 5, 2, 22)
    burnt = [bags.burnt(dealt, dealt + timedelta(hours=h)) for h in (-1, 0, 0.5, 1, 3, 6, 9)]
    self.assertEqual(burnt, [0, 0, 0, 0.125, 0.5, 1, 1])
    self.assertEqual(bags.burnt(None, dealt), 0)

  def test_until_when_the_shops_are_open(self):
    self.assertEqual(bags.closing(date(2026, 12, 31)), (22, (18, 20)))
    self.assertEqual(bags.closing(date(2027, 12, 31)), (23, None))  # a Friday, and nobody said

  def test_only_what_is_on_the_shelf_goes_in(self):
    self.assertTrue(all(bags.known(key) for key in (*bags.BOTTLES, bags.TABLET)))
    for thing in ('', None, 'gin', *bags.KINDS):
      self.assertFalse(bags.known(thing))


if __name__ == '__main__':
  unittest.main()
