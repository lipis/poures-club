"""What the family gets the first time in: the tour of the house (main/family_tour.py)
and the picture their invitation shows in a chat (main/family_card.py)."""

import io
import os
import re
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

from PIL import Image  # noqa: E402

import family_card  # noqa: E402
import family_clock  # noqa: E402
import family_tour  # noqa: E402
import i18n  # noqa: E402

ALL = [slide.art for slide in family_tour.FOR_ALL]


def arts(there, small=False):
  return [slide.art for slide in family_tour.slides(there, small)]


class FamilyTourTest(unittest.TestCase):
  def test_only_what_there_is_something_to_show_in(self):
    self.assertEqual(arts({'end', 'hello'}), ['hello', 'end'])
    self.assertEqual(arts({'end', 'photos', 'house', 'hello'}), ['hello', 'house', 'photos', 'end'])

  def test_the_toys_are_for_those_nobody_calls(self):
    rest = set(ALL) - {'called'}
    self.assertIn('toys', arts(rest))
    self.assertNotIn('toys', arts(rest | {'called'}))
    # A small one has their own already.
    self.assertNotIn('toys', arts(rest, small=True))

  def test_the_small_ones_hear_it_their_way(self):
    for_all = {slide.art: slide for slide in family_tour.slides(set(ALL), small=False)}
    for slide in family_tour.slides(set(ALL), small=True):
      told = (slide.title, slide.text)
      if slide.art in family_tour.FOR_SMALL:
        self.assertEqual(told, family_tour.FOR_SMALL[slide.art])
        self.assertNotEqual(told, (for_all[slide.art].title, for_all[slide.art].text))
      self.assertEqual(slide.look, for_all[slide.art].look)
    self.assertEqual(set(family_tour.FOR_SMALL) - set(ALL), set())

  def test_the_parents_and_whoever_adds_photos_hear_what_is_theirs_to_do(self):
    told = lambda **who: {
      slide.art: (slide.title, slide.text) for slide in family_tour.slides(set(ALL), False, **who)
    }
    plain, parent, adds = told(), told(parent=True), told(adds=True)
    self.assertEqual({art for art in plain if plain[art] != parent[art]}, {'room'})
    self.assertEqual(parent['room'], family_tour.FOR_PARENTS)
    self.assertEqual({art for art in plain if plain[art] != adds[art]}, {'photos'})

  def test_every_word_has_its_english_and_only_blanks_that_are_filled(self):
    told = [(slide.title, slide.text) for slide in family_tour.FOR_ALL]
    told += [*family_tour.FOR_SMALL.values(), family_tour.FOR_PARENTS, (family_tour.FOR_ADDING,)]
    for text in [text for pair in told for text in pair]:
      self.assertIn(text, i18n.EN)
      self.assertEqual(set(re.findall(r'\{(\w+)\}', text)) - {'name', 'keeper', 'founded'}, set())

  def test_every_slide_has_its_picture_and_its_wall(self):
    with open(os.path.join(MAIN, 'templates', 'family_tour.html'), encoding='utf-8') as template:
      drawn = set(re.findall(r"slide\.art == '(\w+)'", template.read()))
    self.assertEqual(drawn, set(ALL))
    walls = set(family_clock.LOOKS.values()) | {toy.look for toy in family_clock.TOYS} | {''}
    self.assertEqual({slide.look for slide in family_tour.FOR_ALL} - walls, set())


class FamilyCardTest(unittest.TestCase):
  def draw(self, name, look=''):
    data = family_card.draw(name, look)
    self.assertLess(len(data), 300 * 1024)  # WhatsApp shows nothing much bigger
    image = Image.open(io.BytesIO(data))
    self.assertEqual((image.format, image.size), ('JPEG', family_card.SIZE))
    return image.convert('L')

  def test_every_name_is_written_on_the_envelope(self):
    names = ('Ό', 'Μαρία', 'Ζαχαροπλαστείο', 'Παππούς Χαράλαμπος', 'W' * 30, 'Θεία 💌 Ρένα')
    for look, name in [(look, name) for look in family_card.PAINTS for name in names]:
      with self.subTest(name, look=look):
        blank, image = self.draw('', look), self.draw(name, look)
        self.assertNotEqual(image.tobytes(), blank.tobytes())
        # Never over the stripes around the envelope.
        for box in ((0, 0, 125, 630), (1075, 0, 1200, 630), (0, 545, 1200, 630)):
          self.assertEqual(image.crop(box).tobytes(), blank.crop(box).tobytes(), box)

  def test_a_long_name_goes_in_two_lines(self):
    self.assertEqual(family_card._lines('Θεία Ρένα'), ['Θεία Ρένα'])
    self.assertEqual(family_card._lines('Παππούς Χαράλαμπος'), ['Παππούς', 'Χαράλαμπος'])
    self.assertEqual(family_card._lines('Ζαχαροπλαστείο'), ['Ζαχαροπλαστείο'])


if __name__ == '__main__':
  unittest.main()
