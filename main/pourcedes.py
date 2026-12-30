"""Pourcedes, the only make of car in the club. There is one of it, and whoever is No. 1 of the
ranking has the keys. Everybody who loses to them gets a small one, 1:43, every time.

On Poures TV it has its ads (control/tv_number_one.py), and on the page of the champion it stands
in the garage (champ.py). What its papers say comes from the matches of its driver.
"""

import itertools

MAKE = 'Pourcedes'
GOALS = (100, 50, 10)  # wins: how fast it is, by the first of these that its driver has
# static/img/tv/film/small-<paint>.webp
PAINTS = ('champagne', 'bordeaux', 'navy', 'silver', 'green', 'ivory', 'sky', 'black')


def model(elo):
  """What is written on its boot."""
  return '%d E' % round(elo)


def papers(won):
  """How fast it is. won says of every match of its driver, from the first one on, whether they
  won it. goal is a number of wins and matches how many it took them, streak the most in a row."""
  wins = [n for n, is_win in enumerate(won, 1) if is_win]
  goal = next((goal for goal in GOALS if goal <= len(wins)), 0)
  runs = [len(list(run)) for is_win, run in itertools.groupby(won) if is_win]
  return {
    'goal': goal,
    'matches': wins[goal - 1] if goal else 0,
    'streak': max(runs, default=0),
  }
