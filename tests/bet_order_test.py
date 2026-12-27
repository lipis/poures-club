"""The order of a bet's dinner and who pays what of its bill (main/bet_order.py)."""

import os
import sys
import unittest
from datetime import datetime
from datetime import timedelta

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
sys.path.insert(0, MAIN)

import bet_order
import bet_places
from bet_order import TWO

TSURU = bet_places.PLACES['tsuru']  # 98 € for the two and 48 € for every guest, with a sake each
SAKE, EDAMAME = 'Sake Sho Chiku Bai', 'Edamame'  # 9 € and 7 €
NOON = datetime(2026, 12, 27, 12)


class BetOrderTest(unittest.TestCase):
  def setUp(self):
    self.order, self.now = bet_order.Order(TSURU, ['7', 'x1'], []), NOON

  def later(self, minutes):
    self.now += timedelta(minutes=minutes)

  def put(self, who, what, many):
    """Whether it could be, with the order as it is after it."""
    changes = bet_order.put(self.order, who, what, many, self.now)
    self.order = self.order._replace(changes=self.order.changes if changes is None else changes)
    return changes is not None

  def add(self, who, name, price):
    changes = bet_order.add(self.order, who, name, price, self.now)
    self.order = self.order._replace(changes=self.order.changes if changes is None else changes)
    return changes is not None

  def many(self, what):
    return {line.what: line.many for line in bet_order.whole(self.order)}.get(what, 0)

  def test_it_starts_as_the_dinner_of_the_restaurant(self):
    for place in bet_places.PLACES.values():
      bill, share = bet_places.bill(place), bet_places.share(place)
      for guests in (0, 1, 8):
        order = bet_order.Order(place, ['x%d' % n for n in range(guests)], [])
        expected = {what: two + more * guests for two, more, what, _price in place.order}
        self.assertEqual(
          {line.what: line.many for line in bet_order.whole(order)},
          {what: many for what, many in expected.items() if many},
        )
        self.assertEqual(bet_order.total(order), bill + guests * share, place.name)
        lost, theirs, won = bet_order.pays(order, bet_order.total(order) * 100)
        self.assertEqual((lost, won), (bill * 100, 0), place.name)
        self.assertEqual(set(theirs.values()), {share * 100} if guests else set(), place.name)

  def test_a_guest_picks_what_they_drink_and_nothing_else(self):
    self.assertEqual(self.many(SAKE), 3)
    self.assertTrue(self.put('7', 'Asahi', 2))
    self.assertTrue(self.put('7', SAKE, 0))
    self.assertEqual((self.many(SAKE), self.many('Asahi')), (2, 2))
    has = {line.what: line.many for line in bet_order.drinks(self.order, '7') if line.many}
    self.assertEqual(has, {'Asahi': 2})
    for what, many in ((EDAMAME, 2), ('Whisky', 1), ('Asahi', -1), ('Asahi', bet_order.MOST + 1)):
      self.assertFalse(self.put('7', what, many), what)
    # The same tap again, because the signal was bad, is still the same two beers.
    self.assertTrue(self.put('7', 'Asahi', 2))
    self.assertEqual(self.many('Asahi'), 2)
    two, guests = bet_order.parts(self.order)
    self.assertEqual((two, guests), (98, {'7': 48 - 9 + 12, 'x1': 48}))

  def test_whoever_leaves_takes_their_drinks_along(self):
    self.put('7', 'Asahi', 5)
    self.order = self.order._replace(guests=['x1'])
    self.assertEqual((self.many('Asahi'), self.many(SAKE)), (0, 2))

  def test_the_two_change_everything(self):
    self.assertTrue(self.put(TWO, EDAMAME, 3))
    self.assertTrue(self.put(TWO, 'Kirin Ichiban', 2))  # theirs, not of the guests
    self.assertEqual((self.many(EDAMAME), self.many('Kirin Ichiban')), (3, 2))
    # The 14 € of what they added on the table is for all four, and the 12 € of the beers theirs.
    two, guests = bet_order.parts(self.order)
    self.assertAlmostEqual(two + sum(guests.values()), bet_order.total(self.order))
    self.assertEqual((round(two), round(guests['7'])), (98 + 7 + 12, 48 + 3))
    self.assertEqual(guests['7'], guests['x1'])
    self.assertTrue(self.put(TWO, EDAMAME, 0))
    self.assertEqual(self.many(EDAMAME), 0)

  def test_something_that_is_not_on_the_list(self):
    self.assertTrue(self.add(TWO, '  Black   Cod ', 24))
    self.assertTrue(self.add('7', 'Umeshu', 7))
    self.assertEqual((self.many('Black Cod'), self.many('Umeshu')), (1, 1))
    self.assertIn(('Black Cod', 24), [line[1:] for line in bet_order.dishes(self.order)])
    self.assertIn(('Umeshu', 7), [line[1:] for line in bet_order.drinks(self.order, '7')])
    self.assertNotIn('Umeshu', [line.what for line in bet_order.drinks(self.order, 'x1')])
    # Once more by its name is one more of it, on the list or not.
    self.assertTrue(self.add(TWO, 'black cod', 24))
    self.assertTrue(self.add('7', 'asahi', 9))
    self.assertEqual((self.many('Black Cod'), self.many('Asahi')), (2, 1))
    self.assertTrue(self.put(TWO, 'Black Cod', 0))
    self.assertNotIn('Black Cod', [line.what for line in bet_order.dishes(self.order)])
    for name, price in (('', 5), ('   ', 5), ('Gold', 0), ('Gold', bet_order.DEAREST + 1)):
      self.assertFalse(self.add(TWO, name, price), name)
    self.assertTrue(self.add(TWO, 'x' * 100, 5))
    self.assertEqual(self.many('x' * bet_order.LONGEST), 1)

  def test_nothing_is_saved_for_a_change_of_mind(self):
    self.put('7', 'Asahi', 4)
    self.put('7', 'Asahi', 0)
    self.assertEqual(self.order.changes, [])

  def test_what_comes_later_is_on_a_ticket_of_its_own(self):
    start = NOON + timedelta(hours=1)
    self.put('7', 'Asahi', 1)  # before it starts, so it is a part of the dinner
    self.assertEqual(len(bet_order.tickets(self.order, start)), 1)
    self.later(70)
    first = self.now
    self.put('7', 'Asahi', 2)
    self.later(1)
    self.put(TWO, EDAMAME, 2)  # right after it: the waiter gets them together
    self.later(1)
    second = self.now
    self.put('x1', 'Asahi', 1)  # they may have seen that one by now
    self.later(1)
    self.put('x1', 'Asahi', 2)
    newest, middle, dinner = bet_order.tickets(self.order, start)
    self.assertEqual(newest, (second, [(2, 'Asahi')]))
    self.assertEqual(middle, (first, [(1, 'Asahi'), (1, EDAMAME)]))
    self.assertIsNone(dinner[0])
    self.assertIn((1, 'Asahi'), dinner[1])
    self.assertIn((1, EDAMAME), dinner[1])
    # Whatever they don't want any more comes off the newest that has it.
    self.later(5)
    self.put('x1', 'Asahi', 0)
    self.put(TWO, EDAMAME, 0)
    middle, dinner = bet_order.tickets(self.order, start)
    self.assertEqual(middle, (first, [(1, 'Asahi')]))
    self.assertIn((1, 'Asahi'), dinner[1])
    self.assertNotIn(EDAMAME, [what for _many, what in dinner[1]])
    # Together they are always the whole order, and with no time there is only that.
    self.put(TWO, SAKE, 4)
    for when in (start, None):
      found = {}
      for _when, lines in bet_order.tickets(self.order, when):
        for many, what in lines:
          found[what] = found.get(what, 0) + many
      whole = {line.what: line.many for line in bet_order.whole(self.order)}
      self.assertEqual(found, whole)
    self.assertEqual(len(bet_order.tickets(self.order)), 1)

  def test_everybody_pays_as_much_of_the_bill_as_they_had(self):
    self.put('7', SAKE, 0)  # a guest who only has water
    self.put('7', 'Νερό', 1)
    lost, theirs, won = bet_order.pays(self.order, 18750)
    self.assertEqual((lost, theirs, won), (9850, {'7': 4100, 'x1': 4800}, 0))
    for cents in (1000, 9999, 12345, 19400, 33333, 100000):
      lost, theirs, won = bet_order.pays(self.order, cents)
      self.assertEqual(lost + sum(theirs.values()) + won, cents)
      self.assertTrue(all(part % 100 == 0 for part in theirs.values()), cents)
      self.assertLess(theirs['7'], theirs['x1'])
      self.assertLessEqual(lost, bet_places.LIMIT * 100)

  def test_whoever_lost_never_pays_more_than_the_limit(self):
    alone = self.order._replace(guests=[])
    self.assertEqual(bet_order.pays(alone, 9800), (9800, {}, 0))
    self.assertEqual(bet_order.pays(alone, 10000), (10000, {}, 0))
    self.assertEqual(bet_order.pays(alone, 13050), (10000, {}, 3050))
    # Four times as much as it says here: the guests pay theirs, and whoever won what is over.
    lost, theirs, won = bet_order.pays(self.order, 4 * 19400)
    self.assertEqual((lost, theirs, won), (10000, {'7': 19200, 'x1': 19200}, 29200))

  def test_with_nothing_left_on_the_order_everybody_pays_the_same(self):
    for line in bet_order.whole(self.order):
      for who in (TWO, '7', 'x1'):
        self.put(who, line.what, 0)
    self.assertEqual(bet_order.whole(self.order), [])
    self.assertEqual(bet_order.pays(self.order, 8000), (4000, {'7': 2000, 'x1': 2000}, 0))

  def test_the_tip_makes_the_total_round(self):
    self.assertEqual(
      [bet_order.with_tip(9800, tip) for tip in bet_order.TIPS], [11000, 12000, 13000]
    )
    self.assertEqual(bet_order.with_tip(10000, 10), 11000)  # round already
    self.assertEqual(bet_order.with_tip(10001, 10), 11500)
    for cents in (1000, 9850, 24260, 100000):
      for tip in bet_order.TIPS:
        total = bet_order.with_tip(cents, tip)
        self.assertEqual(total % (bet_order.ROUND * 100), 0)
        self.assertGreaterEqual(total * 100, cents * (100 + tip))
        self.assertLess(total - cents * (100 + tip) / 100, bet_order.ROUND * 100)


if __name__ == '__main__':
  unittest.main()
