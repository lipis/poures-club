"""What the papers of the one car say, and its pictures (main/pourcedes.py)."""

import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), '..', 'main')
sys.path.insert(0, ROOT)

import pourcedes

FILM = os.path.join(ROOT, 'static', 'img', 'tv', 'film')


class PourcedesTest(unittest.TestCase):
  def test_the_papers(self):
    for won, goal, matches, streak in (
      ('', 0, 0, 0),
      ('-', 0, 0, 0),
      ('+' * 9, 0, 0, 9),  # not even ten yet
      ('-+-' + '+' * 9 + '--+', 10, 12, 9),
      ('+-' * 50, 50, 99, 1),
      ('-' * 5 + '+' * 101, 100, 105, 101),  # the first hundred, whatever comes after it
    ):
      with self.subTest(won=won):
        self.assertEqual(
          pourcedes.papers([one == '+' for one in won]),
          {'goal': goal, 'matches': matches, 'streak': streak},
        )

  def test_the_name_is_the_elo_of_its_driver(self):
    self.assertEqual(pourcedes.model(1870.6), '1871 E')

  def test_there_is_a_small_one_in_every_paint(self):
    pictures = {name for name in os.listdir(FILM) if name.startswith('small-')}
    self.assertEqual(pictures, {'small-%s.webp' % paint for paint in pourcedes.PAINTS})


if __name__ == '__main__':
  unittest.main()
