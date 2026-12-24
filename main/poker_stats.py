"""Poker nights: the numbers of the Poker page (step 3 of the poker plan).
Plain module: no App Engine imports. Nights come in as PokerNight entities
(or anything with the same fields), closed and real, oldest first.

- The money tables (Poker members only): per member, the nights they put
  money in, their net result in cents, tournament wins, paid places, how
  often they were the bubble boy and their best night. Guests never count.
- The Elo ranking (everyone): the ratings of poker_tour.run_elo, with how
  many tournaments each member played and won.
- The past nights: who played, the pot and who won.
- How long each night was played, and all of them together (everyone).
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


def seconds(night_db):
  """How long a finished night was played: what was saved when it closed, or
  worked out from its taps for nights closed before that was kept."""
  if night_db.seconds is not None:
    return night_db.seconds
  if night_db.tournament:
    timer = poker_tour.timer(night_db.actions, night_db.clock, night_db.deal)
  else:
    timer = poker.timer(night_db.actions)
  return timer['seconds'] if timer else 0


def winners(night_db):
  """Player ids in first place (several after a deal); none for cash."""
  if not night_db.tournament:
    return []
  for place, pids in poker_tour.standings(night_db.actions, night_db.deal):
    if place == 1:
      return list(pids)
  return []


def bubble_boy(night_db):
  """The player id of who finished one place outside the money, or None: for
  cash, before it is over, and when the winner takes it all. A deal pays
  everyone in it, so it can move the bubble."""
  if not night_db.tournament or not poker_tour.finished(night_db.actions, night_db.deal):
    return None
  pot = poker_tour.replay(night_db.actions)[0]
  prizes = poker_tour.prizes(pot, night_db.actions, night_db.payouts, night_db.deal)
  if sum(1 for cents in prizes.values() if cents) < 2:
    return None
  for place, pids in poker_tour.standings(night_db.actions, night_db.deal):
    if place > 1 and not prizes[pids[0]]:
      return pids[0]
  return None


def bubbles(nights, user_id):
  """How many times a member was the bubble boy."""
  count = 0
  for night_db in nights:
    pid = bubble_boy(night_db)
    count += any(p['id'] == pid and p['user'] == user_id for p in night_db.players or [])
  return count


def money_table(nights):
  """[{'user', 'nights', 'in', 'net', 'wins', 'paid', 'bubbles', 'best'}] of
  the members, best net result first."""
  rows = {}
  for night_db in nights:
    money = money_of(night_db)
    won = winners(night_db)
    bubble = bubble_boy(night_db)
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
          'bubbles': 0,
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
        row['bubbles'] += 1 if player['id'] == bubble else 0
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


def records(nights, per_night):
  """The poker records: {'open': [...], 'money': [...]}, each one {'key',
  'user', 'value', 'night'}; ties go to who got there first. 'open' is for
  everyone (wins, nights, the best Elo ever, the biggest field won), 'money'
  for the Poker members (the biggest pot, night and prize)."""
  best = {}

  def beat(key, value, user=None, night=None):
    if value and (key not in best or value > best[key]['value']):
      best[key] = {'key': key, 'user': user, 'value': value, 'night': night}

  nights_played = {}
  wins = {}
  elo = {}
  for night_db in nights:
    money = money_of(night_db)
    beat('pot', sum(put for put, _took in money.values()), night=night_db)
    won = winners(night_db)
    changes = per_night.get(night_db.key.id(), {}) if night_db.tournament else {}
    field = len(money)
    for player in night_db.players or []:
      pid, user = player['id'], player['user']
      if not user or pid not in money:
        continue
      put, took = money[pid]
      nights_played[user] = nights_played.get(user, 0) + 1
      beat('nights', nights_played[user], user)
      beat('night', took - put, user, night_db)
      if night_db.tournament:
        beat('prize', took, user, night_db)
        if pid in won:
          wins[user] = wins.get(user, 0) + 1
          beat('wins', wins[user], user)
          beat('field', field, user, night_db)
      if pid in changes:
        elo[user] = elo.get(user, poker_tour.START) + changes[pid]
        beat('elo', elo[user], user, night_db)
  return {
    'open': [best[key] for key in ('wins', 'elo', 'field', 'nights') if key in best],
    'money': [best[key] for key in ('pot', 'night', 'prize') if key in best],
  }
