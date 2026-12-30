"""The clock of a score that is played again, which runs in the browser
(main/static/src/script/site/replay-clock.ts). What it plays is in app_test.py."""

import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')

# [(the seconds of a board in the whole match, and in its key moments)]
MATCH = [(1.2, 0), (40, 0), (1.9, 1.9), (2.1, 2.1), (30, 0), (1.9, 1.9), (4, 4)]


@unittest.skipUnless(shutil.which('node'), 'needs node')
class ClockTest(unittest.TestCase):
  def play(self, *matches):
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'replay_clock.js'), json.dumps(matches)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return json.loads(done.stdout)

  def test_what_is_on_the_board_and_the_time_that_is_left(self):
    moments = [{'lasts': lasts, 'key': key} for lasts, key in MATCH]
    whole, fast, key, short = self.play(
      [moments, False, 1],
      [moments, False, 2],
      [moments, True, 1],
      # Nothing in it could be decided, so there is only how it ended.
      [[{'lasts': 2, 'key': 0}, {'lasts': 4, 'key': 4}], True, 4],
    )
    self.assertEqual(whole['seen'], list(range(7)))
    self.assertEqual(whole['left'], ['1:17', '1:16', '0:36', '0:34', '0:32', '0:02', '0:00'])
    self.assertEqual((fast['seen'], fast['left'][0]), (whole['seen'], '0:39'))
    self.assertEqual(key, {'seen': [2, 3, 5, 6], 'left': ['0:06', '0:04', '0:02', '0:00']})
    self.assertEqual(short, {'seen': [1], 'left': ['0:00']})


if __name__ == '__main__':
  unittest.main()
