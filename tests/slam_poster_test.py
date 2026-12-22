"""Tests for the poster of a Slam's draw (the picture itself):

python tests/slam_poster_test.py
"""

import io
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from PIL import Image  # noqa: E402

import slam_poster  # noqa: E402

NAMES = ['Lipis', 'Giorgos', 'Kostas', 'Nikos', 'Dimitris', 'Stelios', 'Thanasis', 'Vasilis']


def player(index, seed=None, mark='', photo=None):
  return dict(name=NAMES[index % len(NAMES)], photo=photo, seed=seed, mark=mark)


def bye():
  return dict(kind='bye', name='Bye')


def place(name):
  return dict(kind='blank', name=name)


def poster(parts, title='Poures Open 2026'):
  return slam_poster.poster(
    title=title,
    kicker='Κλήρωση',
    facts=['22 Δεκεμβρίου 2026', '8 παίχτες', 'Νοκ άουτ'],
    parts=parts,
    brand='Poures Club',
    link='poures.club/slam/12',
  )


def tree(entries, **more):
  return ('tree', dict(entries=entries, first='Προημιτελικά', end='Τελικός', **more))


class PosterTest(unittest.TestCase):
  def assertPoster(self, data):
    image = Image.open(io.BytesIO(data))
    self.assertEqual((image.format, image.size), ('PNG', (slam_poster.WIDTH, slam_poster.HEIGHT)))
    return image

  def test_a_knockout_of_any_size(self):
    for size in (4, 8, 16, 32):
      entries = [player(index, seed=index + 1 if index < 2 else None) for index in range(size)]
      entries[1] = bye()
      self.assertPoster(poster([tree(entries)]))

  def test_groups_and_what_comes_after_them(self):
    one = [dict(name='Όμιλος', entries=[player(index) for index in range(5)])]
    final = ('tree', dict(entries=[place('1ος ομίλου'), place('2ος ομίλου')], end='Τελικός'))
    self.assertPoster(poster([('groups', one), final]))
    two = [
      dict(name='Όμιλος Sampras', entries=[player(index) for index in range(4)]),
      dict(name='Όμιλος Agassi', entries=[player(index) for index in range(4, 7)]),
    ]
    semis = tree([place('1ος ομίλου Sampras'), place('2ος ομίλου Agassi')] * 2)
    self.assertPoster(poster([('groups', two), semis]))

  def test_a_double_elimination_has_its_final_under_the_bracket(self):
    main = tree([player(index) for index in range(8)], trophy=False)
    final = (
      'tree',
      dict(entries=[place('Νικητής κύριου ταμπλό'), place('Νικητής')], end='Τελικός'),
    )
    self.assertPoster(poster([main, final]))

  def test_the_same_draw_is_the_same_picture(self):
    entries = [player(index, mark='WC' if index == 3 else '') for index in range(8)]
    self.assertEqual(poster([tree(entries)]), poster([tree(entries)]))
    # Another name on a line is another picture.
    other = list(entries)
    other[0] = dict(player(0), name='Somebody')
    self.assertNotEqual(poster([tree(entries)]), poster([tree(other)]))

  def test_a_photo_takes_the_place_of_the_initials(self):
    photo = io.BytesIO()
    Image.new('RGB', (200, 200), (250, 82, 82)).save(photo, 'JPEG')
    plain = [player(index) for index in range(4)]
    with_photo = [player(0, photo=photo.getvalue())] + plain[1:]
    image = self.assertPoster(poster([tree(with_photo)]))
    self.assertNotEqual(image.tobytes(), self.assertPoster(poster([tree(plain)])).tobytes())
    # A file that is no picture is no reason to fail: the initials again.
    broken = [player(0, photo=b'not a picture')] + plain[1:]
    self.assertEqual(poster([tree(broken)]), poster([tree(plain)]))

  def test_names_share_one_size_and_long_ones_never_break_it(self):
    sheet = slam_poster._Sheet()
    short = [player(index) for index in range(4)]
    size = slam_poster._name_size(sheet, short, 320, 104)
    self.assertLessEqual(size, slam_poster.NAME_MAX)
    long = short + [dict(name='A very long nickname that never ends', seed=1, mark='WC')]
    self.assertEqual(slam_poster._name_size(sheet, long, 320, 104), slam_poster.NAME_MIN)
    self.assertLess(slam_poster.NAME_MIN, size)
    self.assertPoster(
      poster([tree(long[1:] + long[:3])], title='A Slam with a very long name ' * 3)
    )


if __name__ == '__main__':
  unittest.main()
