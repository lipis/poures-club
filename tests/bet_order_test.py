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

TSURU = bet_places.PLACES['tsuru']  # the food is 82 € for two and 39 € for one more
SAKE, SODA, NIGIRI, DUBAO = 'Sake Sho Chiku Bai', 'Αναψυκτικό', 'Nigiri Shrimp', 'Dubao'
NOON = datetime(2026, 12, 27, 12)
START = NOON + timedelta(hours=8)


class BetOrderTest(unittest.TestCase):
  def setUp(self):
    people = {'1': None, '2': None, '7': NOON, 'x1': NOON}
    self.order, self.now = bet_order.Order(TSURU, people, [], START), NOON

  def later(self, minutes):
    self.now += timedelta(minutes=minutes)

  def saved(self, changes):
    """Whether it could be, with the order as it is after it."""
    if changes is not None:
      self.order = self.order._replace(changes=changes)
    return changes is not None

  def pick(self, who, kind):
    return self.saved(bet_order.pick(self.order.changes, who, kind, self.now))

  def put(self, who, what, many):
    return self.saved(bet_order.put(self.order, who, what, many, self.now))

  def add(self, name, price):
    return self.saved(bet_order.add(self.order, name, price, self.now))

  def many(self, what):
    return {line.what: line.many for line in bet_order.whole(self.order)}.get(what, 0)

  def test_the_food_is_for_as_many_as_come(self):
    for place in bet_places.PLACES.values():
      for people in range(2, 11):
        order = bet_order.Order(place, dict.fromkeys(map(str, range(people))), [])
        pairs, one = divmod(people, 2)
        expected = {what: two * pairs + more * one for two, more, what, _price in place.order}
        soda, price = place.drinks[2]
        found = {line.what: line.many for line in bet_order.whole(order)}
        self.assertEqual(found.pop(soda), people)  # until they say what they drink
        self.assertEqual(found, {what: many for what, many in expected.items() if many})
        # It costs close to the same for each, however many they are.
        each = bet_order.total(order) / people - price
        self.assertAlmostEqual(each, bet_places.bill(place) / 2 - place.drinks[0][1], delta=3)

  def test_everybody_says_what_they_drink(self):
    self.assertEqual((self.many(SODA), self.many(SAKE)), (4, 0))
    self.assertIsNone(bet_order.glass(self.order, '1'))
    self.assertTrue(self.pick('1', 'wine'))
    self.assertTrue(self.pick('7', 'beer'))
    self.assertEqual((self.many(SODA), self.many(SAKE), self.many('Asahi')), (2, 1, 1))
    self.assertEqual(bet_order.glass(self.order, '7'), 'beer')
    # Another one takes its place, and the same tap again is still the same glass.
    self.assertTrue(self.pick('7', 'wine'))
    self.assertFalse(self.pick('7', 'wine'))
    self.assertEqual((self.many(SODA), self.many(SAKE), self.many('Asahi')), (2, 2, 0))
    self.assertEqual(len(self.order.changes), 2)
    # Whoever may still come has said it already.
    self.assertTrue(self.pick('9', 'wine'))
    self.assertEqual(self.many(SAKE), 2)
    self.order.people['9'] = NOON
    self.assertEqual((self.many(SODA), self.many(SAKE)), (2, 3))
    # Whoever can't come takes their glass along.
    del self.order.people['9'], self.order.people['7']
    self.assertEqual((self.many(SODA), self.many(SAKE)), (2, 1))

  def test_one_more_at_the_table(self):
    self.pick('7', 'beer')
    self.now = START
    self.later(30)
    self.assertTrue(self.put('7', 'beer', 2))
    self.assertTrue(self.put('7', 'wine', 1))
    self.assertEqual([drink.many for drink in bet_order.drinks(self.order, '7')], [1, 2, 0])
    self.assertEqual(bet_order.glass(self.order, '7'), 'wine')
    # The same tap again, because the signal was bad, is still the same two beers.
    self.assertTrue(self.put('7', 'beer', 2))
    self.assertEqual(self.many('Asahi'), 2)
    self.assertTrue(self.put('7', 'wine', 0))
    self.assertEqual(bet_order.glass(self.order, '7'), 'beer')
    # Whoever never said has the one with no alcohol, and still does with a beer on top.
    self.assertTrue(self.put('x1', 'beer', 1))
    self.assertEqual([drink.many for drink in bet_order.drinks(self.order, 'x1')], [0, 1, 1])
    for who, what, many in (
      ('7', DUBAO, 2),
      ('7', 'whisky', 1),
      ('7', 'beer', -1),
      ('7', 'beer', bet_order.MOST + 1),
      ('9', 'beer', 1),
      (TWO, 'beer', 1),
    ):
      self.assertFalse(self.put(who, what, many), (who, what, many))

  def test_on_another_day_everybody_starts_with_one_again(self):
    self.pick('1', 'wine')
    self.pick('7', 'beer')
    self.now = START
    self.put('7', 'beer', 3)
    self.put('7', 'wine', 1)
    self.put(TWO, DUBAO, 1)
    self.saved(bet_order.one_each(self.order.changes))
    self.assertEqual([bet_order.glass(self.order, who) for who in ('1', '7')], ['wine', 'wine'])
    self.assertEqual((self.many(SAKE), self.many('Asahi'), self.many(SODA)), (2, 0, 2))
    self.assertEqual(self.many(DUBAO), 1)

  def test_the_two_change_the_dishes(self):
    self.assertEqual((self.many(NIGIRI), self.many(DUBAO)), (4, 2))
    self.assertTrue(self.put(TWO, NIGIRI, 6))
    self.assertTrue(self.put(TWO, DUBAO, 0))
    self.assertEqual((self.many(NIGIRI), self.many(DUBAO)), (6, 0))
    # It's for everybody, so everybody puts as much of it: 164 € and 6 more, 20 less.
    parts = bet_order.parts(self.order)
    self.assertEqual(set(parts.values()), {150 / 4 + 3})
    self.assertEqual(sum(parts.values()), bet_order.total(self.order))
    # It stays so many more or fewer than what the table gets, whoever else comes.
    self.order.people.update(x2=NOON, x3=NOON)
    self.assertEqual((self.many(NIGIRI), self.many(DUBAO)), (8, 1))

  def test_something_that_is_not_on_the_list(self):
    self.assertTrue(self.add('  Black   Cod ', 24))
    self.assertEqual(self.many('Black Cod'), 1)
    self.assertIn(('Black Cod', 24), [line[1:] for line in bet_order.dishes(self.order)])
    # Once more by its name is one more of it, on the list or not.
    self.assertTrue(self.add('black cod', 24))
    self.assertTrue(self.add('dubao', 9))
    self.assertEqual((self.many('Black Cod'), self.many(DUBAO)), (2, 3))
    self.assertTrue(self.put(TWO, 'Black Cod', 0))
    self.assertNotIn('Black Cod', [line.what for line in bet_order.dishes(self.order)])
    for name, price in (('', 5), ('   ', 5), ('Gold', 0), ('Gold', bet_order.DEAREST + 1)):
      self.assertFalse(self.add(name, price), name)
    self.assertTrue(self.add('x' * 100, 5))
    self.assertEqual(self.many('x' * bet_order.LONGEST), 1)

  def test_nothing_is_saved_for_a_change_of_mind(self):
    self.put(TWO, DUBAO, 4)
    self.put(TWO, DUBAO, 2)
    self.assertEqual(self.order.changes, [])

  def test_what_was_saved_when_there_were_more_drinks_counts_for_nothing(self):
    self.order = self.order._replace(
      changes=[
        {'who': '7', 'what': 'Kirin Ichiban', 'n': 2, 'at': '2026-12-27T10:00'},
        {'who': '7', 'what': 'Umeshu', 'n': 1, 'at': '2026-12-27T10:00', 'price': 7},
        {'who': TWO, 'what': 'Edamame', 'n': -1, 'at': '2026-12-27T10:00'},
      ]
    )
    plain = self.order._replace(changes=[])
    self.assertEqual(bet_order.whole(self.order), bet_order.whole(plain))
    self.assertEqual(bet_order.parts(self.order), bet_order.parts(plain))

  def test_what_comes_later_is_on_a_ticket_of_its_own(self):
    self.pick('7', 'beer')  # before it starts, so it is a part of the dinner
    self.assertEqual([when for when, _lines in bet_order.tickets(self.order)], [None])
    self.now = START
    self.later(10)
    first = self.now
    self.put('7', 'beer', 2)
    self.later(1)
    self.put(TWO, DUBAO, 3)  # right after it: the waiter gets them together
    self.later(1)
    second = self.now
    self.put('x1', 'beer', 1)  # they may have seen that one by now
    self.later(1)
    self.put('x1', 'beer', 2)
    newest, middle, dinner = bet_order.tickets(self.order)
    self.assertEqual(newest, (second, [(2, 'Asahi')]))
    self.assertEqual(middle, (first, [(1, 'Asahi'), (1, DUBAO)]))
    self.assertIsNone(dinner[0])
    self.assertIn((1, 'Asahi'), dinner[1])
    self.assertIn((2, DUBAO), dinner[1])
    self.assertIn((3, SODA), dinner[1])
    # Whatever they don't want any more comes off the newest that has it.
    self.later(5)
    self.put('x1', 'beer', 0)
    self.put(TWO, DUBAO, 0)
    middle, dinner = bet_order.tickets(self.order)
    self.assertEqual(middle, (first, [(1, 'Asahi')]))
    self.assertIn((1, 'Asahi'), dinner[1])
    self.assertNotIn(DUBAO, [what for _many, what in dinner[1]])
    # Together they are always the whole order, and with no time there is only that.
    self.put('1', 'wine', 4)
    for order in (self.order, self.order._replace(start=None)):
      found = {}
      for _when, lines in bet_order.tickets(order):
        for many, what in lines:
          found[what] = found.get(what, 0) + many
      whole = {line.what: line.many for line in bet_order.whole(self.order)}
      self.assertEqual(found, whole)
    self.assertEqual(len(bet_order.tickets(self.order._replace(start=None))), 1)

  def test_whoever_comes_late_gets_a_dinner_for_one(self):
    late = START + timedelta(minutes=40)
    before = bet_order.total(self.order)
    self.order.people['x2'] = late
    self.now = late
    self.pick('x2', 'wine')
    self.assertEqual(bet_order.total(self.order), before + 39 + 9)
    newest, dinner = bet_order.tickets(self.order)
    self.assertEqual(newest[0], late)
    self.assertEqual(
      newest[1],
      [
        (1, 'King Shrimp Tempura Roll'),
        (1, 'Fresh Salmon Roll'),
        (2, NIGIRI),
        (1, 'Sashimi Salmon'),
        (1, SAKE),
      ],
    )
    self.assertIn((4, NIGIRI), dinner[1])
    # When the dinner moves to later than that, they are like everybody else.
    self.order = self.order._replace(start=late + timedelta(hours=1))
    self.assertEqual(len(bet_order.tickets(self.order)), 1)

  def test_everybody_pays_as_much_of_the_bill_as_they_had(self):
    for who, kind in (('1', 'wine'), ('2', 'wine'), ('7', 'beer')):
      self.pick(who, kind)
    # 41 € of food each and their glass: 100 for the two, 47 and 44.
    self.assertEqual(bet_order.total(self.order), 191)
    self.assertEqual(bet_order.pays(self.order, 19100), (10000, {'7': 4700, 'x1': 4400}, 0))
    for cents in (1000, 9999, 12345, 19400, 33333, 100000):
      lost, theirs, won = bet_order.pays(self.order, cents)
      self.assertEqual(lost + sum(theirs.values()) + won, cents)
      self.assertTrue(all(part % 100 == 0 for part in theirs.values()), cents)
      self.assertLessEqual(theirs['x1'], theirs['7'])
      self.assertLessEqual(lost, bet_places.LIMIT * 100)

  def test_whoever_lost_never_pays_more_than_the_limit(self):
    alone = self.order._replace(people={'1': None, '2': None})
    self.assertEqual(bet_order.pays(alone, 9800), (9800, {}, 0))
    self.assertEqual(bet_order.pays(alone, 10000), (10000, {}, 0))
    self.assertEqual(bet_order.pays(alone, 13050), (10000, {}, 3050))
    # Four times as much as it says here: the guests pay theirs, and whoever won what is over.
    lost, theirs, won = bet_order.pays(self.order, 4 * 17600)
    self.assertEqual((lost, theirs, won), (10000, {'7': 17600, 'x1': 17600}, 25200))

  def test_with_nothing_left_on_the_order_everybody_pays_the_same(self):
    for what in bet_order.lines_of(self.order, TWO):
      self.put(TWO, what, 0)
    for who in self.order.people:
      self.put(who, 'none', 0)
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
