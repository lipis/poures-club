"""Tests for main/poker_hands.py: what five cards are worth, their names and the
weak hands a place starts with."""

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import poker_hands  # noqa: E402

# The best of each kind first, and two of a kind the better one first.
RANKED = (
  ('As Ks Qs Js 10s', 'Φλος ρουαγιάλ'),
  ('Kh Qh Jh 10h 9h', 'Κέντα χρώμα'),
  ('5c 4c 3c 2c Ac', 'Κέντα χρώμα'),
  ('9s 9h 9d 9c Ks', 'Καρέ εννιάρια'),
  ('9s 9h 9d 9c 2s', 'Καρέ εννιάρια'),
  ('Ks Kh Kd 2s 2c', 'Φουλ, ρηγάδες και δυάρια'),
  ('2s 2h 2d As Ac', 'Φουλ, δυάρια και άσοι'),
  ('Ad Jd 8d 4d 2d', 'Χρώμα'),
  ('As Kd Qh Jc 10s', 'Κέντα'),
  ('5s 4d 3h 2c As', 'Κέντα'),
  ('Qs Qh Qd 7s 2c', 'Τρεις ντάμες'),
  ('10s 10h 10d As Kc', 'Τρία δεκάρια'),
  ('Js Jh 4s 4c Ad', 'Δύο ζευγάρια, βαλέδες και τεσσάρια'),
  ('10s 10h 9s 9c Ad', 'Δύο ζευγάρια, δεκάρια και εννιάρια'),
  ('As Ah 7d 5c 2s', 'Ζευγάρι άσοι'),
  ('2s 2h Ad Kc Qs', 'Ζευγάρι δυάρια'),
  ('Qs 9h 7d 5c 2s', 'Ψηλό φύλλο, ντάμα'),
  ('7s 6h 5d 4c 2s', 'Ψηλό φύλλο, εφτάρι'),
  ('7s 5h 4d 3c 2s', 'Ψηλό φύλλο, εφτάρι'),
)


class PokerHandsTest(unittest.TestCase):
  def test_the_deck(self):
    self.assertEqual(len(set(poker_hands.DECK)), 52)
    self.assertEqual(poker_hands.DECK[:5], ('As', 'Ah', 'Ad', 'Ac', 'Ks'))
    face = poker_hands.face('10h')
    self.assertEqual((face.rank, face.suit, face.red), ('10', 'heart', True))
    self.assertEqual(face.name, '10 κούπα')
    self.assertFalse(poker_hands.face('7c').red)

  def test_every_kind_of_hand_in_its_order(self):
    hands = [cards.split() for cards, _name in RANKED]
    shuffled = [random.Random(n).sample(cards, 5) for n, cards in enumerate(hands)]
    self.assertEqual([poker_hands.name(cards) for cards in shuffled], [name for _, name in RANKED])
    self.assertEqual(sorted(shuffled, key=poker_hands.worth, reverse=True), shuffled)
    # Laid on the table the way they are written above.
    self.assertEqual([poker_hands.in_order(cards) for cards in shuffled], hands)

  def test_the_suits_are_worth_the_same(self):
    self.assertEqual(
      poker_hands.worth('As Ah 7d 5c 2s'.split()), poker_hands.worth('Ad Ac 7h 5s 2d'.split())
    )

  def test_swapping_a_card(self):
    self.assertEqual(
      poker_hands.swapped('7s 6h 5d 4c 2s'.split(), '7s', '2h'), '2s 2h 6h 5d 4c'.split()
    )

  def test_a_place_starts_with_nothing(self):
    for seed in range(40):
      rng = random.Random(seed)
      free = list(poker_hands.DECK)
      for place in range(10):
        cards = poker_hands.weak(free, rng)
        self.assertEqual(len(set(cards)), 5)
        self.assertLessEqual(set(cards), set(free))
        # Nobody starts with a pair before the deck is nearly out.
        if place < 8:
          self.assertEqual(poker_hands.worth(cards)[0], poker_hands.HIGH, cards)
        # The good cards wait in the deck.
        if place < 4:
          self.assertEqual(cards[0][:-1], '7')
        free = [card for card in free if card not in cards]
      self.assertIsNone(poker_hands.weak(free, rng))


if __name__ == '__main__':
  unittest.main()
