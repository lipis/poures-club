"""Tests for main/house_rules.py: the rules a poker place picks from."""

import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import house_rules  # noqa: E402
import i18n  # noqa: E402
import poker_hands  # noqa: E402
import poker_turf  # noqa: E402


class HouseRulesTest(unittest.TestCase):
  def test_every_rule_has_its_drawing_and_its_words(self):
    drawings = {
      name.removesuffix('.svg') for name in os.listdir(os.path.join(MAIN, 'static', 'img', 'house'))
    }
    # What else is said of a place, on its form, and the tablets that they bring to it.
    more = {'fire', 'fire-out', 'balcony', 'kids', 'tablet', *poker_turf.BY_KEY}
    self.assertEqual({*house_rules.RULES, *dict(house_rules.SUPPLIES), *more}, drawings)
    words = [word for rule in house_rules.RULES.values() for word in (rule.topic, rule.text)]
    words += [name for _key, name in house_rules.SUPPLIES]
    words += [name for kinds in house_rules.KINDS.values() for _kind, name in kinds]
    words += [*poker_hands.NAMES.values(), *poker_hands.SUITS.values(), 'Τρεις {a}']
    words += [word for names in poker_hands.RANK_NAMES for word in names]
    self.assertEqual([word for word in words if word not in i18n.EN], [])

  def test_a_rule_for_each_card_of_the_hand(self):
    self.assertEqual(house_rules.MOST, poker_hands.HAND)
    self.assertGreater(len(house_rules.TOPICS), house_rules.MOST)

  def test_only_five_and_one_of_each_topic(self):
    self.assertEqual(house_rules.clean(None), [])
    self.assertEqual(
      house_rules.clean(['late-wait', 'smoke-out', 'no-such', 'smoke-in', 'late-wait']),
      ['late-wait', 'smoke-out'],
    )
    first_of_each = [
      '%s-%s' % (topic, options[0][0]) for topic, _name, options in house_rules.TOPICS
    ]
    self.assertEqual(house_rules.clean(first_of_each), first_of_each[:5])
    self.assertEqual(set(house_rules.QUIET) - set(house_rules.RULES), set())

  def test_what_holds_and_what_the_house_covers(self):
    house = {'rules': ['pets-cat', 'gone-since'], 'deck': 'kem', 'chips': True, 'mat': False}
    self.assertEqual(house_rules.rules(house), [house_rules.Rule('pets-cat', 'Ζώα', 'Έχει γάτα')])
    # Always all three, each with its kind once its owner has said which.
    self.assertEqual(
      [(it.key, it.name, it.has, it.words, it.good) for it in house_rules.supplies(house)],
      [
        ('deck', 'Τράπουλα', True, 'KEM', True),
        ('chips', 'Μάρκες', True, '', False),
        ('mat', 'Τσόχα', False, '', False),
      ],
    )
    chips = house_rules.supplies({'chips': 'old'})[1]
    self.assertEqual((chips.has, chips.words, chips.good), (True, 'παλιές', False))
    self.assertEqual(house_rules.rules(None), [])
    # What they haven't said yet is neither there nor missing.
    self.assertEqual({supply.has for supply in house_rules.supplies(None)}, {None})

  def test_what_the_taps_say_of_the_three(self):
    # One that nobody taps is there: only a tap says that it isn't.
    self.assertEqual(house_rules.covered({}), {'deck': True, 'chips': True, 'mat': True})
    self.assertEqual(
      house_rules.covered({'deck': 'kem', 'chips': 'none', 'mat': 'nope'}),
      {'deck': 'kem', 'chips': False, 'mat': True},
    )


if __name__ == '__main__':
  unittest.main()
