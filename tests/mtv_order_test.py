"""Which song is on Poures MTV, and which part of it (main/static/src/script/site/mtv-order.ts). It
needs node and `pnpm install`, as the site does."""

import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
IDENT, SHORT, LONG, INTRO, OUTRO = 5, 50, 90, 8, 14  # seconds, as in there
EVENING = 1798736400000  # ms
SONGS = [{'key': 'song %d' % n, 's': 185 + 17 * n} for n in range(12)]


@unittest.skipUnless(shutil.which('node'), 'needs node')
class OrderTest(unittest.TestCase):
  def play(self, songs=None, at=EVENING, turns=200):
    asked = [{'songs': SONGS if songs is None else songs, 'at': at, 'turns': turns}]
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'mtv_order.js'), json.dumps(asked)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return json.loads(done.stdout)[0]

  def test_it_never_stops(self):
    on = self.play()
    self.assertTrue(on[0]['starts'] <= EVENING < on[0]['ends'])
    for one, after in zip(on, on[1:]):
      self.assertEqual(after['starts'], one['ends'])
      self.assertEqual(after['count'], one['count'] + 1)
      self.assertEqual(one['ends'] - one['starts'], (IDENT + one['seconds']) * 1000)

  def test_whoever_turns_it_on_later_hears_the_same(self):
    on = self.play()
    middle = on[70]
    later = self.play(at=middle['starts'] + 20000, turns=3)
    self.assertEqual(later, on[70:73])

  def test_every_song_is_on_before_any_comes_again(self):
    on = self.play()
    count = len(SONGS)
    first = next(n for n, one in enumerate(on) if one['count'] % count == 0)
    rounds = [
      [one['song'] for one in on[n : n + count]] for n in range(first, len(on) - count, count)
    ]
    self.assertGreater(len(rounds), 10)
    for one in rounds:
      self.assertEqual(sorted(one), list(range(count)))
    self.assertEqual(len({tuple(one) for one in rounds}), len(rounds))  # never in the same order
    for before, after in zip(rounds, rounds[1:]):
      self.assertFalse({*before[-4:]} & {*after[:4]})

  def test_a_part_of_it_and_the_next_time_another_one(self):
    on = self.play()
    for n, song in enumerate(SONGS):
      parts = [one for one in on if one['song'] == n]
      for one in parts:
        self.assertTrue(SHORT <= one['seconds'] <= LONG)
        self.assertGreaterEqual(one['from'], INTRO)
        self.assertLessEqual(one['from'] + one['seconds'], song['s'] - OUTRO)
      for one, after in zip(parts, parts[1:]):
        self.assertGreater(abs(one['from'] - after['from']), 5)
      self.assertGreater(len({one['from'] for one in parts}), len(parts) / 2)

  def test_a_handful_of_songs(self):
    for count in range(1, 9):
      with self.subTest(count):
        on = [one['song'] for one in self.play(SONGS[:count], turns=80)]
        self.assertEqual(set(on), set(range(count)))
        if count > 1:
          self.assertNotIn(True, [one == after for one, after in zip(on, on[1:])])

  def test_a_short_song_is_on_from_its_beginning_to_its_end(self):
    [one] = self.play([{'key': 'short', 's': 40}], turns=1)
    self.assertEqual((one['from'], one['seconds']), (0, 40))
    [one] = self.play([{'key': 'a bit longer', 's': 95}], turns=1)
    self.assertGreaterEqual(one['from'], 0)
    self.assertLessEqual(one['from'] + one['seconds'], 95)


if __name__ == '__main__':
  unittest.main()
