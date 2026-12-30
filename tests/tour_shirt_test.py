"""The T-shirt of the tour (tour_shirt.py): a back for every list of nights, and the files."""

from datetime import date
from datetime import timedelta
import io
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image  # noqa: E402
from PIL import ImageChops  # noqa: E402
from PIL import ImageStat  # noqa: E402

import tour_shirt  # noqa: E402

PLACES = (
  'The cellar',
  'Θεσσαλονίκη, λιμάνι',
  'Στο στάδιο',
  'Århus',
  'A stadium with a very long name of 40 let',
  'Πλατεία',
)
ROOM = 1700  # tenths of a millimetre for the list, about what is left by a name of one line


def nights(many, first=date(2027, 1, 8)):
  return [(first + timedelta(days=9 * n), PLACES[n % len(PLACES)]) for n in range(many)]


def opened(data):
  image = Image.open(io.BytesIO(data))
  image.load()
  return image


class TourShirtTest(unittest.TestCase):
  def test_what_it_says(self):
    late, early = (date(2027, 6, 12), 'Στο λιμάνι'), (date(2027, 2, 3), 'The  cellar\n')
    found, _ = tour_shirt.lines([late, early], ROOM)
    self.assertEqual(
      [(line.text, line.ink) for line in found],
      [
        ('03.02.27', 'orange'),
        ('THE CELLAR', 'bone'),
        ('12.06.27', 'orange'),
        ('ΣΤΟ ΛΙΜΑΝΙ', 'bone'),
      ],
    )

  def test_nobody_has_one_before_their_first_night(self):
    with self.assertRaises(ValueError):
      tour_shirt.lines([], ROOM)
    with self.assertRaises(ValueError):
      tour_shirt.back('Maria', [])

  def test_everything_fits_however_many_they_are(self):
    side, wide = tour_shirt.SIDE, tour_shirt.WIDE
    for many in (1, 2, 5, 6, 13, 14, 40, 44, 45, 90):
      with self.subTest(many):
        found, end = tour_shirt.lines(nights(many), ROOM)
        self.assertEqual(len(found), 2 * many)
        self.assertLessEqual(end, tour_shirt.START + ROOM + 1)
        below = {}
        for day, place in zip(found[::2], found[1::2]):
          right = place.x + tour_shirt._wide(place.text) * place.size
          self.assertGreaterEqual(day.x, side - 1)
          self.assertLessEqual(right, wide - side + 1)
          self.assertLess(day.x + tour_shirt._wide(day.text) * day.size, place.x)
          self.assertGreaterEqual(day.y - day.size, tour_shirt.START - 1)
          # Whatever is over it in its column ends before it starts.
          for left, (its_right, its_y) in below.items():
            if left < right and day.x < its_right and its_y < day.y:
              self.assertLess(its_y, day.y - day.size)
          below[day.x] = right, day.y

  def test_a_few_are_as_wide_as_the_shirt(self):
    for many in (1, 3, tour_shirt.FEW):
      found, _ = tour_shirt.lines(
        [(date(2027, 5, 1 + n), 'The harbour') for n in range(many)], 9999
      )
      for day, place in zip(found[::2], found[1::2]):
        wide = place.x + tour_shirt._wide(place.text) * place.size - day.x
        self.assertGreater(wide, tour_shirt.WIDE * 0.7)

  def test_the_file_is_for_a_printer(self):
    for many in (1, 5, 12, 40):
      with self.subTest(many):
        image = opened(tour_shirt.back('Maria', nights(many)))
        self.assertEqual(image.format, 'PNG')
        self.assertEqual([round(dots) for dots in image.info['dpi']], [300, 300])
        wide, tall = (dots / 300 * 2.54 for dots in image.size)
        self.assertAlmostEqual(wide, 28, delta=0.1)
        self.assertLess(tall, 40.1)
        # Ink is there or it isn't, and there is none where the shirt shows.
        seen = image.convert('RGBA').getchannel('A').histogram()
        self.assertEqual(sum(seen[1:255]), 0)
        self.assertGreater(seen[0], seen[255])
        # The list and the name have both of their inks.
        low = image.crop((0, round(tour_shirt.START * tour_shirt.DOT), *image.size)).histogram()
        for ink in tour_shirt.INKS.values():
          self.assertGreater(low[ink], 50_000)

  def test_the_front_is_the_same_kind_of_file(self):
    image = opened(tour_shirt.front())
    back = opened(tour_shirt.back('Maria', nights(3)))
    self.assertEqual((image.format, image.width), ('PNG', back.width))
    self.assertLess(image.height / 300 * 2.54, 40.1)
    self.assertEqual(sum(image.convert('RGBA').getchannel('A').histogram()[1:255]), 0)

  def test_no_two_are_worn_in_the_same_places(self):
    maria = tour_shirt.back('Maria', nights(4))
    self.assertEqual(maria, tour_shirt.back('Maria', nights(4)[::-1]))
    self.assertNotEqual(maria, tour_shirt.back('Maria', nights(5)))
    # Even two with the same letters: only the cracks are different.
    worn = {
      tour_shirt._gone(name, nights(4), (400, 300)).tobytes()
      for name in ('Maria', 'Nikos', 'Eleni', 'Petros')
    }
    self.assertEqual(len(worn), 4)

  def test_a_crack_never_takes_a_whole_letter(self):
    # Wide and tall in dots, from the letters of a poster to the small ones of a long list.
    for since, letter, most in ((1, (110, 240), 0.35), (2, (54, 120), 0.25), (3, (32, 66), 0.2)):
      with self.subTest(since):
        gone = tour_shirt._worn().point([255 * (level >= since) for level in range(256)], 'L')
        self.assertGreater(gone.getextrema()[1], 0)
        self.assertLess(gone.reduce(letter).getextrema()[1], 255 * most)

  def test_a_name_is_theirs(self):
    for name in ('Μαρία', 'Jo', 'Somebody With A Really Very Long Name Indeed', '', '🎸'):
      with self.subTest(name):
        hand = tour_shirt._by_hand(name, 0.2)['bone']
        self.assertEqual(hand.width, tour_shirt.WIDE * 0.2)
        left, _, right, _ = hand.getbbox()
        self.assertGreater(left, 0)
        self.assertLess(right, hand.width)

  def test_only_the_day_and_the_place(self):
    plain = tour_shirt.back('Maria', nights(3))
    more = [(*night, 'https://example.com/', 7) for night in nights(3)]
    self.assertEqual(plain, tour_shirt.back('Maria', more))

  def test_one_file_for_the_shop(self):
    """Both sides in a PDF, a page each, as big as on the shirt and with nothing behind them."""
    sides = tour_shirt.front(), tour_shirt.back('Maria', nights(3))
    data = tour_shirt.pdf(*sides)
    self.assertTrue(data.startswith(b'%PDF-1.4\n'))
    self.assertTrue(data.endswith(b'%%EOF\n'))
    self.assertIn(b'/Count 2', data)
    # Each picture is in it as it was packed, with its first colour as none at all.
    self.assertEqual(data.count(b'/Mask [0 0]'), 2)
    for side in sides:
      self.assertIn(tour_shirt._chunks(side)[b'IDAT'], data)
    pages = re.findall(rb'/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]', data)
    for (wide, tall), side in zip(pages, sides, strict=True):
      image = opened(side)
      self.assertAlmostEqual(float(wide) / 72 * 2.54, 28, delta=0.1)
      self.assertAlmostEqual(float(tall) / float(wide), image.height / image.width, places=3)
    # Every object is where the table at the end says that it is.
    table = int(re.search(rb'startxref\n(\d+)', data)[1])
    rows = re.findall(rb'(\d{10}) 00000 n ', data[table:])
    self.assertEqual(len(rows), 8)
    for number, at in enumerate(rows, 1):
      self.assertTrue(data[int(at) :].startswith(b'%d 0 obj\n' % number))

  def test_the_wall_goes_on_for_a_story(self):
    """Up and down, without a line where the pictures meet."""
    wide, high = 1080, 1920
    image = tour_shirt.tall('Maria', nights(3), (wide, high))
    self.assertEqual((image.size, image.mode), ((wide, high), 'RGB'))
    over = opened(self.asset('over.jpg'))
    small = lambda y: round(y * wide / over.width)
    rows = lambda top: ImageStat.Stat(image.crop((0, top, 140, top + 3))).mean
    for seam in (small(over.height), small(over.height + tour_shirt.ROW)):
      for one, other in zip(rows(seam - 4), rows(seam + 2)):
        self.assertLess(abs(one - other), 9)
    # The T-shirt is the one of the picture, a little smaller.
    plain = opened(tour_shirt.picture('Maria', nights(3)))
    plain = plain.crop((300, 400, 900, 1300)).resize((540, 810), Image.LANCZOS)
    left, top = small(300), small(over.height + 400)
    there = image.crop((left, top, left + 540, top + 810))
    self.assertLess(max(ImageStat.Stat(ImageChops.difference(there, plain)).mean), 6)

  def asset(self, name):
    with open(os.path.join(tour_shirt.HERE, name), 'rb') as file:
      return file.read()

  def test_the_picture_on_the_wall(self):
    wall, light, where = tour_shirt._wall()
    left, top = where['at']
    for many in (1, 40):
      with self.subTest(many):
        data = tour_shirt.picture('Maria', nights(many))
        image = opened(data)
        self.assertEqual((image.format, image.size), ('JPEG', wall.size))
        self.assertLess(len(data), 600_000)  # or a chat shows nothing
        box = left, top, left + light.width, top + light.height
        bare, own = (sum(one.crop(box).convert('L').histogram()[128:]) for one in (wall, image))
        self.assertGreater(own, bare + 5_000)
        # The top of the shirt is as it was.
        above = 0, 0, wall.width, top - 16
        dark, same = (one.crop(above).convert('L').resize((8, 8)) for one in (wall, image))
        for one, other in zip(dark.tobytes(), same.tobytes()):
          self.assertAlmostEqual(one, other, delta=2)


if __name__ == '__main__':
  unittest.main()
