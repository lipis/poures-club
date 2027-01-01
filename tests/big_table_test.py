"""Tests for the big table, a poker night on a huge screen in its room (main/big_table.py). Who can
put it there, and that an old TV can draw it, is in tests/app_test.py."""

from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import big_table  # noqa: E402
import poker  # noqa: E402
import poker_tour  # noqa: E402

START = datetime(2026, 12, 26, 19)


def minute(n):
  return START + timedelta(minutes=n)


def cash(*taps):
  """(minute, kind, who, cents), in the order that they were tapped."""
  return [
    dict(n=n, kind=kind, player=who, cents=cents, by=who, at=poker.stamp(minute(at)))
    for n, (at, kind, who, cents) in enumerate(taps, start=1)
  ]


def players(*seats):
  """{who: their seat}, and a table when it is a pair."""
  found = []
  for who, seat in seats:
    table, seat = seat if isinstance(seat, tuple) else (None, seat)
    found.append({'id': who, 'seat': seat, 'table': table, 'at': poker.stamp(START)})
  return found


class Tour:
  """A tournament that is played: with a clock, and whoever is in."""

  def __init__(self, who, kind='freezeout', **setup):
    self.setup = {**poker_tour.default_setup(kind), 'kind': kind, **setup}
    self.players = players(*((name, n) for n, name in enumerate(who, start=1)))
    self.actions, self.clock = [], poker_tour.new_clock()
    for name in who:
      self.buy(name, START)

  def buy(self, who, at):
    _action, error = poker_tour.buy_in(
      self.players, self.actions, self.setup, self.clock, who, 1, who, at
    )
    assert not error, error

  def start(self):
    self.clock = poker_tour.start(self.clock, self.setup, START)

  def out(self, who, at):
    _action, error = poker_tour.bust(self.players, self.actions, who, who, minute(at))
    assert not error, error

  def level(self, at):
    return big_table.level(self.clock, self.setup, self.actions, minute(at))

  def places(self, at):
    return big_table.places(self.actions, self.clock, self.setup, minute(at))


class BigTableTest(unittest.TestCase):
  def test_everybody_is_in_their_seat(self):
    them = players(('ann', 3), ('bob', 1), ('cat', None), ('dan', 2))
    actions = cash(
      (0, poker.BUY_IN, 'ann', 2000),
      (1, poker.BUY_IN, 'bob', 2000),
      (2, poker.BUY_IN, 'dan', 2000),
      (9, poker.TOP_UP, 'ann', 2000),
      (20, poker.OUT, 'dan', 0),
    )
    seats = big_table.seats(them, actions, False)
    self.assertEqual(
      [(seat.who, seat.card, seat.state) for seat in seats],
      [('bob', 'A', 'in'), ('dan', '2', 'out'), ('ann', '3', 'in'), ('cat', '', 'due')],
    )
    chips = {seat.who: seat.chips for seat in seats}
    self.assertGreater(chips['ann'], chips['bob'])
    self.assertEqual((chips['dan'], chips['cat']), (0, 0))

  def test_a_second_table_begins_with_an_ace_too(self):
    first, second = poker.SEATS, poker.SEATS + 1
    seats = big_table.seats(players(('ann', first), ('bob', second)), [], False)
    self.assertEqual([(seat.table, seat.card) for seat in seats], [(1, str(poker.SEATS)), (2, 'A')])
    # A tournament says which one it is.
    seats = big_table.seats(players(('ann', (2, 1)), ('bob', (1, 4))), [], True)
    self.assertEqual(
      [(seat.who, seat.table, seat.card) for seat in seats], [('bob', 1, '4'), ('ann', 2, 'A')]
    )

  def test_the_clock_of_a_tournament(self):
    tour = Tour(['ann', 'bob', 'cat', 'dan'], minutes=20)
    level = tour.level(0)
    self.assertEqual((level['started'], level['running'], level['no']), (False, False, 1))
    tour.start()
    levels = tour.setup['levels']
    level = tour.level(5)
    self.assertEqual(
      (level['no'], level['blinds'], level['next'], level['left']),
      (1, levels[0], levels[1], 15 * 60 * 1000),
    )
    self.assertTrue(level['running'])
    self.assertEqual(level['average'], tour.setup['stack'])
    # The levels go up by themselves, and so does the break after the last one before it.
    self.assertEqual(tour.level(20)['no'], 2)
    rest = tour.level(20 * poker_tour.BREAK_EVERY + 1)
    self.assertEqual((rest['rest'], rest['no']), (True, poker_tour.BREAK_EVERY))
    self.assertEqual(rest['left'], (poker_tour.BREAK - 1) * 60 * 1000)

  def test_who_is_out_has_their_place_and_the_last_one_has_won(self):
    tour = Tour(['ann', 'bob', 'cat', 'dan'], minutes=20)
    tour.start()
    # Whoever is late can still sit down for a while, and until then a place may change.
    tour.out('cat', 5)
    self.assertEqual(tour.places(6), {})
    self.assertEqual(tour.places(200), {'cat': 4})
    self.assertIsNone(big_table.winner(tour.players, tour.actions, True))
    tour.out('ann', 250)
    tour.out('dan', 270)
    self.assertEqual(tour.places(271), {'cat': 4, 'ann': 3, 'dan': 2, 'bob': 1})
    self.assertEqual(big_table.winner(tour.players, tour.actions, True), 'bob')
    self.assertFalse(tour.level(271)['running'])

  def test_nobody_has_a_place_while_they_can_come_back(self):
    tour = Tour(['ann', 'bob', 'cat'], 'rebuy', minutes=20)
    tour.start()
    tour.out('cat', 5)
    self.assertEqual(tour.places(6), {})
    tour.buy('cat', minute(6))
    self.assertEqual(
      [event.what for event in big_table.news(tour.actions, 2)],
      [big_table.poker_tv.AGAIN, big_table.poker_tv.BUSTED],
    )

  def test_the_bubble_is_the_last_one_who_gets_nothing(self):
    names = ['p%d' % n for n in range(9)]
    tour = Tour(names, minutes=20)
    tour.start()
    paid = len([cents for cents in poker_tour.payouts(9 * 2000, tour.actions) if cents])
    self.assertGreater(paid, 1)
    for n, name in enumerate(names[: 9 - paid - 1]):
      self.assertFalse(tour.level(300 + n)['bubble'])
      tour.out(name, 300 + n)
    self.assertTrue(tour.level(320)['bubble'])
    tour.out(names[-1], 321)
    self.assertFalse(tour.level(322)['bubble'])

  def test_a_cash_game_is_won_by_whoever_leaves_with_the_most(self):
    them = players(('ann', 1), ('bob', 2))
    taps = [
      (0, poker.BUY_IN, 'ann', 2000),
      (1, poker.BUY_IN, 'bob', 2000),
      (60, poker.OUT, 'ann', 500),
    ]
    self.assertIsNone(big_table.winner(them, cash(*taps), False))
    done = cash(*taps, (61, poker.OUT, 'bob', 3500))
    self.assertEqual(big_table.winner(them, done, False), 'bob')
    even = cash(*taps[:2], (60, poker.OUT, 'ann', 2000), (61, poker.OUT, 'bob', 2000))
    self.assertIsNone(big_table.winner(them, even, False))

  def test_every_piece_of_news_has_its_sound_and_its_words(self):
    self.assertEqual(set(big_table.BOOMS), set(big_table.WORDS))
    actions = cash(
      (0, poker.BUY_IN, 'ann', 2000),
      (5, poker.TOP_UP, 'ann', 1000),
      (9, poker.OUT, 'ann', 100),
    )
    self.assertEqual([event.n for event in big_table.news(actions, 2)], [3, 2])


if __name__ == '__main__':
  unittest.main()
