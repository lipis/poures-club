"""A year in review: the club's numbers, awards and every player's year,
worked out from the full match history.

Pure Python on plain tuples, like achievements.py and history.py:
  rows = [(date, player1, player2, sets1, sets2, elo1, elo2, diff1, diff2)]
in the order the matches were played. elo1/elo2 are the ratings at the start
of that day and diff1/diff2 the Elo change of that match.
"""

from collections import defaultdict


def _player():
  return {
    'matches': 0,
    'wins': 0,
    'losses': 0,
    'draws': 0,
    'sets_won': 0,
    'sets_lost': 0,
    'start_elo': None,
    'end_elo': None,
    'peak_elo': None,
    'days': 0,
    'streak': 0,
    'best_streak': 0,
    'run': [],
    'best_run': [],
    'form': [],
    'path': [],
    'peak_date': None,
    'best_win': None,
    'best_day': None,
    'opponents': defaultdict(int),
    'beaten': defaultdict(int),
    'lost_to': defaultdict(int),
    'debut': False,
    'months': defaultdict(int),
  }


def year_review(rows, year):
  """dict(year, totals, awards, rivalries, players) or None if nobody played.

  players: newest Elo first, each a dict with matches, wins, losses, draws,
  sets, start/end/peak Elo, change, best win, best streak, best day, most
  played opponent and whether it was their first year. For their own slides
  (my_year.py) also form (1, 0 or -1 for every match, in order), path (their
  Elo after each day they played), months and best_run, the wins of the best
  streak as (date, opponent)."""
  seen_before = set()
  by_day = defaultdict(list)
  for row in rows:
    if row[0].year < year:
      seen_before.update(row[1:3])
    elif row[0].year == year:
      by_day[row[0]].append(row)
  if not by_day:
    return None

  players = defaultdict(_player)
  pairs = defaultdict(lambda: {'matches': 0, 'wins': defaultdict(int), 'sets': defaultdict(int)})
  months = defaultdict(int)
  totals = {'matches': 0, 'sets': 0, 'days': len(by_day), 'tournaments': 0}
  upset = longest = busiest = best_day = None

  for day in sorted(by_day):
    day_rows = by_day[day]
    gains = defaultdict(float)
    start = {}
    for _, p1, p2, s1, s2, e1, e2, d1, d2 in day_rows:
      totals['matches'] += 1
      totals['sets'] += s1 + s2
      months[day.month] += 1
      pair = tuple(sorted((p1, p2), key=str))
      pairs[pair]['matches'] += 1
      pairs[pair]['sets'][p1] += s1
      pairs[pair]['sets'][p2] += s2
      for me, other, mine, theirs, elo_me, elo_other, diff in (
        (p1, p2, s1, s2, e1, e2, d1),
        (p2, p1, s2, s1, e2, e1, d2),
      ):
        st = players[me]
        st['matches'] += 1
        st['sets_won'] += mine
        st['sets_lost'] += theirs
        st['opponents'][other] += 1
        st['months'][day.month] += 1
        start.setdefault(me, elo_me)
        gains[me] += diff
        if st['start_elo'] is None:
          st['start_elo'] = elo_me
          st['debut'] = me not in seen_before
        if mine > theirs:
          st['wins'] += 1
          st['beaten'][other] += 1
          st['streak'] += 1
          st['form'].append(1)
          st['run'].append((day, other))
          if st['streak'] > st['best_streak']:
            st['best_streak'], st['best_run'] = st['streak'], list(st['run'])
          best = st['best_win']
          # The best win is the one against the highest rated opponent.
          if (
            not best
            or elo_other > best['elo']
            or (elo_other == best['elo'] and mine - theirs > best['score'][0] - best['score'][1])
          ):
            st['best_win'] = {
              'opponent': other,
              'elo': elo_other,
              'gap': elo_other - elo_me,
              'date': day,
              'score': (mine, theirs),
            }
        elif mine < theirs:
          st['losses'] += 1
          st['lost_to'][other] += 1
          st['form'].append(-1)
          st['streak'], st['run'] = 0, []
        else:
          st['draws'] += 1
          st['form'].append(0)
          st['streak'], st['run'] = 0, []

      if s1 != s2:
        winner, loser = (p1, p2) if s1 > s2 else (p2, p1)
        pairs[pair]['wins'][winner] += 1
        elo_w, elo_l = (e1, e2) if s1 > s2 else (e2, e1)
        if elo_l - elo_w > 0 and (not upset or elo_l - elo_w > upset['value']):
          upset = {
            'winner': winner,
            'loser': loser,
            'value': elo_l - elo_w,
            'date': day,
            'score': (max(s1, s2), min(s1, s2)),
          }
      else:
        winner, loser = p1, p2
      if s1 + s2 > 0 and (not longest or s1 + s2 > longest['value']):
        longest = {
          'winner': winner,
          'loser': loser,
          'value': s1 + s2,
          'date': day,
          'score': (max(s1, s2), min(s1, s2)),
        }

    if len(gains) > 2:
      totals['tournaments'] += 1
    if not busiest or len(day_rows) > busiest['value']:
      busiest = {'date': day, 'value': len(day_rows), 'players': len(gains)}
    for p, gain in gains.items():
      st = players[p]
      st['days'] += 1
      st['end_elo'] = start[p] + gain
      st['path'].append(st['end_elo'])
      if st['peak_elo'] is None or st['end_elo'] > st['peak_elo']:
        st['peak_elo'], st['peak_date'] = st['end_elo'], day
      if not st['best_day'] or gain > st['best_day']['value']:
        st['best_day'] = {'value': gain, 'date': day}
      if gain > 0 and (not best_day or gain > best_day['value']):
        best_day = {'player': p, 'value': gain, 'date': day}

  result = []
  for p, st in players.items():
    st['player'] = p
    st['change'] = st['end_elo'] - st['start_elo']
    st['win_rate'] = 100.0 * st['wins'] / st['matches']
    rival = max(st['opponents'], key=lambda o: (st['opponents'][o], str(o)))
    st['rival'] = {
      'player': rival,
      'matches': st['opponents'][rival],
      'wins': st['beaten'].get(rival, 0),
      'losses': st['lost_to'].get(rival, 0),
    }
    st['opponent_count'] = len(st['opponents'])
    st['best_month'] = max(st['months'], key=lambda m: (st['months'][m], -m))
    st['months'] = [st['months'].get(m, 0) for m in range(1, 13)]
    for key in ('opponents', 'beaten', 'lost_to', 'streak', 'run'):
      st.pop(key)
    result.append(st)
  result.sort(key=lambda st: (-st['end_elo'], str(st['player'])))

  def top(key, minimum=1):
    best = max(result, key=lambda st: (st[key], st['matches']))
    return {'player': best['player'], 'value': best[key]} if best[key] >= minimum else None

  rivalries = []
  for pair, info in pairs.items():
    a, b = pair
    rivalries.append(
      {
        'players': [a, b],
        'matches': info['matches'],
        'wins': [info['wins'].get(a, 0), info['wins'].get(b, 0)],
        'sets': [info['sets'].get(a, 0), info['sets'].get(b, 0)],
      }
    )
  rivalries.sort(key=lambda r: (-r['matches'], -min(r['wins']), str(r['players'])))

  climber = max(result, key=lambda st: st['change'])
  totals['players'] = len(result)
  totals['new_players'] = sum(1 for st in result if st['debut'])
  busiest_month = max(months, key=lambda m: (months[m], -m))
  awards = {
    'champion': {'player': result[0]['player'], 'value': result[0]['end_elo']},
    'climber': {'player': climber['player'], 'value': climber['change']}
    if climber['change'] > 0
    else None,
    'iron': top('matches'),
    'streak': top('best_streak', 2),
    'social': top('opponent_count', 2),
    'upset': upset,
    'longest': longest,
    'best_day': best_day,
    'busiest_day': busiest,
    'busiest_month': {'month': busiest_month, 'value': months[busiest_month]},
  }
  return {
    'year': year,
    'totals': totals,
    'awards': awards,
    'rivalries': rivalries[:3],
    'players': result,
    'months': [months.get(m, 0) for m in range(1, 13)],
  }
