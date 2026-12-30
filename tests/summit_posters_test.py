"""The posters of the summits (main/summit_posters.py), over made-up ground (landscape.py), and how
the real one comes in (terrain.py). Nothing here asks the internet."""

import io
import math
import os
import random
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image  # noqa: E402

import clubs  # noqa: E402
import landscape  # noqa: E402
import og_image  # noqa: E402
import summit_posters  # noqa: E402
import summits  # noqa: E402
import terrain  # noqa: E402

SIDE = 40  # the made-up ground is this many cells wide, and grows from there


def ground(metres):
  """metres: how high it is, for how far to the east and to the north, from -1 to 1."""
  small = Image.new('F', (SIDE, SIDE))
  for y in range(SIDE):
    for x in range(SIDE):
      small.putpixel((x, y), metres(x / SIDE * 2 - 1, 1 - y / SIDE * 2))
  return small.resize((terrain.CELLS, terrain.CELLS), Image.BICUBIC)


PLACES = {
  # The mountains are to the north, over 2000 metres, and the sea to the south.
  'mountains': ground(
    lambda east, north: 2400 * max(0, north) * (1.2 + math.sin(east * 9)) - 60 * (north < 0)
  ),
  'plain': ground(lambda east, north: 120 + 20 * math.sin(east * 5)),
  'sea': ground(lambda east, north: -40),
}


def about(**more):
  one = {
    'ref': 'davos',
    'number': 2,
    'name': 'Davos',
    'when': 'Winter 2010–11',
    'tagline': '',
    'people': 7,
    'clubs': (clubs.TENNIS, clubs.CHESS),
    'season': 'winter',
    'lat': 46.8,
    'lon': 9.8,
    'first': False,
  }
  return summit_posters.About(**{**one, **more})


def opened(data):
  image = Image.open(io.BytesIO(data))
  image.load()
  return image


class SummitPostersTest(unittest.TestCase):
  def test_every_place_and_season_has_one(self):
    some = [
      ('mountains', season, number) for season in summit_posters.LOOKS for number in (1, 2, 3)
    ]
    for place, season, number in [*some, ('plain', '', 4), ('sea', '', 5)]:
      one = about(number=number, season=season, first=number == 1)
      with self.subTest(place=place, season=season, number=number):
        image = opened(summit_posters.card(one, PLACES[place], 240))
        self.assertEqual((image.format, image.size), ('JPEG', (240, 160)))
    land = PLACES['mountains']
    self.assertEqual(opened(summit_posters.poster(about(), land, 300)).size, (300, 420))
    self.assertEqual(opened(summit_posters.hero(about(), land, 320)).size, (320, 180))

  def test_it_is_the_same_one_every_time(self):
    # Phones keep it for a year, by what it is about.
    land = PLACES['mountains']
    first = summit_posters.card(about(), land, 240)
    random.seed(1)
    self.assertEqual(summit_posters.card(about(), land, 240), first)
    for more in ({'ref': 'porto'}, {'people': 8}, {'number': 3}):
      self.assertNotEqual(summit_posters.card(about(**more), land, 240), first, more)

  def test_the_founding_one_has_a_frame_of_gold(self):
    corner = lambda **more: opened(  # noqa: E731
      summit_posters.poster(about(**more), PLACES['plain'], 300)
    ).getpixel((3, 3))
    near = lambda one, other: max(abs(a - b) for a, b in zip(one, other)) < 12  # noqa: E731
    self.assertTrue(near(corner(first=True), summit_posters.GOLD))
    self.assertTrue(near(corner(), summit_posters.PAPER))

  def test_everybody_who_was_there_is_on_it(self):
    crew = summit_posters.crew
    for people in range(1, 46):
      names = crew(about(people=people), 'winter')
      self.assertEqual(len(names), people)
      self.assertEqual(names[0], 'flag')
      rows, asleep = summit_posters._rows(names)
      self.assertEqual(sum(map(len, rows)) + len(asleep), people - max(0, names.count('sleep') - 1))
    # Nobody has said who: somebody has to hold the flag.
    self.assertEqual(crew(about(people=0), 'summer'), ['flag'])
    names = crew(about(people=6), 'winter')
    for one in ('ski', 'racket', 'chess'):
      self.assertIn(one, names)
    self.assertNotIn('ski', crew(about(people=6), 'spring'))
    # Half of them at most, however many clubs they are in.
    theirs = set(summit_posters.OF_CLUB.values())
    names = crew(about(people=6, clubs=tuple(summit_posters.OF_CLUB)), 'spring')
    self.assertEqual(len(theirs & set(names)), 3)

  def test_the_potatoes_are_all_there(self):
    _, places = summit_posters._sheet()
    self.assertEqual(set(places), set(summit_posters.ROOM))
    for names in (summit_posters.TALL, summit_posters.SIDE, summit_posters.OF_SEASON.values()):
      self.assertLessEqual(set(names), set(places))
    # A closed club sends nobody: it is not for a poster to say who is in it.
    self.assertLessEqual(set(summit_posters.OF_CLUB), set(clubs.KEYS) - set(clubs.CLOSED))

  def test_the_season(self):
    season = summit_posters.season_of
    self.assertEqual(
      [season(key) for key in ('', '1', '12', '5')], ['', 'winter', 'winter', 'spring']
    )
    for key, _ in summits.PERIODS:
      self.assertIn(season(key), summit_posters.LOOKS, key)

  def test_a_name_fits_however_long(self):
    for name in ('Ios', 'Davos', 'The Unbelievable Mountain Hut Number 2', 'Llanfairpwllgwyngyll'):
      lines = summit_posters._lines(name, 932, 1332)
      self.assertLessEqual(len(lines), 2)
      for text, size, left, top, high in lines:
        wide = og_image._font('peaks', size).getlength(text)
        self.assertGreaterEqual(left, 0, name)
        self.assertLessEqual(left + wide, 932, name)
      self.assertLess(top + high, 1332 * 0.45, name)

  def test_a_letter_that_the_font_has_not(self):
    said = og_image.said
    self.assertEqual(said('peaks', 'Århus & Besançon'), 'Århus & Besançon')
    self.assertEqual(said('peaks', 'Όλυμπος'), 'Olumpos')


class LandscapeTest(unittest.TestCase):
  def test_they_look_at_the_mountains(self):
    view = landscape.View(PLACES['mountains'])
    self.assertFalse(view.flat)
    self.assertGreater(math.cos(view.way), 0.5)  # to the north
    for place in ('plain', 'sea'):
      self.assertTrue(landscape.View(PLACES[place]).flat, place)

  def test_what_is_what(self):
    kinds = lambda land: {  # noqa: E731
      (number - 1) % landscape.KINDS // 2 for _, number in land.getcolors() if number
    }
    view = landscape.View(PLACES['mountains'])
    land = landscape.shapes(view, 400, 250, 60, 1900)
    self.assertEqual(land.size, (landscape.COLUMNS, 400))
    self.assertIn(landscape.SNOW, kinds(land))
    self.assertNotIn(landscape.SNOW, kinds(landscape.shapes(view, 400, 250, 60, 9000)))
    # The highest one comes up to where it was told to, and the sky is over it.
    self.assertAlmostEqual(land.getbbox()[1], 60, delta=6)
    sea = landscape.shapes(landscape.View(PLACES['sea']), 400, 250, 60, 1900)
    self.assertEqual(kinds(sea), {landscape.SEA})
    self.assertTrue(landscape.water(sea).getbbox())


class TerrainTest(unittest.TestCase):
  def tile(self, url, **how):
    """What is asked for: higher to the north and under the sea at the bottom of the map."""
    self.asked.append((url, how))
    y = int(url.split('/')[-1].split('.')[0])
    metres = 32768 + (terrain.TILE - y) * 10
    out = io.BytesIO()
    Image.new('RGB', (terrain.TILE, terrain.TILE), (metres // 256, metres % 256, 0)).save(
      out, 'PNG'
    )
    return mock.Mock(content=out.getvalue())

  def test_the_ground_comes_in_tiles(self):
    self.asked = []
    with mock.patch.object(terrain.requests, 'get', side_effect=self.tile):
      found = terrain.ground(46.8, 9.8)
    self.assertEqual((found.mode, found.size), ('F', (terrain.CELLS, terrain.CELLS)))
    top, bottom = (found.getpixel((5, y)) for y in (5, terrain.CELLS - 5))
    self.assertGreater(top, bottom)
    self.assertTrue(9 <= len(self.asked) <= 16, len(self.asked))
    self.assertEqual(len({url for url, _ in self.asked}), len(self.asked))
    # Whose tiles they are hears nothing of who asks.
    self.assertEqual({tuple(how) for _, how in self.asked}, {('timeout',)})

  def test_it_is_packed_and_unpacked(self):
    packed = terrain.packed(PLACES['mountains'])
    self.assertLess(len(packed), 1000000)  # what memcache takes
    found = terrain.unpacked(packed)
    for spot in ((3, 4), (300, 20), (639, 639)):
      self.assertAlmostEqual(found.getpixel(spot), PLACES['mountains'].getpixel(spot), delta=0.51)


if __name__ == '__main__':
  unittest.main()
