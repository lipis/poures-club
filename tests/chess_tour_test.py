"""Tests for the Poures Chess Tour and its World Championship (points, draw, matches, titles):

python tests/chess_tour_test.py
"""

from datetime import date
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import chess_title  # noqa: E402
import chess_tour  # noqa: E402


def game(white, black, result, day):
  return {
    'White': white,
    'Black': black,
    'Result': result,
    'EndDate': day.strftime('%Y.%m.%d'),
    'TimeControl': '1/259200',
  }


class CalendarTest(unittest.TestCase):
  def test_from_december_to_november(self):
    self.assertEqual(chess_tour.window(2027), (date(2026, 12, 1), date(2027, 11, 30)))
    self.assertEqual(chess_tour.year_of(date(2026, 11, 30)), 2026)
    self.assertEqual(chess_tour.year_of(date(2026, 12, 1)), 2027)
    self.assertEqual(chess_tour.year_of(date(2027, 1, 1)), 2027)
    self.assertTrue(chess_tour.is_open(2027, date(2026, 12, 1)))
    self.assertFalse(chess_tour.is_open(2026, date(2026, 12, 1)))

  def test_the_championship_to_play_is_the_one_of_the_last_tour(self):
    self.assertEqual(chess_tour.closed_year(date(2026, 12, 30)), 2026)
    self.assertEqual(chess_tour.closed_year(date(2027, 11, 30)), 2026)
    self.assertEqual(chess_tour.closed_year(date(2027, 12, 1)), 2027)

  def test_years_and_days(self):
    self.assertEqual(chess_tour.years(date(2026, 11, 30)), [2026])
    self.assertEqual(chess_tour.years(date(2026, 12, 30)), [2026, 2027])
    self.assertEqual(chess_tour.days_left(2027, date(2027, 11, 1)), 29)
    self.assertEqual(chess_tour.days_left(2026, date(2026, 12, 30)), 0)

  def test_final_once_the_games_of_its_last_days_are_in(self):
    self.assertFalse(chess_tour.is_final(2026, date(2026, 11, 30)))
    self.assertTrue(chess_tour.is_final(2026, date(2026, 12, 7)))
    self.assertFalse(chess_tour.is_final(2026, None))
    self.assertEqual(chess_tour.next_update(date(2026, 12, 30)), date(2027, 1, 4))
    self.assertEqual(chess_tour.next_update(date(2027, 1, 4)), date(2027, 1, 11))


class PointsTest(unittest.TestCase):
  def table(self, *games):
    return chess_tour.standings(games, 2027)

  def test_three_for_a_win_one_for_a_draw(self):
    day = date(2027, 3, 1)
    table = self.table(
      game('Ann', 'ben', '1-0', day),
      game('ben', 'ann', '1/2-1/2', day),
      game('cat', 'ann', '1-0', day),
    )
    self.assertEqual([row['player'] for row in table], ['ann', 'cat', 'ben'])
    ann, cat, ben = table
    self.assertEqual((ann['points'], ann['won'], ann['drawn'], ann['lost']), (4, 1, 1, 1))
    self.assertEqual((cat['points'], cat['games']), (3, 1))
    self.assertEqual(ben['points'], 1)

  def test_only_what_ends_inside_it(self):
    table = self.table(
      game('ann', 'ben', '1-0', date(2026, 11, 30)),
      game('ann', 'ben', '1-0', date(2026, 12, 1)),
      game('ann', 'ben', '1-0', date(2027, 11, 30)),
      game('ann', 'ben', '1-0', date(2027, 12, 1)),
    )
    self.assertEqual([(row['player'], row['points']) for row in table], [('ann', 6), ('ben', 0)])

  def test_level_on_points(self):
    day = date(2027, 3, 1)
    # Three points each: one win is more than three draws, and in one game more than in two.
    draws = [game('ann', other, '1/2-1/2', day) for other in ('dan', 'eve', 'fay')]
    table = self.table(
      *draws,
      game('ben', 'fay', '1-0', day),
      game('ben', 'cat', '0-1', day),
      game('gil', 'fay', '1-0', day),
    )
    self.assertEqual([row['player'] for row in table][:4], ['cat', 'gil', 'ben', 'ann'])

  def test_the_champion_gives_the_place_to_the_next(self):
    rows = [
      dict(player=player, points=points) for player, points in zip('abcdefg', range(70, 0, -10))
    ]
    found = chess_tour.number(rows, champion='b')
    self.assertEqual([row['place'] for row in found], [1, None, 2, 3, 4, 5, 6])
    self.assertEqual([row['behind'] for row in found], [None, None, 20, 10, 10, 10, 10])
    self.assertEqual([row['player'] for row in found if row['is_in']], ['a', 'c', 'd', 'e'])
    self.assertEqual([row['player'] for row in found if row['is_line']], ['e'])

  def test_no_line_when_nobody_is_under_it(self):
    rows = [dict(player=player, points=1) for player in 'abcd']
    self.assertFalse(any(row['is_line'] for row in chess_tour.number(rows)))


class CandidatesTest(unittest.TestCase):
  def test_the_best_without_the_champion(self):
    self.assertEqual(chess_title.candidates('abcdef', champion='b'), ['a', 'c', 'd', 'e'])

  def test_a_no_gives_the_place_to_the_next(self):
    self.assertEqual(chess_title.candidates('abcdef', 'b', declined='c'), ['a', 'd', 'e', 'f'])

  def test_whoever_the_arbiter_puts_in_is_one_more(self):
    self.assertEqual(chess_title.candidates('abcdefg', 'b', added='g'), ['a', 'c', 'd', 'e', 'g'])
    # Also when they would be in without it, or have no points at all.
    self.assertEqual(
      chess_title.candidates('abcdefg', 'b', added='az'), ['a', 'c', 'd', 'e', 'f', 'z']
    )
    self.assertEqual(chess_title.candidates('abcdefg', 'b', added='b'), ['a', 'c', 'd', 'e'])

  def test_never_more_than_a_draw_can_take(self):
    self.assertEqual(len(chess_title.candidates(range(20), added=range(4, 14))), chess_title.MOST)

  def test_enough_for_a_draw(self):
    self.assertTrue(chess_title.can_draw('a', 'z'))
    self.assertFalse(chess_title.can_draw('', 'z'))
    self.assertFalse(chess_title.can_draw('a'))
    self.assertTrue(chess_title.can_draw('ab'))


def won(match, white, black, result='1-0'):
  return dict(match=match, white=white, black=black, result=result)


class ChampionshipTest(unittest.TestCase):
  def draw(self, players='abcd', champion='z', seed=1):
    return chess_title.draw(list(players), champion, random.Random(seed))

  def pair(self, drawn, key, games=()):
    return chess_title.find(chess_title.play(drawn, games), key).players

  def test_the_best_two_can_only_meet_at_the_end(self):
    for seed in range(20):
      drawn = self.draw(seed=seed)
      self.assertEqual((drawn['lines'][0], drawn['lines'][3]), ('a', 'b'))
      self.assertEqual(sorted(drawn['lines'][1:3]), ['c', 'd'])
      self.assertEqual([player for _line, player in drawn['steps']][:2], ['a', 'b'])
      self.assertEqual(set(drawn['white']), {'1-0', '1-1', '2-0', 'title'})
      self.assertLessEqual(set(drawn['white'].values()), {0, 1})

  def test_every_size_has_one_title_match(self):
    for count in range(1, chess_title.MOST + 1):
      drawn = self.draw(range(count), champion='z')
      rounds = chess_title.play(drawn)
      found = chess_title.matches(rounds)
      # Everybody but one of them has to be beaten, and then comes the champion.
      self.assertEqual(len(found), count, count)
      self.assertEqual([match.is_title for match in found].count(True), 1)
      self.assertEqual(chess_title.title_match(rounds).players[0], 'z')
      self.assertEqual(chess_title.title_match(rounds).count, 4)

  def test_an_open_title_is_played_for_by_the_candidates(self):
    for count in range(2, chess_title.MOST + 1):
      drawn = self.draw(range(count), champion=None)
      found = chess_title.matches(chess_title.play(drawn))
      self.assertEqual(len(found), count - 1, count)
      self.assertTrue(found[-1].is_title)
      self.assertEqual(found[-1].count, 4)

  def test_one_candidate_goes_straight_to_the_title_match(self):
    match = chess_title.title_match(chess_title.play(self.draw('a')))
    self.assertEqual((match.players, match.state), (['z', 'a'], chess_title.OPEN))

  def test_the_way_to_the_champion(self):
    drawn = self.draw()
    a, c = self.pair(drawn, '1-0')
    d, b = self.pair(drawn, '1-1')
    self.assertEqual((a, b), ('a', 'b'))
    games = [won('1-0', a, c), won('1-1', d, b), won('1-1', b, d, '1/2-1/2')]
    rounds = chess_title.play(drawn, games)
    # One win is enough for whoever did better in the tour, and not for the other one.
    self.assertEqual(chess_title.find(rounds, '1-0').winner_id, 'a')
    self.assertEqual(chess_title.find(rounds, '1-1').winner_id, d)
    self.assertEqual(chess_title.find(rounds, '2-0').players, ['a', d])
    self.assertEqual(chess_title.title_match(rounds).state, chess_title.WAITING)
    games += [won('2-0', 'a', d, '1/2-1/2'), won('2-0', d, 'a', '1/2-1/2')]
    rounds = chess_title.play(drawn, games)
    final = chess_title.find(rounds, '2-0')
    self.assertEqual((final.winner_id, final.how), ('a', chess_title.LEVEL))
    self.assertEqual(chess_title.title_match(rounds).players, ['z', 'a'])
    self.assertIsNone(chess_title.champion_of(rounds))

  def title(self, *results):
    """A title match of these results, each with who had White, against the only candidate."""
    drawn = self.draw('a')
    games = [won('title', white, 'a' if white == 'z' else 'z', result) for white, result in results]
    return chess_title.title_match(chess_title.play(drawn, games))

  def test_a_drawn_title_match_keeps_the_champion(self):
    match = self.title(('z', '1/2-1/2'), ('a', '1/2-1/2'), ('z', '1/2-1/2'), ('a', '1/2-1/2'))
    self.assertEqual((match.winner_id, match.how), ('z', chess_title.LEVEL))
    match = self.title(('z', '0-1'), ('a', '1-0'), ('z', '1-0'), ('a', '0-1'))
    self.assertEqual((match.winner_id, match.score), ('z', [2.0, 2.0]))

  def test_you_have_to_beat_the_champ(self):
    match = self.title(('z', '0-1'), ('a', '1-0'))
    self.assertIsNone(match.winner)  # 0-2, and the champion can still make it 2-2
    self.assertEqual((match.needs(0), match.needs(1)), (2, 0.5))
    match = self.title(('z', '0-1'), ('a', '1-0'), ('z', '1/2-1/2'))
    self.assertEqual((match.winner_id, match.how), ('a', chess_title.SCORE))

  def test_nothing_counts_after_the_end(self):
    match = self.title(('z', '1-0'), ('a', '0-1'), ('z', '0-1'))
    self.assertEqual((match.winner_id, match.score, len(match.games)), ('z', [2.0, 0.0], 2))
    self.assertEqual([slot['is_off'] for slot in match.slots()], [False, False, True, True])

  def test_half_of_the_games_with_each_colour(self):
    match = self.title(('z', '1/2-1/2'), ('z', '1/2-1/2'), ('z', '1-0'))
    self.assertEqual(len(match.games), 2)
    self.assertFalse(match.has_white('z'))
    self.assertTrue(match.has_white('a'))
    whites = [slot['white'] for slot in match.slots()]
    self.assertEqual(whites.count(0), 2)
    self.assertNotEqual(whites[0], whites[1])

  def test_the_arbiter_has_the_last_word(self):
    drawn = self.draw()
    rounds = chess_title.play(drawn, rulings={'1-0': {'winner': self.pair(drawn, '1-0')[1]}})
    match = chess_title.find(rounds, '1-0')
    self.assertEqual((match.winner, match.how), (1, chess_title.RULING))
    # Of somebody who isn't in the match, it says nothing.
    rounds = chess_title.play(drawn, rulings={'1-0': {'winner': 'b'}})
    self.assertEqual(chess_title.find(rounds, '1-0').state, chess_title.OPEN)

  def test_a_result_that_is_taken_back(self):
    drawn = self.draw('ab')
    games = [won('1-0', 'a', 'b'), won('title', 'a', 'z')]
    self.assertEqual(chess_title.title_match(chess_title.play(drawn, games)).score, [0.0, 1.0])
    # Without the first one nobody plays the champion yet, and what they played waits.
    match = chess_title.title_match(chess_title.play(drawn, games[1:]))
    self.assertEqual((match.state, match.games), (chess_title.WAITING, []))

  def test_somebody_in_the_place_of_somebody_else(self):
    drawn = chess_title.swap(self.draw(), 'a', 'x')
    self.assertEqual(drawn['entrants'], ['x', 'b', 'c', 'd'])
    self.assertEqual(self.pair(drawn, '1-0')[0], 'x')
    self.assertEqual(chess_title.swap(drawn, 'z', 'y')['champion'], 'y')
    rounds = chess_title.play(drawn, [won('1-0', *self.pair(drawn, '1-0'))])
    self.assertTrue(chess_title.has_played(rounds, 'x'))
    self.assertFalse(chess_title.has_played(rounds, 'b'))
    self.assertTrue(chess_title.is_out(rounds, self.pair(drawn, '1-0')[1]))
    self.assertFalse(chess_title.is_out(rounds, 'x'))

  def test_the_show(self):
    drawn = self.draw()
    seconds = chess_title.show_seconds(drawn)
    self.assertEqual(chess_title.revealed(drawn, -5), 0)
    self.assertEqual(chess_title.revealed(drawn, chess_title.STEP), 1)
    self.assertEqual(chess_title.revealed(drawn, seconds + 100), 4)
    self.assertGreater(seconds, 4 * chess_title.STEP)

  def test_a_rehearsal_comes_to_an_end(self):
    rng = random.Random(7)
    for count in (1, 4, 7):
      drawn, games = self.draw(range(count), champion='z'), []
      for _n in range(60):
        rounds = chess_title.play(drawn, games)
        match = next((m for m in chess_title.matches(rounds) if m.state == chess_title.OPEN), None)
        if not match:
          break
        games.append(dict(chess_title.pretend(match, {'z': 1800}, rng), match=match.key))
      self.assertIsNotNone(chess_title.champion_of(rounds))


class GamesTest(unittest.TestCase):
  def setUp(self):
    drawn = chess_title.draw(['a'], 'z', random.Random(1))
    self.drawn = drawn
    self.match = chess_title.title_match(chess_title.play(drawn))

  def found(self, white, began, result='1-0', url=None):
    black = 'a' if white == 'z' else 'z'
    return dict(white=white, black=black, began=began, url=url or 'g%d' % began, result=result)

  def test_the_next_games_of_the_two(self):
    games = [
      self.found('z', 90),  # before it opened
      self.found('z', 130, None),
      self.found('a', 110),
      dict(self.found('a', 120), black='b'),
    ]
    over, live = chess_title.belongs(self.match, games, opened=100)
    self.assertEqual([game['began'] for game in over], [110])
    self.assertEqual([game['began'] for game in live], [130])

  def test_two_with_each_colour_in_the_order_they_began(self):
    games = [self.found('z', began) for began in (103, 101, 102)] + [self.found('a', 104)]
    over, _live = chess_title.belongs(self.match, games, opened=100)
    self.assertEqual([game['began'] for game in over], [101, 102, 104])

  def test_what_counts_already_or_was_taken_out(self):
    games = [self.found('z', 101), self.found('z', 102)]
    over, _live = chess_title.belongs(self.match, games, 100, known={'g101'})
    self.assertEqual([game['began'] for game in over], [102])

  def test_nothing_for_a_match_that_is_not_on(self):
    waiting = chess_title.title_match(chess_title.play(chess_title.draw(['a', 'b'], 'z')))
    self.assertEqual(chess_title.belongs(waiting, [self.found('z', 101)], 100), ([], []))

  def test_the_game_of_a_running_one_has_its_place(self):
    live = self.found(self.match.players[self.match.first], 101, None)
    slots = self.match.slots([live])
    self.assertEqual(slots[0]['running'], live)
    self.assertEqual([slot['running'] for slot in slots[1:]], [None, None, None])


class TitlesTest(unittest.TestCase):
  def test_how_many_and_since_when(self):
    found = chess_title.reigns([(2026, 'a'), (2027, 'a'), (2029, 'b'), (2030, 'a')])
    self.assertEqual(found['a'], ('a', [2026, 2027, 2030], 2030))
    self.assertEqual(found['b'], ('b', [2029], None))
    self.assertEqual(chess_title.reigns([]), {})

  def test_a_year_without_a_match_changes_nothing(self):
    self.assertEqual(chess_title.reigns([(2026, 'a'), (2028, 'a')])['a'].since, 2026)


if __name__ == '__main__':
  unittest.main()
