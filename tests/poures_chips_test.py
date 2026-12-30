"""Tests for main/poures_chips.py: the club's own chips, and the files that go with them.
Their page is in app_test.py."""

import os
import re
import sys
import unittest
import zipfile
from urllib.parse import urlsplit

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import house_rules  # noqa: E402
import i18n  # noqa: E402
import poker_tour  # noqa: E402
import poures_chips  # noqa: E402

DRAWINGS = os.path.join(ROOT, 'main', 'static', 'img', 'chips')
STYLE = os.path.join(ROOT, 'main', 'static', 'src', 'style', 'poures-chips.css')
PRINT = os.path.join(ROOT, 'docs', 'chips', 'print')


class PouresChipsTest(unittest.TestCase):
  def test_they_are_the_ones_we_play_with(self):
    self.assertEqual(list(poures_chips.FLAVOURS), poker_tour.CHIPS)
    self.assertEqual(list(poures_chips.CASE), poker_tour.CHIPS)
    self.assertEqual(sum(poures_chips.CASE.values()), 300)

  def test_the_case_is_enough_for_so_many(self):
    # One more and somebody would have no small ones, whatever they start with.
    for stack in poker_tour.STACKS:
      needs = dict(poker_tour.chips_for(stack))
      seats = min(poures_chips.CASE[chip] // count for chip, count in needs.items())
      self.assertEqual(seats, poures_chips.PLAYERS, stack)

  def test_every_chip_has_its_drawings_and_its_files(self):
    for chip in poures_chips.CASE:
      for name in ('%d.svg', '%d-puree.svg', '%d-small.svg'):
        with open(os.path.join(DRAWINGS, name % chip), encoding='utf-8') as file:
          self.assertIn('viewBox="-19.5 -19.5 39.0 39.0"', file.read())
      # Four turns of it, each twice as wide as tall, for the piles.
      with open(os.path.join(DRAWINGS, '%d-lying.svg' % chip), encoding='utf-8') as file:
        self.assertIn('viewBox="0 0 39 78.0"', file.read())
      for name in ('%d.3mf', '%d-weighted.3mf'):
        with zipfile.ZipFile(os.path.join(PRINT, name % chip)) as file:
          parts = file.read('Metadata/Slic3r_PE_model.config').decode()
        # A filament for each colour, and never more than the four a printer at home takes.
        filaments = re.findall('key="extruder" value="(.)"', parts)
        self.assertEqual(filaments, list('1234')[: len(filaments)])
        self.assertGreater(len(filaments), 2)
    for stack in poker_tour.STACKS:
      self.assertTrue(os.path.exists(os.path.join(DRAWINGS, 'stack-%d.webp' % stack)), stack)

  def test_every_chip_has_its_colours_on_every_page(self):
    with open(STYLE, encoding='utf-8') as file:
      style = file.read()
    for chip in poker_tour.CHIPS:
      look = style.split('.chip-%d {' % chip)[1].split('}')[0]
      self.assertEqual(
        re.findall(r"url\('/p/img/chips/([^']+)'\)", look),
        ['%d-small.svg' % chip, '%d-lying.svg' % chip],
      )

  def test_what_is_missing_has_a_shop_and_its_words(self):
    self.assertEqual(
      [thing.key for thing in poures_chips.MISSING], [key for key, _ in house_rules.SUPPLIES]
    )
    for thing in poures_chips.MISSING:
      for shop in filter(None, (thing.shop, thing.other)):
        self.assertEqual(urlsplit(shop.url).scheme, 'https')
        self.assertGreater(shop.euros, 0)
    words = list(poures_chips.FLAVOURS.values())
    words += [word for thing in poures_chips.MISSING for word in (thing.what, thing.why)]
    self.assertEqual([word for word in words if word not in i18n.EN], [])


if __name__ == '__main__':
  unittest.main()
