# coding: utf-8
"""The Poures chess club: games played between us on chess.com.

A snapshot taken from the chess.com public API on 2026-12-19 (the full PGN
is kept outside the repo). Only the head-to-head counts are stored here.
"""

from datetime import date

# (chess.com username, name), names are Greek source text with English in
# i18n.EN.
PLAYERS = [
  ('lipis', u'Λύπης'),
  ('samanat', u'Σταύρος'),
  ('trooper8', u'Κώστας'),
  ('chris-top', u'Χρήστος'),
  ('itsouk', u'Γιάννης'),
  ('dr_s_prime', u'Στέφανος'),
]

GAMES = 456
FIRST_YEAR = 2012
LAST_GAME = date(2026, 12, 15)

# H2H[a][b] = (wins, draws, losses) of a against b.
H2H = {
  'lipis': {'samanat': (2, 0, 38), 'trooper8': (3, 1, 44), 'chris-top': (10, 0, 17), 'itsouk': (2, 0, 10), 'dr_s_prime': (0, 0, 12)},
  'samanat': {'lipis': (38, 0, 2), 'trooper8': (68, 10, 66), 'chris-top': (23, 0, 9), 'itsouk': (8, 2, 4), 'dr_s_prime': (1, 3, 20)},
  'trooper8': {'lipis': (44, 1, 3), 'samanat': (66, 10, 68), 'chris-top': (25, 1, 4), 'itsouk': (6, 1, 9), 'dr_s_prime': (6, 0, 12)},
  'chris-top': {'lipis': (17, 0, 10), 'samanat': (9, 0, 23), 'trooper8': (4, 1, 25), 'itsouk': (4, 2, 7), 'dr_s_prime': (1, 2, 13)},
  'itsouk': {'lipis': (10, 0, 2), 'samanat': (4, 2, 8), 'trooper8': (9, 1, 6), 'chris-top': (7, 2, 4), 'dr_s_prime': (1, 1, 8)},
  'dr_s_prime': {'lipis': (12, 0, 0), 'samanat': (20, 3, 1), 'trooper8': (12, 0, 6), 'chris-top': (13, 2, 1), 'itsouk': (8, 1, 1)},
}


def table():
  """Rows for the head-to-head table, best score first.

  Each row: username, name, cells (one per column, None on the diagonal),
  total (wins, draws, losses) and the score in percent (a draw is half).
  """
  rows = []
  for username, name in PLAYERS:
    results = H2H[username].values()
    total = tuple(sum(r[i] for r in results) for i in range(3))
    games = sum(total)
    score = 100.0 * (total[0] + total[1] / 2.0) / games if games else 0
    rows.append({'username': username, 'name': name, 'total': total, 'score': score})
  rows.sort(key=lambda r: -r['score'])
  order = [r['username'] for r in rows]
  for row in rows:
    row['cells'] = [None if u == row['username'] else H2H[row['username']][u] for u in order]
  return rows
