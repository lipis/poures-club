"""The works of art on Poures TV (main/paintings.py): whose they are, and the files they come in."""

import os
import sys
import unittest

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import paintings  # noqa: E402

FILES = os.path.join(os.path.dirname(paintings.__file__), 'static', 'img', 'art')


class PaintingsTest(unittest.TestCase):
  def test_they_belong_to_everybody(self):
    for one in paintings.ALL:
      # Free from the first of January after the last of the years, and we began in 2026.
      self.assertLess(one.died + paintings.FREE_AFTER, 2026, one.key)
      self.assertLessEqual(one.year, min(one.died, 1930), one.key)
      self.assertNotIn('picasso', ' '.join((one.painter, one.title, one.file)).lower())
      self.assertRegex(one.file, r'\.jpe?g$')

  def test_the_files_are_as_they_say(self):
    names = set()
    for one in paintings.ALL:
      small = one.key + '-small.webp'
      names |= {one.key + '.webp', small}
      with Image.open(os.path.join(FILES, one.key + '.webp')) as image:
        self.assertEqual(image.size, one.size, one.key)
      self.assertLessEqual(max(one.size), paintings.WIDE, one.key)
      with Image.open(os.path.join(FILES, small)) as image:
        self.assertEqual(max(image.size), paintings.SMALL, one.key)
        self.assertAlmostEqual(image.width / image.height, one.size[0] / one.size[1], 2, one.key)
    self.assertEqual(set(os.listdir(FILES)), names)
    self.assertEqual(len(names), 2 * len(paintings.ALL))

  def test_each_has_something_to_say(self):
    self.assertEqual(len({one.line for one in paintings.ALL}), len(paintings.ALL))
    for one in paintings.ALL:
      self.assertRegex(one.line, r'[.;!]$', one.key)
      self.assertTrue(all(0 < share < 100 for share in one.at), one.key)

  def test_who_sees_which(self):
    keys = lambda *args: {one.key for one in paintings.on_show(*args)}
    everything = {one.key for one in paintings.ALL}
    self.assertEqual(keys(True, True), everything)
    self.assertEqual(everything - keys(False, True), {'dogs'})
    self.assertEqual(everything - keys(True, False), {'carols'})


if __name__ == '__main__':
  unittest.main()
