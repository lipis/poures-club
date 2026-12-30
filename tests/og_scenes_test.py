"""The scenes of the clubs' share images (main/og_scenes.py) and the cards
that og_image.py draws on them."""

import io
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image, ImageChops, ImageStat

import clubs
import og_image
import og_scenes
import races


def distance(one, two):
  """How far apart two pictures are, as one number."""
  return sum(ImageStat.Stat(ImageChops.difference(one.convert('RGB'), two.convert('RGB'))).mean)


def opened(png):
  return Image.open(io.BytesIO(png))


class ScenesTest(unittest.TestCase):
  def test_every_scene_is_a_whole_card(self):
    for key in og_scenes.LOOKS:
      scene = og_scenes.background(key)
      self.assertEqual(scene.size, (og_image.WIDTH, og_image.HEIGHT), key)
      self.assertEqual(scene.mode, 'RGBA', key)
      # Nothing see-through is left for the card under it.
      self.assertEqual(scene.getchannel('A').getextrema(), (255, 255), key)

  def test_the_clubs_with_a_page_have_a_look(self):
    for key in (
      clubs.TENNIS,
      clubs.POKER,
      clubs.CHESS,
      clubs.AGENTS,
      clubs.MARATHON,
      clubs.CYCLING,
      clubs.TRAILS,
      clubs.BULLDOGS,
      clubs.WARCRAFT,
    ):
      self.assertIn(key, og_scenes.LOOKS)
      self.assertTrue(og_image.has_look(key), key)
    self.assertFalse(og_image.has_look('padel'))
    self.assertFalse(og_image.has_look(None))
    for key in og_scenes.LOOKS:
      self.assertIn(key, clubs.KEYS)

  def test_a_scene_is_the_same_every_time(self):
    for key in og_scenes.LOOKS:
      first = og_scenes.background(key).tobytes()
      og_scenes._scene.cache_clear()
      self.assertEqual(og_scenes.background(key).tobytes(), first, key)

  def test_a_new_picture_each_time_to_draw_on(self):
    one = og_scenes.background('poker')
    one.paste((0, 0, 0, 255), (0, 0, 200, 200))
    self.assertNotEqual(one.tobytes(), og_scenes.background('poker').tobytes())

  def test_the_quiet_scene_keeps_only_a_hint_of_the_art(self):
    for key, look in og_scenes.LOOKS.items():
      plain = look.base((og_image.WIDTH, og_image.HEIGHT))
      loud = distance(plain, og_scenes.background(key))
      quiet = distance(plain, og_scenes.background(key, quiet=True))
      self.assertGreater(loud, 1, key)
      self.assertGreater(quiet, 0, key)
      self.assertLess(quiet, loud * 0.5, key)

  def test_the_art_leaves_the_left_for_the_words(self):
    # The left of the card, where the title and the numbers go, stays close
    # to the plain background; the right is where the scene is.
    for key, look in og_scenes.LOOKS.items():
      plain = look.base((og_image.WIDTH, og_image.HEIGHT))
      scene = og_scenes.background(key)
      left = (0, 0, look.room - 100, og_image.HEIGHT)
      right = (look.room + 40, 0, og_image.WIDTH, og_image.HEIGHT)
      self.assertLess(
        distance(plain.crop(left), scene.crop(left)),
        distance(plain.crop(right), scene.crop(right)),
        key,
      )

  def test_every_scene_has_its_tile_inside_the_card(self):
    self.assertEqual(set(og_scenes.TILES), set(og_scenes.LOOKS))
    for key in og_scenes.LOOKS:
      for wide in (136, 284):
        self.assertEqual(og_scenes.tile(key, wide, 136).size, (wide, 136), key)

  def test_the_agents_potato_is_whole_and_has_one_dead_pixel(self):
    self.assertEqual(len({len(row) for row in og_scenes.POTATO}), 1)
    self.assertEqual(''.join(og_scenes.POTATO).count('x'), 1)

  def test_every_race_on_a_banner_has_its_icon(self):
    for key, _colour in og_scenes.BANNERS:
      self.assertIsNotNone(races.get(key), key)
      self.assertEqual(og_scenes._race_icon(key, 40).size, (40, 40))


class CardsTest(unittest.TestCase):
  STATS = [('Βραδιές', '12'), ('Παίκτες', '9'), ('Τουρνουά', '4')]

  def test_a_club_card_on_its_scene(self):
    court = opened(og_image.render('Πόκερ', kicker='Club', stats=self.STATS))
    for key in og_scenes.LOOKS:
      card = opened(og_image.render('Πόκερ', kicker='Club', stats=self.STATS, theme=key))
      self.assertEqual(card.size, (og_image.WIDTH, og_image.HEIGHT), key)
      self.assertGreater(distance(card, court), 5, key)

  def test_all_the_clubs_on_one_card(self):
    plain = opened(og_image.render('Club'))
    for count in (5, 7, 9):
      keys = (list(og_scenes.LOOKS) * 2)[:count]
      card = opened(og_image.render('Club', tiles=keys))
      self.assertGreater(distance(card, plain), 5, count)

  def test_the_clubs_around_the_potato(self):
    plain = opened(og_image.render('Club'))
    for count in (5, 7, 8, 9):
      keys = (list(og_scenes.LOOKS) * 2)[:count]
      card = opened(og_image.render('Club', around=keys))
      self.assertGreater(distance(card, plain), 5, count)

  def test_faces_on_a_card(self):
    plain = opened(og_image.render('Club'))
    for count in (1, 2, 5, 9, 12, 17):
      faces = [dict(name='Alice', photo=None)] * count
      card = opened(og_image.render('Club', faces=faces))
      box = ImageChops.difference(card.convert('RGB'), plain.convert('RGB')).getbbox()
      self.assertGreaterEqual(box[0], 550, count)

  def test_the_numbers_stop_where_the_art_starts(self):
    many = [('Ημιμαραθώνιος', '1:34:07')] * 6
    for key, look in og_scenes.LOOKS.items():
      bare = opened(og_image.render('Τίτλος', theme=key))
      full = opened(og_image.render('Τίτλος', stats=many, theme=key))
      row = (0, og_image.HEIGHT - 180, og_image.WIDTH, og_image.HEIGHT - 70)
      changed = ImageChops.difference(bare.crop(row).convert('RGB'), full.crop(row).convert('RGB'))
      self.assertLessEqual(changed.getbbox()[2], look.room, key)

  def test_a_font_has_the_size_that_it_was_asked_for(self):
    """Whatever was drawn before it. The rows of a card go by it, and there is no half pixel."""
    for sizes in ((33.0, 33), (35, 35.0)):
      for size in sizes:
        self.assertIs(type(og_image._font('bold', size).size), type(size))

  def test_a_member_card_takes_the_look_of_a_club(self):
    court = opened(og_image.player_card('Dora Georgiou', kicker='Μέλος', icons=['chess']))
    for key in og_scenes.LOOKS:
      card = opened(
        og_image.player_card('Dora Georgiou', kicker='Club', icons=['chess'], theme=key)
      )
      self.assertEqual(card.size, (og_image.WIDTH, og_image.HEIGHT), key)
      self.assertGreater(distance(card, court), 5, key)

  def test_a_tennis_card_shows_the_other_clubs_small_by_the_kicker(self):
    form = [(True, '2-1'), (False, '0-2')]
    stats = [('Elo', '1.642')]
    plain = opened(og_image.player_card('Alice', kicker='Παίκτης', stats=stats, form=form))
    icons = opened(
      og_image.player_card(
        'Alice', kicker='Παίκτης', stats=stats, form=form, icons=['poker', 'chess']
      )
    )
    changed = ImageChops.difference(plain.convert('RGB'), icons.convert('RGB')).getbbox()
    # Only the header changed, to the left of the kicker.
    self.assertIsNotNone(changed)
    self.assertLess(changed[3], 110)
    self.assertGreater(changed[0], og_image.WIDTH // 2)

  def test_a_podium_on_the_chess_board(self):
    podium = [dict(name='Alice', line='Elo 1.612'), dict(name='Bob', line='Elo 1.540')]
    court = opened(og_image.podium_card('Σκάκι', podium, kicker='Club'))
    board = opened(og_image.podium_card('Σκάκι', podium, kicker='Club', theme='chess'))
    self.assertGreater(distance(board, court), 5)


class RoutesTest(unittest.TestCase):
  """The card of every route, made-up ones in the middle of the sea."""

  BOX = (36, 18, 37, 19)

  def draw(self, *routes, colour=(255, 0, 0), strength=1, box=BOX, **words):
    layers = [(iter(routes), colour, strength)]
    return og_image.routes_card(layers, box, **{'name': 'Alice', 'big': '1.234', **words})

  def card(self, *routes, **more):
    return opened(self.draw(*routes, **more)).convert('RGB')

  def test_a_route_is_where_it_was_run(self):
    empty = self.card()
    self.assertEqual(empty.size, (og_image.WIDTH, og_image.HEIGHT))
    changed = lambda *route: ImageChops.difference(self.card(route), empty).getbbox()
    north = changed((36.9, 18.5), (36.9, 18.9))
    south = changed((36.1, 18.5), (36.1, 18.9))
    west = changed((36.1, 18.1), (36.9, 18.1))
    self.assertLess(north[3], south[1])
    self.assertLess(west[2], north[0])

  def test_each_layer_on_a_map_of_its_own(self):
    route = [(36.1, 18.1), (36.9, 18.9), (36.2, 18.9)]
    far = [(lat + 20, lon - 9) for lat, lon in route]
    draw = lambda *layers: opened(og_image.routes_card(layers, None, name='Alice', big='1.234'))
    first, second = ([route], (255, 0, 0), 1), ([far], (0, 255, 0), 1)
    both, one = draw(first, second).convert('RGB'), draw(first).convert('RGB')
    red, _green, _blue = both.split()
    middle = og_image.HEIGHT // 2
    bright = lambda part: part.point(lambda v: 255 * (v > 200)).getbbox()
    right = 690, 0, og_image.WIDTH
    top, bottom = red.crop((*right, middle)), red.crop((right[0], middle, right[2], 630))
    self.assertIsNotNone(bright(top))
    self.assertIsNone(bright(bottom))
    self.assertIsNotNone(bright(both.split()[1].crop((right[0], middle, right[2], 630))))
    # Alone it takes all of the room.
    self.assertGreater(bright(one.split()[0].crop((*right, 630)))[3], middle)

  def test_it_is_brighter_where_many_of_them_pass(self):
    empty, route = self.card(), [(36.1, 18.1), (36.9, 18.9)]
    one = distance(self.card(route, strength=0.2), empty)
    four = distance(self.card(*[route] * 4, strength=0.2), empty)
    self.assertGreater(one, 0)
    self.assertGreater(four, one * 2)

  def test_every_layer_has_its_colour(self):
    empty, route = self.card(), [(36.1, 18.1), (36.9, 18.9)]
    for index, colour in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 255)]):
      light = ImageStat.Stat(ImageChops.difference(self.card(route, colour=colour), empty)).mean
      self.assertEqual([value > 0 for value in light], [index == at for at in range(3)])

  def test_routes_with_nothing_to_show(self):
    far, spot = [(50, 5), (50.1, 5.1)], [(36.5, 18.5)]
    self.assertEqual(distance(self.card([], spot, far), self.card()), 0)
    # Somebody who never left the spot has a box of no size.
    self.card(spot * 2, box=(36.5, 18.5, 36.5, 18.5))

  def test_long_words_stay_off_the_map(self):
    short = self.card(name='A', big='1', unit='χλμ.', line='1')
    for words in ({'name': 'Dora Georgiou ' * 6}, {'big': '1.234.567.890'}, {'line': '1 ' * 60}):
      long = self.card(**{'name': 'A', 'big': '1', 'unit': 'χλμ.', 'line': '1', **words})
      self.assertLess(ImageChops.difference(long, short).getbbox()[2], 760, words)

  def test_it_is_small_enough_for_a_chat(self):
    # WhatsApp shows no picture of 600 KB or more.
    dice = random.Random(42195)
    routes = []
    for _ in range(800):
      route = [(36.5, 18.5)]
      for _ in range(40):
        lat, lon = route[-1]
        route.append((lat + dice.uniform(-0.03, 0.03), lon + dice.uniform(-0.03, 0.03)))
      routes.append(route)
    size = len(self.draw(*routes, colour=(247, 103, 7), strength=0.13))
    self.assertLess(size, 600 * 1000)


if __name__ == '__main__':
  unittest.main()
