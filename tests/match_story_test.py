"""The story picture of a match (main/match_story.py): with photos and words from the two of
them or with neither, and with more on it than there usually is."""

import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image, ImageChops, ImageDraw

import headlines
import i18n
import match_story
import og_image

LONG = 'Κωνσταντίνος-Αλέξανδρος'
PINK, TEAL, GRAPE = (230, 73, 128), (12, 166, 120), (174, 62, 201)
TV = [(6, 4), (3, 6), (7, 5)]


def photo(colour, size=(1200, 800)):
  out = io.BytesIO()
  Image.new('RGB', size, colour).save(out, 'JPEG')
  return out.getvalue()


def quote(name, answer='«Ο ήλιος. Και το δεξί μου.»', question='Τι πήγε στραβά;'):
  return dict(name=name, question=question, answer=answer, photo=None)


def draw(names=('Alice', 'Bob'), score=(2, 1), **more):
  """The picture, and whatever else of story() a test wants on it."""
  far, near = (
    dict(name=name, line='#%d · Elo +19' % (side + 1), won=score[side] > score[1 - side])
    for side, name in enumerate(names)
  )
  parts = dict(
    headline='Alice παίρνει το αίμα πίσω',
    star='Alice',
    surface='hard',
    strip=['Φύλλο 512', '28 Δεκεμβρίου 2026', 'Σκληρό', 'Τιμή: ένα μπαλάκι'],
    rivalry='Μεταξύ τους 5–3 σετ',
    press='Συνέντευξη Τύπου',
    brand='Poures Club',
    link='poures.club',
  )
  data = match_story.story(far, near, score, **{**parts, **more})
  img = Image.open(io.BytesIO(data))
  assert (img.format, img.mode, img.size) == ('JPEG', 'RGB', (1080, 1920))
  return img


def share(img, colour):
  """How much of the picture is of that colour, but for the noise of a JPEG."""
  apart = ImageChops.difference(img, Image.new('RGB', img.size, colour)).split()
  most = ImageChops.lighter(ImageChops.lighter(apart[0], apart[1]), apart[2])
  return sum(most.histogram()[:12]) / (img.width * img.height)


class MatchStoryTest(unittest.TestCase):
  def changed(self, one, two):
    """The part where two of them differ."""
    apart = ImageChops.difference(one, two).convert('L')
    return apart.point(lambda v: 255 * (v > 28)).getbbox()

  def test_the_photos_are_on_it(self):
    self.assertEqual(share(draw(), PINK), 0)
    lying, standing = photo(PINK), photo(TEAL, (800, 1200))
    for photos, least in (
      ([lying], [0.12]),
      ([standing], [0, 0.12]),
      ([lying, standing], [0.05, 0.05]),
      ([lying, standing, photo(GRAPE)], [0.025, 0.025, 0.025]),
      ([photo(PINK, (3000, 300))], [0.02]),
      ([photo(PINK, (300, 3000))], [0.05]),
    ):
      # As much of them with a press conference under them, if a bit smaller.
      for quotes, less in (((), 1), ([quote('Alice'), quote('Bob')], 0.6)):
        img = draw(photos=photos, quotes=quotes, credit='Φωτογραφία: Bob')
        for colour, part in zip((PINK, TEAL, GRAPE), least):
          self.assertGreaterEqual(share(img, colour), part * less, (len(photos), len(quotes)))

  def test_without_a_photo_the_two_of_them_are_big(self):
    faces = lambda img: [share(img, colour) for colour in (PINK, TEAL)]
    sides = dict(photo=photo(PINK, (400, 400))), dict(photo=photo(TEAL, (400, 400)))
    players = [dict(name='Alice', won=True, **sides[0]), dict(name='Bob', **sides[1])]
    more = dict(headline='Ένα σετ, και σπίτια μας', brand='Poures Club')
    for quotes in ([], [quote('Alice')]):
      data = match_story.story(*players, (1, 0), quotes=quotes, **more)
      for part in faces(Image.open(io.BytesIO(data))):
        self.assertGreater(part, 0.025)

  def test_everything_is_on_the_page(self):
    # Instagram covers what is over and under it, and cuts a post there.
    top, bottom = match_story.TOP, match_story.BOTTOM
    self.assertLessEqual(bottom - top, match_story.WIDTH * 5 / 4)
    word = 'Μακρύτερη'
    speech = '«%s»' % ' '.join([word] * 11)
    for one, others in (
      (
        {},
        (
          dict(names=(LONG, LONG)),
          dict(headline=' '.join([word] * 8)),
          dict(comment=' '.join([word] * 40)),
          dict(comment=word * 12),
          dict(sets=TV),
          dict(score=(1, 1), star=''),
          dict(rivalry=' '.join([word] * 3)),
        ),
      ),
      (
        dict(photos=[photo(PINK)], quotes=[quote('Alice'), quote('Bob')], credit='Bob'),
        (
          dict(names=(LONG, LONG)),
          dict(quotes=[quote(LONG, speech, word * 5), quote('Bob', speech, word * 5)]),
          dict(quotes=[quote('Alice', '«%s»' % (word * 11)), quote('Bob')]),
          dict(quotes=[quote('Alice', speech)]),
          dict(credit=', '.join([LONG] * 3)),
          dict(photos=[photo(PINK)] * 3, sets=TV),
        ),
      ),
    ):
      plain = draw(**one)
      for other in others:
        box = self.changed(plain, draw(**{**one, **other}))
        self.assertTrue(top < box[1] and box[3] < bottom, (box, other))
        self.assertTrue(40 < box[0] and box[2] < match_story.WIDTH - 40, (box, other))

  def test_a_match_of_a_slam_is_a_night_session(self):
    corner = lambda img: img.crop((0, 0, 200, 200)).resize((1, 1)).getpixel((0, 0))
    slam = dict(name='Poures Open', round='Τελικός')
    for surface, (inside, _around) in match_story.SURFACES.items():
      day, night = draw(surface=surface), draw(surface=surface, slam=slam, champion='Πρωταθλητής')
      for seen, meant in zip(corner(day), inside):
        self.assertAlmostEqual(seen, meant, delta=12)
      self.assertLess(sum(corner(night)), sum(corner(day)) / 2)
      # The name of whoever won is in gold there, and not in the green of the ball.
      self.assertGreater(share(day, match_story.LIME), share(night, match_story.LIME) + 0.01)
      self.assertGreater(share(night, match_story.GOLD), share(day, match_story.GOLD) + 0.01)

  def test_every_headline_fits_in_every_language(self):
    pen = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    for lang in i18n.LANGUAGES:
      for lines in headlines.LINES.values():
        for line in lines:
          said = line if lang == 'el' else i18n.WORDS[lang][line]
          for names in (('Alice', 'Bob'), (headlines.short(LONG),) * 2):
            text = said.format(winner=names[0], loser=names[1], n=12)
            words = og_image._caps(text).split()
            spans, font = match_story._headline(pen, words, 250)
            rows = [' '.join(words[start:end]) for start, end in spans]
            self.assertEqual(' '.join(rows), ' '.join(words))
            self.assertLessEqual(len(rows) * font.size * match_story.LEAD, 250)
            self.assertGreaterEqual(font.size, 62, text)
            for row in rows:
              self.assertLessEqual(pen.textlength(row, font=font), match_story.INSIDE)

  def test_a_line_of_a_headline_ends_where_it_may(self):
    pen = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    for text, rows in (
      ('ΕΝΑ ΣΕΤ, ΚΑΙ ΣΠΙΤΙΑ ΜΑΣ', ['ΕΝΑ ΣΕΤ,', 'ΚΑΙ ΣΠΙΤΙΑ ΜΑΣ']),
      ('7 ΝΙΚΕΣ ΣΕΡΙ, ΚΑΙ ΜΕΤΑ BOB', ['7 ΝΙΚΕΣ ΣΕΡΙ,', 'ΚΑΙ ΜΕΤΑ BOB']),
      ('ΧΡΕΙΑΣΤΗΚΑΝ 7 ΑΓΩΝΕΣ. ΑΞΙΖΕ', ['ΧΡΕΙΑΣΤΗΚΑΝ', '7 ΑΓΩΝΕΣ. ΑΞΙΖΕ']),
      ('Η ΡΑΚΕΤΑ ΕΙΠΕ ΤΗΝ ΤΕΛΕΥΤΑΙΑ ΛΕΞΗ', ['Η ΡΑΚΕΤΑ ΕΙΠΕ', 'ΤΗΝ ΤΕΛΕΥΤΑΙΑ ΛΕΞΗ']),
      ('DÉJÀ VU. AGAIN', ['DÉJÀ VU. AGAIN']),
    ):
      words = text.split()
      spans, _font = match_story._headline(pen, words, 250)
      self.assertEqual([' '.join(words[start:end]) for start, end in spans], rows)


class WordsTest(unittest.TestCase):
  def test_capitals(self):
    # Only the Greek ones have no accents.
    for text, caps in (
      ('Αχιλλέας', 'ΑΧΙΛΛΕΑΣ'),
      ('Ο γιος του ήλιου', 'Ο ΓΙΟΣ ΤΟΥ ΗΛΙΟΥ'),
      ('El año que viene, Héctor', 'EL AÑO QUE VIENE, HÉCTOR'),
      ('På banen. Én gang til', 'PÅ BANEN. ÉN GANG TIL'),
    ):
      self.assertEqual(og_image._caps(text), caps)

  def test_only_what_the_fonts_have(self):
    for text, plain in (
      ('Ο ήλιος. 😎 Και το δεξί μου!', 'Ο ήλιος. Και το δεξί μου!'),
      ('6–4 3–6\n 7–5', '6–4 3–6 7–5'),
      ('🎾🏆', ''),
      ('¿Año? «Så» “ja” … €5', '¿Año? «Så» “ja” … €5'),
      (None, ''),
    ):
      self.assertEqual(og_image._plain(text), plain)


if __name__ == '__main__':
  unittest.main()
