"""Tests for main/poker_home.py: the house of a poker place, as it is drawn."""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import house_rules  # noqa: E402
import poker_home  # noqa: E402
import poker_turf  # noqa: E402


def house(user_id=1, rules=(), fire=False, balcony=False, kids=False, area='jersey', **has):
  return SimpleNamespace(
    user=SimpleNamespace(key=SimpleNamespace(id=lambda: user_id)),
    rules=house_rules.rules({'rules': list(rules)}),
    supplies=house_rules.supplies(has),
    fire=fire,
    balcony=balcony,
    kids=kids,
    area=poker_turf.BY_KEY[area],
  )


class PokerHomeTest(unittest.TestCase):
  def test_what_is_said_of_a_place_is_in_its_house(self):
    # A thing that nobody has said anything about yet is there, and it is always somewhere.
    self.assertEqual(poker_home.look(house()).holds, {'deck', 'chips', 'mat', 'jersey'})
    said = house(
      rules=['pets-cat', 'noise-ten'],
      fire=True,
      balcony=True,
      kids=True,
      area='brooklyn',
      deck='kem',
      chips=False,
    )
    # A rule with its topic, for the parts that are the same whatever it says.
    self.assertEqual(
      poker_home.look(said).holds,
      {'pets', 'pets-cat', 'noise', 'noise-ten', 'deck', 'mat'}
      | {'fire', 'balcony', 'kids', 'brooklyn'},
    )

  def test_every_place_is_built_its_own_way_and_stays_like_that(self):
    looks = [poker_home.look(house(n)) for n in range(200)]
    self.assertEqual({look.kind for look in looks}, set(poker_home.KINDS))
    self.assertEqual({look.coat for look in looks}, set(poker_home.COATS))
    for look in looks:
      self.assertEqual(look.chimney, poker_home.CHIMNEYS[look.kind])
      self.assertEqual(look.tiles, poker_home.TILES[look.kind])
    changed = house(7, rules=['late-wait'], fire=True)
    self.assertEqual(poker_home.look(changed).kind, looks[7].kind)

  def test_a_part_is_there_for_what_holds(self):
    for when, holds, there in (
      ('fire', {'fire'}, True),
      ('fire', {'mat'}, False),
      ('!fire', {'mat'}, True),
      ('!fire', {'fire'}, False),
      ('pets-cat !fire', {'pets-cat'}, True),
      ('pets-cat !fire', {'pets-cat', 'fire'}, False),
      ('pets-cat fire', {'pets-cat'}, False),
    ):
      self.assertEqual(poker_home.shows(when, holds), there, (when, holds))

  def test_whoever_lives_there_sits_in_the_middle(self):
    people = [{'id': 'u%d' % n} for n in range(1, 15)]
    seats = poker_home.seats(people[:3], house(3))
    self.assertEqual([who['id'] for _seat, who in seats], ['u3', 'u1', 'u2'])
    self.assertEqual([seat for seat, _who in seats], list(poker_home.CHAIRS[:3]))
    self.assertEqual(seats[0][0].x, 160.5)
    self.assertEqual(poker_home.seats([], house()), [])
    # As they come when it isn't one of them, and as many as there is room for.
    seats = poker_home.seats(people, house(99))
    self.assertEqual([who['id'] for _seat, who in seats], ['u%d' % n for n in range(1, 11)])
    self.assertEqual([seat for seat, _who in seats], list(poker_home.SEATS))
    self.assertEqual(len(set(poker_home.SEATS)), len(poker_home.SEATS))


if __name__ == '__main__':
  unittest.main()
