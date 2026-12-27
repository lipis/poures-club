"""Tests for main/card_backs.py: the back of every member's deck of cards."""

import os
import re
import string
import sys
import unittest
from xml.etree import ElementTree

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import card_backs  # noqa: E402
import card_shapes  # noqa: E402
import clubs  # noqa: E402
import races  # noqa: E402

PLAIN = card_backs.Back(
  name='neo',
  colours=('red', 'yellow'),
  cut='diamond',
  signs=card_shapes.SUITS,
  stars=[],
  pearls=0,
  crown=False,
  potato=False,
)


def written_on(svg):
  """The Morse around the edge, read back from the drawing."""
  marks = re.search(r'stroke-width="4\.4" pathLength="\d+" stroke-dasharray="([\d ]+)"', svg)
  lengths = [int(n) for n in marks.group(1).split()]
  letters, code = [], ''
  for mark, gap in zip(lengths[::2], lengths[1::2]):
    code += '-' if mark == 3 else '.'
    if gap > 1:
      letters.append(code)
      code = ''
  read = {code: letter for letter, code in card_shapes.MORSE.items()}
  return ''.join(read[code] for code in letters)


class CardBacksTest(unittest.TestCase):
  def test_there_is_a_shape_for_everything(self):
    self.assertEqual(set(clubs.KEYS) - set(card_shapes.SIGNS), set())
    self.assertEqual(set(races.KEYS) - set(card_shapes.SIGNS), set())
    letters = set(string.ascii_lowercase + string.digits)
    self.assertEqual(set(card_shapes.LETTERS), letters)
    self.assertEqual(set(card_shapes.MORSE), letters | {'.'})
    self.assertEqual(len(set(card_shapes.MORSE.values())), len(card_shapes.MORSE))

  def test_two_colours_that_nobody_else_has_together(self):
    ids = [5000 + 37 * n for n in range(len(card_backs.PAIRS))]
    found = card_backs.colours(ids)
    self.assertEqual(set(found.values()), set(card_backs.PAIRS))
    # Whoever comes next changes nobody's.
    self.assertEqual(card_backs.colours(ids[:20]), {n: found[n] for n in ids[:20]})
    # Two that would get the same: the first has it, the other takes the next one.
    wish = {n: card_backs.colours([n])[n] for n in range(1, 200)}
    twins = [n for n in wish if wish[n] == wish[1]][:2]
    first, second = card_backs.colours(twins).values()
    self.assertEqual(first, wish[1])
    self.assertNotEqual(second, wish[1])
    # More members than pairs: they start again.
    self.assertEqual(len(card_backs.colours(range(1, 151))), 150)

  def test_no_two_are_the_same(self):
    # Even with the same colours and the same history: it says who they are.
    names = ['neo', 'neo1', 'n.eo', 'ne.o', 'trinity', 'en', 't', '1']
    drawn = [card_backs.draw(PLAIN._replace(name=name)) for name in names]
    self.assertEqual([written_on(svg) for svg in drawn], names)
    # And it is the same every time, or nobody could keep it.
    self.assertEqual(drawn[0], card_backs.draw(PLAIN))
    self.assertEqual({card_backs.pattern(n) for n in range(200)}, set(card_shapes.CUTS))
    self.assertEqual(card_backs.pattern(7), card_backs.pattern(7))

  def test_what_they_have_done_is_on_it(self):
    everything = PLAIN._replace(
      signs=(clubs.TENNIS, 'orc'),
      stars=['gold', 'silver', 'bronze'],
      pearls=12,
      crown=True,
      potato=True,
    )
    stars = lambda svg: re.findall(r'href="#star"[^>]* fill="(#\w+)"', svg)
    pearls = lambda svg: svg.count('stroke-linecap="round" pathLength')
    for back, count in ((PLAIN, 0), (everything, 1)):
      svg = card_backs.draw(back)
      self.assertEqual(svg.count(card_shapes.CROWN), count)
      self.assertEqual(svg.count(card_shapes.POTATO), count)
      self.assertEqual(svg.count(card_shapes.MIDDLE), 1 - count)
      self.assertEqual(pearls(svg), count)
      self.assertEqual(stars(svg), list(card_backs.METALS.values()) if count else [])
      for sign in back.signs:
        self.assertIn(card_shapes.SIGNS[sign], svg)
    self.assertIn(' 0 1' * 11 + ' 0 ', card_backs.draw(everything))
    # As many stars as there is room for, however many they are.
    self.assertEqual(len(stars(card_backs.draw(PLAIN._replace(stars=['gold'] * 20)))), 9)

  def test_the_signs_of_their_clubs(self):
    self.assertEqual(card_backs.signs([]), card_shapes.SUITS)
    in_clubs = [clubs.TENNIS, clubs.WARCRAFT]
    self.assertEqual(card_backs.signs(in_clubs), (clubs.TENNIS, clubs.WARCRAFT))
    self.assertEqual(card_backs.signs(in_clubs, 'undead'), (clubs.TENNIS, 'undead'))
    self.assertEqual(card_backs.signs([clubs.TENNIS], 'undead'), (clubs.TENNIS,))

  def test_every_one_is_a_drawing(self):
    everybody = tuple(clubs.KEYS)
    for cut in card_shapes.CUTS:
      for signs in (everybody, everybody[:1]):
        for stars, pearls, badge in (
          ([], 0, False),
          (['gold'] * 4, 1, True),
          (['bronze'], 90, True),
        ):
          back = PLAIN._replace(
            cut=cut, signs=signs, stars=stars, pearls=pearls, crown=badge, potato=badge
          )
          svg = card_backs.draw(back)
          self.assertEqual(ElementTree.fromstring(svg).get('viewBox'), '0 0 250 350')
          self.assertLess(len(svg), 10000)
          used, there = set(re.findall(r'href="#(\w+)"', svg)), re.findall(r' id="(\w+)"', svg)
          self.assertEqual(used - set(there), set())
          self.assertEqual(len(there), len(set(there)))
    for part in (*card_shapes.SIGNS, *card_backs.METALS, *card_shapes.PARTS):
      self.assertTrue(ElementTree.fromstring(card_backs.tile(PLAIN, part)).findall('.//path'))

  def test_a_username_from_before_the_rules(self):
    self.assertEqual(card_backs.spelled('neo.1'), 'neo.1')
    self.assertEqual(card_backs.spelled('Neo_Λ.'), 'neo')
    self.assertEqual(card_backs.spelled('Ωμέγα'), 'poures')


if __name__ == '__main__':
  unittest.main()
