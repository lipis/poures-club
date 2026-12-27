"""The squares of a QR code for the pictures that draw their own."""

import os
import re
import sys
import unittest

import segno

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import qr_code  # noqa: E402

LINKS = (
  'https://poures.club/the-bet/',
  'https://poures.club/some-words-abcdefgh/',
  'https://poures.club/' + 'long-' * 12 + 'abcdefgh/',
)


class QrCodeTest(unittest.TestCase):
  def test_squares(self):
    """All of the code but its eyes and its middle, which stays far below what may be
    missing: 30% with 'h' and 25% with 'q'."""
    for link in LINKS:
      for error, hole in (('h', 0.27), ('q', 0.25)):
        with self.subTest(link=link, error=error):
          rows = segno.make(link, error=error, micro=False).matrix
          size, path = qr_code.squares_of(link, error, hole)
          self.assertEqual(size, len(rows))
          drawn = set()
          for x, y, wide, back in re.findall(r'M(\d+) (\d+)h(\d+)v1h-(\d+)z', path):
            self.assertEqual(wide, back)
            drawn.update((int(x) + n, int(y)) for n in range(int(wide)))
          self.assertEqual(re.sub(r'M\d+ \d+h\d+v1h-\d+z', '', path), '')
          dark = {(x, y) for y in range(size) for x in range(size) if rows[y][x]}
          self.assertLessEqual(drawn, dark)
          missing = dark - drawn
          eyes = {
            (x, y) for x, y in missing if (x < 7 or x >= size - 7) and (y < 7 or y >= size - 7)
          }
          self.assertEqual(len(eyes), 3 * (24 + 9))
          middle = missing - eyes
          first, last = (min(map(min, middle)), max(map(max, middle)))
          self.assertGreaterEqual(first, (size - round(size * hole)) // 2 - 1)
          self.assertLess(last - first + 1, size * 0.33)
          self.assertLess((last - first + 1) ** 2, size * size * 0.1)


if __name__ == '__main__':
  unittest.main()
