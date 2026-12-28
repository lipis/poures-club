"""The tree that grows on one of the pages (main/static/src/script/site/tree.ts). Needs node
and `pnpm install`, as the site does."""

import json
import math
import os
import shutil
import subprocess
import sys
import unittest
from itertools import combinations

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import legends  # noqa: E402


@unittest.skipUnless(shutil.which('node'), 'needs node')
class TreeTest(unittest.TestCase):
  def test_a_flower_for_every_win(self):
    """It opens on the day of the race, the last one at the finish, and hides no other."""
    wins = [km / legends.MARATHON for km in legends.blooms(legends.KIPCHOGE.tree)]
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'tree_flowers.js'), json.dumps(wins)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    open_by = json.loads(done.stdout)
    self.assertEqual([len(flowers) for flowers in open_by], list(range(1, len(wins) + 1)))
    for one, other in combinations(open_by[-1], 2):
      self.assertGreater(math.dist(one.values(), other.values()), 0.1)


if __name__ == '__main__':
  unittest.main()
