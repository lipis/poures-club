# coding: utf-8
"""The club's story, year by year, worked out from the full match history.

Pure Python on plain tuples, like achievements.py:
  rows = [(date, player1, player2, sets1, sets2, elo1, elo2, diff1, diff2)]
in the order the matches were played (date, then when they were logged).
"""

from collections import defaultdict

# Tournaments (days with 3+ players) are all counted, but only the ones with
# at least this many players make the timeline.
BIG_TOURNAMENT = 4
CLUB_MILESTONES = (100, 200, 300, 400, 500, 600, 700, 800, 900, 1000)


def _winner(row):
  day, p1, p2, s1, s2 = row[:5]
  if s1 > s2:
    return p1, p2
  if s2 > s1:
    return p2, p1
  return None, None


def _new_year(year):
  return {
    'year': year, 'matches': 0, 'sets': 0, 'days': set(),
    'players': defaultdict(int), 'tournaments': 0,
    'events': [], 'podium': [], 'upset': None, 'longest': None,
    'best_day': None, 'streak': None,
  }


def history(rows, today, active_days):
  """dict(years=[...] newest first, each with its events newest first,
  records={...}, totals={...})."""
  years = {}
  first_seen = {}
  elos = {}  # player -> Elo after their last match day
  year_elos = defaultdict(dict)  # year -> player -> Elo at the end of their last day that year
  pairs = defaultdict(lambda: [0, defaultdict(int)])  # pair -> [matches, wins per player]
  streaks = defaultdict(int)  # player -> current win streak
  busiest = None
  leader = None
  last_played = {}
  number = 0

  by_day = defaultdict(list)
  for row in rows:
    by_day[row[0]].append(row)

  for day in sorted(by_day):
    day_rows = by_day[day]
    y = years.setdefault(day.year, _new_year(day.year))
    y['days'].add(day)
    start, gains = {}, defaultdict(float)
    debuts = []
    for row in day_rows:
      _, p1, p2, s1, s2, e1, e2, d1, d2 = row
      number += 1
      y['matches'] += 1
      y['sets'] += (s1 or 0) + (s2 or 0)
      for p, e, d in ((p1, e1, d1), (p2, e2, d2)):
        y['players'][p] += 1
        start.setdefault(p, e or 0)
        gains[p] += d or 0
        if p not in first_seen:
          first_seen[p] = day
          debuts.append(p)
      winner, loser = _winner(row)
      pair = tuple(sorted((p1, p2), key=str))
      pairs[pair][0] += 1
      if winner is not None:
        pairs[pair][1][winner] += 1
        streaks[winner] += 1
        streaks[loser] = 0
        if not y['streak'] or streaks[winner] > y['streak']['value']:
          y['streak'] = {'player': winner, 'value': streaks[winner], 'date': day}
        gap = (e2 if winner == p1 else e1) - (e1 if winner == p1 else e2)
        if gap > 0 and (not y['upset'] or gap > y['upset']['value']):
          y['upset'] = {'winner': winner, 'loser': loser, 'value': gap, 'date': day,
                        'score': (max(s1, s2), min(s1, s2))}
      else:
        streaks[p1] = streaks[p2] = 0
      total = (s1 or 0) + (s2 or 0)
      if not y['longest'] or total > y['longest']['value']:
        y['longest'] = {'winner': winner or p1, 'loser': loser or p2, 'value': total,
                        'date': day, 'score': (max(s1, s2), min(s1, s2))}
      if number == 1:
        y['events'].append({'kind': 'first_match', 'date': day, 'winner': winner or p1,
                            'loser': loser or p2, 'score': (max(s1, s2), min(s1, s2))})
      if number in CLUB_MILESTONES:
        y['events'].append({'kind': 'milestone', 'date': day, 'value': number,
                            'players': [winner or p1, loser or p2]})

    if number == len(day_rows):  # the very first day
      y['events'].append({'kind': 'first_day', 'date': day, 'players': debuts})
    else:
      for p in debuts:
        y['events'].append({'kind': 'debut', 'date': day, 'player': p})

    if len(gains) > 2:
      y['tournaments'] += 1
      best = max(gains, key=lambda p: gains[p])
      if len(gains) >= BIG_TOURNAMENT:
        y['events'].append({'kind': 'tournament', 'date': day, 'players': len(gains),
                            'matches': len(day_rows), 'winner': best, 'gain': gains[best]})
    if busiest is None or len(day_rows) > busiest['value']:
      busiest = {'date': day, 'value': len(day_rows), 'players': len(gains)}

    for p, gain in gains.items():
      elos[p] = start[p] + gain
      year_elos[day.year][p] = elos[p]
      last_played[p] = day
      if not y['best_day'] or gain > y['best_day']['value']:
        y['best_day'] = {'player': p, 'value': gain, 'date': day}

    active = [p for p in elos if (day - last_played[p]).days < active_days]
    new_leader = max(active, key=lambda p: elos[p]) if active else None
    if new_leader is not None and new_leader != leader:
      y['events'].append({'kind': 'new_no1', 'date': day, 'player': new_leader,
                          'previous': leader, 'elo': elos[new_leader]})
      leader = new_leader

  result = []
  for year in sorted(years):
    y = years[year]
    ranking = sorted(year_elos[year], key=lambda p: -year_elos[year][p])
    y['podium'] = [{'player': p, 'elo': year_elos[year][p]} for p in ranking[:3]]
    y['current'] = year == today.year
    y['days'] = len(y['days'])
    played = y['players']
    y['most_matches'] = max(played, key=lambda p: played[p]) if played else None
    y['most_matches_value'] = played[y['most_matches']] if played else 0
    y['players'] = len(played)
    y['events'].sort(key=lambda e: (-e['date'].toordinal(), EVENT_ORDER[e['kind']]))
    result.append(y)

  rivalry = None
  if pairs:
    pair = max(pairs, key=lambda k: pairs[k][0])
    count, wins = pairs[pair]
    rivalry = {'players': list(pair), 'value': count,
               'wins': [wins.get(pair[0], 0), wins.get(pair[1], 0)]}
  totals = {
    'matches': number,
    'sets': sum(y['sets'] for y in result),
    'days': sum(y['days'] for y in result),
    'players': len(first_seen),
    'tournaments': sum(y['tournaments'] for y in result),
    'first_date': min(by_day) if by_day else None,
    'years': len(result),
  }
  records = {
    'busiest_day': busiest,
    'busiest_year': max(result, key=lambda y: y['matches'])['year'] if result else None,
    'rivalry': rivalry,
    'longest': max([y['longest'] for y in result if y['longest']], key=lambda r: r['value'], default=None),
    'upset': max([y['upset'] for y in result if y['upset']], key=lambda r: r['value'], default=None),
  }
  return {'years': result[::-1], 'totals': totals, 'records': records}


EVENT_ORDER = {
  'first_day': 0, 'first_match': 1, 'debut': 2, 'milestone': 3,
  'tournament': 4, 'new_no1': 5,
}
