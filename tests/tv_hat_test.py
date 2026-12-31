"""What comes by chance on Poures TV, and never the same thing twice in a night
(main/static/src/script/site/tv-hat.ts). It needs node and `pnpm install`, as the site does."""

from itertools import pairwise
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
KINDS = ('quiz', 'guess', 'mate', 'who')
LOTS = ['%s %d' % (kind, n) for kind in KINDS for n in range(5)]


@unittest.skipUnless(shutil.which('node'), 'needs node')
class HatTest(unittest.TestCase):
  def play(self, *evenings):
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'tv_hat.js'), json.dumps(evenings)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return json.loads(done.stdout)

  def test_nothing_comes_twice_before_all_the_others(self):
    [seen] = self.play([[LOTS], 60, []])
    self.assertEqual({*seen[:20]}, {*LOTS})
    last = {}
    for n, one in enumerate(seen):
      self.assertGreaterEqual(n - last.get(one, -20), 10, one)  # half of them have been on since
      last[one] = n

  def test_the_kinds_take_turns(self):
    [seen] = self.play([[LOTS], 20, []])
    kinds = [one.split()[0] for one in seen]
    for n in range(0, 20, len(KINDS)):
      self.assertEqual({*kinds[n : n + len(KINDS)]}, {*KINDS})
    self.assertFalse(any(one == other for one, other in pairwise(kinds)))

  def test_what_a_show_had_waits_too(self):
    had = LOTS[:18]
    [seen, others] = self.play([[LOTS], 2, had], [[LOTS[:3], LOTS[3:]], 6, []])
    self.assertEqual({*seen}, {*LOTS[18:]})
    # The server sends others every few minutes.
    self.assertEqual(len({*others}), 6)

  def test_there_is_always_something(self):
    one, none = self.play([[['quiz 1']], 3, []], [[[]], 2, []])
    self.assertEqual(one, ['quiz 1'] * 3)
    self.assertEqual(none, [None, None])


if __name__ == '__main__':
  unittest.main()
