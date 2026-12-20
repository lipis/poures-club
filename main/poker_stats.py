"""Poker nights: the numbers of the Poker page (step 3 of the poker plan).
Plain module: no App Engine imports. Nights come in as PokerNight entities
(or anything with the same fields), closed and real, oldest first.

- The money tables (Poker members only): per member, the nights they put
  money in, their net result in cents, tournament wins, paid places and
  their best night. Guests never count.
- The Elo ranking (everyone): the ratings of poker_tour.run_elo, with how
  many tournaments each member played and won.
- The past nights: who played, the pot and who won.
"""

import poker
import poker_tour


def money_of(night_db):
  """{player id: (cents in, cents out)} of who put money in: a cash night's
  ledger, or a tournament's buy-ins against its prizes."""
  if night_db.tournament:
    pot, lines, _out, _err = poker_tour.replay(night_db.actions)
    prizes = poker_tour.prizes(pot, night_db.actions, night_db.payouts, night_db.deal)
    return dict(
      (pid, (line['in'], prizes.get(pid, 0))) for pid, line in lines.items() if line['entries']
    )
  lines = poker.ledger(night_db.players, night_db.actions)
  return dict((pid, (line['in'], line['out'])) for pid, line in lines.items() if line['buys'])


def winners(night_db):
  """Player ids in first place (several after a deal); none for cash."""
  if not night_db.tournament:
    return []
  for place, pids in poker_tour.standings(night_db.actions, night_db.deal):
    if place == 1:
      return list(pids)
  return []


def money_table(nights):
  """[{'user', 'nights', 'in', 'net', 'wins', 'paid', 'best'}] of the
  members, best net result first."""
  rows = {}
  for night_db in nights:
    money = money_of(night_db)
    won = winners(night_db)
    for player in night_db.players or []:
      if not player['user'] or player['id'] not in money:
        continue
      put, took = money[player['id']]
      row = rows.setdefault(
        player['user'],
        {
          'user': player['user'],
          'nights': 0,
          'in': 0,
          'net': 0,
          'wins': 0,
          'paid': 0,
          'best': None,
        },
      )
      row['nights'] += 1
      row['in'] += put
      row['net'] += took - put
      if row['best'] is None or took - put > row['best']:
        row['best'] = took - put
      if night_db.tournament:
        row['wins'] += 1 if player['id'] in won else 0
        row['paid'] += 1 if took > 0 else 0
  return sorted(rows.values(), key=lambda row: (-row['net'], -row['nights'], row['in']))


def elo_table(nights, ratings, per_night):
  """[{'user', 'elo', 'played', 'wins', 'last'}] of the members who played a
  tournament, highest Elo first. 'last' is the change of their last one."""
  rows = {}
  for night_db in nights:
    if not night_db.tournament:
      continue
    changes = per_night.get(night_db.key.id(), {})
    won = winners(night_db)
    for player in night_db.players or []:
      pid = player['id']
      if not player['user'] or pid not in changes or pid not in ratings:
        continue
      row = rows.setdefault(
        player['user'],
        {'user': player['user'], 'elo': ratings[pid], 'played': 0, 'wins': 0, 'last': 0},
      )
      row['played'] += 1
      row['wins'] += 1 if pid in won else 0
      row['last'] = changes[pid]
  return sorted(rows.values(), key=lambda row: (-row['elo'], -row['played'], row['user']))


def summary(night_db):
  """{'players': who put money in, 'pot': all the money that went in,
  'winners': [player ids in first place]}."""
  money = money_of(night_db)
  return {
    'players': [player for player in night_db.players or [] if player['id'] in money],
    'pot': sum(put for put, _took in money.values()),
    'winners': winners(night_db),
  }
