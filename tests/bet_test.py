import os
import re
import sys
import unittest
from datetime import date
from datetime import timedelta

MAIN = os.path.join(os.path.dirname(__file__), '..', 'main')
sys.path.insert(0, MAIN)

import bet
import bet_places
import i18n

GOALS = (10, 5)


def rows(*sets):
  return [(date(2026, 1, 1) + timedelta(n), *one) for n, one in enumerate(sets)]


class BetTest(unittest.TestCase):
  def test_nobody_yet(self):
    now = bet.standing(rows((3, 1), (3, 0)), GOALS)
    self.assertEqual((now['sets'], now['left'], now['winner']), ([6, 1], [4, 4], None))
    self.assertFalse(now['one_match'])
    self.assertTrue(bet.standing(rows((3, 1), (3, 1)), GOALS)['one_match'])
    self.assertEqual(bet.standing([], GOALS)['sets'], [0, 0])
    self.assertEqual(bet.standing([], (350, 100))['pieces'], [bet.MOST_PIECES] * 2)

  def test_the_first_one_there_wins_for_good(self):
    now = bet.standing(rows((1, 3), (2, 3), (3, 0), (3, 0), (3, 0)), GOALS)
    self.assertEqual((now['winner'], now['day']), (1, date(2026, 1, 2)))
    # The score is the one of that day, whatever they play after it.
    self.assertEqual((now['sets'], now['left']), ([3, 6], [7, 0]))
    self.assertEqual(now['last'], (date(2026, 1, 2), 2, 3))
    self.assertFalse(now['one_match'])

  def test_both_in_the_same_match(self):
    # 7-3, then 3-2: the last set of the match was the tenth, the other had five.
    self.assertEqual(bet.settled(rows((3, 0), (3, 0), (1, 3), (3, 2)), GOALS)[0], 1)
    # 8-3, then 3-2: the winner had one to spare.
    self.assertEqual(bet.settled(rows((3, 0), (3, 0), (2, 3), (3, 2)), GOALS)[0], 0)

  def test_whoever_retires_loses(self):
    played = rows((3, 1), (2, 3), (3, 0), (3, 0), (3, 0))
    now = bet.standing(played, GOALS, (0, date(2026, 1, 2)))
    self.assertEqual((now['winner'], now['retired'], now['day']), (1, 0, date(2026, 1, 2)))
    self.assertEqual((now['sets'], now['left']), ([5, 4], [5, 1]))  # and none of it counts later
    self.assertFalse(now['one_match'])
    # Unless they had won it by then.
    now = bet.standing(played, GOALS, (0, date(2026, 1, 4)))
    self.assertEqual((now['winner'], now['retired'], now['day']), (0, None, date(2026, 1, 4)))
    # Before a single match.
    self.assertEqual(bet.standing([], GOALS, (1, date(2026, 1, 1)))['winner'], 0)

  def test_the_days(self):
    self.assertEqual(bet.days(date(2026, 12, 27), date(2026, 12, 27)), 1)  # the day it was set
    self.assertEqual(bet.days(date(2026, 12, 27), date(2027, 1, 12)), 17)
    self.assertEqual(bet.days(date(2026, 12, 27), date(2026, 12, 20)), 1)  # logged late

  def test_the_climb(self):
    first, second = bet.standing(rows((3, 1), (3, 1)), GOALS)['spots']
    self.assertLess(first[1], 242)  # off the foot of the mountain
    self.assertGreater(second[0], 300)
    self.assertGreater(first[0], bet.climb(0, 9, False)[0])  # closer to the top
    won = bet.standing(rows((1, 3), (2, 3), (3, 0), (3, 0), (3, 0)), GOALS)['spots']
    self.assertEqual(won[1], (300, 150))  # at the door, and the other isn't
    self.assertNotEqual(won[0], won[1])

  def test_the_chance_of_a_set(self):
    # By the Elo, until there are sets of theirs to go by. Later it is half of each.
    self.assertEqual(bet.one_set([], 0.7), 0.7)
    self.assertAlmostEqual(bet.one_set(rows((3, 0)), 0.5), 18 / 33)
    self.assertAlmostEqual(bet.one_set(rows(*[(3, 0)] * 10), 0.5), 0.75)
    # Only the last ones say how they are today.
    before = [(0, 3)] * 40
    self.assertAlmostEqual(bet.one_set(rows(*before, *[(2, 1)] * 10), 0.5), 35 / 60)
    self.assertAlmostEqual(bet.one_set(rows(*before), 0.5), 0.25)

  def test_the_chance_of_a_bet(self):
    self.assertAlmostEqual(bet.chance([1, 1], 0.7), 0.7)
    # The first two sets, or two of three.
    self.assertAlmostEqual(bet.chance([2, 2], 0.7), 0.7**2 + 2 * 0.7**2 * 0.3)
    self.assertAlmostEqual(bet.chance([1, 2], 0.5), 0.75)
    self.assertAlmostEqual(bet.chance([5, 5], 0.5), 0.5)
    # One of the two wins it, and each set brings whoever won it closer.
    for left in ((1, 9), (10, 10), (100, 3), (350, 100)):
      for set_chance in (0.03, 0.4, 0.9):
        chance = bet.chance(left, set_chance)
        self.assertAlmostEqual(chance + bet.chance(left[::-1], 1 - set_chance), 1)
        self.assertLessEqual(bet.chance((left[0] + 1, left[1]), set_chance), chance)
    self.assertGreater(bet.chance([3, 5], 0.4), bet.chance([4, 5], 0.4))

  def test_an_even_bet(self):
    self.assertEqual(bet.even(0.5), (10, 10))
    self.assertEqual(bet.even(0.7), (14, 6))
    # Whoever never won a set can still win the bet.
    self.assertEqual((bet.even(0.001), bet.even(0.999)), ((1, 19), (19, 1)))
    for n in range(10, 91):
      self.assertAlmostEqual(bet.chance(bet.even(n / 100), n / 100), 0.5, delta=0.2, msg=n)

  def test_a_flag_each(self):
    first, second = (side.username for side in bet.SIDES)
    self.assertEqual(bet.legends([first, second]), ('nole', 'rafa'))
    self.assertEqual(bet.legends([second, first]), ('rafa', 'nole'))
    for pair in ((first, 'x'), ('x', first), (second, 'x'), ('x', second), ('x', 'y')):
      flags = dict(zip(pair, bet.legends(pair)))
      self.assertEqual(set(flags.values()), {'rafa', 'nole'}, pair)
      for side in bet.SIDES:
        self.assertIn(flags.get(side.username), (None, side.legend))


class PlacesTest(unittest.TestCase):
  def test_four_foods_with_three_places_for_close_to_the_limit(self):
    self.assertEqual(len(bet_places.FOODS), 4)
    for food in bet_places.FOODS:
      found = bet_places.of(food)
      self.assertEqual(len(found), 3, food)
      for _key, place in found:
        self.assertLessEqual(bet_places.bill(place), bet_places.LIMIT, place.name)
        self.assertGreaterEqual(bet_places.bill(place), 85, place.name)
        self.assertTrue(bet_places.url(place).startswith('https://'))
        self.assertRegex(bet_places.call_url(place), r'^tel:\+30231\d{7}$', place.name)
    self.assertIn(bet.PLACE, bet_places.PLACES)

  def test_every_guest_adds_a_dinner_for_one(self):
    for place in bet_places.PLACES.values():
      share = bet_places.share(place)
      self.assertGreaterEqual(share, 40, place.name)
      self.assertLessEqual(share, bet_places.LIMIT / 2, place.name)

  def test_every_place_has_a_wine_a_beer_and_one_without_alcohol(self):
    glasses = {'🍷': 'Κρασί', '🍶': 'Σάκε', '🍺': 'Μπύρα', '🥤': 'Χωρίς αλκοόλ'}
    for place in bet_places.PLACES.values():
      drinks = bet_places.drinks(place)
      self.assertEqual(tuple(drinks), ('wine', 'beer', 'none'), place.name)
      self.assertTrue(all(0 < price < 10 for _what, price in drinks.values()), place.name)
      self.assertFalse({what for what, _price in drinks.values()} & {row[2] for row in place.order})
      for kind in drinks:
        glass = bet_places.glass(place, kind)
        self.assertEqual(bet_places.word(place, kind), glasses[glass], place.name)
      sake = 'Sake' in drinks['wine'][0]
      self.assertEqual(bet_places.glass(place, 'wine'), '🍶' if sake else '🍷', place.name)
      # The dinner for two comes with one each.
      self.assertEqual(bet_places.table(place)[-1], (2, *drinks['wine']), place.name)

  def test_everything_greek_has_its_english(self):
    texts = [text for place in bet_places.PLACES.values() for text in (place.name, place.address)]
    texts += [line[2] for place in bet_places.PLACES.values() for line in place.order]
    texts += [line[0] for place in bet_places.PLACES.values() for line in place.drinks]
    texts += [label[0] for label in bet_places.LABELS]
    for food in bet_places.FOODS.values():
      texts += [food.name, food.prize, food.menu, food.rule]
      texts += [bet_places.left_text(piece, left)[0] for piece in food.pieces for left in (0, 1, 5)]
    for text in texts:
      if re.search('[Ͱ-Ͽ]', text):
        self.assertIn(text, i18n.EN)

  def test_every_drawing_is_there(self):
    for food in bet_places.FOODS.values():
      names = [food.house, *food.climbers]
      names += [piece.name for piece in food.pieces if piece is not bet_places.NIGIRI]
      for name in names:
        for path in ('static/img/bet/%s.svg', 'og/bet/%s.png'):
          self.assertTrue(os.path.exists(os.path.join(MAIN, path % name)), path % name)

  def test_the_map_goes_around_every_place(self):
    for place in bet_places.PLACES.values():
      view, labels = bet_places.window(place)
      left, top, width, height = map(int, view.split())
      self.assertGreaterEqual(min(left, top), 0, place.name)
      self.assertLessEqual(left + width, bet_places.MAP[0], place.name)
      self.assertLessEqual(top + height, bet_places.MAP[1], place.name)
      self.assertGreater(len(labels), 1, place.name)

  def test_what_is_left_in_words(self):
    self.assertEqual(bet_places.left_text(bet_places.SHRIMP, 0), ('Άδειο πιάτο!', {}))
    self.assertEqual(bet_places.left_text(bet_places.SHRIMP, 1), ('Ακόμα 1 γαρίδα', {}))
    self.assertEqual(
      bet_places.left_text(bet_places.PIZZA, 4), ('Ακόμα {n} κομμάτια πίτσα', {'n': 4})
    )


if __name__ == '__main__':
  unittest.main()
