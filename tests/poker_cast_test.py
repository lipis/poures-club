"""Tests for main/poker_cast.py: the characters of the Poker club, their drawings
(macro/persona.html) and the pictures of them for the links (og/personas.zip)."""

from collections import Counter
import io
import os
import re
import sys
import unittest
import zipfile

import jinja2
from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import flags  # noqa: E402
import poker_cast  # noqa: E402
import poker_hands  # noqa: E402

CAST = poker_cast.CAST


class PokerCastTest(unittest.TestCase):
  def test_nobody_is_like_another(self):
    for name in ('key', 'name', 'short', 'last', 'nick', 'called'):
      counted = Counter(getattr(persona, name) for persona in CAST)
      self.assertEqual([one for one, times in counted.items() if times > 1], [], name)
    # Two cards for each, and no pair of cards twice.
    self.assertEqual(len({frozenset(persona.hand.split()) for persona in CAST}), len(CAST))
    # Nor are any two drawn the same.
    self.assertEqual(len({persona.look for persona in CAST}), len(CAST))

  def test_three_from_every_country(self):
    self.assertEqual(set(poker_cast.COUNTRIES), {persona.flag for persona in CAST})
    for flag in poker_cast.COUNTRIES:
      self.assertIn(flag, flags.NAMES)
      self.assertEqual(len(poker_cast.of(flag)), 3, flag)
    # Enough of them for any table that we'll ever have, and none is from home.
    self.assertGreater(len(CAST), 50)
    self.assertNotIn('gr', poker_cast.COUNTRIES)

  def test_the_address_of_each(self):
    for persona in CAST:
      self.assertRegex(persona.key, r'^[a-z]+(-[a-z]+)+$')
      self.assertIs(poker_cast.BY_KEY[persona.key], persona)
    # Whatever the letters of the name.
    keys = {persona.short: persona.key for persona in CAST}
    self.assertEqual(keys['Björn Bluffqvist'], 'bjorn-bluffqvist')
    self.assertEqual(keys['Seán O’Fold'], 'sean-ofold')
    self.assertEqual(keys['Inês Fado'], 'ines-fado')

  def test_nobody_is_a_real_player(self):
    real = {word.lower() for name in poker_cast.COUNTRIES.values() for word in name.split()}
    for persona in CAST:
      self.assertNotIn(persona.last.lower(), real)
      self.assertNotIn(persona.short, poker_cast.COUNTRIES.values())

  def test_their_hands_are_cards(self):
    for persona in CAST:
      cards = persona.hand.split()
      self.assertEqual(len(set(cards)), 2, persona.short)
      for card in cards:
        self.assertIn(card, poker_hands.DECK)

  def test_all_of_them_can_be_drawn(self):
    env = jinja2.Environment(
      loader=jinja2.FileSystemLoader(os.path.join(ROOT, 'main', 'templates', 'macro')),
      line_statement_prefix='#',
      line_comment_prefix='##',
      undefined=jinja2.StrictUndefined,
      autoescape=True,
    )
    env.globals['_'] = lambda text, **values: text
    face = env.get_template('persona.html').module.face
    drawn = {persona.key: str(face(persona)) for persona in CAST}
    self.assertEqual(len(set(drawn.values())), len(CAST))
    # What they wear shows: a kind that nobody can draw would be as good as not there. Any
    # shades that it doesn't know are plain ones, and the rest of them stops at such a kind.
    for persona in CAST:
      for name in ('hat', 'eyes', 'wear'):
        if getattr(persona.look, name) not in ('', 'wayfarer'):
          odd = persona._replace(look=persona.look._replace(**{name: 'nothing'}))
          self.assertNotEqual(str(face(odd)), drawn[persona.key], (persona.short, name))
    for key, svg in drawn.items():
      self.assertNotRegex(svg, '<circle|None', key)

  def test_the_pictures_for_their_links(self):
    path = os.path.join(ROOT, 'main', 'og', 'personas.zip')
    with zipfile.ZipFile(path) as pictures:
      self.assertEqual(set(pictures.namelist()), {persona.key + '.webp' for persona in CAST})
      for name in pictures.namelist():
        self.assertEqual(Image.open(io.BytesIO(pictures.read(name))).size, (400, 400), name)
    self.assertLess(os.path.getsize(path), 1000 * 1000)

  def test_a_name_is_as_it_is_in_every_language(self):
    for persona in CAST:
      self.assertFalse(re.search('[α-ωΑ-Ω]', persona.name + persona.called + persona.legend))


if __name__ == '__main__':
  unittest.main()
