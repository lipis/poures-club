"""When Poures TV changes channel by itself, and what it has on there
(main/static/src/script/site/tv-zapping.ts). It needs node and `pnpm install`, as the site does."""

import collections
import itertools
import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
STAY, LEFT_ON = 4, 60  # minutes, as in there
CHANNELS = [
  ['tennis', ['news', 'finals', 'courts', 'rivals', 'press', 'camps']],
  ['clubs', ['chess', 'running', 'gallery', 'riding', 'sale']],
  ['asleep', []],
  ['new-york', ['table', 'faces', 'street']],
]


def stays(evening):
  """[(the channel, the minute that it came, its shows)], one after the other."""
  parts = itertools.groupby(evening, key=lambda one: one[1])
  parts = [(key, list(found)) for key, found in parts]
  return [(key, found[0][0], [show for _at, _key, show in found]) for key, found in parts]


@unittest.skipUnless(shutil.which('node'), 'needs node')
class ZappingTest(unittest.TestCase):
  def play(self, **evening):
    evening = {'channels': CHANNELS, 'seconds': 70, 'minutes': 90, **evening}
    done = subprocess.run(
      ['node', os.path.join(ROOT, 'tests', 'tv_zapping.js'), json.dumps([evening])],
      capture_output=True,
      cwd=ROOT,
      text=True,
      timeout=60,
    )
    self.assertEqual(done.returncode, 0, done.stderr)
    return stays(json.loads(done.stdout)[0])

  def test_it_goes_round_all_that_have_something_on(self):
    evening = self.play()
    keys = [key for key, _at, _shows in evening]
    self.assertEqual(keys[:3], ['tennis', 'clubs', 'new-york'])
    self.assertNotIn('asleep', keys)
    ats = [at for _key, at, _shows in evening]
    lengths = [after - before for before, after in zip(ats, ats[1:])]
    self.assertGreater(len(keys), 15)
    self.assertLess(max(lengths), STAY + 2)  # a show gets to its end
    self.assertGreater(min(lengths), STAY - 1)

  def test_what_they_have_had_comes_last(self):
    evening = self.play()
    for key, names in [one for one in CHANNELS if one[1]]:
      had = [show for one, _at, shows in evening if one == key for show in shows]
      self.assertGreater(len(had), 2 * len(names))
      for n in range(0, len(had) - len(names), len(names)):
        self.assertEqual({*had[n : n + len(names)]}, {*names})  # all of them, and then again

  def test_a_channel_with_few_shows_comes_less_often(self):
    sizes = {'tennis': 12, 'clubs': 11, 'new-york': 4}
    channels = [[key, ['%s %d' % (key, n) for n in range(size)]] for key, size in sizes.items()]
    evening = self.play(channels=channels, minutes=240)
    keys = collections.Counter(key for key, _at, _shows in evening)
    self.assertLess(2 * keys['new-york'], min(keys['tennis'], keys['clubs']))
    times = collections.Counter(show for _key, _at, shows in evening for show in shows)
    self.assertEqual(len(times), sum(sizes.values()))
    self.assertLess(max(times.values()), 2 * min(times.values()))

  def test_nothing_is_on_twice_in_a_row(self):
    evening = self.play(channels=[['tennis', ['week']], ['clubs', ['vhs', 'chess']]], minutes=30)
    # Only for whoever has just turned it on, and has a few minutes to look at it.
    self.assertGreater(len(evening[0][2]), 1)
    for key, _at, shows in evening[1:-1]:
      self.assertEqual(len(shows), 1 if key == 'tennis' else 2)

  def test_whoever_is_in_front_of_it_has_more_time(self):
    evening = self.play(touches=[3, 6, 9, 12], minutes=30)
    self.assertEqual(evening[0][0], 'tennis')
    self.assertGreater(evening[1][1], 12 + STAY)
    self.assertLess(evening[1][1], 12 + STAY + 2)

  def test_a_channel_that_they_picked_stays(self):
    evening = self.play(isPicked=True, minutes=LEFT_ON - 1)
    self.assertEqual([key for key, _at, _shows in evening], ['tennis'])
    evening = self.play(isPicked=True, minutes=LEFT_ON + 20)
    self.assertGreater(evening[1][1], LEFT_ON)
    self.assertLess(evening[1][1], LEFT_ON + 2)

  def test_there_is_nowhere_else_to_go(self):
    evening = self.play(channels=[['tennis', ['news']], ['asleep', []]], minutes=20)
    self.assertEqual([key for key, _at, _shows in evening], ['tennis'])


if __name__ == '__main__':
  unittest.main()
