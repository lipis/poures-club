"""Tests for the live score of a match (points, games, whole sets, who serves, the
ends, the breaks, undo and redo, the numbers and what the umpire says):

python tests/live_score_test.py
"""

from datetime import datetime
from datetime import timedelta
import os
import random
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import live_demo  # noqa: E402
import live_score  # noqa: E402
import live_stage  # noqa: E402
from live_score import ENDS  # noqa: E402
from live_score import FIX  # noqa: E402
from live_score import GAME  # noqa: E402
from live_score import HAD  # noqa: E402
from live_score import MORE  # noqa: E402
from live_score import POINT  # noqa: E402
from live_score import SERVE  # noqa: E402
from live_score import SET  # noqa: E402
from live_score import SUPER  # noqa: E402

NOW = datetime(2026, 5, 2, 9, 0)
NAMES = ['Ace', 'Love']


class Court:
  """A match somebody taps, ten seconds between the taps."""

  def __init__(self, server=0):
    self.actions, self.now = [], NOW
    if server is not None:
      self.tap(SERVE, side=server)

  @property
  def score(self):
    return live_score.replay(self.actions)

  def tap(self, kind, seconds=10, **values):
    self.now += timedelta(seconds=seconds)
    action = dict(values, n=len(self.actions) + 1, kind=kind, at=live_score.stamp(self.now))
    error = live_score.check(self.score, kind, action)
    if error:
      return error
    self.actions.append(action)

  def points(self, text, **values):
    """'0011' -> four points, two for each side."""
    for side in text:
      self.tap(POINT, side=int(side), **values)
    return self

  def games(self, text):
    for side in text:
      self.tap(GAME, side=int(side))
    return self

  def sets(self, text, seconds=3600):
    """'64 36' -> two whole sets, side 0's games first."""
    for one in text.split():
      games = [int(number) for number in one]
      side = 0 if games[0] > games[1] else 1
      error = self.tap(SET, side=side, games=games, seconds=seconds)
      assert not error, (one, error)
    return self

  def had(self, mine, theirs, **values):
    """Somebody writes down by hand how many sets each has."""
    self.now += timedelta(seconds=10)
    action = dict(values, n=len(self.actions) + 1, kind=HAD, at=live_score.stamp(self.now))
    self.actions.append(dict(action, sets=[mine, theirs]))
    return self

  def call(self):
    return live_score.call(self.score, NAMES)

  def aloud(self, lang='el'):
    return live_score.aloud(self.score, NAMES, lang)['call']


class PointsTest(unittest.TestCase):
  def test_a_game(self):
    court = Court()
    for side, shown in [('0', ['15', '0']), ('1', ['15', '15']), ('0', ['30', '15'])]:
      self.assertEqual(court.points(side).score.shown_points(), shown)
    score = court.points('00').score
    self.assertEqual((score.games, score.points), ([1, 0], [0, 0]))
    self.assertEqual(score.serving, 1)

  def test_deuces_are_counted(self):
    court = Court().points('000111')
    self.assertEqual(court.score.shown_points(), ['40', '40'])
    self.assertEqual((court.score.deuce, court.score.at_deuce), (1, True))
    self.assertEqual(court.points('1').score.shown_points(), ['40', 'Ad'])
    self.assertEqual((court.score.deuce, court.score.at_deuce), (1, False))
    self.assertEqual(court.points('0').score.deuce, 2)
    score = court.points('11').score
    self.assertEqual((score.games, score.deuces), ([0, 1], 2))
    self.assertEqual(len(live_score.longest_game(score)['points']), 10)

  def test_break_set_and_match_points(self):
    court = Court().points('1')
    self.assertIsNone(court.score.big_point())
    court.points('11')
    self.assertEqual(court.score.big_point(), ('break', 1, 3))
    self.assertEqual(court.points('0').score.big_point(), ('break', 1, 2))
    # The server's own game point is nobody's news.
    court = Court().points('000')
    self.assertEqual(court.score.stake()['count'], 3)
    self.assertIsNone(court.score.big_point())
    court = Court().games('00000').points('111')
    self.assertEqual(court.score.serving, 1)
    self.assertIsNone(court.score.big_point())
    court = Court().games('00000').points('000')
    self.assertEqual(court.score.big_point(), ('set', 0, 3))
    court = Court().games('00000000000').points('0011010')
    self.assertEqual(court.score.big_point(), ('match', 0, 1))
    # Two of them have come and gone by now.
    count = court.points('1').score.count
    self.assertEqual((count['match_chances'], count['match_taken']), ([2, 0], [0, 0]))

  def test_a_point_after_the_end_is_not_a_point(self):
    court = Court().games('0' * 12)
    self.assertEqual(court.score.winner, 0)
    self.assertEqual(court.tap(POINT, side=1), 'over')
    self.assertIsNone(court.score.serving)
    self.assertIsNone(court.score.pause)
    self.assertEqual(Court(server=None).tap(POINT, side=1), 'not-started')


class SetsTest(unittest.TestCase):
  def test_a_set_needs_two_clear_games(self):
    court = Court().games('0101010101')
    self.assertEqual(court.score.games, [5, 5])
    self.assertEqual(court.games('0').score.sets, [])
    score = court.games('0').score
    self.assertEqual((score.sets[0]['games'], score.games), ([7, 5], [0, 0]))
    self.assertEqual(score.sets_won, [1, 0])

  def test_a_tie_break(self):
    court = Court().games('010101010101')
    self.assertEqual(court.score.tiebreak, 7)
    self.assertEqual(court.score.serving, 0)
    # One serve, then two each.
    servers = []
    for side in '01010101':
      servers.append(court.score.serving)
      court.points(side)
    self.assertEqual(servers, [0, 1, 1, 0, 0, 1, 1, 0])
    self.assertEqual(court.score.shown_points(), ['4', '4'])
    court.points('0101')
    self.assertEqual(court.score.shown_points(), ['6', '6'])
    self.assertIsNone(court.score.big_point())
    self.assertEqual(court.points('1').score.big_point(), ('set', 1, 1))
    score = court.points('1').score
    self.assertEqual((score.sets[0]['games'], score.sets[0]['tiebreak']), ([6, 7], [6, 8]))
    # Whoever received first in the tie-break serves the next set.
    self.assertEqual(score.serving, 1)

  def test_a_super_tie_break_is_the_last_set(self):
    court = Court().games('000000')
    self.assertEqual(court.tap(SUPER), 'no-super')
    court.games('111111')
    self.assertTrue(court.score.can_super)
    court.tap(SUPER)
    # The break after the set goes on.
    self.assertEqual(court.score.pause['kind'], 'set')
    self.assertEqual((court.score.tiebreak, court.score.can_super), (10, False))
    score = court.points('0' * 9).score
    self.assertEqual(score.big_point(), ('match', 0, 9))
    score = court.points('0').score
    self.assertEqual((score.winner, score.sets_won), (0, [2, 1]))
    self.assertEqual(live_score.set_result(score.sets[-1], 1), (0, 10))

  def test_one_more_set(self):
    court = Court().games('0' * 12)
    self.assertTrue(court.score.can_go_on)
    court.tap(MORE)
    self.assertIsNone(court.score.winner)
    self.assertEqual(court.score.pause['kind'], 'set')
    score = court.games('0' * 6).score
    self.assertEqual((score.winner, score.sets_won, score.can_go_on), (0, [3, 0], False))
    self.assertEqual(court.tap(MORE), 'no-more')

  def test_the_games_of_the_two_players_have_no_points(self):
    court = Court()
    self.assertTrue(court.score.has_points)
    self.assertFalse(court.games('0').score.has_points)
    self.assertTrue(court.points('0').score.has_points)
    # A whole game after a few of its points: nobody knows the rest of them.
    score = court.points('0').games('1').score
    self.assertEqual((score.has_points, score.points, score.games), (False, [0, 0], [1, 1]))

  def test_the_score_in_a_line(self):
    self.assertEqual(Court().score.text(), '0–0')
    self.assertEqual(Court().games('0' * 6 + '1').points('0001').score.text(), '6–0 0–1 40–15')
    self.assertEqual(Court().games('0' * 12).score.text(), '6–0 6–0')

  def test_a_score_by_hand(self):
    court = Court().games('00').points('01')
    fix = {'sets': [[6, 4], [3, 2]], 'points': [2, 1], 'server': 1}
    self.assertIsNone(court.tap(FIX, **fix))
    score = court.score
    self.assertEqual((score.sets[0]['games'], score.games), ([6, 4], [3, 2]))
    self.assertEqual((score.shown_points(), score.serving), (['30', '15'], 1))
    # A set that is finished by hand opens the next one.
    court.tap(FIX, sets=[[6, 4], [3, 6]], server=0)
    self.assertEqual((court.score.sets_won, court.score.games), ([1, 1], [0, 0]))
    for sets in ([], [[6, 5], [0, 0]], [[7, 3]], [[9, 9]], [[6, 0], [6, 0], [1, 0]], [[3, -1]]):
      self.assertEqual(court.tap(FIX, sets=sets, server=0), 'score', sets)
    self.assertEqual(court.tap(FIX, sets=[[0, 0]], points=[4, 2], server=0), 'score')
    self.assertEqual(court.tap(FIX, sets=[[0, 0]], server=2), 'score')

  def test_the_games_by_hand_say_who_serves(self):
    # Whoever doesn't count the points isn't asked about the serve.
    court = Court().games('0')
    self.assertEqual(court.score.serving, 1)
    self.assertIsNone(court.tap(FIX, sets=[[2, 1]]))
    self.assertEqual((court.score.serving, court.score.has_points), (1, False))
    self.assertIsNone(court.tap(FIX, sets=[[3, 1]]))
    self.assertEqual(court.score.serving, 0)

  def test_a_match_that_was_on_before_anybody_opened_it(self):
    court = Court(server=None)
    self.assertIsNone(court.tap(FIX, sets=[[6, 4], [2, 1]], points=[1, 0], server=1))
    score = court.score
    self.assertEqual((score.sets_won, score.games, score.serving), ([1, 0], [2, 1], 1))
    self.assertEqual((score.started, score.timed), (court.now, False))
    self.assertEqual(court.points('111').score.text(), '6–4 2–1 15–40')
    # Nothing has been played, so it starts now.
    court = Court(server=None)
    self.assertIsNone(court.tap(FIX, sets=[[0, 0]], points=[0, 0], server=0))
    self.assertEqual((court.score.started, court.score.timed), (court.now, True))

  def test_a_score_by_hand_ends_the_break_they_were_in(self):
    court = Court().games('0')
    # Who serves, or how many games each has, but as many as there were: they still rest.
    self.assertIsNone(court.tap(FIX, sets=[[0, 1]], server=0))
    self.assertEqual(court.score.pause['kind'], ENDS)
    self.assertIsNone(court.tap(FIX, sets=[[2, 2]], server=0))
    self.assertEqual((court.score.pause, court.score.turned), (None, False))

  def test_the_end_by_hand(self):
    court = Court().games('0' * 11)
    self.assertIsNone(court.tap(FIX, sets=[[6, 0], [7, 5]]))
    self.assertEqual((court.score.winner, court.score.pause), (0, None))
    self.assertEqual(court.call(), 'Game, set and match, Ace. 6–0, 7–5.')
    # And back again, after the end too.
    self.assertIsNone(court.tap(FIX, sets=[[6, 0], [5, 7]]))
    self.assertEqual((court.score.winner, court.score.sets_won), (None, [1, 1]))

  def test_a_tie_break_by_hand(self):
    court = Court()
    self.assertIsNone(court.tap(FIX, sets=[[6, 6]], points=[5, 3], server=1))
    score = court.score
    self.assertEqual((score.tiebreak, score.shown_points()), (7, ['5', '3']))
    self.assertEqual(score.serving, 1)
    self.assertIsNone(court.tap(FIX, sets=[[6, 6]], points=[8, 7], server=0))
    for points in ([7, 5], [9, 7]):
      self.assertEqual(court.tap(FIX, sets=[[6, 6]], points=points, server=0), 'score', points)

  def test_a_super_tie_break_by_hand(self):
    def started():
      court = Court().games('0' * 6 + '1' * 6)
      court.tap(SUPER)
      return court

    court = started()
    self.assertIsNone(court.tap(FIX, sets=[[6, 0], [0, 6], [0, 0]], points=[9, 8], server=0))
    self.assertEqual((court.score.tiebreak, court.score.points), (10, [9, 8]))
    # Games in it: they play a whole set after all.
    self.assertIsNone(court.tap(FIX, sets=[[6, 0], [0, 6], [1, 0]], server=0))
    self.assertEqual((court.score.super, court.score.games), (False, [1, 0]))
    # One that has been played stays what it was when a later set is typed.
    court = started().points('0' * 10)
    court.tap(MORE)
    self.assertIsNone(court.tap(FIX, sets=[[6, 0], [0, 6], [1, 0], [2, 1]], server=0))
    self.assertEqual((court.score.sets_won, court.score.games), ([2, 1], [2, 1]))
    self.assertEqual(live_score.set_result(court.score.sets[2], 0), (10, 0))

  def test_the_empty_sets_of_the_box_are_left_out(self):
    score = Court().score
    for typed, kept in [
      ([[6, 4], [2, 1], [0, 0]], [[6, 4], [2, 1]]),
      ([[6, 4], [0, 0], [0, 0]], [[6, 4], [0, 0]]),
      ([[6, 4], [6, 4], [0, 0]], [[6, 4], [6, 4]]),
      ([[0, 0], [0, 0], [0, 0]], [[0, 0]]),
      # A hole in the middle is a mistake, so it stays for check() to find.
      ([[0, 0], [6, 4], [0, 0]], [[0, 0], [6, 4]]),
    ]:
      self.assertEqual(live_score.typed_sets(score, typed), kept)


class ServeTest(unittest.TestCase):
  def test_the_serve_changes_with_the_game(self):
    court = Court(server=1)
    self.assertEqual([court.games('0').score.serving for _game in range(4)], [0, 1, 0, 1])

  def test_who_serves_can_be_put_right(self):
    court = Court().points('0')
    court.tap(SERVE, side=1)
    self.assertEqual(court.score.serving, 1)
    self.assertEqual(court.score.shown_points(), ['15', '0'])
    self.assertEqual(court.score.book[-1]['server'], 1)
    court = Court().games('01' * 6).points('01')
    self.assertEqual(court.score.serving, 1)
    court.tap(SERVE, side=0)
    self.assertEqual(court.score.serving, 0)

  def test_the_serves_of_the_first_evening(self):
    """Matches of before the serve stopped counting still have the same score."""
    court = Court()
    for kind in ('play', 'fault', 'play'):
      court.tap(kind, chair=True)
      self.assertEqual((court.score.points, court.score.serving), ([0, 0], 0))
    court.tap('fault', chair=True)
    self.assertEqual(court.score.points, [0, 1])
    # One fault, and the point is played after all.
    court.tap('fault')
    court.points('0', ace=True)
    court.tap('fault')
    self.assertEqual(court.score.points, [1, 1])
    # Out of time: a warning, and then a fault every time.
    court = Court()
    court.tap('late')
    court.tap('late')
    self.assertEqual(court.score.points, [0, 0])
    court.tap('late')
    self.assertEqual(court.score.points, [0, 1])
    self.assertEqual(court.call(), 'Love–fifteen.')

  def test_the_court_the_point_starts_from(self):
    court = Court()
    self.assertFalse(court.score.ad_court)
    self.assertTrue(court.points('0').score.ad_court)
    self.assertFalse(court.points('1').score.ad_court)


class EndsTest(unittest.TestCase):
  def test_after_the_odd_games(self):
    court = Court()
    lefts = [court.games('0' if game % 2 else '1').score.left for game in range(6)]
    self.assertEqual(lefts, [1, 1, 0, 0, 1, 1])

  def test_after_a_set(self):
    # 6-1 is seven games: they change. 6-2 is eight: only after the next game.
    court = Court().games('1000000')
    self.assertEqual((court.score.left, court.score.turned), (0, True))
    court = Court().games('11000000')
    self.assertEqual((court.score.left, court.score.turned), (0, False))
    self.assertEqual(court.score.pause['kind'], 'set')
    self.assertEqual(court.games('0').score.left, 1)

  def test_every_six_points_of_a_tie_break(self):
    court = Court().games('01' * 6)
    before = court.score.left
    court.points('01010')
    self.assertEqual(court.score.left, before)
    court.points('1')
    self.assertEqual((court.score.left, court.score.turned), (1 - before, True))
    self.assertIsNone(court.score.pause)
    # 7-5 is twelve points: they change once, for the set.
    court.points('01010')
    self.assertEqual(court.score.left, 1 - before)
    court = Court().games('01' * 6).points('010101010100')
    self.assertEqual(court.score.sets[0]['tiebreak'], [7, 5])
    self.assertEqual(court.score.left, before)

  def test_turned_by_hand(self):
    court = Court().games('0')
    court.tap(ENDS)
    self.assertEqual(court.score.left, 0)
    # The break goes on.
    self.assertTrue(court.score.pause)
    self.assertEqual(Court(server=None).score.left, 0)

  def test_before_the_first_serve(self):
    court = Court(server=None)
    court.tap(ENDS)
    self.assertEqual((court.score.left, court.score.started), (1, None))
    court.tap(SERVE, side=0)
    self.assertEqual(court.score.left, 1)

  def test_a_score_by_hand_puts_them_on_the_right_ends(self):
    for games in ('0', '00', '001', '0011', '0' * 6, '0' * 6 + '1', '001' + '0' * 4 + '11'):
      played = Court().games(games).score
      court = Court()
      typed = [one['games'] for one in played.sets] + [played.games]
      self.assertIsNone(court.tap(FIX, sets=typed, server=played.serving))
      self.assertEqual(court.score.left, played.left, games)
      self.assertEqual(court.score.serving, played.serving, games)

  def test_one_more_set_after_an_odd_one(self):
    court = Court().games('0' * 6 + '1' + '0' * 6)
    left = court.score.left
    court.tap(MORE)
    self.assertEqual((court.score.left, court.score.turned), (1 - left, True))
    court = Court().games('0' * 12)
    left = court.score.left
    court.tap(MORE)
    self.assertEqual((court.score.left, court.score.turned), (left, False))


class ClockTest(unittest.TestCase):
  def test_the_breaks(self):
    court = Court().games('0')
    pause = court.score.pause
    self.assertEqual((pause['kind'], pause['seconds']), (ENDS, live_score.CHANGEOVER))
    later = court.now + timedelta(seconds=20)
    self.assertEqual(live_score.break_left(court.score, later), 40)
    self.assertEqual(live_score.break_left(court.score, later + timedelta(minutes=5)), 0)
    # No rest between the games they don't change ends after.
    self.assertIsNone(court.games('0').score.pause)
    self.assertIsNone(live_score.break_left(court.score, later))
    pause = court.games('0000').score.pause
    self.assertEqual((pause['kind'], pause['seconds']), ('set', live_score.SET_BREAK))
    self.assertIsNone(court.points('0').score.pause)

  def test_sets_are_timed(self):
    court = Court()
    court.tap(POINT, seconds=42, side=0)
    court.games('000000')
    self.assertEqual(court.score.sets[0]['seconds'], 42 + 60)
    self.assertEqual(live_score.seconds_played(court.score, court.now), 102)
    self.assertEqual(live_score.seconds_played(Court(server=None).score, court.now), 0)


class SetBySetTest(unittest.TestCase):
  """Somebody only says how each set ended, in the order they were played."""

  def test_a_whole_match(self):
    # It can be the first tap of a match, and nobody has to say who served.
    court = Court(server=None).sets('64')
    score = court.score
    self.assertEqual((score.sets_won, score.games, score.server), ([1, 0], [0, 0], None))
    self.assertEqual((score.has_points, score.has_games), (False, False))
    self.assertEqual((score.pause['kind'], score.text()), ('set', '6–4'))
    self.assertEqual(court.call(), 'Game and first set, Ace, six games to four.')
    self.assertEqual(court.sets('36').score.sets_won, [1, 1])
    score = court.sets('67').score
    self.assertEqual((score.winner, score.sets_won), (1, [1, 2]))
    self.assertEqual(court.call(), 'Game, set and match, Love. 4–6, 6–3, 7–6.')
    self.assertEqual(court.tap(SET, side=0, games=[6, 0]), 'over')

  def test_only_what_can_still_happen(self):
    court = Court()
    for side, games in [(0, [6, 5]), (0, [4, 6]), (1, [6, 4]), (0, [8, 6]), (0, []), (0, None)]:
      self.assertEqual(court.tap(SET, side=side, games=games), 'score', games)
    self.assertEqual(court.tap(SET, games=[6, 0]), 'side')
    self.assertEqual(len(live_score.results(court.score, 0)), 7)
    court.games('00111')
    self.assertEqual(live_score.results(court.score, 0), [[6, 3], [6, 4], [7, 5], [7, 6]])
    self.assertEqual(live_score.results(court.score, 1), [[2, 6], [3, 6], [4, 6], [5, 7], [6, 7]])
    self.assertEqual(court.tap(SET, side=0, games=[6, 2]), 'score')
    court.games('100101')
    self.assertEqual(court.score.games, [5, 6])
    self.assertEqual(live_score.results(court.score, 0), [[7, 6]])
    self.assertEqual(live_score.results(court.score, 1), [[5, 7], [6, 7]])

  def test_what_was_counted_of_the_set_stays(self):
    court = Court().games('0').points('110').sets('64')
    score = court.score
    # The game they were in has no end, so it goes from the book.
    self.assertEqual([game['winner'] for game in score.book], [0])
    self.assertEqual((score.points, score.games), ([0, 0], [0, 0]))
    self.assertEqual(score.count['points'], [1, 2])
    # Ten games: who served first serves again.
    self.assertEqual(score.serving, 0)
    self.assertEqual(Court().sets('63').score.serving, 1)

  def test_the_next_set_can_go_point_by_point(self):
    court = Court(server=None).sets('64')
    self.assertEqual(court.tap(POINT, side=0), 'not-started')
    self.assertEqual(court.tap(GAME, side=0), 'not-started')
    court.tap(SERVE, side=1)
    self.assertEqual(court.points('1').score.shown_points(), ['0', '15'])
    self.assertEqual(court.call(), 'Fifteen–love.')
    self.assertTrue(court.score.has_points)
    # And back to whole sets.
    self.assertEqual(court.sets('63').score.winner, 0)

  def test_the_ends_are_right_for_the_photo(self):
    # The same match in one tap a set and in one tap a game.
    for games, sets in [('0' * 6, '60'), ('1' + '0' * 6, '61'), ('0' * 6 + '1' * 6, '60 06')]:
      played, typed = Court().games(games).score, Court().sets(sets).score
      self.assertEqual((typed.left, typed.turned), (played.left, played.turned), sets)
      self.assertEqual(typed.serving, played.serving, sets)

  def test_a_super_tie_break_is_one_tap(self):
    court = Court().sets('64 46')
    court.tap(SUPER)
    self.assertEqual(live_score.results(court.score, 1), [[0, 1]])
    self.assertEqual(court.tap(SET, side=1, games=[4, 6]), 'score')
    court.tap(SET, side=1, games=[0, 1])
    self.assertEqual((court.score.winner, court.score.sets_won), (1, [1, 2]))
    self.assertEqual(live_score.set_result(court.score.sets[-1], 1), (1, 0))
    # The same for whoever counts games.
    court = Court().sets('64 46')
    court.tap(SUPER)
    self.assertEqual(court.games('1').score.sets_won, [1, 2])

  def test_the_clock_says_only_what_it_knows(self):
    court = Court(server=None).sets('64 46')
    # Nobody knows when they started, but the second set is an hour after the first.
    self.assertFalse(court.score.timed)
    self.assertEqual([one['seconds'] for one in court.score.sets], [0, 3600])
    self.assertEqual(live_score.seconds_played(court.score, court.now), 0)
    # Two sets typed one after the other, when it was all over.
    court = Court().sets('64').sets('46', seconds=10)
    self.assertEqual([one['seconds'] for one in court.score.sets], [3600, 0])
    self.assertEqual(live_score.seconds_played(court.score, court.now), 3610)


class BareSetsTest(unittest.TestCase):
  """Sets that nobody has counted: out of a match that somebody wrote down by hand."""

  def shown(self, court):
    return [(numbers, winner) for numbers, _one, winner in live_score.shown_sets(court.score)]

  def test_they_go_on_from_there(self):
    court = Court(None).had(1, 1, on=True)
    score = court.score
    self.assertEqual((score.sets_won, score.games, score.winner), ([1, 1], [0, 0], None))
    self.assertEqual((score.text(), score.timed, score.all_games()), ('1–1 0–0', False, 0))
    self.assertEqual(self.shown(court), [([1, 1], live_score.NOBODY)])
    self.assertEqual((court.call(), court.aloud()), ('One set all.', 'Ένα όλα στα σετ.'))
    self.assertTrue(score.can_super)
    court.tap(SERVE, side=1)
    court.games('0' * 5)
    self.assertEqual(court.call(), 'Game, Ace. Ace leads, five games to love, third set.')
    court.games('0')
    self.assertEqual(self.shown(court), [([1, 1], live_score.NOBODY), ((6, 0), 0)])
    self.assertEqual((court.score.winner, court.score.sets_won), (0, [2, 1]))
    self.assertEqual(court.call(), 'Game, set and match, Ace. 2–1.')
    self.assertEqual(court.aloud(), 'Γκέιμ, σετ και ματς, Ace. Δύο ένα.')

  def test_nobody_has_won_while_they_play(self):
    for sets, to_win in [((1, 0), 2), ((2, 0), 3), ((2, 1), 3), ((2, 2), 3), ((3, 1), 4)]:
      score = Court(None).had(*sets, on=True).score
      self.assertEqual((score.winner, score.to_win, score.sets_won), (None, to_win, list(sets)))
    self.assertEqual(Court(None).had(2, 0, on=True).call(), 'Ace leads, two sets to love.')
    court = Court(None).had(3, 4, on=True).sets('64 64')
    self.assertEqual((court.score.winner, court.score.sets_won), (0, [5, 4]))
    self.assertEqual(court.score.text(), '3–4 6–4 6–4')

  def test_the_result_of_a_match_that_they_stopped_counting(self):
    for sets, winner in [((2, 0), 0), ((1, 2), 1), ((3, 1), 0), ((1, 1), None), ((2, 2), None)]:
      self.assertEqual(Court(None).had(*sets).score.winner, winner, sets)
    court = Court().sets('64 36').games('001').had(2, 1)
    self.assertEqual((court.score.winner, court.score.games), (0, [0, 0]))
    self.assertEqual(self.shown(court), [((6, 4), 0), ((3, 6), 1), ([1, 0], 0)])
    self.assertEqual(court.call(), 'Game, set and match, Ace. 2–1.')

  def test_what_was_counted_stays(self):
    court = Court().sets('64').games('0')
    before = court.score
    court.had(1, 0)
    for what in ('sets', 'games', 'to_win', 'winner'):
      self.assertEqual(getattr(court.score, what), getattr(before, what), what)
    # And a match that somebody has won goes on.
    court = Court().sets('64 63')
    self.assertEqual(court.score.winner, 0)
    court.had(2, 0, on=True)
    self.assertEqual((court.score.winner, court.score.to_win), (None, 3))
    self.assertEqual(self.shown(court), [((6, 4), 0), ((6, 3), 0)])
    self.assertEqual(live_score.undo(court.actions)['kind'], HAD)
    self.assertEqual(court.score.winner, 0)

  def test_one_that_was_counted_for_the_wrong_player(self):
    court = Court().sets('64').games('00').had(0, 2)
    self.assertEqual((court.score.sets_won, court.score.winner), ([0, 2], 1))
    self.assertEqual((court.score.text(), court.score.games), ('0–2', [0, 0]))
    self.assertEqual(Court().sets('64 36').had(2, 0).score.sets_won, [2, 0])
    # What was tapped is still there for whoever takes it back.
    self.assertEqual(live_score.undo(court.actions)['kind'], HAD)
    self.assertEqual(court.score.text(), '6–4 2–0')

  def test_the_score_by_hand_after_them(self):
    court = Court(None).had(0, 1, on=True)
    self.assertIsNone(court.tap(FIX, sets=[[0, 1], [3, 2]], server=0))
    self.assertEqual((court.score.sets_won, court.score.games), ([0, 1], [3, 2]))
    self.assertTrue(court.score.sets[0]['bare'])
    # Somebody remembers how it went.
    self.assertIsNone(court.tap(FIX, sets=[[4, 6], [3, 2]]))
    self.assertFalse(court.score.sets[0]['bare'])
    self.assertEqual(self.shown(court), [((4, 6), 1)])

  def test_they_are_in_no_statistics(self):
    court = Court(None).had(1, 0, on=True)
    self.assertEqual(live_score.stats(court.score), [])
    court.tap(SERVE, side=0)
    court.games('01')
    rows = dict(
      (key, value) for _g, found in live_score.stats(court.score) for key, value, _o in found
    )
    self.assertEqual(rows['games_won'], [1, 1])
    score = live_score.replay(court.actions, chance=0.5)
    self.assertGreater(score.line[0], 0.5)
    self.assertEqual(score.marks, [(0, 2)])

  def test_whoever_taps_next_says_something_new(self):
    court = Court(None).had(1, 0, on=True)
    now = court.now + timedelta(seconds=30)
    self.assertIsNone(live_score.already(court.actions, SET, 'u2', now))


class UndoTest(unittest.TestCase):
  def test_the_last_tap_goes_and_comes_back(self):
    court = Court().points('0000')
    self.assertEqual(court.score.games, [1, 0])
    self.assertIsNone(live_score.undone(court.actions))
    self.assertEqual(live_score.undo(court.actions)['n'], 5)
    self.assertEqual((court.score.games, court.score.points), ([0, 0], [3, 0]))
    live_score.undo(court.actions)
    self.assertEqual(court.score.points, [2, 0])
    # In the order they were tapped.
    self.assertEqual(live_score.redo(court.actions)['n'], 4)
    self.assertEqual(court.score.points, [3, 0])
    self.assertEqual(live_score.redo(court.actions)['n'], 5)
    self.assertEqual(court.score.games, [1, 0])
    self.assertIsNone(live_score.redo(court.actions))

  def test_all_the_way_back(self):
    court = Court().points('00')
    for _tap in range(3):
      self.assertTrue(live_score.undo(court.actions))
    self.assertIsNone(court.score.started)
    self.assertIsNone(live_score.undo(court.actions))
    for _tap in range(3):
      self.assertTrue(live_score.redo(court.actions))
    self.assertEqual(court.score.points, [2, 0])

  def test_a_new_tap_leaves_nothing_to_put_back(self):
    court = Court().points('00')
    live_score.undo(court.actions)
    court.points('1')
    self.assertIsNone(live_score.undone(court.actions))
    self.assertEqual(court.score.points, [1, 1])
    # Nor later, on the way back and forward again.
    for _tap in range(3):
      live_score.undo(court.actions)
    while live_score.redo(court.actions):
      pass
    self.assertEqual(court.score.points, [1, 1])

  def test_the_whole_way_and_back_is_the_same_match(self):
    actions = live_demo.good_match(NOW)
    whole = live_score.replay(actions, chance=0.5)
    for _tap in range(40):
      live_score.undo(actions)
    self.assertIsNone(live_score.replay(actions).winner)
    while live_score.redo(actions):
      pass
    again = live_score.replay(actions, chance=0.5)
    self.assertEqual((again.text(), again.line), (whole.text(), whole.line))
    self.assertEqual(again.count, whole.count)


class SameBallTest(unittest.TestCase):
  """Two people count. What one of them has just said isn't news from the other."""

  def said(self, court, kind, seconds, by='u2'):
    """Whose tap is the same as this one, and what it was, or None."""
    now = court.now + timedelta(seconds=seconds)
    found = live_score.already(court.actions, kind, by, now)
    return found and tuple(found)

  def test_a_point(self):
    court = Court().points('0', by='u1')
    # Whichever of the two they saw it go to, and in whatever way they count.
    for kind in (POINT, GAME, SET, SERVE, ENDS):
      self.assertEqual(self.said(court, kind, 14), ('u1', POINT, 0), kind)
      self.assertIsNone(self.said(court, kind, 15), kind)
    # Whoever counts alone is as quick as they like, and the score by hand is always news.
    self.assertIsNone(self.said(court, POINT, 1, by='u1'))
    self.assertIsNone(self.said(court, FIX, 1))
    self.assertIsNone(self.said(court, live_score.REDO, 1))
    # The first tap of a match can't have been said before.
    self.assertIsNone(self.said(Court(server=None), SERVE, 0))

  def test_a_game_however_it_was_counted(self):
    court = Court().points('000', by='u1')
    court.points('0', by='u3')
    self.assertEqual(self.said(court, GAME, 74), ('u3', GAME, 0))
    self.assertIsNone(self.said(court, GAME, 75))
    # They have played a point since.
    court.points('1', by='u1')
    self.assertEqual(self.said(court, GAME, 20), ('u3', GAME, 0))
    self.assertIsNone(self.said(court, POINT, 20))
    self.assertIsNone(self.said(court, GAME, 20, by='u3'))

  def test_a_set_however_it_was_counted(self):
    court = Court()
    for _game in range(6):
      court.tap(GAME, side=1, by='u1')
    self.assertEqual(self.said(court, SET, 299), ('u1', SET, 1))
    self.assertIsNone(self.said(court, SET, 300))
    # Somebody typed that they were at 6-2.
    court = Court(server=None)
    court.tap(FIX, sets=[[6, 2]], by='u1')
    self.assertEqual(self.said(court, SET, 60), ('u1', FIX, None))

  def test_what_was_taken_back(self):
    court = Court().points('01', by='u1')
    live_score.undo(court.actions)['back'] = ['u2', live_score.stamp(court.now)]
    self.assertEqual(self.said(court, live_score.UNDO, 5, by='u1'), ('u2', live_score.UNDO, None))
    self.assertIsNone(self.said(court, live_score.UNDO, 15, by='u1'))
    self.assertIsNone(self.said(court, live_score.UNDO, 5, by='u2'))
    # It counts no longer, and the right one is news.
    self.assertIsNone(self.said(court, POINT, 5))

  def test_a_demo_says_nothing_first(self):
    """Nobody taps the points of a match that plays itself."""
    self.assertIsNone(self.said(Court().points('0', by=''), POINT, 1))


class EveryPointTest(unittest.TestCase):
  """What can be played again, because somebody counted all of it."""

  GAME_TO_LOVE = '0000'

  def is_whole(self, court):
    return live_score.has_every_point(court.score)

  def finish(self, court):
    """Side 0 wins all the points that are left."""
    while court.score.winner is None:
      court.points('0')
    return court

  def test_counted_to_the_last_point(self):
    for seed in range(20):
      actions = live_demo.play(NOW, 0.5, seed)
      self.assertTrue(live_score.has_every_point(live_score.replay(actions)), seed)
      # They stopped in the middle: it counts when a set is over.
      for cut in (20, 77, len(actions) - 1):
        score = live_score.replay(actions[:cut])
        self.assertEqual(live_score.has_every_point(score), bool(score.sets), (seed, cut))

  def test_a_game_or_a_set_in_one_tap_is_a_hole(self):
    self.assertTrue(self.is_whole(self.finish(Court())))
    self.assertFalse(self.is_whole(self.finish(Court().games('0'))))
    self.assertFalse(self.is_whole(self.finish(Court().points(self.GAME_TO_LOVE).games('1'))))
    # Also when they had begun to count the points of it.
    self.assertFalse(self.is_whole(self.finish(Court().points('01').games('0'))))
    self.assertFalse(self.is_whole(self.finish(Court().sets('64'))))
    self.assertFalse(self.is_whole(Court().sets('64 36 63')))
    # The last game, and the last set.
    court = Court()
    court.points(self.GAME_TO_LOVE * 11).games('0')
    self.assertIsNotNone(court.score.winner)
    self.assertFalse(self.is_whole(court))
    court = Court().points(self.GAME_TO_LOVE * 6).sets('62')
    self.assertIsNotNone(court.score.winner)
    self.assertFalse(self.is_whole(court))

  def test_a_score_by_hand_is_a_hole(self):
    for before, by_hand in (
      ('', {'sets': [[2, 1]]}),
      # A point more, a point less, and one that went to the other.
      ('00', {'sets': [[0, 0]], 'points': [3, 0]}),
      ('000', {'sets': [[0, 0]], 'points': [2, 0]}),
      ('01', {'sets': [[0, 0]], 'points': [2, 0]}),
    ):
      court = Court().points(before)
      self.assertIsNone(court.tap(FIX, server=0, **by_hand), before)
      self.assertFalse(self.is_whole(self.finish(court)), before)
    court = self.finish(Court()).had(0, 2)
    self.assertFalse(self.is_whole(court))

  def test_what_was_taken_back_is_not(self):
    court = Court().points('0010')
    live_score.undo(court.actions)
    self.assertTrue(self.is_whole(self.finish(court.points('1'))))
    # A whole game that nobody meant.
    court = Court().games('1')
    live_score.undo(court.actions)
    self.assertTrue(self.is_whole(self.finish(court)))


class NumbersTest(unittest.TestCase):
  def rows(self, score):
    return dict(
      (key, (value, of)) for _group, rows in live_score.stats(score) for key, value, of in rows
    )

  def test_only_what_was_kept(self):
    self.assertEqual(live_score.stats(Court().score), [])
    rows = self.rows(Court().games('0011').score)
    self.assertEqual(sorted(rows), ['games_won', 'held', 'row_games'])
    self.assertEqual(rows['held'], ([1, 1], [2, 2]))
    rows = self.rows(Court().points('01').score)
    self.assertEqual(rows['points_won'], ([1, 1], [2, 2]))
    # Set by set there are only games to count.
    rows = self.rows(Court(server=None).sets('64 46').score)
    self.assertEqual(rows, {'games_won': ([10, 10], None)})

  def test_breaks_are_saved_and_won(self):
    court = Court().points('111' + '00' + '1')
    rows = self.rows(court.score)
    self.assertEqual(rows['break_won'], ([0, 1], [0, 3]))
    self.assertEqual(rows['break_saved'], ([2, 0], [3, 0]))
    self.assertEqual(rows['return_won'], ([0, 4], [0, 6]))
    self.assertEqual(rows['row_points'], ([2, 3], None))

  def test_set_by_set(self):
    court = Court().games('0' * 6).points('1111')
    self.assertEqual(
      dict(live_score.stats(court.score, 0))['points'], [('games_won', [6, 0], None)]
    )
    second = dict(
      (key, value) for _group, rows in live_score.stats(court.score, 1) for key, value, _of in rows
    )
    self.assertEqual((second['points_won'], second['games_won']), ([0, 4], [0, 1]))
    whole = self.rows(court.score)
    self.assertEqual((whole['points_won'][0], whole['games_won'][0]), ([0, 4], [6, 1]))

  def test_tie_breaks_point_by_point(self):
    court = Court().games('01' * 6).points('0010000')
    self.assertEqual(live_score.tie_breaks(court.score), [(0, [0, 0, 1, 0, 0, 0, 0], [6, 1])])
    court.points('0')
    self.assertEqual(live_score.tie_breaks(court.score), [(0, [0, 0, 1, 0, 0, 0, 0, 0], [7, 1])])

  def test_the_chances(self):
    self.assertAlmostEqual(live_score.point_chance(0.5), 0.5, places=4)
    for chance in (0.1, 0.35, 0.8):
      point = live_score.point_chance(chance)
      self.assertAlmostEqual(live_score.games_chance(point, 0, 0), chance, places=3)
    score = live_score.replay(Court().games('0' * 12).actions, chance=0.5)
    self.assertEqual(score.line[-1], 1.0)
    self.assertEqual(sorted(score.line), score.line)
    self.assertEqual(score.marks, [(6, 2), (12, 3)])
    self.assertAlmostEqual(score.line[0], 0.5, places=3)
    self.assertGreater(score.line[1], 0.5)
    self.assertLess(live_score.replay(Court().points('1').actions, chance=0.5).line[-1], 0.5)

  def test_every_step_of_the_chances_has_its_score(self):
    actions = Court().games('0').points('0101').actions
    score = live_score.replay(actions, chance=0.5)
    self.assertEqual(len(score.line), len(score.trail))
    self.assertEqual(score.trail[:3], ['0–0', '1–0', '1–0 15–0'])
    self.assertEqual(score.trail[-1], '1–0 30–30')
    self.assertEqual(score.book[0]['chance'], score.line[1])

  def test_what_leaves_the_score_as_it_was_is_no_step(self):
    court = Court().points('0')
    court.tap(ENDS)
    court.tap(SERVE, side=1)
    court.tap('fault')
    self.assertEqual(live_score.replay(court.actions, chance=0.5).trail, ['0–0', '0–0 15–0'])


class StageTest(unittest.TestCase):
  """Where the two stand on the broadcast."""

  def test_the_server_and_the_receiver_stand_across(self):
    court = Court()
    for point in range(3):
      (server_x, server_y, server), (x, y, receiver) = live_stage.spots(court.score)
      self.assertEqual((server, receiver), ('serve', 'receive'))
      # Side 0 is on the left of the chair, which is this side of the picture.
      self.assertTrue(server_y < 0 < y)
      # From the right half first, and across: the other half of the picture.
      self.assertEqual(server_x > 0, point % 2 == 0)
      self.assertEqual(server_x > 0, x < 0)
      court.points('0' if point % 2 else '1')

  def test_everywhere_else(self):
    def doing(court):
      return [what for _x, _y, what in live_stage.spots(court.score)]

    self.assertEqual(doing(Court(server=None)), ['wait', 'wait'])
    self.assertEqual(doing(Court().games('0')), ['rest', 'rest'])
    self.assertEqual(doing(Court().games('0' * 12)), ['won', 'lost'])

  def test_what_matters_fits_a_phone(self):
    # The square in the middle of the picture is all that a phone shows.
    edge = (live_stage.WIDTH - live_stage.SQUARE) / 2
    for left in (0, 1):
      for seed in range(5):
        actions = live_demo.play(NOW, seed=seed)
        for tap in range(0, len(actions), 7):
          score = live_score.replay(actions[:tap])
          score.left = left
          for x, y, _what in live_stage.spots(score):
            across, down, _meter = live_stage.place(x, y)
            self.assertTrue(edge < across < live_stage.WIDTH - edge and 0 < down < 900, (x, y))


class UmpireTest(unittest.TestCase):
  """What is written on the screen, and what the voice says in Greek."""

  def test_calls(self):
    court = Court()
    self.assertEqual(court.call(), 'First set. Ace to serve. Play.')
    self.assertEqual(court.aloud(), 'Πρώτο σετ. Στο σερβίς, Ace. Παίξτε.')
    for side, call, aloud in [
      ('0', 'Fifteen–love.', 'Δεκαπέντε μηδέν.'),
      ('1', 'Fifteen all.', 'Δεκαπέντε όλα.'),
      ('1', 'Fifteen–thirty.', 'Δεκαπέντε τριάντα.'),
      ('0', 'Thirty all.', 'Τριάντα όλα.'),
      ('0', 'Forty–thirty.', 'Σαράντα τριάντα.'),
      ('1', 'Deuce.', 'Ισοπαλία.'),
      ('1', 'Advantage, Love.', 'Πλεονέκτημα, Love.'),
      (
        '1',
        'Game, Love. Love leads, one game to love, first set.',
        'Γκέιμ, Love. Προηγείται Love, ένα μηδέν, πρώτο σετ.',
      ),
      # The server's points come first.
      ('0', 'Love–fifteen.', 'Μηδέν δεκαπέντε.'),
    ]:
      self.assertEqual((court.points(side).call(), court.aloud()), (call, aloud))

  def test_games_sets_and_the_match(self):
    court = Court()
    for games, points, call, aloud in [
      (
        '0',
        '',
        'Game, Ace. Ace leads, one game to love, first set.',
        'Γκέιμ, Ace. Προηγείται Ace, ένα μηδέν, πρώτο σετ.',
      ),
      ('1', '', 'Game, Love. One game all, first set.', 'Γκέιμ, Love. Ένα όλα, πρώτο σετ.'),
      (
        '0101010101',
        '',
        'Game, Love. Six games all. Tie-break.',
        'Γκέιμ, Love. Έξι όλα. Τάι μπρέικ.',
      ),
      ('', '1', 'One–zero, Love.', 'Ένα μηδέν, Love.'),
      ('', '0', 'One all.', 'Ένα όλα.'),
      (
        '',
        '000000',
        'Game and first set, Ace, seven games to six.',
        'Γκέιμ και πρώτο σετ, Ace, επτά έξι.',
      ),
      (
        '111111',
        '',
        'Game and second set, Love, six games to love. One set all.',
        'Γκέιμ και δεύτερο σετ, Love, έξι μηδέν. Ένα όλα στα σετ.',
      ),
      (
        '0',
        '',
        'Game, Ace. Ace leads, one game to love, third set.',
        'Γκέιμ, Ace. Προηγείται Ace, ένα μηδέν, τρίτο σετ.',
      ),
      (
        '00000',
        '',
        'Game, set and match, Ace. 7–6, 0–6, 6–0.',
        'Γκέιμ, σετ και ματς, Ace. Επτά έξι, μηδέν έξι, έξι μηδέν.',
      ),
    ]:
      court.games(games).points(points)
      self.assertEqual((court.call(), court.aloud()), (call, aloud))

  def test_a_score_that_somebody_typed(self):
    court = Court()
    for values, call, aloud in [
      ({'sets': [[4, 2]], 'points': [0, 3], 'server': 0}, 'Love–forty.', 'Μηδέν σαράντα.'),
      ({'sets': [[4, 2]], 'points': [0, 3], 'server': 1}, 'Forty–love.', 'Σαράντα μηδέν.'),
      (
        {'sets': [[4, 3]], 'server': 0},
        'Ace leads, four games to three, first set.',
        'Προηγείται Ace, τέσσερα τρία, πρώτο σετ.',
      ),
      (
        {'sets': [[6, 3], [0, 0]]},
        'Game and first set, Ace, six games to three.',
        'Γκέιμ και πρώτο σετ, Ace, έξι τρία.',
      ),
      ({'sets': [[6, 3], [6, 6]], 'points': [2, 2], 'server': 0}, 'Two all.', 'Δύο όλα.'),
      ({'sets': [[0, 0]]}, '', ''),
      (
        {'sets': [[6, 3], [6, 0]]},
        'Game, set and match, Ace. 6–3, 6–0.',
        'Γκέιμ, σετ και ματς, Ace. Έξι τρία, έξι μηδέν.',
      ),
    ]:
      self.assertIsNone(court.tap(FIX, **values), call)
      self.assertEqual((court.call(), court.aloud()), (call, aloud))

  def test_a_last_set_that_is_only_a_tie_break(self):
    court = Court().sets('64 36')
    court.tap(SUPER)
    for points, call, aloud in [
      ('', 'Super tie-break. Love to serve.', 'Σούπερ τάι μπρέικ. Στο σερβίς, Love.'),
      ('01' * 12 + '0', 'Thirteen–twelve, Ace.', 'Δεκατρία δώδεκα, Ace.'),
      (
        '0',
        'Game, set and match, Ace. 6–4, 3–6, 14–12.',
        'Γκέιμ, σετ και ματς, Ace. Έξι τέσσερα, τρία έξι, δεκατέσσερα δώδεκα.',
      ),
    ]:
      self.assertEqual((court.points(points).call(), court.aloud()), (call, aloud))

  def test_one_more_set(self):
    court = Court().sets('64 64')
    court.tap(MORE)
    self.assertEqual(court.call(), 'Third set. Ace to serve.')
    self.assertEqual(court.aloud(), 'Τρίτο σετ. Στο σερβίς, Ace.')

  def test_the_voice_says_it_once(self):
    court = Court().points('0')
    self.assertEqual(court.aloud('en'), 'Fifteen love.')
    # They only stand the other way round: what is written stays, and nobody repeats it.
    court.tap(ENDS)
    self.assertEqual((court.call(), court.aloud('en'), court.aloud()), ('Fifteen–love.', '', ''))
    self.assertEqual(court.points('0').aloud(), 'Τριάντα μηδέν.')
    court.tap(SERVE, side=1)
    self.assertEqual((court.call(), court.aloud()), ('', ''))

  def test_a_game_to_love_is_a_mash(self):
    def mash(court):
      return [live_score.aloud(court.score, NAMES, lang)['mash'] for lang in ('el', 'en')]

    ties = '01' * 6
    # Any game, the one that wins the set or the match too, and a tie-break.
    for court in (
      Court().points('0000'),
      Court().points('00101111').points('1111'),
      Court().games('00000').points('0000'),
      Court().games('0' * 11).points('0000'),
      Court().games(ties).points('1' * 7),
    ):
      self.assertEqual(mash(court), ['Πουρές!', 'Mashed!'], court.call())
    # Not before it is over, nor when nobody knows its points.
    for court in (
      Court(),
      Court().points('000'),
      Court().points('00010'),
      Court().points('0000').points('0'),
      Court().games('0'),
      Court().points('00').games('0'),
      Court().sets('60'),
      Court().games(ties).points('10' + '1' * 6),
    ):
      self.assertEqual(mash(court), ['', ''], court.call())
    court = Court().points('0000')
    court.tap(ENDS)
    self.assertEqual(mash(court), ['', ''])

  def test_the_umpire_has_every_word_in_both_languages(self):
    blank = re.compile(r'\{\w+\}')
    english, greek = live_score.UMPIRE['en'], live_score.UMPIRE['el']
    self.assertEqual(list(english), list(greek))
    for what, words in greek.items():
      if isinstance(words, list):
        self.assertEqual(len(words), len(english[what]), what)
        continue
      # A Greek voice can read a dash as a minus, and Latin letters as it likes.
      self.assertNotRegex(blank.sub('', words), '[a-zA-Z–-]', what)
      self.assertLessEqual(set(blank.findall(words)), set(blank.findall(english[what])), what)


class WholeMatchTest(unittest.TestCase):
  def test_a_match_that_plays_itself(self):
    for seed in range(60):
      actions = live_demo.play(NOW, chance=random.Random(seed).uniform(0.2, 0.8), seed=seed)
      score = live_score.replay(actions, chance=0.5)
      count = score.count
      with self.subTest(seed=seed):
        self.assertEqual(max(score.sets_won), 2)
        self.assertEqual(score.line[-1], float(score.winner == 0))
        self.assertTrue(all(live_score.set_winner(one['games']) is not None for one in score.sets))
        self.assertEqual(sum(count['points']), sum(len(game['points']) for game in score.book))
        self.assertEqual(sum(count['points']), sum(count['served']))
        self.assertEqual(sum(count['match_taken']), 1)
        games = [game for game in score.book if not game['tiebreak']]
        self.assertEqual(sum(game['broke'] for game in games), sum(count['broke']))
        self.assertEqual(count['broke'], count['break_taken'])
        servers = [game['server'] for game in score.book]
        self.assertTrue(all(a != b for a, b in zip(servers, servers[1:])))
        played = live_score.seconds_played(score, None, ended=score.at)
        self.assertEqual(played, sum(one['seconds'] for one in score.sets))
        self.assertTrue(live_score.call(score, NAMES).startswith('Game, set and match'))

  def test_a_match_that_goes_on_by_itself(self):
    for court in (Court().points('0110'), Court(server=None), Court(server=None).sets('46')):
      later = court.now + timedelta(minutes=1)
      actions = live_demo.play(later, seed=3, actions=court.actions)
      self.assertEqual(actions[: len(court.actions)], court.actions)
      self.assertEqual([action['n'] for action in actions], list(range(1, len(actions) + 1)))
      self.assertIsNotNone(live_score.replay(actions).winner)
      self.assertEqual(
        live_score.replay(actions, now=later - timedelta(seconds=1)).text(), court.score.text()
      )

  def test_the_future_hasnt_happened(self):
    actions = live_demo.good_match(NOW)
    score = live_score.replay(actions)
    self.assertEqual(len(score.sets), 3)
    half = live_score.replay(actions, now=NOW + (score.at - NOW) / 2)
    self.assertIsNone(half.winner)
    self.assertIsNone(live_score.replay(actions, now=NOW - timedelta(seconds=1)).started)


if __name__ == '__main__':
  unittest.main()
