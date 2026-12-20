"""Tests for the Race to the Poures Finals (the points of a year):

python tests/slam_race_test.py
"""

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import rating  # noqa: E402
import slam_race  # noqa: E402
import slams  # noqa: E402

K = 30


def match(day, p1, p2, s1, s2, elo1=1500, elo2=1500):
  return (day, p1, p2, s1, s2, elo1, elo2, 0, 0)


def by_player(table):
  return dict((row['player'], row) for row in table)


class CalendarTest(unittest.TestCase):
  def test_january_to_the_end_of_november(self):
    self.assertEqual(slam_race.window(2027), (date(2027, 1, 1), date(2027, 11, 30)))
    self.assertEqual(slam_race.phase(2027, date(2026, 12, 31)), 'ahead')
    self.assertEqual(slam_race.phase(2027, date(2027, 1, 1)), 'open')
    self.assertEqual(slam_race.phase(2027, date(2027, 11, 30)), 'open')
    self.assertEqual(slam_race.phase(2027, date(2027, 12, 1)), 'closed')
    self.assertEqual(slam_race.phase(2027, date(2028, 3, 1)), 'closed')

  def test_days_left(self):
    self.assertEqual(slam_race.days_left(2027, date(2027, 11, 1)), 29)
    self.assertEqual(slam_race.days_left(2027, date(2027, 11, 30)), 0)
    self.assertEqual(slam_race.days_left(2027, date(2027, 12, 20)), 0)

  def test_years_with_a_race(self):
    rows = [match(date(2024, 12, 5), 'a', 'b', 2, 0), match(date(2025, 6, 1), 'a', 'b', 2, 0)]
    # December is outside every Race, so 2024 has none; this year always has one.
    self.assertEqual(slam_race.years(rows, date(2027, 1, 1)), [2025, 2027])
    self.assertEqual(slam_race.years([], date(2026, 12, 20)), [2026])


class FinalsCalendarTest(unittest.TestCase):
  def test_the_finals_start_the_day_after_the_race(self):
    self.assertEqual(slam_race.finals_day(2027), date(2027, 12, 1))

  def test_the_season_to_set_them_up(self):
    # From the start of the run-up to the end of the next January.
    self.assertIsNone(slam_race.season(date(2027, 10, 31)))
    self.assertEqual(slam_race.season(date(2027, 11, 1)), 2027)
    self.assertEqual(slam_race.season(date(2027, 12, 31)), 2027)
    self.assertEqual(slam_race.season(date(2028, 1, 1)), 2027)
    self.assertEqual(slam_race.season(date(2028, 1, 31)), 2027)
    self.assertIsNone(slam_race.season(date(2028, 2, 1)))

  def test_a_rehearsal_takes_the_last_race(self):
    self.assertEqual(slam_race.last_race(date(2027, 6, 1)), 2026)
    self.assertEqual(slam_race.last_race(date(2027, 11, 20)), 2027)
    self.assertEqual(slam_race.last_race(date(2028, 1, 10)), 2027)
    self.assertEqual(slam_race.last_race(date(2028, 2, 10)), 2027)

  def test_the_run_up_hurries_once_a_week_until_the_race_closes(self):
    days = slam_race.nudge_days(2027)
    self.assertEqual(days, [date(2027, 11, day) for day in (1, 8, 15, 22, 29)])
    self.assertTrue(all(slam_race.phase(2027, day) == 'open' for day in days))

  def test_the_reminders_to_set_them_up(self):
    self.assertEqual(slam_race.setup_days(2027), [date(2027, 11, 24), date(2027, 12, 1)])

  def test_four_or_eight_by_how_many_play(self):
    self.assertEqual(
      [slam_race.suggested_places(count) for count in (0, 3, 8, 15, 16, 30)], [4, 4, 4, 4, 8, 8]
    )


class PointsTest(unittest.TestCase):
  def test_a_set_against_an_equal_player_is_half_the_k(self):
    self.assertEqual(slam_race.set_points(1500, 1500, 2, 1, K), (30.0, 15.0))
    self.assertEqual(slam_race.set_points(1500, 1500, 0, 0, K), (0.0, 0.0))

  def test_a_set_is_worth_what_it_moves_the_elo(self):
    # Winning 2-0 moves the Elo by exactly the two sets; so does a 0-2.
    won, lost = slam_race.set_points(1400, 1600, 2, 0, K)
    self.assertAlmostEqual(won, rating.match_diff(1400, 1600, 2, 0, K)[0])
    self.assertEqual(lost, 0)
    won, lost = slam_race.set_points(1400, 1600, 0, 2, K)
    self.assertEqual(won, 0)
    self.assertAlmostEqual(lost, rating.match_diff(1400, 1600, 0, 2, K)[1])

  def test_a_set_against_a_stronger_player_is_worth_more(self):
    underdog, favourite = slam_race.set_points(1400, 1600, 1, 1, K)
    self.assertAlmostEqual(underdog, 22.8, places=1)
    self.assertAlmostEqual(favourite, 7.2, places=1)
    self.assertAlmostEqual(underdog + favourite, K)

  def test_lost_sets_cost_nothing(self):
    table = slam_race.standings([match(date(2027, 3, 1), 'a', 'b', 2, 0)], 2027, K)
    self.assertEqual(
      [(row['player'], row['points'], row['sets'], row['matches']) for row in table],
      [('a', 30.0, 2, 1), ('b', 0.0, 0, 1)],
    )
    # A 1-2 is worth more than not playing: the set won counts.
    table = slam_race.standings([match(date(2027, 3, 1), 'a', 'b', 2, 1)], 2027, K)
    self.assertEqual(by_player(table)['b']['points'], 15.0)

  def test_every_match_of_the_race_counts_and_nothing_else(self):
    rows = [
      match(date(2026, 12, 31), 'a', 'b', 2, 0),  # last year's December
      match(date(2027, 1, 1), 'a', 'b', 2, 0),
      match(date(2027, 6, 9), 'b', 'c', 2, 1),
      match(date(2027, 11, 30), 'a', 'c', 1, 0),
      match(date(2027, 12, 1), 'c', 'a', 3, 0),  # the Race is closed
    ]
    table = by_player(slam_race.standings(rows, 2027, K))
    self.assertEqual(
      (table['a']['points'], table['a']['sets'], table['a']['matches']), (45.0, 3, 2)
    )
    self.assertEqual((table['b']['points'], table['b']['matches']), (30.0, 2))
    self.assertEqual((table['c']['points'], table['c']['matches']), (15.0, 2))
    self.assertEqual(slam_race.standings(rows, 2028, K), [])

  def test_the_order(self):
    rows = [
      match(date(2027, 2, 1), 'a', 'b', 2, 0),
      match(date(2027, 2, 2), 'c', 'd', 2, 0),
      match(date(2027, 2, 3), 'c', 'd', 0, 0),
      match(date(2027, 2, 4), 'e', 'd', 1, 1, 1500, 1500),
      match(date(2027, 2, 5), 'e', 'd', 1, 0, 1600, 1400),
    ]
    table = slam_race.standings(rows, 2027, K)
    # a and c have 30 each from two sets: a played fewer matches. e has
    # two sets too, one of them against a weaker player, so fewer points.
    self.assertEqual([row['player'] for row in table], ['a', 'c', 'e', 'd', 'b'])
    self.assertLess(by_player(table)['e']['points'], 30)

  def test_points_are_whole_and_level_players_go_by_sets(self):
    rows = [
      match(date(2027, 2, 1), 'a', 'b', 1, 0, 1400, 1600),  # one set worth 22.8
      match(date(2027, 2, 2), 'c', 'd', 2, 0, 1588, 1500),  # two sets worth 22.6
    ]
    table = slam_race.standings(rows, 2027, K)
    # Both show 23 points: the fraction nobody sees doesn't put a ahead.
    self.assertEqual(
      [(row['player'], row['points'], row['sets']) for row in table[:2]],
      [('c', 23, 2), ('a', 23, 1)],
    )
    self.assertGreater(by_player(table)['a']['set_points'], by_player(table)['c']['set_points'])
    self.assertIsInstance(table[0]['points'], int)


def knockout(played=None, dropped=None, lines=(1, 4, 3, 2)):
  return slams.build(list(lines), played, dropped)


class BonusTest(unittest.TestCase):
  def test_the_bonus_of_a_knockout(self):
    played = {'0-0': [(1, 4, 2, 0)], '0-1': [(2, 3, 2, 1)]}
    self.assertEqual(slam_race.placings(knockout(played)), {})  # not over yet
    played['1-0'] = [(2, 1, 2, 1)]
    self.assertEqual(
      slam_race.placings(knockout(played)),
      {2: slam_race.CHAMPION, 1: slam_race.RUNNER_UP, 4: slam_race.SEMI, 3: slam_race.SEMI},
    )

  def test_the_bonus_goes_on_top_of_the_sets(self):
    rows = [match(date(2027, 5, 1), 1, 4, 2, 0), match(date(2027, 5, 8), 2, 1, 2, 1)]
    places = {2: slam_race.CHAMPION, 1: slam_race.RUNNER_UP, 4: slam_race.SEMI, 3: slam_race.SEMI}
    table = by_player(slam_race.standings(rows, 2027, K, [(date(2027, 5, 8), 'open', places)]))
    self.assertEqual(
      (table[2]['points'], table[2]['set_points'], table[2]['bonus']), (180.0, 30.0, 150)
    )
    self.assertEqual((table[1]['points'], table[1]['bonus']), (135.0, 90))
    self.assertEqual((table[4]['points'], table[4]['bonus'], table[4]['matches']), (45.0, 45, 1))
    # 3 got to the semi-final on a walkover and played no match: still on the board.
    self.assertEqual(
      (table[3]['points'], table[3]['matches'], table[3]['slams']),
      (45.0, 0, [('open', slam_race.SEMI, 45)]),
    )

  def test_two_slams_add_up(self):
    results = [
      (date(2027, 4, 1), 'spring', {1: slam_race.CHAMPION, 2: slam_race.RUNNER_UP}),
      (date(2027, 10, 1), 'autumn', {2: slam_race.CHAMPION, 1: slam_race.SEMI}),
    ]
    table = by_player(slam_race.standings([], 2027, K, results))
    self.assertEqual((table[1]['bonus'], table[2]['bonus']), (195, 240))
    self.assertEqual([slam for slam, _, _ in table[2]['slams']], ['spring', 'autumn'])

  def test_a_slam_that_ends_outside_the_race_adds_nothing(self):
    places = {1: slam_race.CHAMPION, 2: slam_race.RUNNER_UP}
    for day in (date(2027, 12, 1), date(2026, 11, 30), None):
      self.assertEqual(slam_race.standings([], 2027, K, [(day, 'open', places)]), [])
    self.assertEqual(
      len(slam_race.standings([], 2027, K, [(date(2027, 11, 30), 'open', places)])), 2
    )

  def test_a_place_reached_is_kept_by_whoever_drops_out(self):
    # 1 wins the semi-final and then drops out: the final is 2's without a
    # match, and 1 is still the finalist.
    played = {'0-0': [(1, 4, 2, 0)], '0-1': [(2, 3, 2, 1)]}
    self.assertEqual(
      slam_race.placings(knockout(played, [1])),
      {2: slam_race.CHAMPION, 1: slam_race.RUNNER_UP, 4: slam_race.SEMI, 3: slam_race.SEMI},
    )
    # 3 drops out before the semi-final: a semi-finalist all the same.
    played = {'0-0': [(1, 4, 2, 0)], '1-0': [(1, 2, 2, 0)]}
    self.assertEqual(
      slam_race.placings(knockout(played, [3])),
      {1: slam_race.CHAMPION, 2: slam_race.RUNNER_UP, 4: slam_race.SEMI, 3: slam_race.SEMI},
    )

  def test_nobody_across_nobody_to_reward(self):
    # Three players: 1 has a bye in the semi-final, so only one lost there.
    played = {'0-1': [(2, 3, 2, 0)], '1-0': [(1, 2, 2, 0)]}
    self.assertEqual(
      slam_race.placings(knockout(played, lines=(1, None, 3, 2))),
      {1: slam_race.CHAMPION, 2: slam_race.RUNNER_UP, 3: slam_race.SEMI},
    )
    # Everyone dropped out: no champion, no finalist.
    self.assertEqual(slam_race.placings(knockout({}, [1, 2, 3, 4])), {})

  def test_groups(self):
    lines = [1, 2, 3, 4, 5, 6, 7]
    plan = slams.group_plan([4, 3])
    played = {}
    for winner, loser in [
      (1, 2),
      (1, 3),
      (1, 4),
      (2, 3),
      (2, 4),
      (3, 4),
      (5, 6),
      (5, 7),
      (6, 7),
      (6, 1),
      (5, 2),
      (5, 6),
    ]:
      slot = slams.find_slot(slams.play(plan, lines, played, None, lines), winner, loser)
      played.setdefault(slot['key'], []).append((winner, loser, 2, 0))
    rounds = slams.play(plan, lines, played, None, lines)
    self.assertEqual(
      slam_race.placings(rounds),
      {5: slam_race.CHAMPION, 6: slam_race.RUNNER_UP, 1: slam_race.SEMI, 2: slam_race.SEMI},
    )
    # One group and its final: no semi-finals, so no third bonus.
    lines = [1, 2, 3]
    plan = slams.group_plan([3])
    played = {
      'G0-0-1': [(1, 2, 2, 0)],
      'G0-0-2': [(1, 3, 2, 0)],
      'G0-1-2': [(2, 3, 2, 0)],
      'F': [(2, 1, 2, 1)],
    }
    self.assertEqual(
      slam_race.placings(slams.play(plan, lines, played, None, lines)),
      {2: slam_race.CHAMPION, 1: slam_race.RUNNER_UP},
    )

  def test_double_elimination(self):
    # Nobody is out after the main bracket's last match: third and fourth
    # are the last two to leave the second bracket.
    played = {
      '0-0': [(1, 4, 2, 0)],
      '0-1': [(3, 2, 0, 2)],
      '1-0': [(1, 2, 2, 1)],
      'L0-0': [(3, 4, 2, 0)],
      'L1-0': [(2, 3, 2, 0)],
      'F': [(2, 1, 2, 0)],
    }
    rounds = slams.play(slams.double_plan(4), [1, 4, 3, 2], played)
    self.assertEqual(slams.semi_final_losers(rounds), [3, 4])
    self.assertEqual(
      slam_race.placings(rounds),
      {2: slam_race.CHAMPION, 1: slam_race.RUNNER_UP, 3: slam_race.SEMI, 4: slam_race.SEMI},
    )
    plan = dict((spec['key'], spec) for specs in slams.double_plan(8) for spec in specs)
    self.assertEqual(
      (plan['L3-0']['src_a'], plan['L3-0']['src_b']), (('win', 'L2-0'), ('lose', '2-0'))
    )


class PlacesTest(unittest.TestCase):
  def table(self, count):
    return [dict(player=index, points=100.0 - 10 * index) for index in range(1, count + 1)]

  def test_places_and_the_points_to_the_place_above(self):
    rows = slam_race.number(self.table(3))
    self.assertEqual(
      [(row['place'], row['behind']) for row in rows], [(1, None), (2, 10.0), (3, 10.0)]
    )

  def test_the_lines_under_the_top_four_and_the_top_eight(self):
    rows = slam_race.number(self.table(10))
    self.assertEqual([row['cut'] for row in rows], [4, 4, 4, 4, 8, 8, 8, 8, None, None])
    self.assertEqual(
      [row['line'] for row in rows], [None, None, None, 4, None, None, None, 8, None, None]
    )
    # Nobody under a line: no line to draw.
    self.assertEqual([row['line'] for row in slam_race.number(self.table(4))], [None] * 4)
    self.assertEqual(
      [row['line'] for row in slam_race.number(self.table(6))], [None, None, None, 4, None, None]
    )

  def test_one_line_once_the_finals_have_their_size(self):
    rows = slam_race.number(self.table(10), places=(8,))
    self.assertEqual([row['cut'] for row in rows], [8] * 8 + [None, None])
    self.assertEqual([row['line'] for row in rows], [None] * 7 + [8, None, None])
    rows = slam_race.number(self.table(10), places=(4,))
    self.assertEqual([row['line'] for row in rows], [None, None, None, 4] + [None] * 6)

  def test_whoever_left_the_ranking_keeps_the_row_and_not_the_place(self):
    table = self.table(6)
    rows = slam_race.number(table, out=[2, 5])
    self.assertEqual([row['place'] for row in rows], [1, None, 2, 3, None, 4])
    self.assertEqual([row['cut'] for row in rows], [4, None, 4, 4, None, 4])
    # The gap is to the place above, over the row in between.
    self.assertEqual(rows[2]['behind'], 20.0)
    # The rows of the standings themselves are left alone (they are cached).
    self.assertNotIn('place', table[0])


if __name__ == '__main__':
  unittest.main()
