"""The T-shirts of the summits (main/summit_shirts.py): every style with every kind of name, who picks
from which, and the lines of the mountains (terrain.ridges). The ground is made up."""

from datetime import date
import io
import math
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image  # noqa: E402

import clubs  # noqa: E402
import summit_shirts  # noqa: E402
import terrain  # noqa: E402
import tour_shirt  # noqa: E402

SMALL = 0.12  # pixels to a tenth of a millimetre: enough to see where the ink is
SIDE = 40  # the made-up ground is this many cells wide, and grows from there
NAMES = ('Oy', 'Davos', 'Kraków', 'Ζαγόρι', 'Åre', 'A place with a very long name of 40 letters')


def ground(metres):
  """metres: how high it is, for how far to the east and to the north, from -1 to 1."""
  small = Image.new('F', (SIDE, SIDE))
  for y in range(SIDE):
    for x in range(SIDE):
      small.putpixel((x, y), metres(x / SIDE * 2 - 1, 1 - y / SIDE * 2))
  return small.resize((terrain.CELLS, terrain.CELLS), Image.BICUBIC)


PEAK = ground(lambda east, north: 2000 * math.exp(-20 * ((east - 0.1) ** 2 + (north - 0.3) ** 2)))


def trip(**more):
  one = {
    'name': 'Davos',
    'when': 'Winter 2010–11',
    'year': '2010–11',
    'lat': 46.8,
    'lon': -9.8,
    'people': 7,
  }
  return summit_shirts.Trip(**{**one, **more})


def opened(data):
  image = Image.open(io.BytesIO(data))
  image.load()
  return image


def words_of(style, one):
  """What is written on it."""
  words, line = [], summit_shirts.Sheet.line

  def said(sheet, ink, font, text, *rest):
    words.append(text)
    return line(sheet, ink, font, text, *rest)

  with mock.patch.object(summit_shirts.Sheet, 'line', said):
    summit_shirts.STYLES[style].draw(one, SMALL, terrain.ridges(PEAK))
  return words


class SummitShirtsTest(unittest.TestCase):
  def test_every_style_fits_every_name(self):
    rows = terrain.ridges(PEAK)
    wide = round(tour_shirt.WIDE * SMALL)
    for style, (_, _, cloth, draw) in summit_shirts.STYLES.items():
      self.assertIn(cloth, summit_shirts.CLOTHS)
      for name in NAMES:
        with self.subTest(style=style, name=name):
          sheet = draw(trip(name=name), SMALL, rows).image
          self.assertEqual(sheet.width, wide)
          self.assertLessEqual(sheet.height, 4000 * SMALL)  # 40 centimetres, as tour_shirt.py
          # The words are under what is drawn. The drawing itself may touch the edge.
          words = sheet.crop((0, round(3060 * SMALL), wide, sheet.height))
          left, _, right, bottom = words.point(lambda ink: 255 * bool(ink), 'L').getbbox()
          self.assertGreater(left, 0)
          self.assertLess(right, wide)
          self.assertLess(bottom, words.height)

  def test_the_pictures(self):
    rows = terrain.ridges(PEAK)
    for style in summit_shirts.STYLES:
      with self.subTest(style):
        photo = opened(summit_shirts.photo(style, trip(), rows))
        self.assertEqual((photo.format, photo.size), ('JPEG', (820, 820)))
        close = opened(summit_shirts.close(style, trip(), rows))
        self.assertEqual((close.format, close.size), ('JPEG', summit_shirts.CLOSE))
        # Round the print is only the shirt.
        near = zip(close.getpixel((20, 20)), summit_shirts.cloth_of(style).colour)
        self.assertLess(max(abs(one - other) for one, other in near), 6)

  def test_the_file_for_a_print_shop(self):
    file = opened(summit_shirts.file('first', trip()))
    self.assertEqual((file.format, file.mode, file.width), ('PNG', 'P', 3307))  # 28 centimetres
    self.assertEqual([round(dpi) for dpi in file.info['dpi']], [300, 300])
    self.assertEqual(file.info['transparency'], 0)  # nothing is behind the ink
    inks = {ink for _, ink in file.getcolors()}
    self.assertLess(inks, {0, *summit_shirts.INKS})
    palette = file.getpalette()
    for ink in inks - {0}:
      self.assertEqual(tuple(palette[3 * ink : 3 * ink + 3]), summit_shirts.INKS[ink])

  def test_it_is_the_same_one_every_time(self):
    # Phones keep it for a year, by what it says.
    first = summit_shirts.photo('rock', trip())
    self.assertEqual(summit_shirts.photo('rock', trip()), first)
    self.assertNotEqual(summit_shirts.photo('rock', trip(name='Porto')), first)

  def test_what_they_say(self):
    self.assertIn('WINTER 2010–11', words_of('rock', trip()))
    self.assertIn('46°48′ N   9°48′ W', words_of('lines', trip()))
    self.assertIn('WHAT HAPPENS IN DAVOS', words_of('poker', trip()))
    self.assertIn('OPEN 2010–11', words_of('tennis', trip()))
    # The year isn't there twice.
    self.assertIn('GAME · SET · LUNCH', words_of('tennis', trip(when='2010', year='2010')))

  def test_the_founding_one_says_how_many_they_were(self):
    self.assertEqual(
      words_of('first', trip())[-3:],
      ['EST. 2010', 'WHERE IT ALL STARTED', 'WINTER 2010–11 · ONE OF SEVEN'],
    )
    last = lambda **more: words_of('first', trip(**more))[-1]  # noqa: E731
    self.assertEqual(last(people=12), 'WINTER 2010–11 · ONE OF TWELVE')
    self.assertEqual(last(people=13), 'WINTER 2010–11 · ONE OF 13')
    self.assertEqual(last(people=0), 'WINTER 2010–11')
    self.assertEqual(last(when='2010', year='2010', people=1), 'WHERE IT ALL STARTED')

  def test_the_styles_come_with_the_clubs(self):
    styles_for = summit_shirts.styles_for
    tennis, poker, chess = clubs.TENNIS, clubs.POKER, clubs.CHESS
    self.assertEqual(styles_for([]), ['rock', 'lines'])
    # Whatever most of them are in is first.
    self.assertEqual(styles_for([[tennis], [chess]]), ['rock', 'lines', 'tennis'])
    self.assertEqual(
      styles_for([[tennis, poker], [poker], []]), ['rock', 'lines', 'poker', 'tennis']
    )
    self.assertEqual(
      styles_for([[tennis, poker], [poker]], unheard=[poker]), ['rock', 'lines', 'tennis']
    )
    # The mountains are of a place that we know.
    self.assertEqual(styles_for([[tennis]], on_map=False), ['rock', 'tennis'])
    # The founding one has its own, and nobody else gets that.
    self.assertEqual(styles_for([[tennis, poker]], founding=True), ['first'])

  def test_there_is_time_to_print_them(self):
    self.assertEqual(summit_shirts.last_day(date(2027, 5, 6)), date(2027, 4, 15))


class RidgesTest(unittest.TestCase):
  def test_the_lines_go_up_where_the_ground_does(self):
    rows = terrain.ridges(PEAK)
    self.assertEqual({len(row) for row in rows}, {terrain.POINTS})
    self.assertEqual(len(rows), terrain.LINES)
    self.assertTrue(all(0 <= up < 1.3 for row in rows for up in row))
    # The peak is a little to the east and further to the north, which is at the back.
    _, line, at = max((up, line, at) for line, row in enumerate(rows) for at, up in enumerate(row))
    self.assertLess(line, terrain.LINES / 2)
    self.assertGreater(at, terrain.POINTS / 2)
    # They end at nothing.
    self.assertLess(max(max(row[0], row[-1]) for row in rows), 0.01)

  def test_the_mountains_are_at_the_back(self):
    # With them in the south we look from the north.
    rows = terrain.ridges(ground(lambda east, north: 2000 * max(0, -north)))
    self.assertGreater(max(rows[0]), max(rows[-1]))

  def test_the_sea_is_flat(self):
    rows = terrain.ridges(ground(lambda east, north: -900))
    self.assertLess(max(map(max, rows)), 0.05)


if __name__ == '__main__':
  unittest.main()
