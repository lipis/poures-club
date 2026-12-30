"""The stories of a band for its own Instagram (band_story.py): each kind with short words and
with long ones, in a language that needs its accents, and with the name of the band painted or
not."""

from datetime import date
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image  # noqa: E402
from PIL import ImageChops  # noqa: E402
from PIL import ImageDraw  # noqa: E402
from PIL import ImageStat  # noqa: E402

import band_story as story  # noqa: E402

# Two bars with a hole in the first, as an outline of a name has them.
PAINTED = {
  'path': 'M0 0L40 0L40 20L0 20ZM10 5L30 5L30 15L10 15ZM60,0 L100,0 L100,20 L60,20z',
  'width': 100,
  'height': 20,
}
BAND = {'band': 'The Örkestra', 'lettering': PAINTED, 'at': 'the_orkestra'}
CURVED = BAND | {'lettering': PAINTED | {'path': 'M0 0C1 2 3 4 5 6Z'}}
BARS = [0, 0.5, 1] * 18
LONG = 'Ένα πολύ μεγάλο όνομα που δεν τελειώνει, για μια νύχτα που δεν τελείωσε ποτέ'
WORD = 'Αντικωνσταντινουπολιτάνικο' * 2


def photo(colour=(30, 160, 90), size=(1200, 800)):
  out = io.BytesIO()
  Image.new('RGB', size, colour).save(out, 'JPEG')
  return out.getvalue()


def opened(data):
  image = Image.open(io.BytesIO(data))
  image.load()
  return image


def differs(one, other, box):
  """How much two pictures differ there, 0 for not at all."""
  parts = [image.convert('RGB').crop(box) for image in (one, other)]
  return max(ImageStat.Stat(ImageChops.difference(*parts)).mean)


KINDS = {
  'concert': lambda band, words, cover: story.concert(
    band, 'pub', words, 'A cappella', 'Σάββατο 14 Μαρτίου', ''
  ),
  'festival': lambda band, words, cover: story.concert(
    band, 'festival', words, 'Φεστιβάλ', 'Απόψε', ''
  ),
  'plan': lambda band, words, cover: story.concert(
    band, 'stadium', words, 'Σε άλλο σύμπαν', '', words
  ),
  'song': lambda band, words, cover: story.song(
    band, words, 'NOW PLAYING', 'Poures TV', BARS, cover
  ),
  'show': lambda band, words, cover: story.show(band, words, 'Ημίχρονο', 'Poures TV'),
  'board': lambda band, words, cover: story.board(band, words, 'Bob'),
  'record': lambda band, words, cover: story.flyer(
    band, 'record', '2020', words, words, '', cover or photo()
  ),
  'story': lambda band, words, cover: story.flyer(
    band, 'story', '2016', words, words * 3, 'A magazine', cover
  ),
  'own': lambda band, words, cover: story.flyer(band, 'own', '', words, '', '', cover),
}


class BandStoryTest(unittest.TestCase):
  def test_every_kind_with_any_words(self):
    for kind, draw in KINDS.items():
      for words in ('Ω', LONG, WORD, 'Ж 中 🥔'):
        for cover in (None, photo(size=(300, 900))):
          with self.subTest(kind, words=words, cover=bool(cover)):
            data = draw(BAND, words, cover)
            image = opened(data)
            self.assertEqual((image.format, image.size), ('JPEG', (1080, 1920)))
            self.assertLess(len(data), 900_000)

  def test_whom_to_follow_is_part_of_each(self):
    """Another name on Instagram, and nothing else, is another picture."""
    for kind, draw in KINDS.items():
      with self.subTest(kind):
        one, other = (opened(draw(BAND | {'at': at}, 'Ω', None)) for at in ('one', 'xylophone'))
        self.assertGreater(differs(one, other, (0, 1000, 1080, 1700)), 0.05)
        self.assertLess(differs(one, other, (0, 0, 1080, 1000)), 0.05)

  def test_the_t_shirt_of_the_tour(self):
    """Of whoever was there, on a wall that says who played and whom to follow."""
    nights = [(date(2027, 7, 10), 'The cellar')]
    drawn = {}
    for name, band in (
      ('painted', BAND),
      ('written', CURVED),
      ('long', BAND | {'band': LONG, 'lettering': PAINTED | {'path': ''}, 'at': 'a' * 30}),
      ('nobody', BAND | {'at': ''}),
    ):
      with self.subTest(name):
        data = story.shirt(band, 'Αλίκη', nights)
        drawn[name] = opened(data)
        self.assertEqual((drawn[name].format, drawn[name].size), ('JPEG', (1080, 1920)))
        self.assertLess(len(data), 900_000)
    # Without a name on Instagram the brick next to the hanger is a brick, and nothing else is
    # another one.
    one, other = drawn['painted'], drawn['nobody']
    self.assertGreater(differs(one, other, (700, 480, 1060, 580)), 5)
    for box in ((0, 0, 1080, 460), (0, 460, 680, 1920), (680, 600, 1080, 1920)):
      self.assertLess(differs(one, other, box), 0.05)

  def test_the_name_of_the_band(self):
    """As they paint it, with its holes, or in the letters of a headline when its outline has
    curves."""
    painted = story._name(BAND, 500)
    self.assertEqual(painted.size, (500, 100))
    lit = lambda x, y: painted.getpixel((x, y)) > 128
    self.assertEqual([lit(20, 50), lit(100, 50), lit(250, 50), lit(400, 50)], [1, 0, 0, 1])
    for band in (CURVED, BAND | {'lettering': PAINTED | {'path': 'M0 0L9.5,-2z'}}):
      written = story._name(band, 500)
      self.assertLessEqual(written.width, 500)
      self.assertGreater(written.width, 300)
      self.assertEqual(opened(KINDS['own'](band, 'Ω', None)).size, (1080, 1920))

  def test_no_word_is_left_alone(self):
    draw = ImageDraw.Draw(Image.new('L', (1, 1)))
    font, lines = story._set(draw, 'Στην παραλία, δίπλα στο κύμα', 'hand', (84, 46), 700, 2)
    long = [draw.textlength(line, font) for line in lines]
    self.assertEqual(len(lines), 2)
    self.assertGreater(min(long), 0.45 * max(long))
    # Whatever doesn't fit at all is cut, and stays inside.
    font, lines = story._set(draw, WORD + ' ' + LONG * 3, 'news', (130, 60), 700, 3)
    self.assertEqual(len(lines), 3)
    for line in lines:
      self.assertLessEqual(draw.textlength(line, font), 701)

  def test_what_was_drawn_once(self):
    for name, size in (
      *((name, (1080, 1920)) for name in ('pub', 'festival', 'stadium', 'halftime', 'board')),
      *((name + '-plan', (1080, 1920)) for name in story.STAGES),
    ):
      with self.subTest(name):
        self.assertEqual(story._drawing(name).size, size)


if __name__ == '__main__':
  unittest.main()
