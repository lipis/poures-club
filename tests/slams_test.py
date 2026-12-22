"""Tests for the Slam rules (seeding, the draw, the bracket, who pays whom):

python tests/slams_test.py
"""

from datetime import datetime
from datetime import timedelta
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import slams  # noqa: E402


def players(count):
  """Ids in seed order: 1 is the best."""
  return list(range(1, count + 1))


def states(rounds):
  return [[slot['state'] for slot in slots] for slots in rounds]


def slot_of(rounds, key):
  return next(slot for slot in slams.all_slots(rounds) if slot['key'] == key)


def groups(sizes, results=(), dropped=None, order=None):
  """Groups of the players 1.. in line order (the first group gets 1.., the
  next carries on) after results: (winner, loser, winner's sets, loser's
  sets), each for the place where the two meet at that moment."""
  lines = players(sum(sizes))
  plan = slams.group_plan(sizes)
  played = {}
  for winner, loser, sets_won, sets_lost in results:
    # A match of someone who dropped out was played before they did.
    slot = slams.find_slot(
      slams.play(plan, lines, played, dropped, order or lines), winner, loser
    ) or slams.find_slot(slams.play(plan, lines, played, None, order or lines), winner, loser)
    played.setdefault(slot['key'], []).append((winner, loser, sets_won, sets_lost))
  return slams.play(plan, lines, played, dropped, order or lines)


def table(rounds, group=0, dropped=None):
  return [row['player'] for row in slams.group_tables(rounds, dropped, players(99))[group][2]]


class SignUpTest(unittest.TestCase):
  def test_top_two_are_in_by_default(self):
    ranking = [10, 20, 30, 40]
    self.assertEqual(slams.default_places(ranking, []), [10, 20])
    self.assertEqual(slams.waiting_defaults(ranking, [], []), [10, 20])
    # Confirmed: nothing left to wait for.
    self.assertEqual(slams.waiting_defaults(ranking, [10, 20], []), [])

  def test_a_no_passes_the_place_down(self):
    ranking = [10, 20, 30, 40]
    self.assertEqual(slams.default_places(ranking, [10]), [20, 30])
    self.assertEqual(slams.default_places(ranking, [10, 30]), [20, 40])
    # The next one down had signed up already: nobody to wait for.
    self.assertEqual(slams.waiting_defaults(ranking, [20, 30], [10]), [])


class DrawTest(unittest.TestCase):
  def test_bracket_sizes_and_seeds(self):
    self.assertEqual(
      [slams.bracket_size(n) for n in (3, 4, 5, 8, 9, 16, 17)], [4, 4, 8, 8, 16, 16, 32]
    )
    self.assertEqual(
      [slams.seed_count(n) for n in (3, 4, 5, 8, 9, 16, 17, 32)], [2, 2, 2, 2, 4, 4, 8, 8]
    )

  def test_line_ranks(self):
    self.assertEqual(slams.line_ranks(2), [1, 2])
    self.assertEqual(slams.line_ranks(4), [1, 4, 3, 2])
    self.assertEqual(slams.line_ranks(8), [1, 8, 5, 4, 3, 6, 7, 2])
    ranks = slams.line_ranks(16)
    self.assertEqual(sorted(ranks), list(range(1, 17)))
    self.assertEqual((ranks[0], ranks[-1]), (1, 2))
    # First-round pairs of a full seeding always add up to size + 1.
    self.assertTrue(all(ranks[i] + ranks[i + 1] == 17 for i in range(0, 16, 2)))

  def test_seeds_one_and_two_at_the_ends(self):
    for count in range(3, 33):
      for seed in range(5):
        draw = slams.make_draw(players(count), random.Random(seed))
        lines = draw['lines']
        self.assertEqual(lines[0], 1, count)
        self.assertEqual(lines[-1], 2, count)
        self.assertEqual(sorted(p for p in lines if p), players(count))
        self.assertEqual(len(lines), slams.bracket_size(count))

  def test_seeds_three_and_four_in_the_other_quarters(self):
    seen = set()
    for seed in range(40):
      lines = slams.make_draw(players(16), random.Random(seed))['lines']
      quarter = lambda player, lines=lines: lines.index(player) // 4
      self.assertEqual(quarter(1), 0)
      self.assertEqual(quarter(2), 3)
      self.assertEqual({quarter(3), quarter(4)}, {1, 2})
      seen.add(quarter(3))
    self.assertEqual(seen, {1, 2})  # it really is drawn

  def test_byes_go_to_the_best_seeds(self):
    # 6 players, 8 lines: seeds 1 and 2 sit next to the two empty lines.
    lines = slams.make_draw(players(6), random.Random(1))['lines']
    self.assertEqual((lines[0], lines[1]), (1, None))
    self.assertEqual((lines[6], lines[7]), (None, 2))
    # 7 players: only seed 1 gets one.
    lines = slams.make_draw(players(7), random.Random(1))['lines']
    self.assertEqual(lines[1], None)
    self.assertEqual(lines.count(None), 1)
    # Never two byes against each other.
    for count in range(3, 33):
      lines = slams.make_draw(players(count), random.Random(count))['lines']
      for index in range(0, len(lines), 2):
        self.assertFalse(lines[index] is None and lines[index + 1] is None, count)

  def test_the_show_seeds_first_then_one_name_at_a_time(self):
    draw = slams.make_draw(players(8), random.Random(3))
    steps = draw['steps']
    self.assertEqual(draw['seeds'], [1, 2])
    self.assertEqual(steps[0], [[0, 1], [7, 2]])
    self.assertEqual(len(steps), 1 + 6)
    self.assertTrue(all(len(step) == 1 for step in steps[1:]))
    # Names go onto the open lines from the top.
    self.assertEqual([step[0][0] for step in steps[1:]], [1, 2, 3, 4, 5, 6])
    self.assertEqual(slams.revealed_lines(draw, 0), [None] * 8)
    self.assertEqual(slams.revealed_lines(draw, 1), [1, None, None, None, None, None, None, 2])
    self.assertEqual(slams.revealed_lines(draw, len(steps)), draw['lines'])

  def test_three_players(self):
    draw = slams.make_draw(players(3), random.Random(0))
    self.assertEqual(draw['lines'], [1, None, 3, 2])
    self.assertEqual(slams.bye_lines(draw), [1])

  def test_the_draw_is_random(self):
    orders = {
      tuple(slams.make_draw(players(8), random.Random(seed))['lines']) for seed in range(30)
    }
    self.assertGreater(len(orders), 10)

  def test_the_whole_draw_takes_ten_minutes(self):
    draw_at = datetime(2027, 5, 1, 18, 0)
    end = draw_at + timedelta(seconds=slams.DRAW_WINDOW)
    self.assertEqual(slams.DRAW_WINDOW, 10 * 60)
    # Eight players: the seeds at once, then six names. Left alone, the site
    # starts as late as it can: five names eight seconds apart and the last
    # one ten seconds after them end on the tenth minute.
    self.assertEqual(slams.show_steps(8), 7)
    start = slams.start_alone_at(draw_at, 8)
    self.assertEqual(start, end - timedelta(seconds=5 * slams.AUTO_GAP + slams.FINALE))
    times = [start]
    for revealed in range(1, 7):
      times.append(slams.next_reveal_at(draw_at, times[-1], revealed, 7, True))
    self.assertEqual(
      [(after - before).total_seconds() for before, after in zip(times, times[1:])],
      [8, 8, 8, 8, 8, 10],
    )
    self.assertEqual(times[-1], end)

  def test_the_show_has_as_many_steps_as_expected(self):
    for count in range(3, 20):
      for fmt in (slams.KNOCKOUT, slams.DOUBLE, slams.GROUPS):
        draw = slams.draw_for(slams.resolve_format(fmt, count), players(count))
        self.assertEqual(len(draw['steps']), slams.show_steps(count), (count, fmt))

  def test_the_site_waits_for_whoever_holds_the_button(self):
    draw_at = datetime(2027, 5, 1, 18, 0)
    end = draw_at + timedelta(seconds=slams.DRAW_WINDOW)
    pressed = draw_at + timedelta(seconds=30)
    # No hurry for a name: the site steps in only when what is left of the
    # ten minutes is what the names that are left need.
    self.assertEqual(
      slams.next_reveal_at(draw_at, pressed, 1, 7, False),
      end - timedelta(seconds=4 * slams.AUTO_GAP + slams.FINALE),
    )
    self.assertEqual(
      slams.next_reveal_at(draw_at, pressed, 5, 7, False), end - timedelta(seconds=slams.FINALE)
    )
    # Once it draws alone, the names come eight seconds apart.
    self.assertEqual(
      slams.next_reveal_at(draw_at, pressed, 1, 7, True),
      pressed + timedelta(seconds=slams.AUTO_GAP),
    )

  def test_the_last_name_comes_by_itself(self):
    draw_at = datetime(2027, 5, 1, 18, 0)
    pressed = draw_at + timedelta(seconds=95)
    self.assertEqual(
      [slams.is_finale(revealed, 7) for revealed in (1, 5, 6, 7)], [False, False, True, False]
    )
    # Ten seconds after the name before it, whoever drew that one.
    for auto in (False, True):
      self.assertEqual(
        slams.next_reveal_at(draw_at, pressed, 6, 7, auto),
        pressed + timedelta(seconds=slams.FINALE),
      )
    # Three players: two seeds and one name, which is the last one already.
    self.assertEqual(slams.show_steps(3), 2)
    self.assertTrue(slams.is_finale(1, 2))
    self.assertEqual(
      slams.start_alone_at(draw_at, 3),
      draw_at + timedelta(seconds=slams.DRAW_WINDOW - slams.FINALE),
    )

  def test_a_very_big_draw_still_fits(self):
    draw_at = datetime(2027, 5, 1, 18, 0)
    self.assertEqual(slams.auto_gap(7), slams.AUTO_GAP)
    # 200 players can't have eight seconds a name: the pace quickens, and
    # the button still has half of the ten minutes.
    total = slams.show_steps(200)
    self.assertLess(slams.auto_gap(total), slams.AUTO_GAP)
    start = slams.start_alone_at(draw_at, 200)
    self.assertAlmostEqual((start - draw_at).total_seconds(), slams.DRAW_WINDOW / 2.0, places=3)

  def test_who_gets_the_button(self):
    order = slams.honour_order(9, [1, 2, 3, 4], {3: 5, 2: 5, 4: -2})
    # Last champion, top seed, longest streak (the better seed on a tie).
    self.assertEqual(order, [9, 1, 2])
    self.assertEqual(slams.honour_order(None, [1, 2, 3], {1: 4}), [1])
    self.assertEqual(slams.honour_order(1, [1, 2, 3], {}), [1])
    self.assertEqual(slams.button_holder(order, {2, 1}), 1)
    self.assertEqual(slams.button_holder(order, {2, 7}), 2)
    self.assertEqual(slams.button_holder(order, {7}), None)


class BracketTest(unittest.TestCase):
  def test_a_fresh_bracket(self):
    rounds = slams.build([1, 4, 3, 2])
    self.assertEqual(states(rounds), [['pending', 'pending'], ['waiting']])
    self.assertEqual([(s['a'], s['b']) for s in rounds[0]], [(1, 4), (3, 2)])
    self.assertFalse(slams.is_over(rounds))
    self.assertEqual(slams.champion(rounds), None)
    self.assertEqual(slams.alive(rounds), [1, 4, 3, 2])

  def test_two_sets_and_more_than_the_other_wins(self):
    for score, won in [
      ((2, 0), True),
      ((2, 1), True),
      ((3, 1), True),
      ((3, 2), True),
      ((0, 2), True),
      ((1, 0), False),
      ((1, 1), False),
      ((2, 2), False),
      ((0, 0), False),
    ]:
      self.assertEqual(slams.is_won(*score), won, score)

  def test_results_move_winners_on(self):
    played = {'0-0': [(4, 1, 2, 1)], '0-1': [(3, 2, 0, 2)]}
    rounds = slams.build([1, 4, 3, 2], played)
    self.assertEqual(states(rounds), [['done', 'done'], ['pending']])
    self.assertEqual((rounds[0][0]['winner'], rounds[0][0]['loser']), (4, 1))
    self.assertEqual((rounds[0][0]['sets_a'], rounds[0][0]['sets_b']), (1, 2))
    self.assertEqual((rounds[1][0]['a'], rounds[1][0]['b']), (4, 2))
    self.assertEqual(slams.find_slot(rounds, 2, 4)['key'], '1-0')
    self.assertEqual(slams.find_slot(rounds, 1, 4), None)
    played['1-0'] = [(2, 4, 3, 2)]
    rounds = slams.build([1, 4, 3, 2], played)
    self.assertTrue(slams.is_over(rounds))
    self.assertEqual((slams.champion(rounds), slams.runner_up(rounds)), (2, 4))
    self.assertEqual(slams.alive(rounds), [])

  def test_who_lost_in_the_semi_finals(self):
    rounds = slams.build([1, 4, 3, 2], {'0-0': [(1, 4, 2, 0)]})
    self.assertEqual(slams.semi_final_losers(rounds), [4])
    rounds = slams.build([1, 4, 3, 2], {'0-0': [(1, 4, 2, 0)], '0-1': [(2, 3, 2, 1)]})
    self.assertEqual(slams.semi_final_losers(rounds), [4, 3])
    # Eight players: whoever lost a round earlier isn't one of them.
    played = {
      '0-0': [(1, 8, 2, 0)],
      '0-1': [(4, 5, 2, 0)],
      '0-2': [(3, 6, 2, 0)],
      '0-3': [(2, 7, 2, 0)],
      '1-0': [(4, 1, 2, 1)],
      '1-1': [(2, 3, 2, 0)],
    }
    self.assertEqual(slams.semi_final_losers(slams.build([1, 8, 5, 4, 3, 6, 7, 2], played)), [1, 3])
    # A bye in the semi-final has nobody to lose it.
    self.assertEqual(
      slams.semi_final_losers(slams.build([1, None, 3, 2], {'0-1': [(2, 3, 2, 0)]})), [3]
    )

  def test_a_suspended_match_carries_on(self):
    rounds = slams.build([1, 4, 3, 2], {'0-0': [(1, 4, 1, 1)]})
    self.assertEqual(rounds[0][0]['state'], 'suspended')
    self.assertEqual(slams.find_slot(rounds, 4, 1)['key'], '0-0')
    # The next match adds up: 1-1 and then 0-1 is 1-2.
    rounds = slams.build([1, 4, 3, 2], {'0-0': [(1, 4, 1, 1), (4, 1, 1, 0)]})
    self.assertEqual((rounds[0][0]['state'], rounds[0][0]['winner']), ('done', 4))
    self.assertEqual((rounds[0][0]['sets_a'], rounds[0][0]['sets_b']), (1, 2))
    self.assertEqual(rounds[0][0]['counted'], [0, 1])
    # 1-0 then 0-1 is 1-1: still on.
    rounds = slams.build([1, 4, 3, 2], {'0-0': [(1, 4, 1, 0), (1, 4, 0, 1)]})
    self.assertEqual(rounds[0][0]['state'], 'suspended')

  def test_only_the_pair_s_matches_count_and_nothing_after_the_win(self):
    played = {'0-0': [(1, 3, 2, 0), (1, 4, 2, 0), (1, 4, 0, 2)]}
    rounds = slams.build([1, 4, 3, 2], played)
    slot = rounds[0][0]
    self.assertEqual((slot['state'], slot['winner'], slot['counted']), ('done', 1, [1]))
    self.assertEqual((slot['sets_a'], slot['sets_b']), (2, 0))

  def test_byes(self):
    rounds = slams.build([1, None, 3, 2])
    self.assertEqual(states(rounds), [['bye', 'pending'], ['waiting']])
    self.assertEqual((rounds[1][0]['a'], rounds[1][0]['b']), (1, None))
    self.assertEqual(slams.first_stop(rounds, 1)['key'], '1-0')
    self.assertEqual(slams.first_stop(rounds, 3)['key'], '0-1')
    self.assertEqual(slams.feeder(rounds, rounds[1][0], 1)['key'], '0-1')
    self.assertEqual(slams.alive(rounds), [3, 2, 1])
    # Two byes meet in the next round at once.
    rounds = slams.build([1, None, 3, 4, 5, None, None, 2])
    self.assertEqual(
      states(rounds), [['bye', 'pending', 'bye', 'bye'], ['waiting', 'pending'], ['waiting']]
    )
    self.assertEqual(slams.first_stop(rounds, 5)['key'], '1-1')

  def test_a_dropout_gives_a_walkover(self):
    rounds = slams.build([1, 4, 3, 2], dropped=[4])
    self.assertEqual(
      (rounds[0][0]['state'], rounds[0][0]['winner'], rounds[0][0]['loser']), ('walkover', 1, 4)
    )
    self.assertEqual(slams.alive(rounds, [4]), [3, 2, 1])
    # In the middle of a suspended match too.
    rounds = slams.build([1, 4, 3, 2], {'0-0': [(1, 4, 0, 1)]}, dropped=[4])
    self.assertEqual((rounds[0][0]['state'], rounds[0][0]['winner']), ('walkover', 1))
    # A match that was already won stays won; the walkover is in the next round.
    played = {'0-0': [(1, 4, 0, 2)], '0-1': [(3, 2, 2, 0)]}
    rounds = slams.build([1, 4, 3, 2], played, dropped=[4])
    self.assertEqual((rounds[0][0]['state'], rounds[0][0]['winner']), ('done', 4))
    self.assertEqual((rounds[1][0]['state'], rounds[1][0]['winner']), ('walkover', 3))
    self.assertEqual((slams.champion(rounds), slams.runner_up(rounds)), (3, 4))

  def test_dropping_out_before_the_other_side_is_known(self):
    rounds = slams.build([1, None, 3, 2], dropped=[1])
    # Empty at once: nobody waits for a player who is gone.
    self.assertEqual(states(rounds), [['empty', 'pending'], ['waiting']])
    rounds = slams.build([1, None, 3, 2], {'0-1': [(3, 2, 2, 1)]}, dropped=[1])
    self.assertEqual((rounds[1][0]['state'], rounds[1][0]['winner']), ('walkover', 3))
    self.assertEqual((slams.champion(rounds), slams.runner_up(rounds)), (3, None))

  def test_both_drop_out(self):
    rounds = slams.build([1, 4, 3, 2], dropped=[1, 4])
    self.assertEqual(states(rounds), [['empty', 'pending'], ['waiting']])
    rounds = slams.build([1, 4, 3, 2], {'0-1': [(3, 2, 0, 2)]}, dropped=[1, 4])
    self.assertEqual((rounds[1][0]['state'], rounds[1][0]['winner']), ('walkover', 2))
    # Everyone gone: over, with no champion.
    rounds = slams.build([1, 4, 3, 2], dropped=[1, 2, 3, 4])
    self.assertTrue(slams.is_over(rounds))
    self.assertEqual(slams.champion(rounds), None)
    self.assertEqual(slams.runner_up(rounds), None)

  def test_exit_round(self):
    played = {'0-0': [(1, 4, 2, 0)], '0-1': [(3, 2, 0, 2)], '1-0': [(1, 2, 2, 1)]}
    rounds = slams.build([1, 4, 3, 2], played)
    self.assertEqual([slams.exit_round(rounds, p) for p in (1, 2, 3, 4)], [1, 1, 0, 0])


class FormatTest(unittest.TestCase):
  def test_what_the_site_suggests(self):
    self.assertEqual([slams.suggested_format(count) for count in (3, 5, 6, 7)], [slams.GROUPS] * 4)
    self.assertEqual([slams.suggested_format(count) for count in (8, 9, 16)], [slams.KNOCKOUT] * 3)
    self.assertEqual(
      [slams.group_sizes(count) for count in (3, 5, 6, 7, 8)], [[3], [5], [3, 3], [4, 3], [4, 4]]
    )

  def test_the_choice_wins_over_the_suggestion(self):
    self.assertEqual(slams.resolve_format('auto', 4), slams.GROUPS)
    self.assertEqual(slams.resolve_format('auto', 12), slams.KNOCKOUT)
    self.assertEqual(slams.resolve_format(None, 12), slams.KNOCKOUT)
    for choice in (slams.KNOCKOUT, slams.DOUBLE, slams.GROUPS):
      self.assertEqual(slams.resolve_format(choice, 9), choice)
    # A second bracket needs four players.
    self.assertEqual(slams.resolve_format(slams.DOUBLE, 3), slams.KNOCKOUT)
    self.assertEqual(slams.resolve_format(slams.DOUBLE, 4), slams.DOUBLE)

  def test_a_draw_remembers_its_format(self):
    self.assertEqual(slams.format_of(None), slams.KNOCKOUT)
    self.assertEqual(
      slams.format_of(slams.make_draw(players(4))), slams.KNOCKOUT
    )  # the ones before the choice
    for fmt in (slams.KNOCKOUT, slams.DOUBLE, slams.GROUPS):
      self.assertEqual(slams.format_of(slams.draw_for(fmt, players(6))), fmt)
    self.assertEqual(slams.draw_for(slams.GROUPS, players(7))['groups'], [4, 3])
    self.assertNotIn('groups', slams.draw_for(slams.DOUBLE, players(7)))

  def test_every_format_has_a_name(self):
    self.assertEqual(
      sorted(slams.FORMAT_NAMES), sorted([slams.KNOCKOUT, slams.DOUBLE, slams.GROUPS])
    )


class GroupDrawTest(unittest.TestCase):
  def test_the_top_two_head_a_group_each(self):
    for count in (6, 7, 8, 11):
      for seed in range(20):
        draw = slams.make_group_draw(players(count), random.Random(seed))
        first, second = draw['groups']
        self.assertEqual(sorted(draw['lines']), players(count))
        self.assertEqual((draw['lines'][0], draw['lines'][first]), (1, 2))
        self.assertEqual(first + second, count)
        self.assertEqual(draw['size'], count)
        self.assertEqual(slams.bye_lines(draw), [])

  def test_the_next_seeds_are_drawn_one_into_each_group(self):
    seen = set()
    for seed in range(40):
      draw = slams.make_group_draw(players(16), random.Random(seed))
      self.assertEqual(draw['seeds'], [1, 2, 3, 4])
      self.assertEqual(sorted(draw['lines'][line] for line in (1, 9)), [3, 4])
      seen.add(draw['lines'][1])
    self.assertEqual(seen, {3, 4})

  def test_the_show_seeds_first_then_one_name_at_a_time(self):
    draw = slams.make_group_draw(players(7), random.Random(3))
    self.assertEqual(draw['steps'][0], [[0, 1], [4, 2]])
    self.assertEqual([len(step) for step in draw['steps'][1:]], [1] * 5)
    # The names fill a row of both groups at a time.
    self.assertEqual([step[0][0] for step in draw['steps'][1:]], [1, 5, 2, 6, 3])
    self.assertEqual(slams.revealed_lines(draw, 1), [1, None, None, None, 2, None, None])
    self.assertEqual(slams.revealed_lines(draw, len(draw['steps'])), draw['lines'])

  def test_one_group(self):
    draw = slams.make_group_draw(players(4), random.Random(1))
    self.assertEqual(draw['groups'], [4])
    self.assertEqual(draw['lines'][:2], [1, 2])
    self.assertEqual(sorted(draw['lines']), [1, 2, 3, 4])

  def test_the_draw_is_random(self):
    drawn = set(
      tuple(slams.make_group_draw(players(8), random.Random(seed))['lines']) for seed in range(30)
    )
    self.assertGreater(len(drawn), 5)


class GroupTest(unittest.TestCase):
  def test_everyone_plays_everyone_then_the_top_two_meet(self):
    rounds = groups([4])
    self.assertEqual(states(rounds), [['pending'] * 6, ['waiting']])
    self.assertEqual([slot['part'] for slot in slams.all_slots(rounds)], ['group'] * 6 + ['final'])
    self.assertEqual(
      sorted(sorted([slot['a'], slot['b']]) for slot in rounds[0]),
      [[1, 2], [1, 3], [1, 4], [2, 3], [2, 4], [3, 4]],
    )
    self.assertEqual(slams.alive(rounds), [1, 2, 3, 4])
    self.assertIsNone(slams.champion(rounds))
    done = groups([4], [(1, 2, 2, 0), (1, 3, 2, 1), (1, 4, 2, 0), (2, 3, 2, 0), (2, 4, 2, 0)])
    # One match left: nobody is through yet, however clear it looks.
    self.assertEqual(slams.final(done)['state'], 'waiting')
    self.assertEqual(slams.alive(done), [1, 2, 3, 4])
    done = groups(
      [4], [(1, 2, 2, 0), (1, 3, 2, 1), (1, 4, 2, 0), (2, 3, 2, 0), (2, 4, 2, 0), (4, 3, 2, 1)]
    )
    self.assertEqual(table(done), [1, 2, 4, 3])
    last = slams.final(done)
    self.assertEqual((last['a'], last['b'], last['state']), (1, 2, 'pending'))
    self.assertEqual(slams.alive(done), [1, 2])
    # The two meet again: this time it's the final.
    self.assertEqual(slams.find_slot(done, 2, 1)['key'], 'F')
    over = groups(
      [4],
      [
        (1, 2, 2, 0),
        (1, 3, 2, 1),
        (1, 4, 2, 0),
        (2, 3, 2, 0),
        (2, 4, 2, 0),
        (4, 3, 2, 1),
        (2, 1, 2, 1),
      ],
    )
    self.assertEqual((slams.champion(over), slams.runner_up(over)), (2, 1))
    self.assertEqual(slams.alive(over), [])

  def test_the_table_counts_matches_and_sets(self):
    rounds = groups([3], [(1, 2, 2, 1), (3, 1, 3, 1)])
    rows = dict((row['player'], row) for row in slams.group_tables(rounds)[0][2])
    self.assertEqual(
      [rows[1][name] for name in ('played', 'won', 'lost', 'sets_won', 'sets_lost')],
      [2, 1, 1, 3, 4],
    )
    self.assertEqual(
      [rows[2][name] for name in ('played', 'won', 'lost', 'sets_won', 'sets_lost')],
      [1, 0, 1, 1, 2],
    )
    self.assertEqual(
      [rows[3][name] for name in ('played', 'won', 'lost', 'sets_won', 'sets_lost')],
      [1, 1, 0, 3, 1],
    )
    # A suspended match is not in the table yet.
    rounds = groups([3], [(1, 2, 1, 0)])
    self.assertEqual([row['played'] for row in slams.group_tables(rounds)[0][2]], [0, 0, 0])

  def test_two_level_on_wins_the_match_between_them_decides(self):
    # 1 and 2 both win twice, and 1 has the better sets: but 2 beat 1.
    # The same lower down: 4 beat 3.
    rounds = groups(
      [4], [(2, 1, 2, 1), (1, 3, 2, 0), (1, 4, 2, 0), (3, 2, 2, 0), (2, 4, 2, 1), (4, 3, 2, 0)]
    )
    self.assertEqual(
      [(row['player'], row['won']) for row in slams.group_tables(rounds)[0][2]],
      [(2, 2), (1, 2), (4, 1), (3, 1)],
    )
    self.assertEqual([slams.final(rounds)[side] for side in 'ab'], [2, 1])

  def test_three_level_on_wins_start_from_the_matches_between_them(self):
    # 1, 2 and 3 win twice each, in a circle. 3 has the worst sets, so 1
    # and 2 are left level: 2 beat 1.
    rounds = groups(
      [4], [(3, 2, 2, 0), (2, 1, 2, 0), (2, 4, 2, 0), (3, 4, 2, 1), (1, 3, 2, 0), (1, 4, 2, 0)]
    )
    self.assertEqual(
      [(row['player'], row['won']) for row in slams.group_tables(rounds)[0][2]],
      [(2, 2), (1, 2), (3, 2), (4, 0)],
    )

  def test_three_in_a_circle_the_share_of_sets_decides(self):
    # 1 beat 2, 2 beat 3, 3 beat 1 over five sets. By sets won 3 would be
    # ahead of 2 (3 against 2); by the share of sets it's 1, 2, 3.
    rounds = groups([3], [(1, 2, 2, 0), (2, 3, 2, 0), (3, 1, 3, 2)])
    self.assertEqual(table(rounds), [1, 2, 3])
    self.assertEqual([slams.final(rounds)[side] for side in 'ab'], [1, 2])

  def test_still_level_after_the_sets_it_goes_back_to_their_match(self):
    # 1 and 3 have the same share of sets (3/5), 2 has less: 3 beat 1.
    rounds = groups([3], [(1, 2, 3, 0), (2, 3, 2, 1), (3, 1, 2, 0)])
    self.assertEqual(table(rounds), [3, 1, 2])

  def test_nothing_tells_them_apart_the_seeding_does(self):
    rounds = groups([3], [(1, 2, 2, 1), (2, 3, 2, 1), (3, 1, 2, 1)])
    self.assertEqual(table(rounds), [1, 2, 3])
    rounds = groups([3], [(1, 2, 2, 1), (2, 3, 2, 1), (3, 1, 2, 1)], order=[3, 2, 1])
    self.assertEqual(
      [row['player'] for row in slams.group_tables(rounds, None, [3, 2, 1])[0][2]], [3, 2, 1]
    )
    self.assertEqual([slams.final(rounds)[side] for side in 'ab'], [3, 2])

  def test_two_groups_cross_in_the_semi_finals(self):
    rounds = groups([4, 3])
    self.assertEqual([len(slots) for slots in rounds], [6, 3, 2, 1])
    self.assertEqual(
      sorted(set(player for slot in rounds[1] for player in (slot['a'], slot['b']))), [5, 6, 7]
    )
    results = [(1, 2, 2, 0), (1, 3, 2, 0), (1, 4, 2, 0), (2, 3, 2, 0), (2, 4, 2, 0), (3, 4, 2, 0)]
    rounds = groups([4, 3], results)
    # Group A is over, B isn't: its two know where they go and wait.
    self.assertEqual(
      [(slot['a'], slot['b'], slot['state']) for slot in rounds[2]],
      [(1, None, 'waiting'), (None, 2, 'waiting')],
    )
    self.assertEqual(
      slams.waiting_for(rounds, rounds[2][0], 1), dict(kind='place', group=1, place=1)
    )
    self.assertEqual(
      slams.waiting_for(rounds, rounds[2][1], 2), dict(kind='place', group=1, place=0)
    )
    self.assertEqual(sorted(slams.alive(rounds)), [1, 2, 5, 6, 7])
    results += [(5, 6, 2, 0), (5, 7, 2, 0), (6, 7, 2, 0)]
    rounds = groups([4, 3], results)
    self.assertEqual(
      [(slot['key'], slot['a'], slot['b'], slot['state']) for slot in rounds[2]],
      [('S-0', 1, 6, 'pending'), ('S-1', 5, 2, 'pending')],
    )
    rounds = groups([4, 3], results + [(6, 1, 2, 1), (5, 2, 2, 0), (5, 6, 2, 0)])
    self.assertEqual((slams.champion(rounds), slams.runner_up(rounds)), (5, 6))

  def test_dropping_out_of_a_group(self):
    results = [(4, 1, 2, 0), (4, 2, 2, 1)]
    rounds = groups([4], results, {4: True})
    # What 4 played stands; the match left is a win for 3.
    left = slot_of(rounds, 'G0-2-3')
    self.assertEqual((left['state'], left['winner'], left['loser']), ('walkover', 3, 4))
    rows = slams.group_tables(rounds, {4: True}, players(4))[0][2]
    # 2 took a set off 4 and 1 didn't, which puts 2 ahead for now; 4 is last whatever they won.
    self.assertEqual(
      [(row['player'], row['won'], row['lost'], row['gone'], row['out']) for row in rows],
      [
        (3, 1, 0, False, False),
        (2, 0, 1, False, False),
        (1, 0, 1, False, False),
        (4, 2, 1, True, True),
      ],
    )
    self.assertEqual(slams.alive(rounds, {4: True}), [1, 2, 3])
    # 4 is still the best on wins at the end, and doesn't go through.
    rounds = groups([4], results + [(1, 2, 2, 0), (3, 1, 2, 0), (2, 3, 2, 0)], {4: True})
    self.assertEqual(table(rounds, dropped={4: True}), [3, 1, 2, 4])
    self.assertEqual([slams.final(rounds)[side] for side in 'ab'], [3, 1])

  def test_dropping_out_with_everything_played_while_the_group_is_on(self):
    results = [(1, 2, 2, 0), (1, 3, 2, 0), (1, 4, 2, 0), (2, 3, 2, 0), (2, 4, 2, 0)]
    rounds = groups([4], results)
    self.assertTrue(slams.group_open(rounds, 1))
    # The winner of the group leaves before its last match: the next two go on.
    rounds = groups([4], results + [(3, 4, 2, 0)], {1: True})
    self.assertEqual(table(rounds, dropped={1: True}), [2, 3, 4, 1])
    self.assertEqual([slams.final(rounds)[side] for side in 'ab'], [2, 3])

  def test_dropping_out_after_the_group_is_a_walkover_in_the_final(self):
    results = [(1, 2, 2, 0), (1, 3, 2, 0), (1, 4, 2, 0), (2, 3, 2, 0), (2, 4, 2, 0), (3, 4, 2, 0)]
    rounds = groups([4], results)
    self.assertFalse(slams.group_open(rounds, 2))
    for dropped in ({2: False}, [2]):
      rounds = groups([4], results, dropped)
      self.assertEqual(table(rounds, dropped=dropped), [1, 2, 3, 4])
      last = slams.final(rounds)
      self.assertEqual((last['a'], last['b'], last['state'], last['winner']), (1, 2, 'walkover', 1))
      self.assertEqual((slams.champion(rounds), slams.runner_up(rounds)), (1, 2))

  def test_a_group_with_one_player_left(self):
    rounds = groups([3], [], {2: True, 3: True})
    self.assertEqual(states(rounds), [['walkover', 'walkover', 'empty'], ['walkover']])
    self.assertEqual((slams.champion(rounds), slams.runner_up(rounds)), (1, None))
    # Two groups: the semi-final across from an empty place is a walkover.
    rounds = groups([3, 3], [(1, 2, 2, 0)], {3: True, 4: True, 5: True, 6: True})
    self.assertEqual(
      [(slot['a'], slot['b'], slot['state'], slot['winner']) for slot in rounds[2]],
      [(1, None, 'walkover', 1), (None, 2, 'walkover', 2)],
    )
    self.assertEqual(slams.final(rounds)['state'], 'pending')

  def test_whole_slams_from_a_draw(self):
    draw = slams.draw_for(slams.GROUPS, players(6), random.Random(5))
    rounds = slams.build_draw(draw)
    self.assertEqual([len(slots) for slots in rounds], [3, 3, 2, 1])
    self.assertEqual(slams.first_stop(rounds, 1)['part'], 'group')
    self.assertEqual(len(slams.group_slots(rounds, 1)), 3)
    self.assertEqual(
      slams.group_slots(slams.build_draw(slams.draw_for(slams.KNOCKOUT, players(6))), 1), []
    )


class DoubleTest(unittest.TestCase):
  def setUp(self):
    self.lines = [1, 4, 3, 2]
    self.plan = slams.double_plan(4)

  def play(self, played=None, dropped=None):
    return slams.play(self.plan, self.lines, played, dropped)

  def test_the_shape(self):
    self.assertEqual(
      [[spec['key'] for spec in specs] for specs in self.plan],
      [['0-0', '0-1'], ['1-0'], ['L0-0'], ['L1-0'], ['F']],
    )
    self.assertEqual(
      [specs[0]['part'] for specs in self.plan], ['main', 'main', 'second', 'second', 'final']
    )
    # 2n - 2 matches: everyone but the champion loses twice, bar one final.
    for size in (4, 8, 16, 32):
      plan = slams.double_plan(size)
      self.assertEqual(sum(len(specs) for specs in plan), 2 * size - 2)
      main = [spec['key'] for specs in plan for spec in specs if spec['part'] == 'main']
      falls = [
        spec[side][1]
        for specs in plan
        for spec in specs
        for side in ('src_a', 'src_b')
        if spec[side][0] == 'lose'
      ]
      self.assertEqual(sorted(falls), sorted(main))
    # Two players are a plain final.
    self.assertEqual([[spec['key'] for spec in specs] for specs in slams.double_plan(2)], [['0-0']])

  def test_losers_of_a_round_two_match_cross_to_the_other_half(self):
    plan = dict((spec['key'], spec) for specs in slams.double_plan(8) for spec in specs)
    # L0-0 has the losers of 0-0 and 0-1, whose winners meet in 1-0: the
    # loser of 1-0 goes to the other side, so nobody meets again at once.
    self.assertEqual(
      (plan['L1-0']['src_a'], plan['L1-0']['src_b']), (('win', 'L0-0'), ('lose', '1-1'))
    )
    self.assertEqual(
      (plan['L1-1']['src_a'], plan['L1-1']['src_b']), (('win', 'L0-1'), ('lose', '1-0'))
    )
    self.assertEqual((plan['F']['src_a'], plan['F']['src_b']), (('win', '2-0'), ('win', 'L3-0')))

  def test_lose_once_and_you_drop_to_the_second_bracket(self):
    rounds = self.play()
    self.assertEqual(
      states(rounds), [['pending', 'pending'], ['waiting'], ['waiting'], ['waiting'], ['waiting']]
    )
    rounds = self.play({'0-0': [(1, 4, 2, 0)], '0-1': [(3, 2, 0, 2)]})
    self.assertEqual(
      [(slot['key'], slot['a'], slot['b'], slot['state']) for slot in slams.all_slots(rounds)[2:]],
      [
        ('1-0', 1, 2, 'pending'),
        ('L0-0', 4, 3, 'pending'),
        ('L1-0', None, None, 'waiting'),
        ('F', None, None, 'waiting'),
      ],
    )
    self.assertEqual(slams.alive(rounds), [1, 2, 4, 3])
    rounds = self.play(
      {'0-0': [(1, 4, 2, 0)], '0-1': [(3, 2, 0, 2)], '1-0': [(1, 2, 2, 1)], 'L0-0': [(3, 4, 2, 0)]}
    )
    # 2 lost the main final and meets the best of the second bracket; 4 lost twice and is out.
    second = slot_of(rounds, 'L1-0')
    self.assertEqual((second['a'], second['b'], second['state']), (3, 2, 'pending'))
    self.assertEqual(slams.alive(rounds), [3, 2, 1])
    self.assertEqual(
      slams.waiting_for(rounds, slams.final(rounds), 1), dict(kind='win', slot=second)
    )
    self.assertIsNone(slams.champion(rounds))

  def test_the_second_bracket_s_winner_can_take_the_title(self):
    played = {
      '0-0': [(1, 4, 2, 0)],
      '0-1': [(3, 2, 0, 2)],
      '1-0': [(1, 2, 2, 1)],
      'L0-0': [(3, 4, 2, 0)],
      'L1-0': [(2, 3, 2, 0)],
    }
    rounds = self.play(played)
    last = slams.final(rounds)
    self.assertEqual(
      (last['a'], last['b'], last['state'], last['part']), (1, 2, 'pending', 'final')
    )
    # They met before (1-0): this one is the final, and one final is all there is.
    self.assertEqual(slams.find_slot(rounds, 1, 2)['key'], 'F')
    played['F'] = [(2, 1, 2, 0)]
    rounds = self.play(played)
    self.assertEqual((slams.champion(rounds), slams.runner_up(rounds)), (2, 1))
    self.assertTrue(slams.is_over(rounds))
    self.assertEqual(slams.alive(rounds), [])

  def test_who_you_wait_for(self):
    rounds = self.play({'0-0': [(1, 4, 2, 0)]})
    self.assertEqual(
      slams.waiting_for(rounds, slot_of(rounds, '1-0'), 1),
      dict(kind='win', slot=slot_of(rounds, '0-1')),
    )
    self.assertEqual(
      slams.waiting_for(rounds, slot_of(rounds, 'L0-0'), 4),
      dict(kind='lose', slot=slot_of(rounds, '0-1')),
    )
    self.assertEqual(slams.feeder(rounds, slot_of(rounds, 'L0-0'), 4)['key'], '0-1')

  def test_byes_carry_into_the_second_bracket(self):
    draw = slams.draw_for(slams.DOUBLE, players(5), random.Random(2))
    rounds = slams.build_draw(draw)
    self.assertEqual([slot['state'] for slot in rounds[0]].count('bye'), 3)
    by_key = dict((slot['key'], slot) for slot in slams.all_slots(rounds))
    # Nobody loses a bye: the second bracket starts with places nobody is
    # coming to (a bye with no player) and one where a loser will wait alone.
    self.assertEqual(
      sorted((slot['state'], slot['winner']) for slot in rounds[3]),
      [('bye', None), ('waiting', None)],
    )
    self.assertNotIn('walkover', [slot['state'] for slot in slams.all_slots(rounds)])
    self.assertNotIn('empty', [slot['state'] for slot in slams.all_slots(rounds)])
    # The one real first-round match: its loser gets a bye in the second bracket.
    real = next(slot for slot in rounds[0] if slot['state'] == 'pending')
    rounds = slams.build_draw(draw, {real['key']: [(real['a'], real['b'], 2, 0)]})
    fell = [slot for slot in rounds[3] if slot['winner'] == real['b']]
    self.assertEqual([slot['state'] for slot in fell], ['bye'])
    self.assertEqual(by_key['F']['part'], 'final')

  def test_every_size_plays_out(self):
    rng = random.Random(11)
    for count in range(4, 18):
      order = players(count)
      draw = slams.draw_for(slams.DOUBLE, order, rng)
      draw['entrants'] = order
      played = {}
      for _ in range(200):
        rounds = slams.build_draw(draw, played)
        if slams.is_over(rounds):
          break
        slot = rng.choice(slams.open_slots(rounds))
        pair = [slot['a'], slot['b']]
        rng.shuffle(pair)
        played.setdefault(slot['key'], []).append((pair[0], pair[1], 2, rng.choice([0, 1])))
      lost = {}
      for slot in slams.all_slots(rounds):
        if slot['state'] == 'done':
          lost[slot['loser']] = lost.get(slot['loser'], 0) + 1
      champion = slams.champion(rounds)
      self.assertIsNotNone(champion)
      # The champion lost once at most; everyone else twice, bar the
      # finalist who came through the main bracket.
      self.assertLessEqual(lost.get(champion, 0), 1)
      others = sorted(lost.get(player, 0) for player in order if player != champion)
      self.assertIn(others[0], (1, 2))
      self.assertEqual(others[1:], [2] * (count - 2))
      self.assertEqual(others[0] + lost.get(champion, 0), 2)

  def test_dropping_out_gives_a_walkover_in_both_brackets(self):
    rounds = self.play({'0-0': [(1, 4, 2, 0)]}, [3])
    first = slot_of(rounds, '0-1')
    self.assertEqual((first['state'], first['winner'], first['loser']), ('walkover', 2, 3))
    second = slot_of(rounds, 'L0-0')
    self.assertEqual(
      (second['a'], second['b'], second['state'], second['winner']), (4, 3, 'walkover', 4)
    )
    self.assertEqual(slams.alive(rounds, [3]), [1, 2, 4])


class LabelTest(unittest.TestCase):
  def labels(self, rounds, heading=False):
    found = []
    for index in range(len(rounds)):
      text, blanks = slams.round_label(rounds, index, heading)
      found.append(text.format(**blanks))
    return found

  def test_a_knockout(self):
    rounds = slams.build(players(8))
    self.assertEqual(self.labels(rounds), ['Προημιτελικός', 'Ημιτελικός', 'Τελικός'])
    self.assertEqual(self.labels(rounds, True), ['Προημιτελικά', 'Ημιτελικά', 'Τελικός'])
    self.assertEqual(self.labels(slams.build(players(16)))[0], 'Φάση των 16')
    # The same names as before the other formats came.
    for size in (2, 4, 8, 16, 32):
      rounds = slams.build(players(size))
      for heading in (False, True):
        self.assertEqual(
          self.labels(rounds, heading),
          [slams.round_name(index, len(rounds), heading) for index in range(len(rounds))],
        )

  def test_groups(self):
    self.assertEqual(self.labels(groups([4])), ['Όμιλος', 'Τελικός'])
    self.assertEqual(
      self.labels(groups([4, 3])), ['Όμιλος Sampras', 'Όμιλος Agassi', 'Ημιτελικός', 'Τελικός']
    )
    self.assertEqual(
      self.labels(groups([4, 3]), True), ['Όμιλος Sampras', 'Όμιλος Agassi', 'Ημιτελικά', 'Τελικός']
    )

  def test_double_elimination(self):
    rounds = slams.play(slams.double_plan(8), players(8))
    self.assertEqual(
      self.labels(rounds),
      [
        'Κύριο ταμπλό, γύρος 1',
        'Κύριο ταμπλό, γύρος 2',
        'Τελικός κύριου ταμπλό',
        'Δεύτερη ευκαιρία, γύρος 1',
        'Δεύτερη ευκαιρία, γύρος 2',
        'Δεύτερη ευκαιρία, γύρος 3',
        'Τελικός δεύτερης ευκαιρίας',
        'Τελικός',
      ],
    )
    self.assertEqual(
      self.labels(rounds, True),
      ['Γύρος 1', 'Γύρος 2', 'Γύρος 3', 'Γύρος 1', 'Γύρος 2', 'Γύρος 3', 'Γύρος 4', 'Τελικός'],
    )


class TimelineTest(unittest.TestCase):
  def test_a_knockout_move_by_move(self):
    draw = dict(slams.make_draw(players(4), random.Random(1)), entrants=players(4))
    rounds = slams.build_draw(draw)
    one, two = rounds[0]
    moves = [
      ('match', one['key'], (one['a'], one['b'], 1, 0)),
      ('match', one['key'], (one['a'], one['b'], 1, 0)),
      # Logged for a place whose players aren't known yet: nothing to show.
      ('match', '1-0', (one['a'], two['b'], 2, 0)),
      ('match', two['key'], (two['b'], two['a'], 2, 1)),
    ]
    frames = slams.timeline(draw, moves)
    self.assertEqual([frame['move'] for frame in frames], [None, 0, 1, 3])
    self.assertEqual(states(frames[0]['rounds']), [['pending', 'pending'], ['waiting']])
    self.assertEqual((frames[1]['changed'], frames[1]['lit']), ([one['key']], [one['key']]))
    self.assertEqual(slot_of(frames[1]['rounds'], one['key'])['state'], 'suspended')
    # The winner moves on: that place changes too, but only the match lights up.
    self.assertEqual((frames[2]['changed'], frames[2]['lit']), ([one['key'], '1-0'], [one['key']]))
    # The last first-round match is in: the final that was logged early counts at once.
    self.assertEqual(
      (frames[3]['changed'], frames[3]['lit']), ([two['key'], '1-0'], [two['key'], '1-0'])
    )
    self.assertEqual(slams.champion(frames[3]['rounds']), one['a'])
    # Every frame is the bracket as play() has it for the moves so far.
    self.assertEqual(states(frames[-1]['rounds']), [['done', 'done'], ['done']])

  def test_a_drop_out_lights_the_walkover(self):
    draw = dict(slams.draw_for(slams.GROUPS, players(3), random.Random(1)), entrants=players(3))
    frames = slams.timeline(draw, [('out', 3, True)])
    self.assertEqual(len(frames), 2)
    lit = [slot_of(frames[1]['rounds'], key) for key in frames[1]['lit']]
    self.assertEqual(
      sorted((slot['state'], slot['winner']) for slot in lit), [('walkover', 1), ('walkover', 2)]
    )
    self.assertEqual(slams.final(frames[1]['rounds'])['state'], 'waiting')
    # Nothing played, nothing but the draw.
    self.assertEqual(len(slams.timeline(draw, [])), 1)


class EventsTest(unittest.TestCase):
  def setUp(self):
    self.lines = [1, None, 3, 2]
    self.now = datetime(2027, 5, 1, 18, 15)

  def picture(self, played=None, dropped=None, before=None, now=None):
    return slams.snapshot(slams.build(self.lines, played, dropped), before, now or self.now)

  def test_since_is_kept_while_the_pair_is_the_same(self):
    first = self.picture()
    self.assertEqual(first['0-1'], [3, 2, 'pending', None, self.now.isoformat()])
    self.assertEqual(first['1-0'], [1, None, 'waiting', None, None])
    later = self.picture({'0-1': [(3, 2, 1, 0)]}, before=first, now=self.now + timedelta(days=3))
    self.assertEqual(later['0-1'][4], self.now.isoformat())
    done = self.picture({'0-1': [(3, 2, 2, 0)]}, before=later, now=self.now + timedelta(days=5))
    self.assertEqual(
      done['1-0'], [1, 3, 'pending', None, (self.now + timedelta(days=5)).isoformat()]
    )

  def test_next_opponent_known(self):
    first = self.picture()
    self.assertEqual(slams.events(first, first), [])
    # A suspended match is no news.
    self.assertEqual(slams.events(first, self.picture({'0-1': [(3, 2, 1, 1)]})), [])
    done = self.picture({'0-1': [(3, 2, 2, 0)]})
    self.assertEqual(slams.events(first, done), [dict(kind='pair', slot='1-0', a=1, b=3)])
    # The result is fixed the other way: a new pair.
    flipped = self.picture({'0-1': [(3, 2, 0, 2)]})
    self.assertEqual(slams.events(done, flipped), [dict(kind='pair', slot='1-0', a=1, b=2)])

  def test_walkover_and_champion(self):
    first = self.picture()
    out = self.picture(dropped=[3])
    self.assertEqual(
      slams.events(first, out, [3]),
      [
        dict(kind='walkover', slot='0-1', winner=2, out=3),
        dict(kind='pair', slot='1-0', a=1, b=2),
      ],
    )
    over = self.picture({'1-0': [(2, 1, 2, 0)]}, dropped=[3])
    self.assertEqual(slams.events(out, over, [3]), [dict(kind='champion', champion=2, runner_up=1)])
    self.assertEqual(slams.events(over, over, [3]), [])
    # The final is fixed: a new champion; deleted: open again.
    fixed = self.picture({'1-0': [(2, 1, 1, 2)]}, dropped=[3])
    self.assertEqual(
      slams.events(over, fixed, [3]), [dict(kind='champion', champion=1, runner_up=2)]
    )
    self.assertEqual(slams.events(over, out, [3]), [dict(kind='reopened')])

  def test_first_snapshot_announces_the_first_round(self):
    self.assertEqual(slams.events({}, self.picture()), [dict(kind='pair', slot='0-1', a=3, b=2)])

  def test_a_group_then_its_final(self):
    start = slams.snapshot(groups([3]), None, self.now)
    self.assertEqual(list(start)[-1], 'F')
    # 3 leaves: the two matches left are wins for the others.
    out = slams.snapshot(groups([3], [], {3: True}), start, self.now)
    self.assertEqual(
      slams.events(start, out, {3: True}),
      [
        dict(kind='walkover', slot='G0-0-2', winner=1, out=3),
        dict(kind='walkover', slot='G0-1-2', winner=2, out=3),
      ],
    )
    done = slams.snapshot(groups([3], [(2, 1, 2, 0)], {3: True}), out, self.now)
    self.assertEqual(slams.events(out, done, {3: True}), [dict(kind='pair', slot='F', a=2, b=1)])
    over = slams.snapshot(groups([3], [(2, 1, 2, 0), (1, 2, 2, 1)], {3: True}), done, self.now)
    self.assertEqual(
      slams.events(done, over, {3: True}), [dict(kind='champion', champion=1, runner_up=2)]
    )

  def test_the_final_of_a_double_elimination(self):
    plan = slams.double_plan(4)
    played = {
      '0-0': [(1, 4, 2, 0)],
      '0-1': [(3, 2, 0, 2)],
      '1-0': [(1, 2, 2, 1)],
      'L0-0': [(3, 4, 2, 0)],
    }
    before = slams.snapshot(slams.play(plan, [1, 4, 3, 2], played), None, self.now)
    played['L1-0'] = [(2, 3, 2, 0)]
    after = slams.snapshot(slams.play(plan, [1, 4, 3, 2], played), before, self.now)
    # Winning the main bracket's final is no title yet.
    self.assertEqual(slams.events(before, after), [dict(kind='pair', slot='F', a=1, b=2)])
    played['F'] = [(1, 2, 2, 0)]
    over = slams.snapshot(slams.play(plan, [1, 4, 3, 2], played), after, self.now)
    self.assertEqual(slams.events(after, over), [dict(kind='champion', champion=1, runner_up=2)])


class FieldTest(unittest.TestCase):
  """After the draw: late wildcards and alternates."""

  def knockout(self, count, seed=3):
    draw = slams.draw_for(slams.KNOCKOUT, players(count), random.Random(seed))
    draw['entrants'] = players(count)
    return draw

  def rounds(self, draw, changes=(), played=None, dropped=None):
    return slams.build_draw(slams.field(draw, list(changes)), played, dropped)

  def test_nothing_changed_is_the_draw_itself(self):
    draw = self.knockout(5)
    now = slams.field(draw)
    self.assertEqual((now['lines'], now['entrants']), (draw['lines'], players(5)))
    self.assertEqual((now['stands'], now['roots'], now['added']), ({}, {}, []))
    self.assertEqual(states(slams.build_draw(now)), states(slams.build_draw(draw)))

  def test_a_late_wildcard_takes_the_bye_of_the_lowest_seed(self):
    draw = self.knockout(5)  # three byes in a bracket of 8
    byes = slams.bye_lines(draw)
    self.assertEqual(len(byes), 3)
    change = slams.late_place(draw, [], 9)
    self.assertEqual((change['kind'], change['player']), ('in', 9))
    # The best seeds keep their bye: the lowest one who had one gives it up.
    across = [draw['lines'][line ^ 1] for line in byes]
    self.assertEqual(draw['lines'][change['line'] ^ 1], max(across))
    now = slams.field(draw, [change])
    self.assertEqual(now['lines'][change['line']], 9)
    self.assertEqual(now['entrants'], players(5) + [9])  # last in the seeding
    self.assertEqual(now['added'], [change['line']])
    self.assertEqual(len(slams.bye_lines(now)), 2)
    slot = slams.find_slot(slams.build_draw(now), 9, max(across))
    self.assertEqual(slot['state'], slams.PENDING)
    # The next wildcards take the byes that are left, then there is no room.
    changes = [change]
    for player in (10, 11):
      changes.append(slams.late_place(draw, changes, player))
    self.assertEqual(slams.bye_lines(slams.field(draw, changes)), [])
    self.assertIsNone(slams.late_place(draw, changes, 12))

  def test_no_wildcard_on_a_bye_that_was_played_past(self):
    draw = self.knockout(3)  # the top seed has the only bye, straight to the final
    [bye] = slams.bye_lines(draw)
    self.assertEqual(draw['lines'][bye ^ 1], 1)
    semi = slams.find_slot(slams.build_draw(draw), 2, 3)
    played = {semi['key']: [(2, 3, 2, 0)]}
    # The final wasn't started: the wildcard still fits, and plays the top seed.
    self.assertEqual(slams.late_place(draw, [], 9, played)['line'], bye)
    # A set of the final was played: too late, nothing of it may be lost.
    played['1-0'] = [(1, 2, 1, 0)]
    self.assertIsNone(slams.late_place(draw, [], 9, played))

  def test_a_late_wildcard_joins_the_smallest_group(self):
    draw = slams.draw_for(slams.GROUPS, players(7), random.Random(2))
    draw['entrants'] = players(7)
    self.assertEqual(draw['groups'], [4, 3])
    change = slams.late_place(draw, [], 9)
    self.assertEqual(change['group'], 1)
    now = slams.field(draw, [change])
    self.assertEqual((now['groups'], now['size'], now['lines'][-1]), ([4, 4], 8, 9))
    # The next one is drawn into one of the two, which are level again.
    seen = set(
      slams.late_place(draw, [change], 10, rng=random.Random(seed))['group'] for seed in range(20)
    )
    self.assertEqual(seen, {0, 1})
    first = dict(kind='in', player=10, group=0)
    now = slams.field(draw, [change, first])
    self.assertEqual(now['groups'], [5, 4])
    self.assertEqual(now['lines'][4], 10)  # the last place of the first group
    self.assertEqual(now['lines'][:4], draw['lines'][:4])
    self.assertEqual(now['lines'][5:8], draw['lines'][4:])
    self.assertEqual(sorted(now['added']), [4, 8])

  def test_a_group_wildcard_loses_nothing_that_was_played(self):
    draw = slams.draw_for(slams.GROUPS, players(6), random.Random(2))
    draw['entrants'] = players(6)
    one, two, three = draw['lines'][3:]  # the second group
    played = {'G1-0-1': [(one, two, 2, 0)], 'G1-0-2': [(one, three, 2, 1)]}
    before = self.rounds(draw, played=played)
    change = dict(kind='in', player=9, group=0)
    after = self.rounds(draw, [change], played)
    self.assertTrue(slams.keeps_play(before, after))
    # The second group's places kept their keys, though its lines moved down.
    self.assertEqual(
      (slot_of(after, 'G1-0-1')['winner'], slot_of(after, 'G1-0-2')['winner']), (one, one)
    )
    # The newcomer meets everyone of the first group.
    met = sorted(
      (slot['a'] if slot['b'] == 9 else slot['b'])
      for slot in slams.all_slots(after)
      if 9 in (slot['a'], slot['b'])
    )
    self.assertEqual(met, sorted(draw['lines'][:3]))

  def test_no_wildcard_in_a_group_whose_players_played_on(self):
    draw = slams.draw_for(slams.GROUPS, players(4), random.Random(2))
    draw['entrants'] = players(4)
    lines = draw['lines']
    played = {}
    for one in range(4):
      for two in range(one + 1, 4):
        first, second = sorted((lines[one], lines[two]))
        played['G0-%d-%d' % (one, two)] = [(first, second, 2, 0)]
    # All played, the final not yet: a wildcard opens the group again.
    self.assertEqual(slams.late_place(draw, [], 9, played)['group'], 0)
    played['F'] = [(1, 2, 1, 0)]
    self.assertIsNone(slams.late_place(draw, [], 9, played))

  def test_an_alternate_takes_the_place_and_what_was_played(self):
    draw = self.knockout(4)
    first = slams.find_slot(slams.build_draw(draw), 1, draw['lines'][draw['lines'].index(1) ^ 1])
    rival = first['a'] if first['b'] == 1 else first['b']
    played = {first['key']: [(1, rival, 2, 0)]}
    before = self.rounds(draw, played=played)
    swap = dict(kind='swap', out=1, player=9)
    now = slams.field(draw, [swap])
    self.assertEqual(now['lines'], [9 if player == 1 else player for player in draw['lines']])
    self.assertEqual(now['entrants'], [9, 2, 3, 4])  # the place in the seeding too
    self.assertEqual(now['seeds'][0], None)  # no seed number for the alternate
    self.assertEqual((now['stands'], now['roots']), ({1: 9}, {9: 1}))
    after = slams.build_draw(now, played)
    self.assertTrue(slams.keeps_play(before, after))
    # The match the player won stands, shows them, and counts for the place.
    slot = slot_of(after, first['key'])
    self.assertEqual((slot['state'], slot['winner']), (slams.DONE, 9))
    self.assertEqual({slot['was_a'], slot['was_b']}, {1, None})
    last = slams.final(after)
    self.assertIn(9, (last['a'], last['b']))
    self.assertNotIn(1, slams.alive(after))
    self.assertIn(9, slams.alive(after))
    # The final is the alternate's to play, and to win.
    other = None
    second = [slot for slot in after[0] if slot['key'] != first['key']][0]
    played[second['key']] = [(second['a'], second['b'], 2, 1)]
    after = slams.build_draw(now, played)
    other = second['a']
    played[slams.final(after)['key']] = [(9, other, 2, 0)]
    after = slams.build_draw(now, played)
    self.assertEqual((slams.champion(after), slams.runner_up(after)), (9, other))
    self.assertEqual((slams.final(after)['was_a'], slams.final(after)['was_b']), (None, None))

  def test_a_match_left_in_the_middle_is_carried_on_by_the_alternate(self):
    draw = self.knockout(2)
    played = {'0-0': [(1, 2, 1, 0)]}
    now = slams.field(draw, [dict(kind='swap', out=1, player=9)])
    slot = slams.final(slams.build_draw(now, played))
    self.assertEqual((slot['state'], slot['was_a'], slot['was_b']), (slams.SUSPENDED, None, None))
    played['0-0'].append((2, 9, 0, 1))
    slot = slams.final(slams.build_draw(now, played))
    self.assertEqual((slot['state'], slot['winner']), (slams.DONE, 9))
    self.assertEqual((slot['sets_a'], slot['sets_b']), (2, 0) if slot['a'] == 9 else (0, 2))
    self.assertEqual((slot['was_a'], slot['was_b']), (None, None))  # they finished it themselves

  def test_an_alternate_turns_a_walkover_back_unless_it_was_played_past(self):
    draw = self.knockout(4)
    rival = draw['lines'][draw['lines'].index(4) ^ 1]
    before = self.rounds(draw, dropped=[4])
    slot = slams.first_stop(before, rival)
    self.assertEqual((slot['state'], slot['winner']), (slams.WALKOVER, rival))
    swap = dict(kind='swap', out=4, player=9)
    after = self.rounds(draw, [swap])
    self.assertTrue(slams.keeps_play(before, after))
    self.assertEqual(slams.find_slot(after, 9, rival)['state'], slams.PENDING)
    # Once whoever went through has played the next match, it stays a walkover.
    other = [slot for slot in before[0] if rival not in (slot['a'], slot['b'])][0]
    played = {other['key']: [(other['a'], other['b'], 2, 0)]}
    played['1-0'] = [(rival, other['a'], 1, 0)]
    before = self.rounds(draw, played=played, dropped=[4])
    self.assertEqual(slams.final(before)['state'], slams.SUSPENDED)
    self.assertFalse(slams.keeps_play(before, self.rounds(draw, [swap], played)))

  def test_places_can_change_hands_more_than_once(self):
    draw = self.knockout(4)
    changes = [dict(kind='swap', out=2, player=9), dict(kind='swap', out=9, player=10)]
    now = slams.field(draw, changes)
    self.assertEqual(now['stands'], {2: 10, 9: 10})
    self.assertEqual(now['roots'], {10: 2})
    self.assertEqual(now['entrants'], [1, 10, 3, 4])
    # A late wildcard can hand the place on as well.
    draw = self.knockout(3)
    late = slams.late_place(draw, [], 9)
    now = slams.field(draw, [late, dict(kind='swap', out=9, player=10)])
    self.assertEqual(now['lines'][late['line']], 10)
    self.assertEqual(now['entrants'], [1, 2, 3, 10])
    self.assertEqual((now['roots'], now['added']), ({10: 9}, [late['line']]))

  def test_the_alternate_pays_and_the_pot_stays(self):
    draw = self.knockout(8)
    before = slams.settlement(players(8), 1, 2, 20, 'split')
    now = slams.field(draw, [dict(kind='swap', out=5, player=9)])
    after = slams.settlement(now['entrants'], 1, 2, 20, 'split')
    # Who went out owes nothing; the alternate pays exactly what they would have.
    self.assertNotIn(5, [payer for payer, _, _ in after])
    self.assertEqual(
      sorted((9 if payer == 5 else payer, receiver, amount) for payer, receiver, amount in before),
      sorted(after),
    )
    self.assertEqual(sum(amount for _, _, amount in after), sum(amount for _, _, amount in before))
    self.assertEqual(slams.prizes(len(now['entrants']), 20, 'split'), slams.prizes(8, 20, 'split'))
    # An alternate who wins it collects like any champion.
    wins = slams.settlement(now['entrants'], 9, 2, 20, 'winner')
    self.assertEqual(set(receiver for _, receiver, _ in wins), {9})
    self.assertEqual(sum(amount for _, _, amount in wins), 7 * 20)
    # A late wildcard is one more entrant: one more fee in the pot.
    draw = self.knockout(5)
    now = slams.field(draw, [slams.late_place(draw, [], 9)])
    pays = slams.settlement(now['entrants'], 1, 2, 20, 'winner')
    self.assertIn(9, [payer for payer, _, _ in pays])
    self.assertEqual(sum(amount for _, _, amount in pays), 5 * 20)

  def test_a_walkover_won_before_the_take_over_is_no_news(self):
    draw = self.knockout(4)
    rival = draw['lines'][draw['lines'].index(1) ^ 1]
    before = slams.snapshot(self.rounds(draw, dropped=[rival]))
    swap = dict(kind='swap', out=1, player=9)
    now = slams.field(draw, [swap])
    after = slams.snapshot(slams.build_draw(now, None, [rival]), before)
    kinds = [event['kind'] for event in slams.events(before, after, [rival], now['stands'])]
    self.assertNotIn('walkover', kinds)
    # Without knowing who stands for whom it would be told again.
    self.assertIn('walkover', [e['kind'] for e in slams.events(before, after, [rival])])

  def test_the_replay_brings_them_in_when_they_came(self):
    draw = self.knockout(3)
    late = slams.late_place(draw, [], 9)
    semi = slams.find_slot(slams.build_draw(draw), 2, 3)
    changes = [late, dict(kind='swap', out=2, player=10)]
    now = slams.field(draw, changes)
    key = slams.first_stop(slams.build_draw(now), 9)['key']
    moves = [
      ('match', semi['key'], (2, 3, 2, 0)),
      ('in', 9),
      ('swap', 2, 10),
      ('match', key, (9, 1, 2, 1)),
      ('match', '1-0', (10, 9, 2, 0)),
    ]
    frames = slams.timeline(now, moves)
    self.assertEqual([frame['move'] for frame in frames], [None, 0, 1, 2, 3, 4])
    self.assertEqual([(frame['what'] or [None])[0] for frame in frames][2:4], ['in', 'swap'])
    # At the draw the line was a bye and the place was the player's own.
    self.assertEqual(slot_of(frames[0]['rounds'], key)['state'], slams.BYE)
    drawn = slot_of(frames[0]['rounds'], semi['key'])
    self.assertIn(2, (drawn['a'], drawn['b']))
    # The wildcard arrives: a match is on where the bye was, and the final
    # waits for its winner. Nothing was played, so nothing lights up.
    self.assertEqual(slot_of(frames[2]['rounds'], key)['state'], slams.PENDING)
    self.assertEqual(sorted(frames[2]['changed']), sorted([key, '1-0']))
    self.assertEqual(frames[2]['lit'], [])
    # The alternate arrives: the match the player won still shows the player.
    won = slot_of(frames[3]['rounds'], semi['key'])
    self.assertEqual((won['winner'], {won['was_a'], won['was_b']}), (10, {2, None}))
    self.assertEqual(frames[3]['changed'], ['1-0'])
    self.assertEqual(frames[3]['lit'], [])
    self.assertEqual(slams.champion(frames[-1]['rounds']), 10)
    # Somebody who is in the moves but not in the field changes nothing.
    self.assertEqual(len(slams.timeline(now, [('in', 77)])), 1)


class SettlementTest(unittest.TestCase):
  def check(self, entrants, payments, champion, runner_up, fee, prize):
    """Everyone pays their fee once in total; the money in equals the prizes."""
    paid, got = {}, {}
    for payer, receiver, amount in payments:
      self.assertGreater(amount, 0)
      paid[payer] = paid.get(payer, 0) + amount
      got[receiver] = got.get(receiver, 0) + amount
    first, second = slams.prizes(len(entrants), fee, prize, runner_up is not None)
    self.assertEqual(first + second, len(entrants) * fee)
    for player in entrants:
      if player == champion:
        self.assertEqual((paid.get(player, 0), got.get(player, 0)), (0, first - fee))
      elif player == runner_up and prize == 'split':
        self.assertEqual((paid.get(player, 0), got.get(player, 0)), (0, second - fee))
      else:
        self.assertEqual((paid.get(player, 0), got.get(player, 0)), (fee, 0))

  def test_rounding_to_ten(self):
    self.assertEqual(
      [slams.round_to_ten(x) for x in (9, 18, 27, 44, 45, 48, 112)], [10, 20, 30, 40, 50, 50, 110]
    )

  def test_the_plan_s_example(self):
    # 8 players at 20: pot 160, champion 110, runner-up 50.
    self.assertEqual(slams.prizes(8, 20, 'split'), (110, 50))
    payments = slams.settlement(players(8), 1, 2, 20, 'split')
    self.assertEqual(
      payments,
      [
        (3, 2, 20),
        (4, 2, 10),
        (4, 1, 10),
        (5, 1, 20),
        (6, 1, 20),
        (7, 1, 20),
        (8, 1, 20),
      ],
    )
    self.check(players(8), payments, 1, 2, 20, 'split')

  def test_winner_takes_all(self):
    payments = slams.settlement(players(5), 3, 4, 10, 'winner')
    self.assertEqual(payments, [(1, 3, 10), (2, 3, 10), (4, 3, 10), (5, 3, 10)])
    self.assertEqual(slams.prizes(5, 10, 'winner'), (50, 0))

  def test_free_or_no_champion_is_nothing_to_pay(self):
    self.assertEqual(slams.settlement(players(8), 1, 2, 0, 'split'), [])
    self.assertEqual(slams.settlement(players(8), None, None, 20, 'split'), [])

  def test_no_runner_up_means_the_champion_takes_all(self):
    payments = slams.settlement(players(4), 1, None, 20, 'split')
    self.assertEqual(payments, [(2, 1, 20), (3, 1, 20), (4, 1, 20)])

  def test_every_size_and_fee_adds_up_with_one_split_at_most(self):
    for count in range(3, 33):
      for fee in slams.FEES[1:]:
        for prize in slams.PRIZES:
          entrants = players(count)
          payments = slams.settlement(entrants, 2, 5 if count >= 5 else 3, fee, prize)
          runner_up = 5 if count >= 5 else 3
          self.check(entrants, payments, 2, runner_up, fee, prize)
          first, second = slams.prizes(count, fee, prize)
          # The runner-up never pays, the champion always wins something.
          self.assertGreaterEqual(second, fee if prize == 'split' else 0)
          self.assertGreater(first, fee)
          self.assertEqual(second % 10, 0)
          payers = {}
          for payer, _, _ in payments:
            payers[payer] = payers.get(payer, 0) + 1
          self.assertLessEqual(len([p for p in payers.values() if p > 1]), 1, (count, fee, prize))
          losers = count - (2 if prize == 'split' else 1)
          self.assertLessEqual(len(payments), losers + 1)

  def test_payment_states(self):
    self.assertEqual(slams.payment_key(3, 1), '3-1')
    self.assertEqual(slams.payment_state(None), 'due')
    self.assertEqual(slams.payment_state({'paid': 'x'}), 'paid')
    self.assertEqual(slams.payment_state({'paid': 'x', 'got': 'y'}), 'settled')
    self.assertEqual(slams.payment_state({'got': 'y'}), 'settled')


class WordingTest(unittest.TestCase):
  """Greek is the source text: every Slam text needs its English too."""

  FILES = [
    'control/slam.py',
    'slam_notify.py',
    'slam_store.py',
    'templates/slam/slam_view.html',
    'templates/slam/slam_list.html',
    'templates/slam/slam_form.html',
    'templates/macro/slam.html',
    'templates/mail/slam.html',
    'templates/mail/slam.txt',
    'control/race.py',
    'templates/slam/race.html',
  ]

  def test_every_text_has_english(self):
    import re
    import i18n

    main = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
    call = re.compile(r"""(?:_|gettext)\(\s*u?(['"])((?:\\.|(?!\1).)*)\1""", re.S)
    greek = re.compile('[\u0370-\u03ff\u1f00-\u1fff]')
    texts = set()
    for name in self.FILES:
      source = open(os.path.join(main, name), encoding='utf-8').read()
      for quote, text in call.findall(source):
        texts.add(text.replace('\\' + quote, quote))
    self.assertGreater(len(texts), 150)
    # Texts that reach _() through a name: round names and what the store shows.
    for names in (slams.ROUND_NAMES, slams.ROUND_TITLES, slams.ROUND_OF, slams.FORMAT_NAMES):
      texts.update(names.values())
    texts.update(slams.GROUP_NAMES)
    for rounds in (groups([3]), slams.play(slams.double_plan(8), players(8))):
      for index in range(len(rounds)):
        texts.update(slams.round_label(rounds, index, heading)[0] for heading in (False, True))
    texts.update(
      [
        'Όνομα',
        'Κόστος συμμετοχής',
        'Ποιος παίρνει τα λεφτά',
        'Κλήρωση',
        'Τρόπος διεξαγωγής',
        'Πόσοι παίζουν',
        'Ο νικητής τα παίρνει όλα',
        'Νικητής 70%, φιναλίστ 30%',
        'Δεν είναι πια μέλος',
        'Slam: κλήρωση, αντίπαλοι, αποτελέσματα',
      ]
    )
    missing = sorted(text for text in texts if greek.search(text) and text not in i18n.EN)
    self.assertEqual(missing, [])
    # The same blanks on both sides, or a name would go missing in English.
    blank = re.compile(r'\{(\w+)\}')
    for text in texts:
      if text in i18n.EN:
        self.assertEqual(sorted(blank.findall(text)), sorted(blank.findall(i18n.EN[text])), text)


if __name__ == '__main__':
  unittest.main()
