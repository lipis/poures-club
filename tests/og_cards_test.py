"""The share images of the pages with a look of their own (main/og_cards.py), also with
more on them than there usually is."""

import io
import os
import sys
from types import SimpleNamespace
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image, ImageChops, ImageDraw

import family_clock
import flags
import flow
import og_cards
import og_image
import summits
import tennis_profile
from summit_samples import SAMPLES

LONG = 'Κωνσταντίνος-Αλέξανδρος Παπαχατζηκωνσταντίνου'
BRAND = 'Poures Club'


def photo(size=(600, 800)):
  out = io.BytesIO()
  Image.new('RGB', size, (18, 184, 134)).save(out, 'JPEG')
  return out.getvalue()


def spot(name, lat, lon):
  return SimpleNamespace(name=name, lat=lat, lon=lon, founding=False)


class CardsTest(unittest.TestCase):
  def opened(self, data):
    self.assertLess(len(data), 600 * 1024)  # else WhatsApp shows no picture
    img = Image.open(io.BytesIO(data))
    self.assertEqual((img.format, img.mode, img.size), ('JPEG', 'RGB', og_cards.SIZE))
    return img

  def changed(self, one, two):
    """The part where two of them differ, but for the noise of a JPEG."""
    apart = ImageChops.difference(self.opened(one), self.opened(two)).convert('L')
    return apart.point(lambda v: 255 * (v > 24)).getbbox()

  def test_those_that_are_always_the_same(self):
    for name in ('bus', 'band'):
      self.opened(og_cards.drawing(name))
    self.opened(og_cards.teapot_card('Μόνο τσάι.', BRAND))
    self.opened(og_cards.eggs_card('Μην το πεις πουθενά.', BRAND))
    self.opened(og_cards.privacy_card('Απόρρητο και όροι', 'Για πλάκα.', BRAND))
    self.opened(og_cards.tv_card('Poures TV', 'Όλη μέρα.', BRAND))
    self.opened(og_cards.day_lewis_card('Daniel Day-Lewis', 'Cut!', BRAND))

  def test_an_invitation_sealed_and_open(self):
    sealed = lambda title='.', lights=True: og_cards.sealed_card(title, 'Σσσ.', lights)
    night = lambda name='.', lights=True: og_cards.night_card(name, 'Με πρόσκληση', 'Σσσ.', lights)
    for card in (sealed, night):
      # The lights hang over the envelope: no words there.
      self.assertLess(self.changed(card(), card(lights=False))[3], 170)
    left, top, right, bottom = self.changed(sealed(), sealed('Έχεις πρόσκληση'))
    self.assertTrue(290 < left < right < 920 and 430 < top < bottom < 530)
    # Any name stays on its card, over the seal.
    for name in ('Πόκα', 'PSOP 2026 Main Event', LONG):
      left, top, right, bottom = self.changed(night(), night(name))
      self.assertTrue(310 < left < right < 890 and 190 < top < bottom < 360, name)

  def test_the_family_has_a_floor_for_each_generation(self):
    looks = list(family_clock.LOOKS.values())
    self.assertEqual(set(looks), set(og_cards.FLOORS))
    draw = lambda floors: og_cards.family_card('Η οικογένεια', 'Εδώ.', floors, BRAND)
    lonely = draw([('radio', [(None, 'Alice')])])
    for some in (looks, looks[1:], looks[2:3]):
      for many in (1, 5, 16):
        house = draw([(look, [(photo(), LONG)] * many) for look in some])
        # It never comes near the words.
        self.assertGreater(self.changed(lonely, house)[0], 560)

  def test_the_map_of_the_summits(self):
    draw = lambda chart: og_cards.summits_card('Summits', 'The Boys', 'Μέχρι σήμερα.', chart, BRAND)
    empty = draw(None)
    chart_of = lambda rows: summits.chart(rows, [row.name for row in rows])
    alone, near = spot('Alone', 38.2, 22.9), spot(LONG, 38.21, 22.91)
    for rows in (SAMPLES, [alone], [alone, near], [near] * 9, [spot('Far', 69.6, 18.9), alone]):
      self.assertGreater(self.changed(empty, draw(chart_of(rows)))[0], og_cards.MAP - 20)

  def test_the_names_on_the_map_dont_fall_on_one_another(self):
    draw = ImageDraw.Draw(Image.new('RGB', og_cards.SIZE))
    font = og_image._font('bold', 22)
    spots = [(700 + 37 * (n % 9), 60 + 31 * n, 'Summit %d' % n, 'right') for n in range(18)]
    spots += [(1190, 300, 'The edge', 'right'), (900, 4, 'The top', 'top')]
    named = og_cards._named(draw, spots, font)
    self.assertGreater(len(named), 10)
    boxes = [draw.textbbox((x, y), name, font, anchor) for x, y, name, anchor in named]
    for n, (left, top, right, bottom) in enumerate(boxes):
      self.assertTrue(og_cards.MAP < left and right < 1200 and 0 < top and bottom < 630)
      for other in boxes[n + 1 :]:
        over = left < other[2] and other[0] < right and top < other[3] and other[1] < bottom
        self.assertFalse(over, (named[n], other))

  def test_a_summit(self):
    draw = lambda name='Vienna', year=2024, people=(), picture=None: og_cards.summit_card(
      name, 'Άνοιξη 2024', 'By the river', picture, year, people, BRAND
    )
    self.assertEqual(len({draw(year=year) for year in range(2020, 2025)}), 5)
    self.assertEqual(draw(year=2020), draw(year=2025))
    everybody = [(photo((90, 90)), 'Alice'), (None, LONG)] * 20
    for picture in (None, photo((2000, 1300)), photo((300, 2000))):
      self.opened(draw(LONG, 2024, everybody, picture))
      self.assertNotEqual(draw(picture=picture), draw(picture=picture, people=everybody))

  def test_the_marathons(self):
    races = [(str(2020 + n), '3:%02d:11' % n) for n in range(7)]
    draw = lambda races, days, picture: og_cards.rafters_card(
      LONG, '42.195', '2020–2026', races, LONG, days, 'μέρες χωρίς', picture, (None, LONG), BRAND
    )
    for picture in (None, photo(), photo((900, 300))):
      for some in (races[:1], races[:3], races):
        self.opened(draw(some, '12.345', picture))
      # Only the last ones hang there.
      self.assertEqual(draw(races, '7', picture), draw(races[-4:], '7', picture))

  def test_the_river(self):
    draw = lambda people, title='Το ποτάμι', line='Όλοι μαζί.': og_cards.flow_card(
      title, line, flow.outlines(people), flow.trees(people), BRAND
    )
    crew = [
      flow.Person(n, [(flow.HOUR * (n + 1) * m, 0) for m in range(1, 1 + flow.MONTHS)], None)
      for n in range(17)
    ]
    for people in (crew[:1], crew[:4], crew):
      self.opened(draw(people))
      self.opened(draw(people, LONG, LONG + ' ' + LONG))
    # Everybody has their own place in it.
    self.assertIsNotNone(self.changed(draw(crew[:4]), draw(crew[:5])))

  def test_the_champion(self):
    for name, days in (('Al', '1'), (LONG, '12.345')):
      for picture in (None, photo((512, 512))):
        self.opened(og_cards.champ_card(name, 'No. 1', days, 'μέρες στην κορυφή', picture, BRAND))

  def test_the_table(self):
    for name in ('Al', LONG):
      self.opened(og_cards.foodie_card(name, 'Το τραπέζι στρώνεται.', BRAND))

  def test_somebody_at_the_decks(self):
    draw = lambda name='.', flag='es': og_cards.dj_card(name, flag)
    # Any name is in the lamps of the wall and on the booth, and all of it is in the picture.
    for name in ('DJ', 'Ο Κάποιος', 'Konstantinos Maximilianos', 'W' * 24, LONG):
      left, top, right, bottom = self.changed(draw(), draw(name))
      self.assertTrue(10 < left < right < 1190 and top < 80 and 400 < bottom < 483, name)
    # A flag is only on the booth.
    x, y, to_x, to_y = og_cards.BOOTH
    for flag in ('gr', 'poures', 'gb-wls'):
      left, top, right, bottom = self.changed(draw(), draw(flag=flag))
      self.assertTrue(x < left < right < to_x and y < top < bottom < to_y, flag)

  def test_somebody_with_a_radio(self):
    draw = lambda name='.', music=(), dots=None: og_cards.radio_card(name, list(music), dots)
    # Any name is behind the radio, on one line or on two, and all of it is in the picture.
    for name in ('DJ', 'Ο Κάποιος', 'Konstantinos Maximilianos', 'W' * 24, LONG):
      left, top, right, bottom = self.changed(draw(), draw(name))
      self.assertTrue(40 < left < right < 1160 and 20 < top < bottom < 240, name)
    # A photo is only in the speaker, and the music only on the front of it.
    x, y, side, _count = og_cards.SPEAKER
    for light in (0, 255):
      out = io.BytesIO()
      Image.new('L', (96, 64), light).save(out, 'PNG')
      left, top, right, bottom = self.changed(draw(), draw(dots=out.getvalue()))
      self.assertTrue(x - 2 < left < right < x + side + 2 and y - 2 < top < bottom < y + side + 2)
    for music in (['Funk'], ['Funk', 'Ελληνικά'], ['W' * 16, 'Drum and bass']):
      left, top, right, bottom = self.changed(draw(), draw(music=music))
      self.assertTrue(620 < left < right < 806 and 466 < top < bottom < 548, music)

  def test_the_contract_of_a_team(self):
    draw = lambda people, name='', signed='': og_cards.contract_card(
      LONG, 'Συμβόλαιο', LONG, people, name, signed, BRAND
    )
    nobody = draw([])
    for signed in ('', 'Kenji', LONG):
      alone = draw([(photo(), 'Kenji', 'np')], LONG, signed)
      self.assertTrue(self.changed(nobody, alone))
    everybody = [(None if n % 2 else photo(), LONG, 'gb-sct' if n else '') for n in range(9)]
    for some in (everybody[:2], everybody[:3], everybody[:6]):
      self.opened(draw(some))
    # The paper takes six of them.
    self.assertEqual(draw(everybody), draw(everybody[:6]))
    # Many roles in one go stay to the left of it.
    left, _, right, _ = self.changed(
      nobody, og_cards.contract_card(LONG, LONG * 3, LONG, [], '', '', BRAND)
    )
    self.assertTrue(80 <= left < right < 700)

  def test_the_folder_of_every_contract(self):
    # Only the word on its label is of a language, and the label is all that it needs.
    empty = og_cards.folder_card('', BRAND)
    for word in ('Για:', 'For:', 'Para:', 'Til:', 'Для:', LONG):
      left, top, right, bottom = self.changed(empty, og_cards.folder_card(word, BRAND))
      self.assertTrue(360 < left < right < 590 and 400 < top < bottom < 530, word)

  def test_the_words_of_a_scene_stay_out_of_its_drawing(self):
    for name, scene in og_cards.SCENES.items():
      kicker = LONG if scene.palette.accent else ''
      empty = og_cards.scene_card(name, '.', '', '', BRAND)
      for title, line in (('Poures', LONG * 9), (LONG, ' '.join([LONG] * 9)), ('Η ομάδα ' * 9, '')):
        full = og_cards.scene_card(name, title, kicker, line, BRAND)
        left, top, right, bottom = self.changed(empty, full)
        self.assertTrue(70 < left < right <= 84 + scene.width, (name, title, right))
        self.assertTrue(130 < top < bottom < 610, (name, title, top, bottom))

  def test_the_contract_that_waits_for_somebody(self):
    words = {'title': 'Προσλαμβάνουμε', 'here': 'Εσύ;', 'boss': 'Al'}

    def draw(**more):
      title, here, boss = {**words, **more}.values()
      return og_cards.hired_card(title, 'Ψάχνουμε κόσμο.', 'Συμβόλαιο', here, boss, BRAND)

    # The paper has the right half to itself, and the words the left one.
    for more in ({'boss': LONG}, {'boss': ''}, {'here': LONG}):
      self.assertGreater(self.changed(draw(), draw(**more))[0], 640, more)
    left, _, right, _ = self.changed(draw(), draw(title=LONG * 2))
    self.assertTrue(80 <= left < right < 700)

  def test_the_postcards_of_the_finals(self):
    draw = lambda people, line='Κλήρωση: Σάββατο 2 Ιανουαρίου στις 21:00': og_cards.finals_card(
      'Poures Finals 2026', line, people, BRAND
    )
    camps = [camp.key for camp in tennis_profile.CAMPS]
    crew = [
      (None if n % 2 else photo(), LONG if n % 3 else 'Kei', camps[n % len(camps)], 'gb-sct')
      for n in range(8)
    ]
    # Two are left after the groups, and at the start there are four or eight of them.
    for many in (1, 2, 3, 4, 8):
      self.opened(draw(crew[:many]))
    self.opened(draw(crew[:4], LONG * 2))
    # Somewhere else, or with another flag, it is another picture.
    one = [(None, 'Kei', 'city', 'poures')]
    self.assertTrue(self.changed(draw(one), draw([(None, 'Kei', 'couch', 'poures')])))
    self.assertTrue(self.changed(draw(one), draw([(None, 'Kei', 'city', 'jp')])))

  def test_every_flag_is_there_to_draw(self):
    with zipfile.ZipFile(os.path.join(og_image.ASSETS, 'flags.zip')) as kept:
      self.assertEqual(set(kept.namelist()), {key + '.webp' for key, _ in flags.WORLD})


if __name__ == '__main__':
  unittest.main()
