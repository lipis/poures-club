"""Tests for what happened to a live match, as a list and as a tape:

python tests/live_tape_test.py
"""

from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import live_score  # noqa: E402
import live_tape  # noqa: E402

NOW = datetime(2026, 5, 2, 9, 0)
ACE, LOVE = 'u1', 'u2'


def at(minutes):
  return NOW + timedelta(minutes=minutes)


class Match:
  """One that somebody opened at NOW, with what they tapped and what happened to it, each at
  so many minutes from then."""

  def __init__(self):
    self.actions, self.log = [], []

  def tap(self, minutes, kind, by=ACE, **values):
    stamp = live_score.stamp(at(minutes))
    self.actions.append({'n': len(self.actions) + 1, 'kind': kind, 'at': stamp, 'by': by, **values})
    return self

  def games(self, start, sides, by=ACE):
    """'0010' -> four games, a minute between them."""
    for minute, side in enumerate(sides):
      self.tap(start + minute, live_score.GAME, by, side=int(side))
    return self

  def happened(self, minutes, what, by=None, **more):
    stamp = live_score.stamp(at(minutes))
    self.log.append({'what': what, 'at': stamp, 'by': by, 'after': len(self.actions), **more})
    return self

  def events(self):
    """[(what, minutes from the start, by, score)]"""
    return [
      (one['what'], (one['at'] - NOW).total_seconds() / 60, one['by'], one['score'])
      for one in live_tape.events(NOW, ACE, self.actions, self.log)
    ]

  def tape(self, now=1000):
    """[(kind, from, to, how many taps)]"""
    return [
      (
        piece['kind'],
        (piece['start'] - NOW).total_seconds() / 60,
        (piece['end'] - NOW).total_seconds() / 60,
        len(piece['taps']),
      )
      for piece in live_tape.tape(NOW, self.actions, self.log, at(now))
    ]


class EventsTest(unittest.TestCase):
  def test_one_that_ended_by_itself(self):
    match = Match().tap(5, live_score.SERVE, side=0).games(10, '0000001')
    match.happened(46, 'closed', rang=[1]).happened(196, 'over', sets=[1, 0])
    self.assertEqual(
      match.events(),
      [
        ('opened', 0, ACE, ''),
        ('started', 5, ACE, '0–0'),
        ('set', 15, ACE, '6–0 0–0'),
        ('last', 16, ACE, '6–0 0–1'),
        ('closed', 46, None, '6–0 0–1'),
        ('over', 196, None, '6–0 0–1'),
      ],
    )
    found = live_tape.events(NOW, ACE, match.actions, match.log)
    self.assertEqual((found[2]['side'], found[4]['rang'], found[5]['sets']), (0, [1], [1, 0]))

  def test_the_last_tap_says_nothing_more_when_it_won_the_set(self):
    match = Match().tap(5, live_score.SERVE, side=0).games(10, '000000').happened(45, 'closed')
    self.assertEqual([one[0] for one in match.events()], ['opened', 'started', 'set', 'closed'])

  def test_one_that_they_never_started(self):
    match = Match().happened(30, 'closed').happened(180, 'cancelled')
    self.assertEqual(
      match.events(),
      [
        ('opened', 0, ACE, ''),
        ('closed', 30, None, '0–0'),
        ('cancelled', 180, None, '0–0'),
      ],
    )

  def test_somebody_puts_it_on_again_and_ends_it(self):
    match = Match().tap(1, live_score.SERVE, by=LOVE, side=0).games(2, '0', LOVE)
    match.happened(32, 'closed').happened(40, 'on', LOVE).games(41, '00000', LOVE)
    match.happened(50, 'over', LOVE, sets=[1, 0])
    self.assertEqual(
      [one[:3] for one in match.events()],
      [
        ('opened', 0, ACE),
        ('started', 1, LOVE),
        ('last', 2, LOVE),
        ('closed', 32, None),
        ('on', 40, LOVE),
        ('set', 45, LOVE),
        ('over', 50, LOVE),
      ],
    )

  def test_whoever_wins_it(self):
    match = Match().tap(1, live_score.SERVE, side=1).games(2, '1' * 12).happened(29, 'over')
    self.assertEqual(
      [one[0] for one in match.events()], ['opened', 'started', 'set', 'won', 'over']
    )

  def test_the_sets_that_they_had_already(self):
    match = Match().tap(0, live_score.HAD, sets=[1, 0], on=True).happened(30, 'closed')
    found = live_tape.events(NOW, ACE, match.actions, match.log)
    self.assertEqual([one['what'] for one in found], ['opened', 'closed'])
    self.assertEqual((found[0]['sets'], found[1]['score']), ([1, 0], '1–0 0–0'))

  def test_a_tap_taken_back_never_happened(self):
    match = Match().tap(1, live_score.SERVE, side=0).games(2, '00')
    live_score.undo(match.actions)
    match.happened(40, 'closed')
    self.assertEqual(match.events()[-2:], [('last', 2, ACE, '1–0'), ('closed', 40, None, '1–0')])

  def test_what_somebody_puts_right_after_the_end(self):
    match = Match().tap(1, live_score.SERVE, side=0).games(2, '000000')
    match.happened(40, 'closed').happened(190, 'over', sets=[1, 0])
    # Such a tap has the time of the end on it, and says nothing about when they played.
    match.tap(7, live_score.HAD, by='', sets=[2, 0]).happened(300, 'fixed', LOVE)
    self.assertEqual(
      match.events()[-2:],
      [('over', 190, None, '6–0 0–0'), ('fixed', 300, LOVE, '6–0 1–0')],
    )

  def test_whoever_taps_without_an_account(self):
    match = Match().tap(1, live_score.SERVE, by='', side=0).happened(31, 'closed')
    self.assertEqual(match.events()[1], ('started', 1, 'chair', '0–0'))


class TapeTest(unittest.TestCase):
  def test_one_that_ended_by_itself(self):
    match = Match().tap(5, live_score.SERVE, side=0).games(10, '0000001')
    match.happened(46, 'closed').happened(196, 'over')
    self.assertEqual(
      match.tape(),
      [('warm', 0, 5, 0), ('play', 5, 16, 8), ('quiet', 16, 46, 0), ('hold', 46, 196, 0)],
    )
    # Each tap is a line on its piece.
    taps = live_tape.tape(NOW, match.actions, match.log, NOW)[1]['taps']
    self.assertEqual((taps[0], taps[-1], sorted(taps)), (0, 1, taps))

  def test_one_that_is_still_on_hold(self):
    match = Match().tap(5, live_score.SERVE, side=0).games(6, '0').happened(36, 'closed')
    self.assertEqual(match.tape(now=60)[-1], ('hold', 36, 60, 0))

  def test_one_that_they_never_started(self):
    match = Match().happened(30, 'closed').happened(180, 'cancelled')
    self.assertEqual(match.tape(), [('quiet', 0, 30, 0), ('hold', 30, 180, 0)])

  def test_one_that_is_on_again(self):
    match = Match().tap(5, live_score.SERVE, side=0).games(6, '0').happened(36, 'closed')
    match.happened(40, 'on', ACE).games(42, '00')
    self.assertEqual(
      match.tape(now=50),
      [
        ('warm', 0, 5, 0),
        ('play', 5, 6, 2),
        ('quiet', 6, 36, 0),
        ('hold', 36, 40, 0),
        ('play', 40, 50, 2),
      ],
    )

  def test_one_that_had_ended_already(self):
    match = Match().tap(5, live_score.SERVE, side=0).games(6, '000000').happened(20, 'over', ACE)
    match.happened(80, 'on', ACE).games(81, '0').happened(112, 'closed')
    kinds = [piece[0] for piece in match.tape(now=120)]
    self.assertEqual(kinds, ['warm', 'play', 'quiet', 'cut', 'play', 'quiet', 'hold'])

  def test_two_things_in_the_same_second(self):
    match = Match().tap(0, live_score.SERVE, side=0).games(0, '0').happened(30, 'closed')
    match.happened(30, 'over')
    self.assertEqual(match.tape(), [('quiet', 0, 30, 0)])


if __name__ == '__main__':
  unittest.main()
