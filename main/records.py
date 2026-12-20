"""All-time records for the /records/ page, worked out from every match.

Pure Python on plain tuples, like achievements.py and history.py:
  rows = [(date, player1, player2, sets1, sets2, elo1, elo2, diff1, diff2)]
in the order the matches were played. Entries that point at one match carry
'match': its index in rows, so the page can link to it.

Every record is a dict(key, icon, unit, decimals, top) where top is the podium
(up to PODIUM entries, best first). An entry has 'value' and any of 'players',
'date', 'until', 'year', 'month', 'score', 'match', 'wins', 'matches'.
Ties go to whoever got there first.
"""

from collections import defaultdict
from datetime import date as date_type

import achievements

PODIUM = 3
# Win rate and rivalry records only count players and pairs with this many matches.
MIN_MATCHES = 20
MIN_RIVALRY = 10


def _top(entries):
  """The podium: best value first, ties to the earliest."""
  entries = [e for e in entries if e['value']]
  first = lambda e: e.get('date') or e.get('until') or date_type.max
  entries.sort(key=lambda e: (-e['value'], first(e)))
  return entries[:PODIUM]


def _record(key, icon, unit, top, decimals=0):
  return {'key': key, 'icon': icon, 'unit': unit, 'decimals': decimals, 'top': top}


def _reigns(day_totals, day_start, today, active_days):
  """[(player, from, until, days)] for every spell at No. 1, using the same
  rule as achievements.days_at_no1."""
  last_elo, last_played = {}, {}
  days = sorted(day_totals)
  reigns = []
  for i, day in enumerate(days):
    for player, total in day_totals[day].items():
      last_elo[player] = day_start[day][player] + total
      last_played[player] = day
    active = [p for p in last_elo if (day - last_played[p]).days < active_days]
    if not active:
      continue
    leader = max(active, key=lambda p: last_elo[p])
    until = days[i + 1] if i + 1 < len(days) else today
    held = max(1, (until - day).days)
    if reigns and reigns[-1][0] == leader and reigns[-1][2] == day:
      p, start, _, total = reigns[-1]
      reigns[-1] = (p, start, until, total + held)
    else:
      reigns.append((leader, day, until, held))
  return reigns


def records(rows, today, active_days):
  """dict(groups=[(name, [record, ...]), ...], totals={...}); the groups are
  players, matches, rivalries, club and fun (records nobody wants)."""
  stats, day_totals, day_start = achievements.player_stats(rows)
  no1 = achievements.days_at_no1(day_totals, day_start, today, active_days)

  sets_won = defaultdict(int)
  sweeps = defaultdict(int)
  player_days = defaultdict(set)
  player_year = defaultdict(int)  # (player, year) -> matches
  player_day = defaultdict(int)  # (player, date) -> matches
  pairs = defaultdict(lambda: defaultdict(int))  # pair -> player -> wins, plus 'n'
  day_matches = defaultdict(int)
  day_players = defaultdict(set)
  year_matches = defaultdict(int)
  month_matches = defaultdict(int)
  longest, upsets, swings, whitewashes = [], [], [], []
  total_sets = 0

  for index, (day, p1, p2, s1, s2, e1, e2, d1, d2) in enumerate(rows):
    s1, s2 = s1 or 0, s2 or 0
    total_sets += s1 + s2
    day_matches[day] += 1
    year_matches[day.year] += 1
    month_matches[(day.year, day.month)] += 1
    for me, mine in ((p1, s1), (p2, s2)):
      sets_won[me] += mine
      player_days[me].add(day)
      day_players[day].add(me)
      player_year[(me, day.year)] += 1
      player_day[(me, day)] += 1
    pair = tuple(sorted((p1, p2), key=str))
    pairs[pair]['n'] += 1
    score = (max(s1, s2), min(s1, s2))
    if s1 == s2:
      winner, loser, w_elo, l_elo, w_diff = p1, p2, e1, e2, None
    else:
      won = s1 > s2
      winner, loser = (p1, p2) if won else (p2, p1)
      w_elo, l_elo = (e1, e2) if won else (e2, e1)
      w_diff = d1 if won else d2
      pairs[pair][winner] += 1
      if score[1] == 0:
        sweeps[winner] += 1
        whitewashes.append(
          {
            'players': [winner, loser],
            'value': score[0],
            'score': score,
            'date': day,
            'match': index,
          }
        )
    entry = {'players': [winner, loser], 'score': score, 'date': day, 'match': index}
    longest.append(dict(entry, value=s1 + s2))
    if w_diff is not None:
      gap = (l_elo or 0) - (w_elo or 0)
      if gap > 0:
        upsets.append(dict(entry, value=gap))
      swings.append(dict(entry, value=w_diff or 0))

  def per_player(fn, only=None):
    return [dict(fn(p, st), players=[p]) for p, st in stats.items() if only is None or only(st)]

  # One podium place per player for "best day": keep each player's best.
  def best_per_player(entries):
    seen, result = set(), []
    for e in sorted(
      [e for e in entries if e['value'] > 0],
      key=lambda e: (-e['value'], e.get('date') or date_type.max),
    ):
      if e['players'][0] not in seen:
        seen.add(e['players'][0])
        result.append(e)
    return result[:PODIUM]

  all_best_days = [
    {'players': [p], 'value': t, 'date': d} for d, ts in day_totals.items() for p, t in ts.items()
  ]
  all_worst_days = [
    {'players': [p], 'value': -t, 'date': d} for d, ts in day_totals.items() for p, t in ts.items()
  ]

  reigns = _reigns(day_totals, day_start, today, active_days)

  players = [
    _record('no1_days', '👑', 'days', _top([{'players': [p], 'value': d} for p, d in no1.items()])),
    _record(
      'no1_reign',
      '🏰',
      'days',
      _top([{'players': [p], 'value': n, 'date': a, 'until': b} for p, a, b, n in reigns]),
    ),
    _record(
      'peak_elo',
      '⛰️',
      'elo',
      _top(per_player(lambda p, st: {'value': st['peak_elo'], 'date': st['peak_date']})),
    ),
    _record('matches', '🏃', 'matches', _top(per_player(lambda p, st: {'value': st['matches']}))),
    _record('wins', '💪', 'wins', _top(per_player(lambda p, st: {'value': st['wins']}))),
    _record(
      'win_rate',
      '🎯',
      'percent',
      _top(
        per_player(
          lambda p, st: {
            'value': 100.0 * st['wins'] / st['matches'],
            'wins': st['wins'],
            'matches': st['matches'],
          },
          only=lambda st: st['matches'] >= MIN_MATCHES,
        )
      ),
      decimals=1,
    ),
    _record(
      'win_streak',
      '🔥',
      'wins_row',
      _top(per_player(lambda p, st: {'value': st['best_win_streak']})),
    ),
    _record(
      'sets', '🎾', 'sets', _top([{'players': [p], 'value': n} for p, n in sets_won.items()])
    ),
    _record(
      'sweeps', '🧹', 'sweeps', _top([{'players': [p], 'value': n} for p, n in sweeps.items()])
    ),
    _record('best_day', '🚀', 'elo_plus', best_per_player(all_best_days), decimals=1),
    _record(
      'days_played',
      '📆',
      'days_played',
      _top([{'players': [p], 'value': len(d)} for p, d in player_days.items()]),
    ),
    _record(
      'year_matches',
      '📊',
      'matches',
      _top([{'players': [p], 'value': n, 'year': y} for (p, y), n in player_year.items()]),
    ),
    _record(
      'day_matches',
      '⚡',
      'matches',
      _top([{'players': [p], 'value': n, 'date': d} for (p, d), n in player_day.items()]),
    ),
    _record(
      'opponents',
      '🤝',
      'opponents',
      _top(per_player(lambda p, st: {'value': len(st['opponents'])})),
    ),
  ]

  fun = [
    _record('losses', '🫠', 'losses', _top(per_player(lambda p, st: {'value': st['losses']}))),
    _record(
      'loss_streak',
      '🌧️',
      'losses_row',
      _top(per_player(lambda p, st: {'value': st['worst_loss_streak']})),
    ),
    _record('worst_day', '📉', 'elo_minus', best_per_player(all_worst_days), decimals=1),
  ]

  matches = [
    _record('upset', '🗡️', 'elo_below', _top(upsets)),
    _record('longest', '⏱️', 'sets', _top(longest)),
    _record('whitewash', '🧱', 'sets', _top(whitewashes)),
    _record('swing', '💥', 'elo_plus', _top(swings), decimals=1),
  ]

  rivalry_rows = []
  for pair, wins in pairs.items():
    a, b = pair
    rivalry_rows.append(
      {'players': [a, b], 'value': wins['n'], 'wins': [wins.get(a, 0), wins.get(b, 0)]}
    )
  for r in rivalry_rows:  # leader of the pair first
    if r['wins'][1] > r['wins'][0]:
      r['players'].reverse()
      r['wins'].reverse()
  serious = [r for r in rivalry_rows if r['value'] >= MIN_RIVALRY]
  rivalries = [
    _record('rivalry', '⚔️', 'matches', _top([dict(r) for r in rivalry_rows])),
    _record(
      'closest',
      '⚖️',
      'matches',
      sorted(
        serious, key=lambda r: (abs(r['wins'][0] - r['wins'][1]) / float(r['value']), -r['value'])
      )[:PODIUM],
    ),
    _record(
      'one_sided',
      '🦈',
      'percent',
      _top([dict(r, matches=r['value'], value=100.0 * r['wins'][0] / r['value']) for r in serious]),
      decimals=0,
    ),
  ]

  match_days = sorted(day_matches)
  breaks = [
    {'value': (b - a).days, 'date': a, 'until': b} for a, b in zip(match_days, match_days[1:])
  ]
  club = [
    _record(
      'busiest_day',
      '📅',
      'matches',
      _top(
        [
          {'value': n, 'date': d, 'players_count': len(day_players[d])}
          for d, n in day_matches.items()
        ]
      ),
    ),
    _record(
      'biggest_day',
      '🏆',
      'players',
      _top(
        [{'value': len(day_players[d]), 'date': d, 'matches': n} for d, n in day_matches.items()]
      ),
    ),
    _record(
      'busiest_month',
      '🌙',
      'matches',
      _top([{'value': n, 'month': date_type(y, m, 1)} for (y, m), n in month_matches.items()]),
    ),
    _record(
      'busiest_year',
      '📈',
      'matches',
      _top([{'value': n, 'year': y} for y, n in year_matches.items()]),
    ),
    _record('break', '🏖️', 'days', _top(breaks)),
  ]

  totals = {
    'matches': len(rows),
    'sets': total_sets,
    'days': len(day_matches),
    'players': len(stats),
    'first_date': match_days[0] if match_days else None,
  }

  def keep(group):
    return [r for r in group if r['top']]

  return {
    'groups': [
      (name, keep(group))
      for name, group in (
        ('players', players),
        ('matches', matches),
        ('rivalries', rivalries),
        ('club', club),
        ('fun', fun),
      )
      if keep(group)
    ],
    'totals': totals,
  }
