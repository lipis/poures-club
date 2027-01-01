"""Tests for the cash night rules (the pot, buy-ins, top ups, outs, taking a
tap back, closing):

python tests/poker_test.py
"""

from collections import Counter
from datetime import datetime
from datetime import timedelta
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import poker  # noqa: E402

NOW = datetime(2026, 12, 26, 21, 0)


def table(*names):
  """Players: members u1.. for names starting with a capital, else guests."""
  players = []
  for index, name in enumerate(names):
    if name[0].isupper():
      poker.add_member(players, index + 1, NOW)
    else:
      poker.add_guest(players, name, NOW)
  return players


class MoneyTest(unittest.TestCase):
  def test_parse_cents(self):
    self.assertEqual(poker.parse_cents('20'), 2000)
    self.assertEqual(poker.parse_cents('12.5'), 1250)
    self.assertEqual(poker.parse_cents('12,50'), 1250)
    self.assertEqual(poker.parse_cents(' € 7,05 '), 705)
    self.assertEqual(poker.parse_cents('0'), 0)
    for bad in ('', None, 'ten', '-5', '1.234', '1,2,3', '1e3'):
      self.assertIsNone(poker.parse_cents(bad), bad)

  def test_euros(self):
    self.assertEqual(poker.euros(2000), '20')
    self.assertEqual(poker.euros(1250), '12.50')
    self.assertEqual(poker.euros(-705), '-7.05')
    self.assertEqual(poker.euros(1250, sign=True), '+12.50')
    self.assertEqual(poker.euros(-1000, sign=True), '\u221210')
    self.assertEqual(poker.euros(0, sign=True), '0')

  def test_buy_in_choices_are_tens_up_to_the_max(self):
    self.assertEqual(poker.buy_in_choices(30), [10, 20, 30])
    # Tens only: no other amount, and a max between tens rounds down.
    self.assertEqual(poker.buy_in_choices(45), [10, 20, 30, 40])
    self.assertEqual(poker.buy_in_choices(5), [10])
    self.assertEqual(poker.buy_in_choices(0), [10])

  def test_a_max_is_whole_tens(self):
    self.assertEqual(poker.max_buy_in(35), 30)
    self.assertEqual(poker.max_buy_in(50), 50)
    self.assertEqual(poker.max_buy_in(3), 10)
    self.assertEqual(poker.max_buy_in(9999), poker.MAX_LIMIT)


class PlayersTest(unittest.TestCase):
  def test_members_and_guests(self):
    players = table('Alice', 'nikos', 'Bob')
    self.assertEqual([p['id'] for p in players], ['u1', 'g1', 'u3'])
    self.assertEqual(players[1]['name'], 'nikos')
    # Saying "I'm in" twice is still one seat; the same guest name is that guest.
    poker.add_member(players, 1, NOW)
    self.assertEqual(poker.add_guest(players, '  NIKOS ', NOW)['id'], 'g1')
    self.assertEqual(poker.add_guest(players, 'Μαρία  Π.', NOW)['name'], 'Μαρία Π.')
    self.assertIsNone(poker.add_guest(players, '   ', NOW))
    self.assertEqual(len(players), 4)
    self.assertEqual(len(poker.guest_name('x' * 80)), poker.GUEST_NAME)

  def test_only_who_never_paid_can_leave_the_list(self):
    players = table('Alice', 'Bob')
    actions = []
    poker.add_money(players, actions, 'u1', 2000, 30, 'u1', NOW)
    self.assertFalse(poker.can_leave(players, actions, 'u1'))
    self.assertTrue(poker.can_leave(players, actions, 'u2'))
    self.assertEqual([p['id'] for p in poker.remove(players, 'u2')], ['u1'])
    # A buy-in taken back doesn't count.
    poker.undo(actions, 1, 'u1', NOW)
    self.assertTrue(poker.can_leave(players, actions, 'u1'))

  def test_seats_are_dealt_at_random_and_late_comers_get_the_next(self):
    players = table('Alice', 'Bob', 'carol', 'Dave')
    self.assertIsNone(players[0]['seat'])  # nothing dealt yet
    poker.deal_seats(players, random.Random(7))
    self.assertEqual(sorted(p['seat'] for p in players), [1, 2, 3, 4])
    late = poker.add_guest(players, 'eve', NOW)
    self.assertEqual(late['seat'], 5)
    players = poker.remove(players, players[0]['id'])
    gap = players and [s for s in range(1, 6) if s not in [p['seat'] for p in players]][0]
    self.assertEqual(poker.add_guest(players, 'frank', NOW)['seat'], gap)

  def test_tables_of_ten(self):
    self.assertEqual([poker.table_of(s) for s in (None, 1, 10, 11, 20, 21)], [None, 1, 1, 2, 2, 3])

  def test_nobody_sits_alone_at_a_second_table(self):
    def sizes(count):
      players = table(*('P%d' % n for n in range(count)))
      poker.deal_seats(players, random.Random(count))
      seats = [player['seat'] for player in players]
      self.assertEqual(len(set(seats)), count)
      return sorted(Counter(poker.table_of(seat) for seat in seats).items()), players

    self.assertEqual(sizes(10)[0], [(1, 10)])
    self.assertEqual(sizes(11)[0], [(1, 6), (2, 5)])
    self.assertEqual(sizes(19)[0], [(1, 10), (2, 9)])
    self.assertEqual(sizes(21)[0], [(1, 7), (2, 7), (3, 7)])
    # Whoever comes later sits where there are fewer, and at a full table not at all.
    self.assertEqual(poker.table_of(poker.add_guest(sizes(11)[1], 'Late', NOW)['seat']), 2)
    self.assertIsNone(poker.add_guest(sizes(10)[1], 'Late', NOW)['seat'])

  def test_the_seats_are_dealt_without_who_has_gone(self):
    players = table(*('P%d' % n for n in range(1, 13)))
    actions = []
    for player in players:
      poker.add_money(players, actions, player['id'], 2000, 50, player['id'], NOW)
    self.assertEqual([player['seat'] for player in players], [None] * 12)
    for player in players[:4]:
      self.assertIsNone(poker.cash_out(players, actions, player['id'], 0, 'u1', NOW)[1])
    self.assertEqual(poker.gone(actions), ['u1', 'u2', 'u3', 'u4'])
    poker.deal_seats(players, random.Random(7), gone=poker.gone(actions))
    self.assertEqual([player['seat'] for player in players[:4]], [None] * 4)
    self.assertEqual(sorted(player['seat'] for player in players[4:]), list(range(1, 9)))
    # With more chips they are back, and take the next seat. A top-up keeps it.
    for _tap in range(2):
      poker.add_money(players, actions, 'u2', 2000, 50, 'u2', NOW)
      self.assertEqual(players[1]['seat'], 9)


class LedgerTest(unittest.TestCase):
  def setUp(self):
    self.players = table('Alice', 'Bob', 'nikos')
    self.actions = []

  def buy(self, player, euros, by=None, now=NOW, max_euros=30):
    return poker.add_money(
      self.players, self.actions, player, euros * 100, max_euros, by or player, now
    )

  def out(self, player, euros, by=None, now=NOW):
    cents = poker.parse_cents(str(euros))
    return poker.cash_out(self.players, self.actions, player, cents, by or player, now)

  def test_a_night(self):
    self.buy('u1', 20)
    self.buy('u2', 30)
    self.buy('g1', 20, by='u1')  # a member at the table taps for a guest
    self.assertEqual(poker.pot(self.actions), 7000)
    # Money while playing is a top up.
    action, error = self.buy('u1', 10)
    self.assertEqual((action['kind'], error), (poker.TOP_UP, None))
    self.assertEqual(poker.pot(self.actions), 8000)
    self.assertEqual(sorted(poker.playing(self.actions)), ['g1', 'u1', 'u2'])
    # Out with what they have: the pot pays.
    self.assertEqual(self.out('u2', 0)[1], None)  # busted
    self.assertEqual(self.out('g1', 45)[1], None)
    self.assertFalse(poker.can_close(self.actions))
    # The last at the table takes what's left.
    self.assertEqual(poker.suggested_out(self.actions, 'u1'), 3500)
    self.assertIsNone(poker.suggested_out(self.actions, 'u2'))
    self.out('u1', 35)
    self.assertEqual(poker.pot(self.actions), 0)
    self.assertTrue(poker.can_close(self.actions))
    lines = poker.ledger(self.players, self.actions)
    self.assertEqual(
      lines['u1'], {'in': 3000, 'out': 3500, 'buys': 2, 'playing': False, 'net': 500}
    )
    self.assertEqual(lines['u2']['net'], -3000)
    self.assertEqual(lines['g1']['net'], 2500)
    # Up or down, the night adds up to 0.
    self.assertEqual(sum(line['net'] for line in lines.values()), 0)
    self.assertEqual(
      [p['id'] for p, line in poker.results(self.players, self.actions)], ['g1', 'u1', 'u2']
    )

  def test_money_rules(self):
    self.assertEqual(self.buy('u1', 40)[1], poker.OVER_MAX)  # the max is per buy-in
    self.assertEqual(self.buy('u1', 40, max_euros=50)[1], None)  # the host raised it
    self.assertEqual(self.buy('u1', 0)[1], poker.NO_AMOUNT)
    self.assertEqual(self.buy('zz', 10)[1], poker.NO_PLAYER)
    self.assertEqual(self.out('u2', 10)[1], poker.NOT_PLAYING)  # never bought in
    self.assertEqual(self.out('u1', 41)[1], poker.OVER_POT)
    self.assertEqual(
      poker.cash_out(self.players, self.actions, 'u1', None, 'u1', NOW)[1], poker.NO_AMOUNT
    )
    self.assertEqual(self.out('u1', 40)[1], None)
    self.assertEqual(self.out('u1', 0)[1], poker.NOT_PLAYING)  # out already
    # Back in after going out: a new buy-in, the net counts both.
    action, error = self.buy('u1', 20)
    self.assertEqual((action['kind'], error), (poker.BUY_IN, None))
    self.out('u1', 5)
    self.assertEqual(poker.ledger(self.players, self.actions)['u1']['net'], -1500)
    self.assertFalse(poker.can_close(self.actions))  # 15 euros still in the pot

  def test_in_by_tens_out_by_fives(self):
    # Lipis, 2026-12-20: buy-ins and top-ups only in tens, leaving in fives.
    self.assertEqual(self.buy('u1', 15)[1], poker.NOT_TENS)
    self.assertEqual(
      poker.add_money(self.players, self.actions, 'u1', 2050, 30, 'u1', NOW)[1], poker.NOT_TENS
    )
    self.buy('u1', 20)
    self.buy('u2', 20)
    self.assertEqual(self.out('u1', 12)[1], poker.NOT_FIVES)
    self.assertEqual(self.out('u1', '12.50')[1], poker.NOT_FIVES)
    self.assertEqual(self.out('u1', 15)[1], None)
    # The last one takes what is left, even an odd amount from an old night.
    self.actions.append(
      {
        'n': 99,
        'kind': poker.TOP_UP,
        'player': 'u2',
        'cents': 250,
        'by': 'u2',
        'at': '2026-12-20T21:00:00',
      }
    )
    self.assertEqual(self.out('u2', 27)[1], poker.NOT_FIVES)
    self.assertEqual(self.out('u2', '27.50')[1], None)
    self.assertTrue(poker.can_close(self.actions))

  def test_nothing_to_close_without_money(self):
    self.assertFalse(poker.can_close([]))

  def test_undo_own_last_tap_within_a_minute(self):
    self.buy('u1', 20)
    self.buy('u2', 20)
    self.buy('g1', 10, by='u1')
    # Only the last of their own taps, and only for a minute.
    self.assertFalse(poker.can_undo(self.actions, 1, 'u1', NOW))  # not their last
    self.assertTrue(poker.can_undo(self.actions, 3, 'u1', NOW))
    self.assertFalse(poker.can_undo(self.actions, 2, 'u1', NOW))  # Bob's tap
    later = NOW + timedelta(seconds=poker.UNDO_SECONDS + 1)
    self.assertFalse(poker.can_undo(self.actions, 2, 'u2', later))
    self.assertTrue(poker.undo(self.actions, 3, 'u1', NOW))
    self.assertEqual(poker.pot(self.actions), 4000)
    self.assertFalse(poker.undo(self.actions, 3, 'u1', NOW))  # once
    # The taps stay on the list, marked.
    self.assertEqual(len(self.actions), 3)
    self.assertTrue(self.actions[2]['undone'])
    # Now Alice's own buy-in is her last tap again.
    self.assertTrue(poker.can_undo(self.actions, 1, 'u1', NOW))
    # The host takes back anything, any time.
    self.assertTrue(poker.can_undo(self.actions, 1, 'u3', later, host=True))

  def test_undo_never_breaks_the_money(self):
    self.buy('u1', 30)
    self.buy('u2', 10)
    self.out('u2', 35)  # won it off Alice
    # Alice's buy-in paid for Bob's out: it can't go, not even by the host.
    self.assertFalse(poker.can_undo(self.actions, 1, 'u3', NOW, host=True))
    # Bob's out can.
    self.assertTrue(poker.undo(self.actions, 3, 'u2', NOW))
    self.assertEqual(poker.pot(self.actions), 4000)

  def test_next_number_counts_undone_taps(self):
    self.buy('u1', 20)
    poker.undo(self.actions, 1, 'u1', NOW)
    self.assertEqual(self.buy('u1', 10)[0]['n'], 2)


class TimerTest(unittest.TestCase):
  def test_timer_runs_from_the_first_buy_in_to_the_last_out(self):
    players, actions = table('Alice', 'Bob'), []

    def at(minutes):
      return NOW + timedelta(minutes=minutes)

    self.assertIsNone(poker.timer(actions, NOW))
    poker.add_money(players, actions, 'u1', 2000, 50, 'u1', at(0))
    poker.undo(actions, 1, 'u1', at(0))
    self.assertIsNone(poker.timer(actions, at(1)))  # taken back: not started
    poker.add_money(players, actions, 'u1', 2000, 50, 'u1', at(10))
    poker.add_money(players, actions, 'u2', 2000, 50, 'u2', at(20))
    timer = poker.timer(actions, at(70))
    self.assertEqual(timer, {'start': at(10), 'seconds': 3600, 'running': True})
    poker.cash_out(players, actions, 'u1', 0, 'u1', at(100))
    self.assertTrue(poker.timer(actions, at(130))['running'])
    poker.cash_out(players, actions, 'u2', 4000, 'u2', at(215))
    # Everyone is out: it stops there, however late the night is closed.
    timer = poker.timer(actions, at(900))
    self.assertEqual((timer['seconds'], timer['running']), (205 * 60, False))

  def test_the_table_goes_round_from_my_own_seat(self):
    ring = lambda players, me: [p['id'] for p in poker.around(players, me)]  # noqa: E731
    table = [{'id': name, 'seat': n + 1} for n, name in enumerate('abcd')]
    self.assertEqual(ring(table, 'c'), list('cdab'))
    self.assertEqual(ring(table, 'a'), list('abcd'))
    for nobody in ('x', None):
      self.assertEqual(ring(table, nobody), list('abcd'))
    # Nobody next to me without a seat: I come first, and the rest stay as they came.
    for player in table:
      player['seat'] = None
    self.assertEqual(ring(table, 'c'), list('cabd'))

  def test_new_seats_are_due_after_an_hour_and_a_half_on_the_same_ones(self):
    players, actions = table('Alice', 'Bob', 'Carol'), []
    for player, seat in zip(players, (1, 2, 11), strict=True):
      player['seat'] = seat  # Carol is at the second table

    def at(minutes):
      return NOW + timedelta(minutes=minutes)

    due = lambda seated, now: poker.seats_due(players, actions, seated, now)  # noqa: E731
    self.assertFalse(due(None, at(500)))  # nobody plays yet
    for player in players:
      poker.add_money(players, actions, player['id'], 2000, 50, player['id'], at(10))
    self.assertFalse(due(None, at(99)))
    self.assertTrue(due(None, at(100)))
    # Dealt before the first buy-in, they count from that.
    self.assertEqual(poker.same_seats(actions, at(0), at(100)), at(10))
    self.assertTrue(due(at(0), at(100)))
    # And from every deal, or "not now", after it.
    self.assertFalse(due(at(60), at(149)))
    self.assertTrue(due(at(60), at(150)))
    # Once the second table has gone home the first has nothing to change, and neither has an
    # empty one.
    poker.cash_out(players, actions, 'u3', 0, 'u3', at(160))
    self.assertFalse(due(None, at(170)))
    poker.cash_out(players, actions, 'u1', 0, 'u1', at(180))
    poker.cash_out(players, actions, 'u2', 6000, 'u2', at(180))
    self.assertIsNone(poker.same_seats(actions, None, at(300)))
    self.assertFalse(due(None, at(300)))

  def test_a_single_table_is_never_offered_new_seats(self):
    players, actions = table(*('Player%d' % n for n in range(poker.SEATS))), []
    for player in players:
      poker.add_money(players, actions, player['id'], 2000, 50, player['id'], NOW)
    late = NOW + timedelta(hours=5)
    self.assertFalse(poker.seats_due(players, actions, None, late))
    poker.deal_seats(players)
    self.assertFalse(poker.seats_due(players, actions, NOW, late))
    # One more than it holds, and they are two tables, also before anybody deals them.
    extra = poker.add_guest(players, 'late', NOW)
    self.assertFalse(poker.seats_due(players, actions, NOW, late))  # hasn't bought in yet
    poker.add_money(players, actions, extra['id'], 2000, 50, extra['id'], NOW)
    self.assertIsNone(extra['seat'])
    self.assertTrue(poker.seats_due(players, actions, NOW, late))
    poker.deal_seats(players)
    self.assertEqual(poker.count_tables(players, actions), 2)
    self.assertTrue(poker.seats_due(players, actions, NOW, late))

  def test_time_text(self):
    self.assertEqual(poker.time_text(12300), '3:25')
    self.assertEqual(poker.time_text(12309, exact=True), '3:25:09')
    self.assertEqual(poker.time_text(None), '0:00')
    self.assertEqual(poker.time_text(100 * 3600 + 60), '100:01')


class ForgottenTest(unittest.TestCase):
  def test_share_out_is_in_fives_and_loses_nothing(self):
    puts = {'a': 1000, 'b': 1000, 'c': 1000}
    shares = poker.share_out(5000, puts)
    self.assertEqual(sum(shares.values()), 5000)
    self.assertTrue(all(cents % 500 == 0 and 1500 <= cents <= 2000 for cents in shares.values()))
    self.assertEqual(sum(poker.share_out(1230, puts).values()), 1230)
    self.assertTrue(all(cents >= 0 for cents in poker.share_out(300, puts).values()))
    self.assertEqual(poker.share_out(0, puts), {'a': 0, 'b': 0, 'c': 0})

  def test_nobody_left_so_everyone_gets_their_money_back(self):
    players = table('Alice', 'Bob')
    actions = []
    poker.add_money(players, actions, 'u1', 2000, 50, 'u1', NOW)
    poker.add_money(players, actions, 'u2', 5000, 50, 'u2', NOW)
    poker.settle(actions)
    self.assertTrue(poker.can_close(actions))
    self.assertEqual([line['net'] for line in poker.ledger(players, actions).values()], [0, 0])
    poker.unsettle(actions)
    self.assertEqual(poker.pot(actions), 7000)
    self.assertEqual(sorted(poker.playing(actions)), ['u1', 'u2'])

  def test_whoever_came_back_counts_with_what_they_came_back_with(self):
    players = table('Alice', 'Bob')
    actions = []
    poker.add_money(players, actions, 'u1', 5000, 50, 'u1', NOW)
    poker.add_money(players, actions, 'u2', 1000, 50, 'u2', NOW)
    poker.cash_out(players, actions, 'u1', 4000, 'u1', NOW)
    poker.add_money(players, actions, 'u1', 1000, 50, 'u1', NOW)
    poker.settle(actions)  # 30 in the pot, 10 and 10 behind it
    self.assertEqual([a['cents'] for a in actions if a.get('auto')], [1500, 1500])


class BringTest(unittest.TestCase):
  def test_the_first_to_say_so_brings_it(self):
    brings = poker.bring(None, 'mat', 'u1', True)
    self.assertEqual(brings, {'mat': 'u1'})
    # The same tap again, somebody who was late, and them taking it back.
    for player_id, yes in (('u1', True), ('u2', True), ('u2', False)):
      self.assertEqual(poker.bring(brings, 'mat', player_id, yes), brings)
    self.assertEqual(poker.bring(brings, 'mat', 'u1', False), {})
    self.assertEqual(poker.bring({}, 'mat', 'u1', False), {})
    # Whoever the host picks takes the place of who said so, and the last pick counts.
    for player_id in ('u2', 'g1'):
      brings = poker.bring(brings, 'mat', player_id, True, picked=True)
      self.assertEqual(brings, {'mat': player_id})
    # It is taken back as theirs, and never from somebody that the page was too late to show.
    self.assertEqual(poker.bring(brings, 'mat', 'u2', False, picked=True), brings)
    self.assertEqual(poker.bring(brings, 'mat', 'g1', False, picked=True), {})

  def test_whoever_leaves_the_table_brings_nothing(self):
    players = table('Alice', 'nikos')
    brings = {'deck': 'u1', 'chips': 'g1', 'mat': 'u9'}
    self.assertEqual(poker.still_brought(brings, players), {'deck': 'u1', 'chips': 'g1'})
    self.assertEqual(poker.still_brought(None, players), {})


class LinkTest(unittest.TestCase):
  def test_link_guest(self):
    players = table('Alice')
    guest = poker.add_guest(players, 'Nikos', NOW)
    actions = []
    poker.add_money(players, actions, guest['id'], 2000, 50, guest['id'], NOW)
    poker.add_money(players, actions, 'u1', 2000, 50, 'u1', NOW)
    guest_id = guest['id']
    deal, brings = {guest_id: 1000}, {'mat': guest_id, 'deck': 'u1'}
    self.assertEqual(poker.link_guest(players, actions, deal, guest_id, 7, brings), 'u7')
    self.assertEqual(poker.find(players, 'u7')['user'], 7)
    self.assertIsNone(poker.find(players, guest_id))
    self.assertEqual([a['player'] for a in actions], ['u7', 'u1'])
    self.assertEqual(actions[0]['by'], 'u7')
    self.assertEqual(deal, {'u7': 1000})
    self.assertEqual(brings, {'mat': 'u7', 'deck': 'u1'})
    # Not a guest, or the member is already there: nothing moves.
    self.assertIsNone(poker.link_guest(players, actions, None, 'u1', 9))
    other = poker.add_guest(players, 'Petros', NOW)
    self.assertIsNone(poker.link_guest(players, actions, None, other['id'], 1))


if __name__ == '__main__':
  unittest.main()
