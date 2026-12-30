"""What a band says about itself on Poures TV (flyers.py)."""

from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import flyers  # noqa: E402
import gigs  # noqa: E402
import tracks  # noqa: E402

NOW = datetime(2027, 3, 10, 18, 30)
AT = NOW.isoformat()
FILE = {
  'records': [
    {'title': 'One', 'songs': [{'title': 'So Far'}]},
    {'title': 'Two', 'songs': [{'title': 'Nein'}, {'title': 'Encore'}]},
  ],
  'stories': [{'title': {'en': 'It is true'}, 'picture': 'live'}],
}
ONE, TWO, STORY = (one.id for one in flyers.ready(FILE))


def own(head='A gig?', **more):
  values = {'head': head, 'line': '', 'url': '', 'picture': '', 'song': ''} | more
  return flyers.clean(values, {'live', 'own-1'}, {'s1'}) | {'at': AT}


class FlyersTest(unittest.TestCase):
  def test_the_ready_ones(self):
    ready = flyers.ready(FILE)
    self.assertEqual([one.kind for one in ready], ['record', 'record', 'story'])
    self.assertEqual([one.picture for one in ready], ['cover0', 'cover1', 'live'])
    # The same after another file, and an older one has no stories.
    self.assertEqual([one.id for one in flyers.ready({'records': FILE['records'][:1]})], [ONE])
    self.assertEqual(flyers.up([], FILE), [])

  def test_all_of_them_with_one_tap(self):
    mine = own()
    tap = lambda rows, now=NOW: flyers.all_ready(rows, FILE, now)
    ids = lambda rows: [one.id for one in flyers.up(rows, FILE)]
    some = [{'id': TWO, 'at': AT}, mine]
    everything = tap(some)
    self.assertEqual(ids(everything), [mine['id'], ONE, TWO, STORY])
    self.assertEqual(everything[:2], some)  # and nothing of what was up has changed
    down = tap(everything)
    self.assertEqual(ids(down), [mine['id']])
    # Once more, also before the ones that came down are forgotten: each is there once.
    again = tap(down, NOW + timedelta(minutes=1))
    self.assertEqual(ids(again), ids(everything))
    self.assertEqual(len(again), 4)

  def test_one_of_their_own(self):
    one = own('  We need  a drummer ' + '!' * 50, line='x' * 200, url='example.com/drums')
    self.assertEqual(one['head'][:20], 'We need a drummer !!')
    self.assertEqual((len(one['head']), len(one['line'])), (flyers.HEAD, flyers.LINE))
    self.assertEqual(one['url'], 'https://example.com/drums')
    found = own(picture='live', song='s1')
    self.assertEqual((found['picture'], found['song']), ('live', 's1'))
    # What they can't have is not on it.
    found = own(picture='photo0', song='s2')
    self.assertEqual((found['picture'], found['song']), ('', ''))
    for wrong in ({'head': '  '}, {'url': 'javascript:alert(1)//.'}):
      with self.subTest(wrong), self.assertRaises(gigs.Wrong):
        own(**({'head': 'A'} | wrong))

  def test_the_newest_of_their_own_first(self):
    first, second = own('First'), own('Second')
    rows = flyers.added(flyers.added([{'id': ONE, 'at': AT}], first), second)
    self.assertEqual([one.id for one in flyers.up(rows, FILE)], [second['id'], first['id'], ONE])
    self.assertEqual(flyers.stamp_of(flyers.up(rows, FILE)[0], rows), AT)
    down = gigs.taken_down(rows, second['id'], NOW)
    self.assertEqual([one.id for one in flyers.up(down, FILE)], [first['id'], ONE])
    self.assertEqual(len(flyers.swept(down, NOW + gigs.BACK)), 3)
    self.assertEqual(len(flyers.swept(down, NOW + gigs.BACK * 2)), 2)
    rows = []
    for n in range(flyers.MOST):
      rows = flyers.added(rows, own(str(n)))
    with self.assertRaises(gigs.Wrong):
      flyers.added(rows, own('One more'))
    self.assertEqual(len(flyers.added(rows, {'id': ONE, 'at': AT})), flyers.MOST + 1)

  def test_one_at_a_time(self):
    rows = [{'id': ONE, 'at': AT}, {'id': STORY, 'at': AT}]
    turn = lambda n: flyers.whose_turn(rows, FILE, NOW + timedelta(minutes=n * flyers.TURN)).id
    self.assertEqual({turn(0), turn(1)}, {ONE, STORY})
    self.assertEqual(turn(0), turn(2))
    self.assertIsNone(flyers.whose_turn([], FILE, NOW))

  def test_the_song_on_it(self):
    """Never one that hasn't had its yes."""
    encore = {'id': 's1', 'title': 'encore', 'on': True}
    waits = encore | {'on': False}
    one, two, story = flyers.ready(FILE)
    mine = flyers.own([own(song='s1')])[0]
    self.assertEqual(tracks.on_air([encore]), [encore])
    for flyer in (two, mine):
      self.assertEqual(flyers.song_of(flyer, [encore]), encore)
      self.assertIsNone(flyers.song_of(flyer, [waits]))
      self.assertIsNone(flyers.song_of(flyer, []))
    self.assertIsNone(flyers.song_of(one, [encore]))
    self.assertIsNone(flyers.song_of(story, [encore]))

  def test_the_pictures_that_are_kept(self):
    pictures = [{'name': 'own-%d' % n} for n in range(flyers.PICTURES + 3)]
    kept = flyers.kept_pictures(pictures, [{'id': ONE}, {'picture': 'own-13'}])
    self.assertEqual([one['name'] for one in kept[flyers.PICTURES :]], ['own-13'])


if __name__ == '__main__':
  unittest.main()
