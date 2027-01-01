"""Tests for main/poker_cast.py: the characters of the Poker club and their drawings
(macro/persona.html)."""

from collections import Counter
from datetime import datetime
from datetime import timedelta
import os
import re
import sys
import unittest

import jinja2

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import flags  # noqa: E402
import poker_cast  # noqa: E402
import poker_heroes  # noqa: E402
import poker_hands  # noqa: E402
import poker_promo  # noqa: E402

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

  def macro(self, name):
    """One that draws them."""
    env = jinja2.Environment(
      loader=jinja2.FileSystemLoader(os.path.join(ROOT, 'main', 'templates')),
      line_statement_prefix='#',
      line_comment_prefix='##',
      undefined=jinja2.StrictUndefined,
      autoescape=True,
    )
    env.globals['_'] = lambda text, **values: text
    return getattr(env.get_template('macro/persona.html').module, name)

  def test_each_of_them_is_a_hero(self):
    heroes = poker_heroes.HEROES
    self.assertEqual({persona.key: persona.hero for persona in CAST}, heroes)
    for name in ('name', 'power'):
      self.assertEqual(len({getattr(hero, name) for hero in heroes.values()}), len(CAST), name)
    for key, hero in heroes.items():
      self.assertIn(hero.part('mask').kind, poker_heroes.MASKS, key)
      self.assertIn(hero.part('suit').kind, poker_heroes.SUITS, key)
      self.assertTrue(hero.sign or len(hero.emblem) <= 2, key)
      # A plate at the table has no room for more, and there is no money in any of it.
      self.assertLessEqual(len(hero.name), 16, key)
      self.assertLessEqual(len(hero.power), 60, key)
      self.assertNotRegex(hero.name + hero.power, r'[€$£]|[α-ωΑ-Ω]', key)
      self.assertNotIn(hero.name, {persona.nick for persona in CAST})
      self.assertRegex(hero.handle, '^@[a-z0-9]{6,15}$')
    # Every kind of mask and of suit is on somebody, or nobody needs it.
    worn = {hero.part(name).kind for hero in heroes.values() for name in ('mask', 'suit')}
    self.assertEqual(worn, {*poker_heroes.MASKS, *poker_heroes.SUITS})

  def test_all_of_the_heroes_can_be_drawn(self):
    face = self.macro('face')
    drawn = {persona.key: str(face(persona)) for persona in CAST}
    self.assertEqual(len(set(drawn.values())), len(CAST))
    for key, svg in drawn.items():
      self.assertNotRegex(svg, '<circle|None', key)
      self.assertIn('is-hero', svg)

  def test_all_of_them_can_be_drawn(self):
    civil = self.macro('civil')
    drawn = {persona.key: str(civil(persona)) for persona in CAST}
    self.assertEqual(len(set(drawn.values())), len(CAST))
    # What they wear shows: a kind that nobody can draw would be as good as not there. Any
    # shades that it doesn't know are plain ones, and the rest of them stops at such a kind.
    for persona in CAST:
      for name in ('hat', 'eyes', 'wear'):
        if getattr(persona.look, name) not in ('', 'wayfarer'):
          odd = persona._replace(look=persona.look._replace(**{name: 'nothing'}))
          self.assertNotEqual(str(civil(odd)), drawn[persona.key], (persona.short, name))
    for key, svg in drawn.items():
      self.assertNotRegex(svg, '<circle|None', key)

  def test_all_of_them_have_something_to_say_before_a_night(self):
    self.assertEqual(set(poker_promo.CHIRPS), set(poker_cast.BY_KEY))
    said = [*poker_promo.CHIRPS.values(), *poker_promo.RUMOURS, *dict(poker_promo.SELFIES).values()]
    self.assertEqual(len(set(said)), len(said))
    # On a small screen there is no room for more, and no money in any of it.
    for text in said:
      self.assertLessEqual(len(text), 80, text)
      self.assertNotRegex(text, r'[€$]|[α-ωΑ-Ω]', text)
    for paper in poker_promo.PAPERS:
      self.assertNotRegex(' '.join(paper), r'[€$]|[α-ωΑ-Ω]')

  def test_what_is_said_of_the_places(self):
    said = [*(words for words, _who in poker_promo.REVIEWS), *poker_promo.RUINS]
    self.assertEqual(len(set(said)), len(said))
    for text in (*said, *(who for _words, who in poker_promo.REVIEWS)):
      self.assertLessEqual(len(text), 56, text)
      self.assertNotRegex(text, r'[€$]|[α-ωΑ-Ω]', text)

  def test_the_hours_of_a_night(self):
    midnight = datetime(2026, 12, 31, 22)
    starts = midnight + timedelta(hours=1)
    hours = poker_promo.hours(midnight, starts)
    self.assertEqual([hour.at for hour in hours], sorted(hour.at for hour in hours))
    self.assertEqual([hour.at for hour in hours if hour.big], [starts])
    # When it begins on TV is one more line, for whoever has it there.
    opens = midnight - timedelta(hours=1)
    first, *rest = poker_promo.hours(midnight, starts, opens)
    self.assertEqual((first.at, rest), (opens, hours))

  def test_a_name_is_as_it_is_in_every_language(self):
    for persona in CAST:
      self.assertFalse(re.search('[α-ωΑ-Ω]', persona.name + persona.called + persona.legend))


if __name__ == '__main__':
  unittest.main()
