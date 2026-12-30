"""The rules of the pictures on a string (main/streams.py)."""

from datetime import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import streams

LOOK, OTHER = '0' * 64, 'f' * 64


def shot(number, at=None, look=LOOK):
  return streams.as_one('p%d' % number, 'google-%d' % number, at and datetime(*at), look)


def ids(photos):
  return [one['id'] for one in photos]


class NamesTest(unittest.TestCase):
  def test_a_name_a_link_or_both(self):
    album, share = 'https://photos.google.com/album/AF1Q-x_y', 'https://photos.app.goo.gl/AbC'
    for text, answer in (
      ('', ('', '')),
      (None, ('', '')),
      ('  Zoe   from\tthe beach\n', ('Zoe from the beach', '')),
      (album, ('', album)),
      # What the app shares is the name and the link, and a computer may leave out the start.
      ('Zoe from the beach\n%s' % share, ('Zoe from the beach', share)),
      ('photos.google.com/u/1/album/x', ('', 'https://photos.google.com/u/1/album/x')),
      # The first of them, and none of what only looks like one.
      ('%s %s' % (share, album), ('', share)),
      ('http://photos.google.com/album/x', ('http://photos.google.com/album/x', '')),
      ('https://photos.google.com.example.com/', ('https://photos.google.com.example.com/', '')),
      ('https://example.com/photos.google.com', ('https://example.com/photos.google.com', '')),
      ('photos.google.com.example.com/x', ('photos.google.com.example.com/x', '')),
      ('javascript:alert(1)', ('javascript:alert(1)', '')),
      ('https://[photos.google.com', ('https://[photos.google.com', '')),
    ):
      self.assertEqual(streams.read(text), answer, text)
    self.assertEqual(streams.read('a' * 200), ('a' * streams.LONGEST, ''))

  def test_where_it_opens(self):
    self.assertEqual(streams.way_to('', ''), '')
    self.assertEqual(
      streams.way_to('Zoe', 'https://photos.app.goo.gl/x'), 'https://photos.app.goo.gl/x'
    )
    self.assertEqual(
      streams.way_to('Ζωή & Co/50%?', ''),
      'https://photos.google.com/search/%CE%96%CF%89%CE%AE%20%26%20Co%2F50%25%3F',
    )


class PhotosTest(unittest.TestCase):
  def test_what_is_kept_of_one(self):
    one = shot(1, (2026, 5, 1, 9, 30, 15))
    self.assertEqual((one['id'], one['at'], one['look']), ('p1', '2026-05-01T09:30:15', LOOK))
    self.assertEqual(len(one['google']), 16)
    self.assertEqual(shot(1)['at'], '')
    self.assertTrue(streams.has([one], 'google-1'))
    self.assertFalse(streams.has([one], 'google-2'))

  def test_the_latest_comes_first(self):
    old, new, undated = shot(1, (2019, 5, 1)), shot(2, (2026, 5, 1)), shot(3)
    photos = streams.with_more([], [old, undated, new])
    self.assertEqual(ids(photos), ['p2', 'p1', 'p3'])
    self.assertEqual(
      ids(streams.with_more(photos, [shot(4, (2022, 1, 1))])), ['p2', 'p4', 'p1', 'p3']
    )
    self.assertEqual(ids(streams.without(photos, 'p1')), ['p2', 'p3'])
    self.assertEqual(ids(photos), ['p2', 'p1', 'p3'])

  def test_none_is_there_twice(self):
    at = (2026, 5, 1, 9, 30, 15)
    one = shot(1, at)
    self.assertTrue(streams.is_in([one], dict(shot(2), google=one['google'])))
    # A copy of it, and what isn't one: from the second after, something else, or who knows when.
    self.assertTrue(streams.is_in([one], shot(2, at)))
    self.assertFalse(streams.is_in([one], shot(2, (2026, 5, 1, 9, 30, 16))))
    self.assertFalse(streams.is_in([one], shot(2, at, OTHER)))
    self.assertFalse(streams.is_in([shot(1)], shot(2)))
    self.assertEqual(ids(streams.with_more([one], [shot(2, at), shot(3, at, OTHER)])), ['p1', 'p3'])

  def test_only_so_many_fit(self):
    photos = streams.with_more([], [shot(n) for n in range(streams.MOST + 5)])
    self.assertEqual(len(photos), streams.MOST)
    self.assertEqual(streams.with_more(photos, [shot(999)]), photos)

  def test_year_by_year(self):
    photos = streams.with_more(
      [], [shot(n, at) for n, at in enumerate([(2019, 5, 1), (2026, 1, 1), None, (2026, 5, 1)])]
    )
    self.assertEqual(
      [(year, ids(ones)) for year, ones in streams.by_year(photos)],
      [('2026', ['p3', 'p1']), ('2019', ['p0']), ('', ['p2'])],
    )
    self.assertEqual(streams.by_year([]), [])


if __name__ == '__main__':
  unittest.main()
