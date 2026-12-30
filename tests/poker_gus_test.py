"""The hands against Gus Hansen: the facts hold together (a small evaluator plays every
hand again), and the game around them (main/poker_gus.py)."""

from datetime import datetime
from datetime import timedelta
from types import SimpleNamespace
import collections
import itertools
import os
import random
import re
import sys
import unittest

sys.path.insert(
  0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
)

import i18n
import poker
import poker_gus

RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
SUITS = list(poker_gus.SUITS.values())
DECK = list(itertools.product(RANKS, SUITS))
CHIPS = poker_gus.ENTRIES * 20000
NOW = datetime(2027, 1, 1, 5, 0)


def straight(ranks):
  """The top of the best straight in a set of ranks (0 to 12), or None."""
  for top in range(12, 3, -1):
    if ranks >= set(range(top - 4, top + 1)):
      return top
  return 3 if ranks >= {12, 0, 1, 2, 3} else None  # from the ace down to the five


def strength(cards):
  """How good the best five of these cards are: the bigger wins, equal is a split."""
  ranks = [RANKS.index(rank) for rank, _suit in cards]
  suit, suited = collections.Counter(suit for _rank, suit in cards).most_common(1)[0]
  flush = {RANKS.index(rank) for rank, its in cards if its == suit} if suited > 4 else set()
  if straight(flush) is not None:
    return 8, straight(flush)
  # The most of a kind first, and the bigger of two that are as many.
  kinds = sorted(collections.Counter(ranks).items(), key=lambda kind: (-kind[1], -kind[0]))
  times = [many for _rank, many in kinds]
  order = [rank for rank, _many in kinds]
  if times[0] == 4:
    return 7, order[0], max(order[1:])
  if times[0] == 3 and times[1] > 1:
    return 6, order[0], order[1]
  if flush:
    return 5, *sorted(flush, reverse=True)[:5]
  if straight(set(ranks)) is not None:
    return 4, straight(set(ranks))
  if times[0] == 3:
    return 3, *order[:3]
  if times[0] == 2 and times[1] == 2:
    return 2, order[0], order[1], max(order[2:])
  return (1 if times[0] == 2 else 0), *order[: 4 if times[0] == 2 else 5]


def chances(yours, his, board, samples=None, rng=None):
  """(yours, his) in %, over every way the rest of the board can come, or over some."""
  left = [card for card in DECK if card not in (*yours, *his, *board)]
  missing = 5 - len(board)
  if samples:
    rest = (rng.sample(left, missing) for _ in range(samples))
  else:
    rest = itertools.combinations(left, missing)
  won = lost = count = 0
  for more in rest:
    a, b = strength((*yours, *board, *more)), strength((*his, *board, *more))
    won, lost, count = won + (a > b), lost + (a < b), count + 1
  return 100 * won / count, 100 * lost / count


def every_suit(cards, taken):
  """The ways to give a suit to the cards that nobody wrote one down for."""
  ways = [[(rank, s) for s in SUITS] if not suit else [(rank, suit)] for rank, suit in cards]
  for way in itertools.product(*ways):
    if len({*way, *taken}) == len(way) + len(taken):
      yield way


def known(cards):
  return all(rank and suit for rank, suit in cards)


class FactsTest(unittest.TestCase):
  def test_the_hands_have_a_key_and_an_order(self):
    self.assertEqual(len(poker_gus.BY_KEY), len(poker_gus.HANDS))
    days = [hand.day for hand in poker_gus.HANDS]
    self.assertEqual(days, sorted(days))
    for a, b in itertools.pairwise(hand.left for hand in poker_gus.HANDS if hand.left):
      self.assertGreaterEqual(a, b)
    for a, b in itertools.pairwise(hand.blinds for hand in poker_gus.HANDS if hand.blinds):
      self.assertLessEqual(a, b)
    books = [hand.book for hand in poker_gus.HANDS if hand.book]
    self.assertEqual(books, sorted(set(books)))

  def test_no_card_is_there_twice(self):
    for hand in poker_gus.HANDS:
      with self.subTest(hand.key):
        self.assertEqual((len(hand.yours), len(hand.his)), (2, 2))
        self.assertIn(len(hand.board), (0, 3, 5))
        self.assertIn(hand.shown, (0, 3, 4, 5))
        self.assertLessEqual(hand.shown, len(hand.board))
        cards = [card for card in (*hand.yours, *hand.his, *hand.board) if known([card])]
        self.assertEqual(len(cards), len(set(cards)))
        self.assertLessEqual(set(cards), set(DECK))
        # What the player sees is all there, but for the hand that nobody ever saw.
        for rank, _suit in (*hand.yours, *hand.board[: hand.shown]):
          self.assertTrue(rank or hand.key == 'vogl-shove')

  def test_the_cards_say_who_won(self):
    checked = []
    for hand in poker_gus.HANDS:
      if len(hand.board) < 5 or not known(hand.board) or not known(hand.yours):
        continue
      ways = list(every_suit(hand.his, (*hand.yours, *hand.board)))
      for his in ways:
        ours, theirs = strength((*hand.yours, *hand.board)), strength((*his, *hand.board))
        self.assertEqual(ours > theirs, hand.wins, hand.key)
        self.assertNotEqual(ours, theirs, hand.key)
      checked.append(hand.key)
    self.assertGreaterEqual(len(checked), 12)

  def test_the_odds(self):
    rng = random.Random(7)
    for hand in poker_gus.HANDS:
      if not hand.odds or hand.key == 'goldfarb-ak':
        continue
      with self.subTest(hand.key):
        shown = hand.board[: hand.shown]
        ways = [
          (yours, his)
          for yours in every_suit(hand.yours, shown)
          for his in every_suit(hand.his, (*yours, *shown))
        ]
        samples = None if shown else 4000 // len(ways)
        found = [chances(yours, his, shown, samples, rng) for yours, his in ways]
        for told, side in zip(hand.odds, zip(*found, strict=True), strict=True):
          self.assertAlmostEqual(sum(side) / len(ways), told, delta=3 if samples else 0.5)

  def test_the_stacks_are_no_more_than_the_chips_there_are(self):
    for hand in poker_gus.HANDS:
      if not hand.stacks:
        continue
      with self.subTest(hand.key):
        self.assertIn(hand.stacks.when, poker_gus.COUNTED)
        everybody = [hand.stacks.yours, hand.stacks.his or 0]
        everybody += [chips for _name, chips in hand.stacks.others]
        # What was counted at the table is a little off now and then.
        self.assertLess(sum(everybody), CHIPS * 1.03)
        if hand.left == 2:
          self.assertAlmostEqual(sum(everybody) / CHIPS, 1, delta=0.01)
        chips = hand.go[1]
        if chips and hand.go[0] == poker_gus.ALL_IN and hand.stacks.when == 'hand':
          self.assertLessEqual(chips, hand.stacks.yours)

  def test_the_real_one_is_not_on_the_list_of_the_others(self):
    for hand in poker_gus.HANDS:
      name = (poker_gus.SEATS[hand.seat].name or '').split(' ')[-1]
      others = [other for other, _chips in (hand.stacks.others if hand.stacks else ())]
      self.assertNotIn(name, others)
      for text in (hand.scene, hand.told):
        if name:
          self.assertNotIn(name, text)

  def test_as_many_to_go_in_with_as_to_leave(self):
    wins = [hand.wins for hand in poker_gus.HANDS]
    self.assertEqual(wins.count(True), wins.count(False))
    demo = [poker_gus.BY_KEY[key].wins for key in poker_gus.DEMO]
    self.assertEqual(demo.count(True), demo.count(False))

  def test_every_text_is_in_every_language_with_the_same_numbers(self):
    texts = [text for hand in poker_gus.HANDS for text in (hand.scene, hand.told)]
    texts += [seat.line for seat in poker_gus.SEATS.values() if seat.line]
    texts += [*poker_gus.COUNTED.values(), *poker_gus.CROWD.values(), poker_gus.CROWD_SPLIT]

    def numbers(text):
      return sorted(
        re.sub(r'[.,\xa0](?=\d{3})', '', one) for one in re.findall(r'\d[\d.,/\xa0]*\d|\d', text)
      )

    for lang, words in i18n.WORDS.items():
      for text in texts:
        with self.subTest(lang=lang, text=text):
          self.assertIn(text, words)
          said = numbers(words[text].replace('2.5 m', '2,5 m').replace('2000s', ''))
          self.assertEqual(said, numbers(text))


class PickTest(unittest.TestCase):
  def test_none_comes_again_before_the_rest_of_its_half(self):
    for seed in range(20):
      rng, dealt = random.Random(seed), []
      for _night in range(60):
        dealt.append(poker_gus.pick(dealt, rng).key)
      for wins in (True, False):
        half = [key for key in dealt if poker_gus.BY_KEY[key].wins == wins]
        self.assertEqual(len(set(half[:10])), len(half[:10]))
        # Those of the demo are the last ones of the round.
        self.assertFalse(set(half[:7]) & set(poker_gus.DEMO))

  def test_it_is_a_fair_coin(self):
    rng = random.Random(3)
    wins = sum(poker_gus.pick([], rng).wins for _ in range(2000))
    self.assertAlmostEqual(wins / 2000, 0.5, delta=0.05)

  def test_the_demo_goes_through_its_own(self):
    rng, seen = random.Random(5), []
    for _ in range(len(poker_gus.DEMO)):
      seen.append(poker_gus.pick_demo(seen, rng).key)
    self.assertEqual(sorted(seen), sorted(poker_gus.DEMO))


def a_night(buyers=('u1', 'u2'), **more):
  """A closed cash night of three members, the first its host, and a guest."""
  players, actions = [], []
  for user_id in (1, 2, 3):
    poker.add_member(players, user_id, NOW)
  poker.add_guest(players, 'Guest', NOW)
  for player_id in buyers:
    poker.add_money(players, actions, player_id, 2000, 50, player_id, NOW)
  night = {
    'status': 'closed',
    'closed': NOW,
    'forgotten': False,
    'demo': False,
    'rehearsal': False,
    'tournament': False,
    'gus': None,
    'user_key': SimpleNamespace(id=lambda: 1),
    'players': players,
    'actions': actions,
  }
  return SimpleNamespace(**(night | more))


class NightTest(unittest.TestCase):
  hand = poker_gus.BY_KEY['boatman-a9']  # going in is right

  def dealt(self, **more):
    night = a_night(**more)
    self.assertIsNone(poker_gus.deal(night, self.hand, 'u1', NOW))
    return night

  def test_when_there_is_a_hand(self):
    self.assertTrue(poker_gus.offered(a_night(), NOW))
    self.assertTrue(poker_gus.offered(a_night(), NOW + timedelta(hours=23)))
    self.assertFalse(poker_gus.offered(a_night(), NOW + timedelta(hours=24)))
    self.assertFalse(poker_gus.offered(a_night(status='live', closed=None), NOW))
    # Closed by its host, after a game with somebody in it.
    self.assertFalse(poker_gus.offered(a_night(forgotten=True), NOW))
    self.assertFalse(poker_gus.offered(a_night(buyers=['u1']), NOW))
    # Only once, but a demo stays there to be played with.
    self.assertFalse(poker_gus.offered(self.dealt(), NOW))
    self.assertTrue(poker_gus.offered(a_night(demo=True), NOW + timedelta(days=9)))

  def test_one_hand_a_night(self):
    night = self.dealt()
    first = dict(night.gus)
    other = poker_gus.BY_KEY['tens']
    self.assertIsNone(poker_gus.deal(night, other, 'u1', NOW))  # a second tap
    self.assertEqual(night.gus, first)
    poker_gus.move(night, 'u1', poker_gus.GO, NOW)
    self.assertEqual(poker_gus.deal(night, other, 'u1', NOW), poker_gus.NOT_NOW)
    self.assertEqual(night.gus['hand'], self.hand.key)

  def test_a_demo_deals_as_many_as_they_like(self):
    night = self.dealt(demo=True)
    self.assertIsNone(poker_gus.deal(night, poker_gus.BY_KEY['tens'], 'u2', NOW))
    self.assertEqual(night.gus['hand'], self.hand.key)  # not in the middle of one
    poker_gus.move(night, 'u1', poker_gus.GO, NOW)
    self.assertIsNone(poker_gus.deal(night, poker_gus.BY_KEY['karam-kj'], 'u2', NOW))
    self.assertEqual(night.gus['seen'], [self.hand.key, 'karam-kj'])
    self.assertEqual(night.gus['player'], 'u2')

  def test_the_rest_shout_and_can_change_their_mind(self):
    night = self.dealt()
    self.assertIsNone(poker_gus.shout(night, 'u2', poker_gus.STAY))
    self.assertIsNone(poker_gus.shout(night, 'g1', poker_gus.GO))
    self.assertIsNone(poker_gus.shout(night, 'u2', poker_gus.GO))
    self.assertEqual(poker_gus.voices(night, NOW), {'u2': 'go', 'g1': 'go'})
    poker_gus.renamed(night, 'g1', 'u7')  # the guest made an account
    self.assertEqual(poker_gus.voices(night, NOW), {'u2': 'go', 'u7': 'go'})
    self.assertEqual(poker_gus.shout(night, 'u1', poker_gus.GO), 'not-yours')  # who plays
    self.assertEqual(poker_gus.shout(night, 'u9', poker_gus.GO), 'not-yours')  # wasn't there
    self.assertEqual(poker_gus.shout(night, 'u3', 'maybe'), poker_gus.NOT_NOW)
    poker_gus.move(night, 'u1', poker_gus.GO, NOW)
    self.assertEqual(poker_gus.shout(night, 'u3', poker_gus.GO), poker_gus.OVER)

  def test_one_move_and_only_theirs(self):
    night = self.dealt()
    self.assertEqual(poker_gus.move(night, 'u2', poker_gus.STAY, NOW), 'not-yours')
    self.assertEqual(poker_gus.move(night, 'u1', 'both', NOW), poker_gus.NOT_NOW)
    self.assertTrue(poker_gus.thinking(night))
    at = NOW + timedelta(seconds=42)
    self.assertIsNone(poker_gus.move(night, 'u1', poker_gus.GO, at))
    self.assertFalse(poker_gus.thinking(night))
    self.assertTrue(night.gus['won'])
    self.assertEqual(poker_gus.seconds(night.gus), 42)
    self.assertIsNone(poker_gus.move(night, 'u1', poker_gus.STAY, at))  # no second thoughts
    self.assertEqual(night.gus['move'], poker_gus.GO)
    self.assertEqual(poker_gus.move(a_night(), 'u1', poker_gus.GO, NOW), poker_gus.NOT_NOW)

  def test_beating_him_is_the_move_that_worked_out(self):
    for hand in poker_gus.HANDS:
      for what in (poker_gus.GO, poker_gus.STAY):
        night = a_night()
        poker_gus.deal(night, hand, 'u1', NOW)
        poker_gus.move(night, 'u1', what, NOW)
        self.assertEqual(night.gus['won'], (what == poker_gus.GO) == hand.wins)

  def test_in_a_demo_the_table_shouts_by_itself(self):
    night = self.dealt(demo=True)
    self.assertEqual(poker_gus.voices(night, NOW), {})
    self.assertEqual(list(poker_gus.voices(night, NOW + timedelta(seconds=3))), ['u2'])
    said = poker_gus.voices(night, NOW + timedelta(seconds=60))
    self.assertEqual(sorted(said), ['g1', 'u2', 'u3'])
    poker_gus.shout(night, 'u3', poker_gus.GO)
    self.assertEqual(poker_gus.voices(night, NOW)['u3'], poker_gus.GO)
    poker_gus.move(night, 'u1', poker_gus.GO, NOW + timedelta(seconds=60))
    self.assertEqual(sorted(night.gus['shouts']), ['g1', 'u2', 'u3'])
    # On a real night only whoever is there.
    self.assertEqual(poker_gus.voices(self.dealt(), NOW + timedelta(seconds=60)), {})

  def test_what_the_table_said(self):
    self.assertEqual(poker_gus.crowd({}), '')
    self.assertEqual(poker_gus.crowd({'a': 'go', 'b': 'stay'}), 'both')
    self.assertEqual(poker_gus.crowd({'a': 'go', 'b': 'stay', 'c': 'go'}), 'go')
    self.assertEqual(poker_gus.crowd({'a': 'stay'}), 'stay')

  def test_the_count_of_every_member(self):
    nights = []
    for player_id, what in (('u1', 'go'), ('u1', 'stay'), ('u2', 'go')):
      night = a_night()
      poker_gus.deal(night, self.hand, player_id, NOW)
      poker_gus.move(night, player_id, what, NOW)
      nights.append(night)
    nights += [a_night(), self.dealt()]  # none, and one that waits for its move
    demo = self.dealt(demo=True)
    poker_gus.move(demo, 'u1', poker_gus.GO, NOW)
    self.assertEqual(poker_gus.tally([*nights, demo]), {1: (2, 1), 2: (1, 1)})


if __name__ == '__main__':
  unittest.main()
