"""The rooms of the small ones in the family (main/family_room.py)."""

from datetime import datetime
import json
import os
import re
import sys
import unittest
from xml.etree import ElementTree

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import family_room  # noqa: E402
import i18n  # noqa: E402

SVG = '{http://www.w3.org/2000/svg}'
STAMPS = {'🐰'}
LINE = ['red', 1, [100, 100, 900, 400]]


def read(*lines):
  return family_room.read(json.dumps(lines), STAMPS)


def drawn(lines, **how):
  """What is on the paper, as (what it is, its attributes)."""
  root = ElementTree.fromstring(family_room.svg(lines, **how))
  return [(one.tag.replace(SVG, ''), one.attrib) for one in root.find(SVG + 'g')]


class FamilyRoomTest(unittest.TestCase):
  def test_every_crayon_has_its_name_and_its_paint(self):
    with open(os.path.join(MAIN, 'static', 'src', 'style', 'family-room.css')) as style:
      paints = set(re.findall(r"^\[data-hue='(\w+)'\]", style.read(), re.M))
    self.assertEqual(paints, set(family_room.CRAYONS))
    for crayon in family_room.CRAYONS.values():
      self.assertIn(crayon.name, i18n.EN)
      for ink in (crayon.paper, crayon.wall):
        self.assertRegex(ink, '^#[0-9a-f]{6}$')
    # In the box there is no gap: it has rows of six, and the animals of up to twelve.
    self.assertEqual(len(family_room.CRAYONS) % 6, 0)
    self.assertEqual(len(family_room.ANIMALS) % 36, 0)

  def test_an_animal_is_never_what_it_goes_for(self):
    for animal, goal in family_room.ANIMALS.items():
      self.assertTrue(goal and goal != animal, animal)

  def test_what_a_page_may_send(self):
    self.assertEqual(read(LINE, ['🐰', 2, [5, 5]]), [LINE, ['🐰', 2, [5, 5]]])
    self.assertEqual(read(['rubber', 0, [-2000, 4000]]), [['rubber', 0, [-2000, 4000]]])
    most_lines, most_points = family_room.MOST
    for wrong in (
      '',
      'null',
      '{}',
      '[]',
      '"red"',
      json.dumps([LINE] * (most_lines + 1)),
      json.dumps([['red', 1, [1, 1] * most_points], LINE]),
    ):
      with self.assertRaises(ValueError, msg=wrong[:40]):
        family_room.read(wrong, STAMPS)
    for line in (
      None,
      'red',
      ['red', 1],
      ['red', 1, [1, 1], 1],
      ['mauve', 1, [1, 1]],
      ['🦊', 1, [1, 1]],
      ['"/><script>', 1, [1, 1]],
      [['red'], 1, [1, 1]],
      [None, 1, [1, 1]],
      ['red', 3, [1, 1]],
      ['red', -1, [1, 1]],
      ['red', '1', [1, 1]],
      ['red', [1], [1, 1]],
      ['red', 1, []],
      ['red', 1, [1]],
      ['red', 1, [1, 1, 1]],
      ['red', 1, 'M1 1'],
      ['red', 1, {'1': 1, '2': 2}],
      ['red', 1, [1, '1']],
      ['red', 1, [1, 1.5]],
      ['red', 1, [1, True]],
      ['red', 1, [1, None]],
      ['red', 1, [1, 4001]],
      ['red', 1, [-2001, 1]],
    ):
      with self.assertRaises(ValueError, msg=line):
        read(LINE, line)

  def test_a_full_paper_still_goes_on_the_fridge(self):
    """With all ten fingers on it, each at the end of the longest line there can be."""
    with open(os.path.join(MAIN, 'static', 'src', 'script', 'site', 'family-easel.ts')) as script:
      longest = int(re.search(r'^const LONG = (\d+)', script.read(), re.M)[1])
    lines, points = family_room.FULL
    self.assertLessEqual(lines + 10, family_room.MOST[0])
    self.assertLessEqual(points + 10 * longest, family_room.MOST[1])

  def test_the_paper_and_the_wall(self):
    [(tag, line)] = drawn([LINE])
    self.assertEqual((tag, line['d'], line['stroke-width']), ('path', 'M100 100l800 300', '46'))
    self.assertEqual(line['stroke'], family_room.CRAYONS['red'].paper)
    # At night it has a light around it, and the rubber has none.
    marks = [mark for _tag, mark in drawn([LINE], night=True)]
    self.assertEqual({mark['stroke'] for mark in marks}, {family_room.CRAYONS['red'].wall})
    widths = [int(mark['stroke-width']) for mark in marks]
    self.assertEqual(widths, sorted(widths, reverse=True))
    self.assertEqual(len(widths), 1 + len(family_room.GLOWS))
    for night, ink in ((False, family_room.PAPER), (True, family_room.WALL)):
      [(_tag, line)] = drawn([['rubber', 2, [1, 1, 9, 9]]], night=night)
      self.assertEqual(line['stroke'], ink)
    # Somebody only touched it, and somebody pressed an animal on it.
    self.assertEqual(drawn([['red', 1, [7, 9]]])[0][1]['d'], 'M7 9h1')
    [(tag, stamp)] = drawn([['🐰', 2, [7, 9]]])
    self.assertEqual((tag, stamp['x'], stamp['y'], stamp['font-size']), ('text', '7', '9', '620'))
    self.assertEqual(drawn([]), [])

  def test_who_has_a_wall(self):
    found = [family_room.surface(age) for age in (-1, 0, 12, 13, 17)]
    self.assertEqual(found, ['paper', 'paper', 'paper', 'wall', 'wall'])
    self.assertEqual(set(found), set(family_room.SURFACES))

  def test_it_draws_itself_in_the_order_it_was_drawn(self):
    long = ['blue', 1, [0, 0, 2000, 0, 2000, 2000, 0, 2000]]
    dot = ['red', 1, [5, 5]]
    times = family_room.times([long, dot, LINE])
    for (start, takes), (then, _takes) in zip(times, times[1:], strict=False):
      self.assertAlmostEqual(start + takes, then)
      self.assertGreater(takes, 0)
    self.assertGreater(times[0][1], times[2][1])
    # A small one is not over at once, and nobody waits for a big one.
    whole = lambda lines: sum(family_room.times(lines)[-1])
    least, most = family_room.REPLAY
    self.assertAlmostEqual(whole([dot]), least)
    self.assertAlmostEqual(whole([long] * 500), most)
    self.assertTrue(least < whole([long] * 3) < most)
    self.assertEqual(family_room.times([]), [])
    # Only where it plays: the picture on the fridge is still.
    self.assertNotIn('style', drawn([LINE])[0][1])
    styles = [mark['style'] for _tag, mark in drawn([LINE, dot], night=True, plays=True)]
    self.assertEqual(len(set(styles)), 2)
    self.assertRegex(styles[0], r'^--at:0\.00s;--for:\d+\.\d\ds$')

  def test_when_they_took_the_paper(self):
    ms = int((datetime(2026, 12, 27, 18, 32, 9) - datetime(1970, 1, 1)).total_seconds() * 1000)
    self.assertEqual(family_room.taken('123-%d' % ms), datetime(2026, 12, 27, 18, 32, 9))

  def test_the_house_is_a_drawing_like_any(self):
    for sample in (family_room.SAMPLE, family_room.SAMPLE_CARD):
      self.assertEqual(read(*sample), sample)

  def test_a_card_has_its_year_along_the_top(self):
    self.assertEqual(set(family_room.NUMBERS), set('0123456789'))
    for night in (False, True):
      card = ElementTree.fromstring(family_room.svg([LINE], night, plays=True, year=2027))
      mask = card.find(SVG + 'mask')
      pens = [pen.attrib['d'] for pen in mask]
      # Four fat ones, and the same less fat inside of them.
      self.assertEqual(pens, [family_room.NUMBERS[one] for one in '2027'] * 2)
      self.assertEqual(card[-1].attrib['mask'], 'url(#%s)' % mask.attrib['id'])
      # Only what somebody drew draws itself: that is what is in a group (family-room.css).
      self.assertEqual(len(card.findall('.//%sg' % SVG)), 1)
    self.assertNotIn('mask', family_room.svg([LINE]))


if __name__ == '__main__':
  unittest.main()
