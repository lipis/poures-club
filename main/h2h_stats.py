"""Highlights and streaks between two players, from their matches.

Pure Python on plain tuples so it is easy to test. Every row is seen from the
page's player 1:
  rows = [(date, sets1, sets2, elo1, elo2, diff1, surface)]
where elo1/elo2 are the ratings stored on the match and diff1 is player 1's
Elo change (player 2's is the opposite).
"""

from collections import OrderedDict

FORM_SIZE = 10


def _result(s1, s2):
  if s1 > s2:
    return 1
  if s2 > s1:
    return 2
  return 0


def h2h_stats(rows):
  rows = sorted(rows, key=lambda r: r[0])  # oldest first, stable for same day
  side = {
    1: {
      'wins': 0,
      'sets': 0,
      'best_streak': 0,
      'streak_date': None,
      'biggest': None,
      'upset': None,
      'elo': 0.0,
    },
    2: {
      'wins': 0,
      'sets': 0,
      'best_streak': 0,
      'streak_date': None,
      'biggest': None,
      'upset': None,
      'elo': 0.0,
    },
  }
  draws = 0
  run_player, run = 0, 0
  years = OrderedDict()
  results = []

  for day, s1, s2, elo1, elo2, diff1, surface in rows:
    winner = _result(s1, s2)
    results.append({'date': day, 'winner': winner, 'sets1': s1, 'sets2': s2, 'surface': surface})
    side[1]['sets'] += s1
    side[2]['sets'] += s2
    side[1]['elo'] += diff1 or 0
    side[2]['elo'] -= diff1 or 0

    year = years.setdefault(
      day.year, {'year': day.year, 'matches': 0, 'sets1': 0, 'sets2': 0, 'wins1': 0, 'wins2': 0}
    )
    year['matches'] += 1
    year['sets1'] += s1
    year['sets2'] += s2

    if not winner:
      draws += 1
      run_player, run = 0, 0
      continue

    st = side[winner]
    st['wins'] += 1
    year['wins%d' % winner] += 1
    if run_player == winner:
      run += 1
    else:
      run_player, run = winner, 1
    if run > st['best_streak']:
      st['best_streak'], st['streak_date'] = run, day

    mine, theirs = (s1, s2) if winner == 1 else (s2, s1)
    margin = mine - theirs
    biggest = st['biggest']
    # Biggest margin, then most sets won; the latest one wins a tie.
    if not biggest or (margin, mine) >= (biggest['margin'], biggest['sets']):
      st['biggest'] = {
        'margin': margin,
        'sets': mine,
        'against': theirs,
        'date': day,
        'surface': surface,
      }

    gap = ((elo2 if winner == 1 else elo1) or 0) - ((elo1 if winner == 1 else elo2) or 0)
    if (elo1 and elo2 and gap > 0) and (not st['upset'] or gap >= st['upset']['gap']):
      st['upset'] = {'gap': gap, 'date': day, 'sets': mine, 'against': theirs}

  matches = len(rows)
  total_sets = side[1]['sets'] + side[2]['sets']
  for n in (1, 2):
    side[n]['set_rate'] = 100.0 * side[n]['sets'] / total_sets if total_sets else 0

  # The year with the most matches, only when one year stands out.
  counts = sorted((y['matches'] for y in years.values()), reverse=True)
  busiest = None
  if len(counts) > 1 and counts[0] > counts[1]:
    busiest = max(years.values(), key=lambda y: y['matches'])
  first = results[0] if results else None
  last = results[-1] if results else None

  return {
    'matches': matches,
    'draws': draws,
    'p1': side[1],
    'p2': side[2],
    # Current run of match wins in a row by the same player (0 if the last one was a draw).
    'streak_player': run_player,
    'streak': run,
    'form': results[-FORM_SIZE:],
    'first': first,
    'last': last,
    'years': list(reversed(list(years.values()))),  # newest first
    'busiest': busiest,
  }
