"""Tests for the career of a persona and the hand it holds (poker_career.py):

python tests/poker_career_test.py
"""

from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from poker_stats_test import bust, cash, freezeout, money, night  # noqa: E402

import poker_career  # noqa: E402
import poker_hands  # noqa: E402
import poker_tour as tour  # noqa: E402

START = datetime(2026, 1, 1, 21)


def careers(nights, days=None, now=None, members=(1, 2, 3, 4, 5)):
  """nights: one on each of these days of the year, in their order."""
  days = days or range(len(nights))
  for day, night_db in zip(days, nights):
    night_db.starts_at = START + timedelta(days=day)
  per_night = tour.run_elo(
    [
      (
        night_db.key.id(),
        [ids for place, ids in tour.standings(night_db.actions, night_db.deal) if place],
        {player['id']: not player['user'] for player in night_db.players},
      )
      for night_db in nights
      if night_db.tournament
    ]
  )[1]
  return poker_career.careers(nights, per_night, set(members), START + timedelta(days=now or 100))


def won(number, *order):
  """A tournament that finished in this order, the winner first."""
  return freezeout(number, ['u%d' % one if one else 'g1' for one in reversed(order)])


class CareerTest(unittest.TestCase):
  def test_the_places(self):
    found = careers([won(1, 1, 2, 3, 0), won(2, 1, 3, 2), cash(3, {'u4': (1000, 0)}), won(4, 2, 1)])
    self.assertEqual(sorted(found), [1, 2, 3])  # no guests, and a cash game isn't one
    self.assertEqual([found[one].podium for one in (1, 2, 3)], [(2, 1, 0), (1, 1, 1), (0, 1, 1)])
    self.assertEqual([found[one].played for one in (1, 2, 3)], [3, 3, 2])
    self.assertEqual([found[one].best for one in (1, 2, 3)], [1, 1, 2])

  def test_somebody_who_left_is_in_no_ranking(self):
    nights = [won(1, 1, 2, 3)]
    found = careers(nights, members=(2, 3))
    self.assertEqual(sorted(found), [2, 3])
    self.assertEqual((found[2].rank, found[2].podium), (1, (0, 1, 0)))

  def test_the_highest_and_the_days_at_the_top(self):
    # One is first for ten days, and then two until today.
    found = careers([won(1, 1, 2, 3), won(2, 2, 3, 1)], days=[0, 10], now=12.5)
    self.assertEqual((found[1].rank, found[1].days), (1, 10))
    self.assertEqual((found[2].rank, found[2].days), (1, 3))
    self.assertEqual((found[3].rank, found[3].days), (3, 0))
    self.assertEqual(found[1].elo, 1500 + tour.K / 2)
    self.assertGreater(found[2].elo, 1500)
    # Whoever only ever lost never had the 1500 they started from.
    self.assertLess(careers([won(1, 1, 2)])[2].elo, 1500)

  def test_a_deal_is_a_first_place_for_all_of_them(self):
    actions = [money(tour.IN, 'u%d' % one, 2000, times=1) for one in (1, 2, 3)] + [bust('u3')]
    night_db = night(1, 'freezeout', ['u1', 'u2', 'u3'], actions, deal={'u1': 3000, 'u2': 3000})
    found = careers([night_db])
    self.assertEqual([found[one].podium for one in (1, 2, 3)], [(1, 0, 0), (1, 0, 0), (0, 0, 1)])

  def test_nobody_won_the_one_that_closed_by_itself(self):
    actions = [money(tour.IN, 'u%d' % one, 2000, times=1) for one in (1, 2, 3)] + [bust('u3')]
    night_db = night(1, 'freezeout', ['u1', 'u2', 'u3'], actions, deal={'u1': 3000, 'u2': 3000})
    night_db.forgotten = True
    found = careers([night_db])
    self.assertEqual([found[one].podium for one in (1, 2, 3)], [(0, 0, 0), (0, 0, 0), (0, 0, 1)])
    self.assertEqual((found[1].played, found[1].best, found[1].results), (1, None, []))

  def test_the_table_of_all_time(self):
    found = careers([won(1, 1, 2, 3), won(2, 2, 3, 1), won(3, 4, 2, 5)])
    order = sorted(found, key=lambda one: poker_career.greatness(found[one]))
    self.assertEqual([found[one].podium for one in order[:3]], [(1, 2, 0), (1, 0, 1), (1, 0, 0)])
    self.assertEqual(order[-1], 5)


class HandTest(unittest.TestCase):
  def results(self, *places, suits='shdc'):
    results = [poker_career.Result(place, list(suits)) for place in places]
    return poker_career.Career(len(places), (0, 0, 0), 1, 1500, 1, 0, results)

  def cards(self, hand):
    return [card.face and card.face.rank + (card.face.suit or '?')[0] for card in hand.board]

  def test_before_the_first_tournament(self):
    for career in (None, self.results()):
      hand = poker_career.hand('As Ah', career)
      self.assertEqual((hand.name, hand.waits), ('Ζευγάρι άσοι', 5))
      self.assertEqual([card.face for card in hand.board], [None] * 5)
      self.assertEqual([card.used for card in hand.own], [True, True])
    self.assertEqual(poker_career.hand('7d 3c').name, 'Ψηλό φύλλο, εφτάρι')

  def test_a_place_is_a_card(self):
    hand = poker_career.hand('7d 3c', self.results(1, 2, 3, 4, 5))
    self.assertEqual(self.cards(hand), ['As', 'Ks', 'Qs', 'Js', '10s'])
    self.assertEqual([card.place for card in hand.board], [1, 2, 3, 4, 5])
    self.assertEqual((hand.name, hand.waits), ('Φλος ρουαγιάλ', 0))
    self.assertEqual([card.used for card in hand.own + hand.board], [False] * 2 + [True] * 5)
    # The lowest card is for the last ones of a big table.
    self.assertEqual(
      self.cards(poker_career.hand('7d 3c', self.results(13, 14, 40)))[:3], ['2s', '2h', '2d']
    )

  def test_the_oldest_leaves_for_the_newest(self):
    hand = poker_career.hand('7d 3c', self.results(1, 6, 6, 5, 4, 3))
    self.assertEqual(self.cards(hand), ['9s', '9h', '10s', 'Js', 'Qs'])
    self.assertEqual(hand.name, 'Ζευγάρι εννιάρια')

  def test_no_card_is_there_twice(self):
    hand = poker_career.hand('As Kh', self.results(1, 1, 2))
    self.assertEqual(self.cards(hand), ['Ah', 'Ad', 'Ks', None, None])
    self.assertEqual((hand.name, hand.waits), ('Φουλ, άσοι και ρηγάδες', 2))
    # A card stays the same when another one leaves.
    long = poker_career.hand('As Kh', self.results(1, 1, 2, 9, 8, 7))
    self.assertEqual(self.cards(long)[:2], ['Ad', 'Ks'])

  def test_a_fifth_ace(self):
    hand = poker_career.hand('As Kh', self.results(1, 1, 1, 1, 2))
    self.assertEqual(self.cards(hand), ['Ah', 'Ad', 'Ac', 'A?', 'Ks'])
    self.assertEqual(hand.name, 'Καρέ άσοι')
    self.assertFalse(hand.board[3].used)

  def test_the_better_one(self):
    three = poker_career.hand('As Ah', self.results(1))
    pair = poker_career.hand('Ks Kh', self.results(9))
    self.assertGreater(three.worth, pair.worth)

  def test_luck_is_the_same_every_time(self):
    self.assertEqual(poker_career._suits(7, 1), poker_career._suits(7, 1))
    self.assertEqual(sorted(poker_career._suits(7, 1)), ['c', 'd', 'h', 's'])
    first = {poker_career._suits(number, 1)[0] for number in range(40)}
    self.assertEqual(len(first), 4)


class BestTest(unittest.TestCase):
  def test_the_best_five_of_seven(self):
    for cards, best, name in (
      ('2c 3c 4c 5d Ah 9s 9h', '5d 4c 3c 2c Ah', 'Κέντα'),
      ('9s 9c As Ah Ad Kd Kh', 'As Ah Ad Kh Kd', 'Φουλ, άσοι και ρηγάδες'),
      ('As 2s 2h Ad', 'As Ad 2s 2h', 'Δύο ζευγάρια, άσοι και δυάρια'),
      ('Ks 10d', 'Ks 10d', 'Ψηλό φύλλο, ρήγας'),
      ('Js Jd', 'Js Jd', 'Ζευγάρι βαλέδες'),
    ):
      found = poker_hands.best(cards.split())
      self.assertEqual((found, poker_hands.name(found)), (best.split(), name))


if __name__ == '__main__':
  unittest.main()
