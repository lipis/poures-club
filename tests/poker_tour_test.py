"""Tests for the tournament rules (buy-ins, rebuys, the add-on, the clock,
places, payouts, deals and the poker Elo):

python tests/poker_tour_test.py
"""

from datetime import datetime
from datetime import timedelta
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import poker  # noqa: E402
import poker_tour as tour  # noqa: E402

NOW = datetime(2026, 12, 26, 21, 0)


def setup_of(kind, **more):
  setup = tour.default_setup(kind)
  setup['kind'] = kind
  setup.update(more)
  return setup


def field(count):
  players = []
  for index in range(count):
    poker.add_member(players, index + 1, NOW)
  return players


class SetupTest(unittest.TestCase):
  def test_defaults_follow_the_plan(self):
    rebuy, freeze = tour.default_setup('rebuy'), tour.default_setup('freezeout')
    self.assertEqual(
      (rebuy['stack'], rebuy['late'], rebuy['minutes'], rebuy['addon']), (1500, 4, 15, 2500)
    )
    self.assertEqual(
      (freeze['stack'], freeze['late'], freeze['minutes'], freeze['addon']), (3000, 2, 20, 0)
    )
    self.assertEqual(rebuy['levels'][0], [25, 50])  # never 25/25
    # Four full boxes of four, with a break between them.
    self.assertEqual(len(rebuy['levels']), 16)
    self.assertEqual(rebuy['levels'][-1], [4000, 8000])
    self.assertEqual(tour.breaks(rebuy), [4, 8, 12])
    self.assertEqual([tour.addon_for(s) for s in (1500, 2000, 3000)], [2500, 3000, 5000])

  def test_levels_text(self):
    self.assertEqual(tour.parse_levels('25/50, 50/100\n75/150'), [[25, 50], [50, 100], [75, 150]])
    for bad in ('', '25-50', '50/25', '0/0', 'abc'):
      self.assertIsNone(tour.parse_levels(bad), bad)
    self.assertEqual(tour.levels_text([[25, 50], [50, 100]]), '25/50, 50/100')

  def test_tables_spread_evenly(self):
    self.assertEqual([tour.tables_for(n) for n in (2, 9, 10, 18, 19)], [1, 1, 2, 2, 3])
    players = tour.deal_tables(field(14), 2, random.Random(1))
    sizes = [len([p for p in players if p['table'] == t]) for t in (1, 2)]
    self.assertEqual(sizes, [7, 7])
    one = tour.deal_tables(field(5), 1, random.Random(1))
    self.assertEqual(sorted(p['seat'] for p in one), [1, 2, 3, 4, 5])
    self.assertEqual({p['table'] for p in one}, {None})


class ClockTest(unittest.TestCase):
  def test_levels_run_on_their_own(self):
    setup = setup_of('freezeout')
    clock = tour.start(None, setup, NOW)
    self.assertEqual(tour.left_now(clock, setup, NOW + timedelta(minutes=5)), 15 * 60)
    later = tour.normalize(clock, setup, NOW + timedelta(minutes=45))
    self.assertEqual((later['level'], int(later['left'])), (2, 15 * 60))
    # Paused, nothing moves.
    paused = tour.pause(clock, setup, NOW + timedelta(minutes=5))
    self.assertEqual(tour.normalize(paused, setup, NOW + timedelta(hours=3)), paused)
    back = tour.resume(paused, setup, NOW + timedelta(hours=3))
    self.assertEqual(tour.left_now(back, setup, NOW + timedelta(hours=3, minutes=1)), 14 * 60)
    # Anyone sets the minutes left, or a level by hand.
    self.assertEqual(tour.left_now(tour.set_left(clock, setup, NOW, 3), setup, NOW), 180)
    self.assertEqual(tour.set_level(clock, setup, NOW, 5)['level'], 5)
    self.assertEqual(tour.minute_choices(clock, setup), [1, '+5', 20])
    self.assertEqual(tour.minute_choices(dict(clock, **{'break': True}), setup), [1, '+5', 10])
    self.assertEqual(tour.minute_choices(clock, dict(setup, minutes=9)), [1, 9])
    self.assertEqual(tour.minute_choices(clock, dict(setup, minutes=1)), [1])
    # Five more: from where the clock is, never past the whole level.
    late = NOW + timedelta(minutes=12)
    self.assertEqual(tour.left_now(tour.add_minutes(clock, setup, late, 5), setup, late), 13 * 60)
    late = NOW + timedelta(minutes=2)
    self.assertEqual(tour.left_now(tour.add_minutes(clock, setup, late, 5), setup, late), 20 * 60)
    # The last level just goes on.
    end = tour.normalize(clock, setup, NOW + timedelta(hours=10))
    self.assertEqual(end['level'], len(tour.LEVELS) - 1)

  def test_the_add_on_break(self):
    setup = setup_of('rebuy')
    clock = tour.start(None, setup, NOW)
    self.assertTrue(tour.late_open(clock, setup))
    self.assertFalse(tour.addon_open(clock, setup))
    last = tour.normalize(clock, setup, NOW + timedelta(minutes=50))
    self.assertEqual(last['level'], 3)
    self.assertTrue(tour.addon_open(last, setup))
    self.assertEqual(tour.break_in(last, setup), 10 * 60)
    # The fourth level ends: ten minutes of break, then it goes on.
    stop = tour.normalize(clock, setup, NOW + timedelta(minutes=63))
    self.assertEqual((stop['level'], stop['break'], tour.running(stop)), (3, True, True))
    self.assertEqual(int(stop['left']), 7 * 60)
    self.assertIsNone(tour.break_in(stop, setup))
    go = tour.normalize(clock, setup, NOW + timedelta(minutes=71))
    self.assertEqual((go['level'], go['break'], int(go['left'])), (4, False, 14 * 60))
    self.assertFalse(tour.late_open(go, setup) or tour.addon_open(go, setup))
    self.assertTrue(tour.late_open(stop, setup) and tour.addon_open(stop, setup))
    # Starting the next level closes it all.
    on = tour.next_level(stop, setup, NOW + timedelta(minutes=63))
    self.assertEqual((on['level'], on['break'], tour.running(on)), (4, False, True))
    self.assertFalse(tour.late_open(on, setup) or tour.addon_open(on, setup))

  def test_freezeout_closes_late_registration_after_two_levels(self):
    setup = setup_of('freezeout')
    clock = tour.start(None, setup, NOW)
    self.assertTrue(
      tour.late_open(tour.normalize(clock, setup, NOW + timedelta(minutes=39)), setup)
    )
    self.assertFalse(
      tour.late_open(tour.normalize(clock, setup, NOW + timedelta(minutes=41)), setup)
    )
    self.assertFalse(tour.addon_open(clock, setup))
    # A break every four levels, none where late registration closes.
    self.assertEqual(tour.breaks(setup), [4, 8, 12])
    stop = tour.normalize(clock, setup, NOW + timedelta(minutes=85))
    self.assertTrue(stop['break'])
    self.assertFalse(tour.late_open(stop, setup) or tour.addon_open(stop, setup))


class TournamentTest(unittest.TestCase):
  def setUp(self):
    self.setup = setup_of('rebuy')
    self.players = field(6)
    self.actions = []
    self.clock = tour.start(None, self.setup, NOW)

  def buy(self, pid, times=1, clock=None):
    return tour.buy_in(
      self.players, self.actions, self.setup, clock or self.clock, pid, times, pid, NOW
    )

  def out(self, pid):
    return tour.bust(self.players, self.actions, pid, pid, NOW)

  def test_nobody_leaves_once_the_clock_has_started(self):
    self.buy('u1')

    def can(clock, pid, own):
      return tour.can_leave(self.players, self.actions, clock, pid, own)

    self.assertTrue(can(None, 'u2', True))
    self.assertFalse(can(self.clock, 'u2', True))
    self.assertTrue(can(self.clock, 'u2', False))  # the host, for a no-show
    self.assertFalse(can(None, 'u1', True))  # the money is in
    self.assertFalse(can(self.clock, 'u1', False))

  def test_a_rebuy_night(self):
    for pid in ('u1', 'u2', 'u3', 'u4', 'u5'):
      self.assertIsNone(self.buy(pid)[1])
    action, error = self.buy('u1', times=2)  # a double rebuy
    self.assertEqual((action['kind'], action['cents'], action['chips']), (tour.REBUY, 2000, 3000))
    self.out('u2')
    action, error = self.buy('u2')  # back in with a rebuy
    self.assertEqual(action['kind'], tour.REBUY)
    self.assertNotIn('u2', tour.replay(self.actions)[2])
    # The add-on, once, in the last rebuy level.
    last = tour.normalize(self.clock, self.setup, NOW + timedelta(minutes=50))
    self.assertEqual(
      tour.add_on(self.players, self.actions, self.setup, self.clock, 'u3', 'u3', NOW)[1],
      tour.NO_ADDON,
    )
    self.assertIsNone(tour.add_on(self.players, self.actions, self.setup, last, 'u3', 'u3', NOW)[1])
    self.assertEqual(
      tour.add_on(self.players, self.actions, self.setup, last, 'u3', 'u3', NOW)[1], tour.NO_ADDON
    )
    pot, lines, _out, _ = tour.replay(self.actions)
    self.assertEqual(pot, 9000)  # 5 buy-ins, a double, a rebuy, an add-on
    self.assertEqual(lines['u3']['chips'], 1500 + 2500)
    # After the break: no more money in.
    on = tour.next_level(
      tour.normalize(self.clock, self.setup, NOW + timedelta(hours=2)), self.setup, NOW
    )
    self.assertEqual(self.buy('u6', clock=on)[1], tour.LATE)
    # Out one by one; the last one can't go out.
    for pid in ('u5', 'u4', 'u2', 'u3'):
      self.assertIsNone(self.out(pid)[1])
    self.assertEqual(self.out('u1')[1], tour.LAST_ONE)
    self.assertEqual(self.out('u5')[1], tour.IS_OUT)
    self.assertEqual(self.out('u6')[1], tour.NOT_IN)
    self.assertTrue(tour.finished(self.actions))
    self.assertEqual(
      tour.standings(self.actions),
      [(1, ['u1']), (2, ['u3']), (3, ['u2']), (4, ['u4']), (5, ['u5'])],
    )
    # 5 entrants: 65/35 of 90 euros; 31.50 rounds to 30, first takes the rest.
    self.assertEqual(tour.payouts(pot, self.actions), [6000, 3000])
    self.assertEqual(
      tour.prizes(pot, self.actions), {'u1': 6000, 'u3': 3000, 'u2': 0, 'u4': 0, 'u5': 0}
    )
    # The host fixes the order: u2 went out after u3.
    self.assertTrue(tour.swap_out(self.actions, 'u2'))
    self.assertEqual(tour.standings(self.actions)[1], (2, ['u2']))

  def test_two_buy_ins_each_before_the_clock_starts(self):
    before = tour.new_clock()
    self.assertIsNone(self.buy('u1', clock=before)[1])
    self.assertEqual(self.buy('u1', times=2, clock=before)[1], tour.NOT_YET)  # never cut to one
    self.assertIsNone(self.buy('u1', clock=before)[1])
    self.assertIsNone(self.buy('u2', times=2, clock=before)[1])
    count = len(self.actions)
    for pid in ('u1', 'u2'):
      self.assertEqual(self.buy(pid, clock=before)[1], tour.NOT_YET)
    self.assertEqual(len(self.actions), count)
    # A wrong tap taken back gives the room back.
    self.actions[-1]['undone'] = True
    self.assertIsNone(self.buy('u2', clock=before)[1])
    # Once it's on, no cap.
    for _ in range(2):
      self.assertIsNone(self.buy('u1', times=2)[1])
    self.assertEqual(tour.replay(self.actions)[1]['u1']['entries'], 6)

  def test_the_most_in_one_go(self):
    def most(pid, clock):
      return tour.max_out(self.players, self.actions, self.setup, clock, pid, pid, NOW)[1]

    for pid in ('u1', 'u2', 'u3'):
      self.buy(pid)
    self.out('u2')
    stop = tour.normalize(self.clock, self.setup, NOW + timedelta(minutes=61))
    self.assertTrue(stop['break'])
    self.assertEqual(tour.max_cost(self.setup), (3000, 5500))
    # Not before the add-on, and not without a buy-in: nothing is written.
    before = len(self.actions)
    self.assertEqual(most('u1', self.clock), tour.NO_ADDON)
    self.assertEqual(most('u4', stop), tour.NOT_IN)
    self.assertEqual(len(self.actions), before)
    # Both at once, and only once; who went out is back in.
    for pid in ('u1', 'u2'):
      self.assertIsNone(most(pid, stop))
      self.assertEqual(most(pid, stop), tour.NO_ADDON)
      line = tour.replay(self.actions)[1][pid]
      self.assertEqual((line['in'], line['chips'], line['rebuys']), (4000, 7000, 2))
      self.assertTrue(line['addon'] and line['playing'])
    self.assertEqual(len(self.actions), before + 4)

  def test_freezeout_has_no_rebuys(self):
    self.setup = setup_of('freezeout')
    self.buy('u1')
    self.assertEqual(self.buy('u1')[1], tour.NO_REBUYS)
    self.assertEqual(self.buy('u2', times=2)[0]['cents'], 2000)  # never double

  def test_a_deal(self):
    for pid in ('u1', 'u2', 'u3', 'u4', 'u5', 'u6'):
      self.buy(pid)
    for pid in ('u6', 'u5', 'u4'):
      self.out(pid)
    pot = tour.replay(self.actions)[0]
    self.assertEqual(tour.payouts(pot, self.actions), [4000, 2000])  # 6 entrants: 65/35 of 60
    # Three left: they share what is due (the whole pot, as no one out is paid).
    self.assertEqual(
      tour.check_deal(pot, self.actions, {'u1': 3000, 'u2': 2000, 'u3': 500}), tour.BAD_DEAL
    )
    deal = {'u1': 3000, 'u2': 2000, 'u3': 1000}
    self.assertIsNone(tour.check_deal(pot, self.actions, deal))
    self.assertTrue(tour.finished(self.actions, deal))
    self.assertEqual(tour.standings(self.actions, deal)[0], (1, ['u1', 'u2', 'u3']))
    self.assertEqual(tour.prizes(pot, self.actions, deal=deal)['u3'], 1000)

  def test_rounding(self):
    self.assertEqual(tour.amounts(13000, [50, 30, 20]), [6500, 4000, 2500])
    self.assertEqual(tour.amounts(7000, [65, 35]), [4500, 2500])
    self.assertEqual(sum(tour.amounts(12345, [40, 25, 20, 15])), 12345)
    self.assertEqual(
      [len(tour.split(n)) for n in (2, 4, 5, 6, 7, 9, 10, 20)], [1, 1, 2, 2, 3, 3, 4, 4]
    )


class EloTest(unittest.TestCase):
  def test_eight_equal_players(self):
    groups = [['p%d' % i] for i in range(8)]
    changes = tour.elo_changes(groups, {})
    self.assertEqual(changes['p0'], 16)
    self.assertEqual(changes['p1'], 11)
    self.assertEqual(changes['p7'], -16)
    self.assertEqual(sum(changes.values()), 0)

  def test_a_tie_and_ratings(self):
    changes = tour.elo_changes([['a', 'b'], ['c']], {})
    self.assertEqual(changes['a'], changes['b'])
    # Beating stronger players earns more.
    weak = tour.elo_changes([['a'], ['b']], {'a': 1400, 'b': 1600})['a']
    strong = tour.elo_changes([['a'], ['b']], {'a': 1600, 'b': 1400})['a']
    self.assertGreater(weak, strong)

  def test_guests_play_as_1500_and_keep_nothing(self):
    ratings, per_night = tour.run_elo(
      [
        ('n1', [['u1'], ['g1'], ['u2']], {'g1': True}),
        ('n2', [['u2'], ['g1'], ['u1']], {'g1': True}),
      ]
    )
    self.assertNotIn('g1', ratings)
    self.assertEqual(ratings['u1'], 1500 + per_night['n1']['u1'] + per_night['n2']['u1'])
    self.assertEqual(per_night['n1']['g1'], per_night['n2']['g1'])  # 1500 both times
    self.assertEqual(per_night['n1']['u1'], 16)


class ExtrasTest(unittest.TestCase):
  def test_length(self):
    # The plan's numbers: 8 players, 20 minute levels, 3000 chips: 3 to 4 hours,
    # and the breaks.
    self.assertEqual(tour.length(setup_of('freezeout'), 8), (200, 270, False))
    self.assertIsNone(tour.length(setup_of('freezeout'), 1))
    soon, late, _past = tour.length(setup_of('rebuy'), 8)
    self.assertLessEqual(soon, late)
    # Few levels run out: past the end.
    self.assertTrue(tour.length(setup_of('freezeout', levels=[[25, 50], [50, 100]]), 8)[2])

  def test_ends_in(self):
    setup = setup_of('freezeout')
    players, actions = field(8), []
    self.assertIsNone(tour.ends_in(actions, tour.new_clock(), setup))
    clock = tour.start(None, setup, NOW)
    self.assertIsNone(tour.ends_in(actions, clock, setup))  # nobody in
    for player in players:
      tour.buy_in(players, actions, setup, clock, player['id'], 1, player['id'], NOW)
    # At the start it is the middle of length(): 200 to 270 minutes.
    self.assertEqual(tour.ends_in(actions, clock, setup), 235 * 60)
    # Played on time, the end stays where it was, in a break too.
    for minutes in (50, 85, 95):
      later = tour.normalize(clock, setup, NOW + timedelta(minutes=minutes))
      self.assertEqual(tour.ends_in(actions, later, setup), (235 - minutes) * 60)
    self.assertTrue(tour.normalize(clock, setup, NOW + timedelta(minutes=85))['break'])
    # Past the guess: the end of the level being played.
    late = tour.set_level(clock, setup, NOW, 12)
    self.assertEqual(tour.ends_in(actions, late, setup), 20 * 60)
    # More rebuys than it counted on: later.
    setup = setup_of('rebuy')
    actions = []
    for player in players:
      tour.buy_in(players, actions, setup, clock, player['id'], 1, player['id'], NOW)
    clock = tour.start(None, setup, NOW)
    before = tour.ends_in(actions, clock, setup)
    for player in players * 2:
      tour.buy_in(players, actions, setup, clock, player['id'], 2, player['id'], NOW)
    self.assertGreater(tour.ends_in(actions, clock, setup), before)

  def test_chips(self):
    # The club's way: 8 red, 8 blue, one black, the rest green.
    self.assertEqual(tour.chips_for(1500), [(25, 8), (100, 8), (500, 1)])
    self.assertEqual(tour.chips_for(2000), [(25, 8), (100, 8), (1000, 1)])
    self.assertEqual(tour.chips_for(3000), [(25, 8), (100, 8), (500, 2), (1000, 1)])
    self.assertEqual(tour.chips_for(500), [(25, 8), (100, 3)])
    # A cash night (cents): 8 red, 8 blue, 4 green, the rest black. 50 euros first.
    for euros, pile in (
      (50, [(25, 8), (100, 8), (500, 4), (1000, 2)]),
      (10, [(25, 8), (100, 8)]),
      (20, [(25, 8), (100, 8), (500, 2)]),
      (30, [(25, 8), (100, 8), (500, 4)]),
      (40, [(25, 8), (100, 8), (500, 4), (1000, 1)]),
      (100, [(25, 8), (100, 8), (500, 4), (1000, 7)]),
    ):
      self.assertEqual(tour.chips_for(euros * 100, cash=True), pile, euros)
    self.assertEqual(tour.chips_for(0), [])
    for amount in range(25, 20001, 25):
      for cash in (False, True):
        pile = tour.chips_for(amount, cash)
        self.assertEqual(sum(chip * count for chip, count in pile), amount, amount)
        self.assertTrue(all(count > 0 for _chip, count in pile))
    self.assertEqual(tour.chips_for(1510), tour.chips_for(1500))  # no chip under 25


class TimerTest(unittest.TestCase):
  def test_from_the_start_of_the_clock_to_the_last_out_or_the_deal(self):
    actions = [
      {'n': 1, 'kind': 'in', 'player': 'u1', 'cents': 2000, 'at': '2026-12-26T20:30:00'},
      {'n': 2, 'kind': 'in', 'player': 'u2', 'cents': 2000, 'at': '2026-12-26T20:40:00'},
    ]
    now = datetime(2026, 12, 26, 22, 0)
    self.assertIsNone(tour.timer(actions, tour.new_clock(), None, now))
    setup = tour.default_setup('freezeout')
    nine = datetime(2026, 12, 26, 21, 0)
    # The clock pauses, the evening doesn't.
    clock = tour.pause(tour.start(None, setup, nine), setup, datetime(2026, 12, 26, 21, 30))
    self.assertEqual(
      tour.timer(actions, clock, None, now), {'start': nine, 'seconds': 3600, 'running': True}
    )
    # A deal ends it, unless it is taken back.
    clock['dealt'] = '2026-12-26T21:45:00'
    dealt = tour.timer(actions, clock, {'u1': 2000, 'u2': 2000}, now)
    self.assertEqual((dealt['seconds'], dealt['running']), (45 * 60, False))
    self.assertTrue(tour.timer(actions, clock, None, now)['running'])
    # The last one out ends it.
    actions.append(
      {'n': 3, 'kind': 'bust', 'player': 'u2', 'cents': 0, 'at': '2026-12-26T23:00:00'}
    )
    late = datetime(2026, 12, 27, 9, 0)
    timer = tour.timer(actions, clock, None, late)
    self.assertEqual((timer['seconds'], timer['running']), (2 * 3600, False))
    # Nights from before the start was kept count from the first buy-in.
    del clock['began']
    self.assertEqual(tour.timer(actions, clock)['seconds'], 9000)

  def test_shows_after_the_add_on_break(self):
    setup = dict(tour.default_setup('rebuy'), kind='rebuy', late=6)
    clock = dict(tour.new_clock(), started=True)
    self.assertFalse(tour.shows_timer(dict(clock, level=4), setup))  # after a plain break
    self.assertFalse(tour.shows_timer(dict(clock, level=5, **{'break': True}), setup))
    self.assertTrue(tour.shows_timer(dict(clock, level=6), setup))
    setup = dict(tour.default_setup('freezeout'), kind='freezeout')
    self.assertFalse(tour.shows_timer(dict(clock, level=3), setup))
    self.assertTrue(tour.shows_timer(dict(clock, level=4), setup))


if __name__ == '__main__':
  unittest.main()
