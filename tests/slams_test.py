# coding: utf-8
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
    self.assertEqual([slams.bracket_size(n) for n in (3, 4, 5, 8, 9, 16, 17)], [4, 4, 8, 8, 16, 16, 32])
    self.assertEqual([slams.seed_count(n) for n in (3, 4, 5, 8, 9, 16, 17, 32)], [2, 2, 2, 2, 4, 4, 8, 8])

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
      quarter = lambda player: lines.index(player) // 4  # noqa: E731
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
    orders = {tuple(slams.make_draw(players(8), random.Random(seed))['lines']) for seed in range(30)}
    self.assertGreater(len(orders), 10)

  def test_the_site_finishes_a_stalled_draw_in_time(self):
    draw_at = datetime(2027, 5, 1, 18, 0)
    start = draw_at + timedelta(seconds=30)
    # A player holds the button: a minute's patience.
    self.assertEqual(slams.next_reveal_at(draw_at, start, 1, 7, False), start + timedelta(seconds=slams.STALL))
    # The site draws alone: a few seconds between names.
    self.assertEqual(slams.next_reveal_at(draw_at, start, 1, 7, True), start + timedelta(seconds=slams.AUTO_GAP))
    # Out of time: the last name is out 15 minutes after the draw time.
    late = draw_at + timedelta(seconds=slams.DRAW_WINDOW - 2)
    self.assertEqual(slams.next_reveal_at(draw_at, late, 6, 7, False), draw_at + timedelta(seconds=slams.DRAW_WINDOW))
    self.assertEqual(slams.next_reveal_at(draw_at, late, 5, 7, False),
                     draw_at + timedelta(seconds=slams.DRAW_WINDOW - slams.FINISH_GAP))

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
    for score, won in [((2, 0), True), ((2, 1), True), ((3, 1), True), ((3, 2), True), ((0, 2), True),
                       ((1, 0), False), ((1, 1), False), ((2, 2), False), ((0, 0), False)]:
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
    self.assertEqual(states(rounds), [['bye', 'pending', 'bye', 'bye'], ['waiting', 'pending'], ['waiting']])
    self.assertEqual(slams.first_stop(rounds, 5)['key'], '1-1')

  def test_a_dropout_gives_a_walkover(self):
    rounds = slams.build([1, 4, 3, 2], dropped=[4])
    self.assertEqual((rounds[0][0]['state'], rounds[0][0]['winner'], rounds[0][0]['loser']), ('walkover', 1, 4))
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
    self.assertEqual(done['1-0'], [1, 3, 'pending', None, (self.now + timedelta(days=5)).isoformat()])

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
    self.assertEqual(slams.events(first, out, [3]), [
      dict(kind='walkover', slot='0-1', winner=2, out=3),
      dict(kind='pair', slot='1-0', a=1, b=2),
    ])
    over = self.picture({'1-0': [(2, 1, 2, 0)]}, dropped=[3])
    self.assertEqual(slams.events(out, over, [3]), [dict(kind='champion', champion=2, runner_up=1)])
    self.assertEqual(slams.events(over, over, [3]), [])
    # The final is fixed: a new champion; deleted: open again.
    fixed = self.picture({'1-0': [(2, 1, 1, 2)]}, dropped=[3])
    self.assertEqual(slams.events(over, fixed, [3]), [dict(kind='champion', champion=1, runner_up=2)])
    self.assertEqual(slams.events(over, out, [3]), [dict(kind='reopened')])

  def test_first_snapshot_announces_the_first_round(self):
    self.assertEqual(slams.events({}, self.picture()), [dict(kind='pair', slot='0-1', a=3, b=2)])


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
    self.assertEqual([slams.round_to_ten(x) for x in (9, 18, 27, 44, 45, 48, 112)], [10, 20, 30, 40, 50, 50, 110])

  def test_the_plan_s_example(self):
    # 8 players at 20: pot 160, champion 110, runner-up 50.
    self.assertEqual(slams.prizes(8, 20, 'split'), (110, 50))
    payments = slams.settlement(players(8), 1, 2, 20, 'split')
    self.assertEqual(payments, [
      (3, 2, 20), (4, 2, 10), (4, 1, 10), (5, 1, 20), (6, 1, 20), (7, 1, 20), (8, 1, 20),
    ])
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
    'control/slam.py', 'slam_notify.py', 'slam_store.py',
    'templates/slam/slam_view.html', 'templates/slam/slam_list.html', 'templates/slam/slam_form.html',
    'templates/macro/slam.html', 'templates/mail/slam.html', 'templates/mail/slam.txt',
  ]

  def test_every_text_has_english(self):
    import io
    import re
    import i18n
    main = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
    call = re.compile(r"""(?:_|gettext)\(\s*u?(['"])((?:\\.|(?!\1).)*)\1""", re.S)
    greek = re.compile(u'[\u0370-\u03ff\u1f00-\u1fff]')
    texts = set()
    for name in self.FILES:
      source = io.open(os.path.join(main, name), encoding='utf-8').read()
      for quote, text in call.findall(source):
        texts.add(text.replace('\\' + quote, quote))
    self.assertGreater(len(texts), 150)
    # Texts that reach _() through a name: round names and what the store shows.
    for names in (slams.ROUND_NAMES, slams.ROUND_TITLES, slams.ROUND_OF):
      texts.update(names.values())
    texts.update([u'Όνομα', u'Κόστος συμμετοχής', u'Ποιος παίρνει τα λεφτά', u'Κλήρωση',
                  u'Ο νικητής τα παίρνει όλα', u'Νικητής 70%, φιναλίστ 30%',
                  u'Δεν είναι πια μέλος', u'Slam: κλήρωση, αντίπαλοι, αποτελέσματα'])
    missing = sorted(text for text in texts if greek.search(text) and text not in i18n.EN)
    self.assertEqual(missing, [])
    # The same blanks on both sides, or a name would go missing in English.
    blank = re.compile(r'\{(\w+)\}')
    for text in texts:
      if text in i18n.EN:
        self.assertEqual(sorted(blank.findall(text)), sorted(blank.findall(i18n.EN[text])), text)


if __name__ == '__main__':
  unittest.main()
