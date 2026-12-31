"""How the ads of Poures TV take turns on the screen (main/static/src/script/site/tv-turns.ts). It
needs node and `pnpm install`, as the site does."""

import json
import os
import random
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SALE = ['shirt', 'poster', 'boat', 'hull']
# As they come from the server for somebody without any news: every second one is for sale.
ADS = [
  'bets',
  'shirt',
  'news',
  'poster',
  'film',
  'boat',
  'song',
  'hull',
  'face',
  'run',
  'air',
  'pub',
]


@unittest.skipUnless(shutil.which('node'), 'needs node')
class TurnsTest(unittest.TestCase):
  def play(self, *evenings):
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'tv_turns.js'), json.dumps(evenings)],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return json.loads(done.stdout)

  def test_what_is_for_sale_waits_for_its_turn(self):
    told = ['news', 'film', 'face']
    plain, less = self.play([[ADS], SALE, [], 60], [[ADS], SALE, told, 60])
    for evening, never in ((plain, []), (less, told)):
      seen = evening['seen']
      with self.subTest(never):
        self.assertEqual({*seen}, {*ADS} - {*never})  # and each of them is on
        sales = [n for n, one in enumerate(seen) if one in SALE]
        steps = [b - a for a, b in zip(sales, sales[1:])]
        self.assertGreater(min(steps), 3)  # at least three others between two of them
        self.assertLess(max(steps), 9)  # and they aren't forgotten
        self.assertLess(evening['longest'], 2 * len(ADS))  # the ones that wait don't pile up

  def test_none_comes_back_before_the_others(self):
    """The server sends two in three of them each time, in another order."""
    dice = random.Random(8)
    ads = ADS + ['chess', 'watch', 'rain', 'cats', 'shoes', 'gift']
    batches = [dice.sample(ads, 12) for _ in range(20)]
    [evening] = self.play([batches, SALE, [], 120])
    seen = evening['seen']
    self.assertEqual({*seen}, {*ads})
    last, steps = {}, []
    for n, one in enumerate(seen):
      steps += [n - last[one]] if one in last else []
      last[one] = n
    self.assertGreater(min(steps), 12)
    # What had to wait has the news of today when its turn comes.
    self.assertEqual(evening['old'], 0)

  def test_what_begins_at_an_hour_comes_again_until_then(self):
    [evening] = self.play([[ADS], SALE, [], 60, ['pub'], 40])
    seen = evening['seen']
    turns = [n for n, one in enumerate(seen) if one == 'pub']
    self.assertEqual(turns, list(range(0, 40, 5)))  # the first one of all, and then every fifth
    self.assertEqual({*seen}, {*ADS})  # the others have their turns all the same

  def test_there_is_always_something_on(self):
    alone, told, nothing = self.play(
      [[SALE], SALE, [], 9],
      [[ADS], SALE, ADS[::2] + ADS[9:], 9],
      [[ADS], SALE, ADS, 2],
    )
    self.assertNotIn(None, alone['seen'])
    self.assertEqual({*told['seen']}, {*SALE})
    self.assertEqual(nothing['seen'], [None, None])


if __name__ == '__main__':
  unittest.main()
