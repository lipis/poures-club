"""Tests for the numbers of the Poker page (money tables, Elo ranking, past
nights):

python tests/poker_stats_test.py
"""

from datetime import datetime
from datetime import timedelta
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import poker  # noqa: E402
import poker_stats as stats  # noqa: E402
import poker_tour as tour  # noqa: E402


class Key:
  def __init__(self, number):
    self.number = number

  def id(self):
    return self.number


def player(pid):
  user = int(pid[1:]) if pid.startswith('u') else None
  return {'id': pid, 'user': user, 'name': '' if user else 'Guest ' + pid, 'seat': None, 'at': ''}


def night(number, kind, players, actions, payouts=None, deal=None):
  return types.SimpleNamespace(
    key=Key(number),
    kind=kind,
    tournament=kind != 'cash',
    players=[player(pid) for pid in players],
    actions=[dict(action, n=n + 1, by=None, at='') for n, action in enumerate(actions)],
    payouts=payouts,
    deal=deal,
    forgotten=False,
  )


def money(kind, pid, cents, **more):
  return dict({'kind': kind, 'player': pid, 'cents': cents}, **more)


def bust(pid):
  return {'kind': tour.BUST, 'player': pid}


def freezeout(number, order, buy_in=2000):
  """A freezeout where everyone buys in once and goes out in this order
  (first out first); the last one wins."""
  actions = [money(tour.IN, pid, buy_in, times=1) for pid in order]
  actions += [bust(pid) for pid in order[:-1]]
  return night(number, 'freezeout', order, actions)


def cash(number, lines):
  """lines: {player id: (in, out)} in cents."""
  actions = [money('in', pid, put) for pid, (put, _took) in lines.items()]
  actions += [money('out', pid, took) for pid, (_put, took) in lines.items()]
  return night(number, 'cash', list(lines), actions)


class MoneyTest(unittest.TestCase):
  def test_tournament_money_is_buy_ins_against_prizes(self):
    # Six players, 120 euros: 65/35 is 80/40.
    night_db = freezeout(1, ['g1', 'u5', 'u4', 'u3', 'u2', 'u1'])
    found = stats.money_of(night_db)
    self.assertEqual(found['u1'], (2000, 8000))
    self.assertEqual(found['u2'], (2000, 4000))
    self.assertEqual(found['u3'], (2000, 0))
    self.assertEqual(stats.winners(night_db), ['u1'])

  def test_cash_money_is_the_ledger(self):
    night_db = cash(1, {'u1': (3000, 5500), 'u2': (2000, 0), 'g1': (1000, 500)})
    self.assertEqual(stats.money_of(night_db)['u1'], (3000, 5500))
    self.assertEqual(stats.winners(night_db), [])

  def test_table_ranks_by_net_and_leaves_guests_out(self):
    nights = [
      freezeout(1, ['g1', 'u5', 'u4', 'u3', 'u2', 'u1']),  # u1 +60, u2 +20
      cash(2, {'u1': (3000, 500), 'u2': (2000, 4500), 'g1': (1000, 1000)}),  # u1 -25, u2 +25
    ]
    rows = stats.money_table(nights)
    self.assertEqual([row['user'] for row in rows][:2], [2, 1])
    two = rows[0]
    self.assertEqual(two['net'], 4500)
    self.assertEqual(two['nights'], 2)
    self.assertEqual(two['wins'], 0)
    self.assertEqual(two['paid'], 1)
    self.assertEqual(two['best'], 2500)
    one = rows[1]
    self.assertEqual((one['net'], one['wins'], one['paid'], one['best']), (3500, 1, 1, 6000))
    self.assertNotIn(None, [row['user'] for row in rows])

  def test_a_deal_wins_for_everyone_in_it(self):
    order = ['u5', 'u4', 'u3', 'u2', 'u1']
    actions = [money(tour.IN, pid, 2000, times=1) for pid in order]
    actions += [bust(pid) for pid in order[:3]]
    night_db = night(1, 'freezeout', order, actions, deal={'u1': 6000, 'u2': 4000})
    self.assertEqual(sorted(stats.winners(night_db)), ['u1', 'u2'])
    rows = dict((row['user'], row) for row in stats.money_table([night_db]))
    self.assertEqual(rows[1]['wins'], 1)
    self.assertEqual(rows[2]['net'], 2000)


class BubbleTest(unittest.TestCase):
  ORDER = ['g1', 'u5', 'u4', 'u3', 'u2', 'u1']  # six players: two are paid

  def test_one_place_outside_the_money(self):
    night_db = freezeout(1, self.ORDER)
    self.assertEqual(stats.bubble_out(night_db), 'u3')
    # The host's own payouts move it.
    night_db.payouts = [6000, 4000, 2000]
    self.assertEqual(stats.bubble_out(night_db), 'u4')

  def test_nobody(self):
    self.assertIsNone(stats.bubble_out(cash(1, {'u1': (2000, 4000), 'u2': (2000, 0)})))
    # The winner takes it all.
    self.assertIsNone(stats.bubble_out(freezeout(1, ['u3', 'u2', 'u1'])))
    # Two are still in.
    playing = freezeout(1, self.ORDER)
    playing.actions.pop()
    self.assertIsNone(stats.bubble_out(playing))

  def test_a_deal_moves_it(self):
    night_db = freezeout(1, self.ORDER)
    del night_db.actions[-2:]  # three still in
    night_db.deal = {'u1': 5000, 'u2': 4000, 'u3': 3000}
    self.assertEqual(stats.bubble_out(night_db), 'u4')
    # Everyone shares: nobody is left out.
    night_db = freezeout(1, ['u3', 'u2', 'u1'])
    del night_db.actions[-2:]
    night_db.deal = {'u1': 2000, 'u2': 2000, 'u3': 2000}
    self.assertIsNone(stats.bubble_out(night_db))

  def test_a_rebuy_takes_it_back(self):
    night_db = freezeout(1, self.ORDER)
    again = [bust('u3'), money(tour.REBUY, 'u3', 2000, times=1)]
    night_db.actions[6:6] = [
      dict(action, n=100 + n, by=None, at='') for n, action in enumerate(again)
    ]
    self.assertEqual(stats.bubble_out(night_db), 'u3')  # the second time counts

  def test_counts_members_only(self):
    nights = [
      freezeout(1, self.ORDER),
      freezeout(2, ['u5', 'u4', 'u2', 'u3', 'g1', 'u1']),
      freezeout(3, ['u5', 'u4', 'u2', 'g1', 'u3', 'u1']),
    ]
    self.assertEqual(stats.bubbles(nights, 3), 2)
    self.assertEqual(stats.bubbles(nights, 2), 0)
    rows = dict((row['user'], row['bubbles']) for row in stats.money_table(nights))
    self.assertEqual(rows, {1: 0, 2: 0, 3: 2, 4: 0, 5: 0})


class StoryTest(unittest.TestCase):
  def rebuy(self, busts, clock=None, closed=None, deal=None):
    """Four players from 21:00; busts: [(player, minutes after the start)]."""
    began = datetime(2026, 1, 10, 21)
    taps = [(money(tour.IN, pid, 1000, times=1, chips=1500), 0) for pid in ('u1', 'u2', 'u3', 'g1')]
    taps += [(money(tour.REBUY, 'u2', 2000, times=2, chips=3000), 10)]
    taps += [(money(tour.ADDON, 'u1', 1000, chips=2500), 70)]
    taps += [(bust(pid), at) for pid, at in busts]
    found = night(1, 'rebuy', ['u1', 'u2', 'u3', 'g1'], [tap for tap, _at in taps], deal=deal)
    for action, (_tap, at) in zip(found.actions, taps, strict=True):
      action['at'] = poker.stamp(began + timedelta(minutes=at))
    found.setup = dict(tour.default_setup('rebuy'), kind='rebuy', minutes=15)
    found.clock = clock or tour.start(None, found.setup, began)
    found.closed = closed
    return found

  BUSTS = [('g1', 75), ('u3', 80), ('u2', 104)]

  def test_story(self):
    # Four levels, the break, and 34 minutes more: the seventh level.
    self.assertEqual(
      stats.story(self.rebuy(self.BUSTS)),
      {
        'level': 6,
        'heads_up': 24 * 60,
        'first_out': 'g1',
        'rebuys': 2,
        'addons': 1,
        'chips': 11500,
        'rebuyer': ('u2', 2),
      },
    )

  def test_rebuys(self):
    """What the guinea pig of a place gets a leaf for: a double one is two, the add-on none,
    and on a cash night the first buy-in of each is none either."""
    again = money(tour.REBUY, 'u2', 2000, times=2)
    actions = [money(tour.IN, 'u1', 2000, times=2), money(tour.IN, 'u2', 1000, times=1)]
    actions += [again, dict(again, undone=True), money(tour.ADDON, 'u1', 1000)]
    self.assertEqual(len(stats.rebuys(night(1, 'rebuy', ['u1', 'u2'], actions))), 2)
    night_db = cash(2, {'u1': (2000, 0), 'u2': (1000, 5000)})
    self.assertEqual(stats.rebuys(night_db), [])
    more = [money('in', 'u1', 1000), money('top', 'u1', 1000), money('in', 'g1', 1000)]
    night_db.actions += [dict(action, at=str(n)) for n, action in enumerate(more)]
    self.assertEqual(stats.rebuys(night_db), ['0', '1'])

  def test_a_deal_ends_the_heads_up(self):
    night_db = self.rebuy(self.BUSTS[:2], deal={'u1': 5000, 'u2': 2000})
    night_db.clock['dealt'] = '2026-01-10T22:30:00'
    self.assertEqual(stats.story(night_db)['heads_up'], 10 * 60)
    night_db = self.rebuy(self.BUSTS[:1], deal={'u1': 4000, 'u2': 2000, 'u3': 1000})
    night_db.clock['dealt'] = '2026-01-10T22:30:00'
    self.assertEqual(stats.story(night_db)['heads_up'], 0)

  def test_the_last_level_of_a_night_closed_late(self):
    night_db = self.rebuy(self.BUSTS)
    end = stats.ended_at(night_db)
    self.assertEqual(end, datetime(2026, 1, 10, 22, 44))
    running, setup = night_db.clock, night_db.setup
    night_db.clock = tour.end(running, setup, end)
    self.assertEqual(stats.last_level(night_db), 6)
    # Before the clock stopped at the end: right only if closed in that level.
    for minutes, level in ((2, 6), (40, None)):
      night_db.closed = end + timedelta(minutes=minutes)
      night_db.clock = tour.pause(running, setup, night_db.closed)
      self.assertEqual(stats.last_level(night_db), level)


class EloTest(unittest.TestCase):
  def test_elo_table(self):
    nights = [
      freezeout(1, ['u4', 'u3', 'u2', 'u1']),
      cash(2, {'u4': (2000, 8000), 'u1': (6000, 0)}),  # cash never counts
      freezeout(3, ['g1', 'u3', 'u2', 'u1']),
    ]
    ratings, per_night = tour.run_elo(
      [
        (n.key.id(), [[pid] for pid in reversed([p['id'] for p in n.players])], {'g1': True})
        for n in nights
        if n.tournament
      ]
    )
    rows = stats.elo_table(nights, ratings, per_night)
    self.assertEqual([row['user'] for row in rows], [1, 2, 3, 4])
    self.assertEqual((rows[0]['played'], rows[0]['wins']), (2, 2))
    self.assertEqual(rows[0]['last'], per_night[3]['u1'])
    self.assertEqual(rows[3]['played'], 1)


class SummaryTest(unittest.TestCase):
  def test_summary(self):
    night_db = freezeout(1, ['g1', 'u2', 'u1'])
    found = stats.summary(night_db)
    self.assertEqual(len(found['players']), 3)
    self.assertEqual(found['pot'], 6000)
    self.assertEqual(found['winners'], ['u1'])


class RecordsTest(unittest.TestCase):
  def test_records(self):
    nights = [
      freezeout(1, ['u4', 'u3', 'u2', 'u1']),
      freezeout(2, ['g1', 'u4', 'u3', 'u2', 'u1', 'u5'], buy_in=5000),
      cash(3, {'u4': (2000, 9000), 'u1': (7000, 0)}),
    ]
    ratings, per_night = tour.run_elo(
      [
        (n.key.id(), [[p['id']] for p in reversed(n.players)], {'g1': True})
        for n in nights
        if n.tournament
      ]
    )
    found = stats.records(nights, per_night)
    open_ = dict((r['key'], r) for r in found['open'])
    money = dict((r['key'], r) for r in found['money'])
    self.assertEqual((open_['wins']['user'], open_['wins']['value']), (1, 1))  # first to 1 win
    self.assertEqual((open_['field']['user'], open_['field']['value']), (5, 6))
    self.assertEqual(open_['nights']['user'], 4)
    # The best Elo ever: at least where everyone ended, and u1's 1516 after night 1.
    self.assertEqual(open_['elo']['value'], max(max(ratings.values()), 1516))
    self.assertEqual(money['pot']['value'], 30000)
    self.assertEqual(money['pot']['night'].key.id(), 2)
    self.assertEqual(money['prize']['value'], 19500)  # 65 % of 300, to 5 euros
    self.assertEqual((money['night']['user'], money['night']['value']), (5, 14500))


if __name__ == '__main__':
  unittest.main()
