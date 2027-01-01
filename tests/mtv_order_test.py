"""Which song is on Poures MTV, and which part of it (main/static/src/script/site/mtv-order.ts). It
needs node and `pnpm install`, as the site does."""

import json
import os
import shutil
import subprocess
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
IDENT, SHORT, LONG, INTRO, OUTRO, LEAST = 5, 50, 90, 8, 14, 14  # seconds, as in there
EVENING = 1798736400000  # ms
SONGS = [{'key': 'song %d' % n, 's': 185 + 17 * n} for n in range(12)]


@unittest.skipUnless(shutil.which('node'), 'needs node')
class OrderTest(unittest.TestCase):
  def play(self, songs=None, at=EVENING, turns=200, premiere=None):
    songs = SONGS if songs is None else songs
    asked = [{'songs': songs, 'at': at, 'turns': turns, 'premiere': premiere}]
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
      self.assertEqual(one['opens'] - one['starts'], IDENT * 1000)
      self.assertEqual(one['ends'] - one['opens'], one['seconds'] * 1000)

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

  def test_every_band_is_spread_over_the_whole_evening(self):
    few = [{'key': 'few %d' % n, 's': 200, 'band': 1} for n in range(3)]
    on = [one['song'] for one in self.play([*SONGS, *few])]
    places = [n for n, song in enumerate(on) if song >= len(SONGS)]
    apart = [after - one for one, after in zip(places, places[1:])]
    self.assertEqual(sum(apart) / len(apart), 5)  # one in five, as they are
    self.assertGreaterEqual(min(apart), 4)
    self.assertLessEqual(max(apart), 6)
    self.assertEqual({on[n] for n in places}, {12, 13, 14})

  def test_a_band_that_is_on_twice_as_often(self):
    others = [{'key': 'other %d' % n, 's': 200, 'band': 1, 'isTwice': True} for n in range(4)]
    songs = [*SONGS, *others]
    on = self.play(songs)
    first = next(n for n, one in enumerate(on) if one['count'] % 20 == 0)
    for at in range(first, len(on) - 20, 20):
      played = [one['song'] for one in on[at : at + 20]]
      self.assertEqual(sorted(played), sorted([*range(16), *range(12, 16)]))
    for n in range(12, 16):
      parts = [one for one in on if one['song'] == n]
      for one, after in zip(parts, parts[1:]):
        self.assertGreater(abs(one['from'] - after['from']), 5)
        self.assertGreater(after['starts'] - one['ends'], 4 * 60 * 1000)

  def test_the_same_song_is_never_on_twice_in_a_row(self):
    for sizes in ((1, 1), (2, 1), (1, 3), (1, 1, 1), (2, 2), (3, 1, 1), (5, 1)):
      for often in ({0}, {1}, {0, 1}, set()):
        with self.subTest(sizes=sizes, often=often):
          songs = [
            {'key': '%d of %d' % (n, band), 's': 200, 'band': band, 'isTwice': band in often}
            for band, count in enumerate(sizes)
            for n in range(count)
          ]
          on = [one['song'] for one in self.play(songs, turns=90)]
          self.assertEqual(set(on), set(range(len(songs))))
          self.assertNotIn(True, [one == after for one, after in zip(on, on[1:])])

  def premiere(self, at, songs=SONGS, star=5, turns=40):
    """What was on, and which of them it was."""
    new = {'key': songs[star]['key'], 'at': at}
    on = self.play(songs, turns=turns, premiere=new)
    [n] = [n for n, one in enumerate(on) if one.get('isPremiere')]
    return on, n

  def test_a_premiere_is_on_from_its_first_second_to_its_last(self):
    # Wherever it falls in the song that is on.
    for late in range(0, 200, 7):
      with self.subTest(late):
        at = EVENING + 15 * 60 * 1000 + late * 1000
        on, n = self.premiere(at)
        new = on[n]
        self.assertEqual((new['song'], new['from'], new['opens']), (5, 0, at))
        self.assertEqual(new['seconds'], SONGS[5]['s'])
        self.assertEqual(new['ends'], at + SONGS[5]['s'] * 1000)
        # Its curtain is never up for less than ten seconds, or for ever.
        self.assertTrue(10 <= (at - new['starts']) / 1000 < 10 + LEAST + IDENT)
        # It never stops here either, and nobody begins with a song that has no time.
        for one, after in zip(on, on[1:]):
          self.assertEqual(after['starts'], one['ends'])
        for one in on:
          self.assertGreaterEqual(one['seconds'], LEAST)
          self.assertEqual(one['ends'] - one['opens'], one['seconds'] * 1000)
          self.assertLessEqual(one['from'] + one['seconds'], SONGS[one['song']]['s'])
          self.assertGreaterEqual(one['opens'] - one['starts'], IDENT * 1000)

  def test_nobody_hears_it_before(self):
    on, n = self.premiere(EVENING + 2 * 60 * 60 * 1000, turns=120)
    self.assertGreater(n, 60)
    self.assertNotIn(5, [one['song'] for one in on[:n]])
    self.assertIn(5, [one['song'] for one in on[n + 1 :]])
    # Whoever comes in the middle of it hears what everybody else hears.
    new = {'key': SONGS[5]['key'], 'at': on[n]['opens']}
    [there] = self.play(at=on[n]['opens'] + 60000, turns=1, premiere=new)
    self.assertEqual(there, on[n])
    # One that nobody has any more is no premiere.
    self.assertEqual(
      self.play(turns=9, premiere={'key': 'gone', 'at': EVENING + 60000}), self.play(turns=9)
    )

  def test_the_first_song_of_all_has_a_long_curtain(self):
    new = {'key': 'only', 'at': EVENING + 60 * 60 * 1000}
    [one, after] = self.play([{'key': 'only', 's': 200}], turns=2, premiere=new)
    self.assertEqual((one['starts'], one['opens']), (EVENING, new['at']))
    self.assertEqual((after['starts'], after.get('isPremiere')), (one['ends'], None))


if __name__ == '__main__':
  unittest.main()
