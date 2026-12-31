"""Tests for what the TV in the header says of a poker night (main/poker_board.py). Who sees it
is in tests/app_test.py."""

from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import poker  # noqa: E402
import poker_board as board  # noqa: E402
import poker_tour as tour  # noqa: E402

STARTS = datetime(2026, 12, 26, 19)
NAMES = ('zoe', 'max', 'ida', 'leo', 'ned')
PLAYERS = [{'id': name, 'name': name, 'user': None} for name in NAMES]


def after(minutes, seconds=0):
  return STARTS + timedelta(minutes=minutes, seconds=seconds)


def taps(*list_of):
  """The taps of a table: (minutes after the start, what, who, cents)."""
  return [
    dict(n=n, at=poker.stamp(after(at)), kind=kind, player=who, cents=cents)
    for n, (at, kind, who, cents) in enumerate(list_of, start=1)
  ]


def numbers(shown):
  return [number for _icon, _what, number in shown.rows]


class CashTest(unittest.TestCase):
  TAPS = taps(
    (0, poker.BUY_IN, 'zoe', 2000),
    (0, poker.BUY_IN, 'max', 2000),
    (3, poker.BUY_IN, 'ida', 3000),
    (40, poker.TOP_UP, 'max', 2000),
    (70, poker.OUT, 'ida', 0),
    (90, poker.OUT, 'zoe', 5500),
  )

  def at(self, minutes):
    """The board of that minute."""
    until = [tap for tap in self.TAPS if tap['at'] <= poker.stamp(after(minutes))]
    return board.of_cash(PLAYERS, until, after(minutes))

  def test_who_is_in_and_how_often_somebody_bought_in_again(self):
    shown = [numbers(self.at(minutes)) for minutes in (0, 5, 40, 70, 90)]
    self.assertEqual(shown, [['2', '0'], ['3', '0'], ['3', '1'], ['2', '1'], ['1', '1']])
    self.assertEqual(self.at(90).said, 'PLAYERS 1, RE-BUYS 1')

  def test_the_clock_counts_from_the_first_chips(self):
    self.assertEqual({self.at(minutes).since for minutes in (0, 5, 90)}, {STARTS})
    nobody = board.of_cash(PLAYERS, [], STARTS)
    self.assertEqual((nobody.since, nobody.word, numbers(nobody)), (None, '', ['0', '0']))

  def test_what_just_happened_is_the_news_for_a_while(self):
    words = {minutes: self.at(minutes).word for minutes in (3, 12, 13, 40, 70, 90, 100)}
    self.assertEqual(
      words,
      {
        3: 'SITS DOWN',
        12: 'SITS DOWN',
        13: '',
        40: 'MORE CHIPS',
        70: 'MASHED',
        90: 'GOES HOME',
        100: '',
      },
    )

  def test_no_money_and_nobody_by_name(self):
    for minutes in range(0, 101, 5):
      shown = self.at(minutes)
      said = '%s %s %s' % (shown.rows, shown.word, shown.said)
      for hidden in (*NAMES, '00', '20', '30', '55', '€'):
        self.assertNotIn(hidden, said.lower(), minutes)


class TournamentTest(unittest.TestCase):
  """Five who play a freezeout: 20 minutes a level, and nobody new after the second."""

  def setUp(self):
    self.setup = dict(tour.default_setup('freezeout'), kind='freezeout')
    self.clock = tour.start(None, self.setup, STARTS)
    self.actions = taps(*((0, tour.IN, name, 2000) for name in NAMES))

  def at(self, minutes, seconds=0, clock=None, out=0):
    """The board of that minute. out: how many have lost by then."""
    busts = taps(*((0, tour.BUST, name, 0) for name in NAMES[:out]))
    for n, tap in enumerate(busts, start=len(self.actions) + 1):
      tap['n'] = n
    clock = clock or self.clock
    actions = self.actions + busts
    return board.of_tournament(actions, clock, self.setup, None, after(minutes, seconds))

  def test_the_blinds_and_who_is_left(self):
    self.assertEqual(self.at(5).said, 'LEVEL 1 25/50, LEFT 5/5')
    self.assertEqual(self.at(25, out=1).said, 'LEVEL 2 50/100, LEFT 4/5')

  def test_the_clock_is_that_of_the_level(self):
    self.assertEqual(self.at(0).until, after(20))
    # Whoever asks a bit later gets the same second, or the header would change all the time.
    self.assertEqual({self.at(7, seconds).until for seconds in range(0, 60, 7)}, {after(20)})
    self.assertEqual(self.at(21).until, after(40))
    # Before it starts there is none, and one that somebody has stopped stands still.
    shown = self.at(0, clock=tour.new_clock())
    self.assertEqual((shown.word, shown.until, shown.left), ('SIT DOWN', None, None))
    stopped = tour.pause(self.clock, self.setup, after(5))
    for minutes in (5, 90):
      shown = self.at(minutes, clock=stopped)
      self.assertEqual((shown.word, shown.until, shown.left), ('PAUSED', None, 15 * 60))

  def test_the_word_is_what_everybody_waits_for(self):
    paid = len(tour.payouts(10000, self.actions))
    self.assertGreater(paid, 1)
    bubble = len(NAMES) - paid - 1
    # Until nobody can buy in again, whoever is out is not out for good.
    self.assertEqual([self.at(5, out=out).word for out in (0, bubble, 3)], ['', '', ''])
    self.assertEqual(self.at(45, out=bubble - 1).word, '')
    self.assertEqual(self.at(45, out=bubble).word, 'BUBBLE')
    self.assertEqual(self.at(45, out=3).word, 'HEADS UP')
    # A break is a break, whoever is left.
    first = tour.breaks(self.setup)[0] * self.setup['minutes']
    shown = self.at(first + 1, out=3)
    self.assertEqual((shown.word, shown.until), ('BREAK', after(first + tour.BREAK)))


if __name__ == '__main__':
  unittest.main()
