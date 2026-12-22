"""The logo and the pictures made from it: the same potato at every size."""

import os
import re
import unittest

from PIL import Image

MAIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'main')
IMG = os.path.join(MAIN, 'static', 'img')
LIME = (169, 227, 75)  # oc-lime-4, the tile


def near(one, two, slack=6):
  return all(abs(a - b) <= slack for a, b in zip(one, two))


class LogoTest(unittest.TestCase):
  def picture(self, *path):
    with Image.open(os.path.join(*path)) as picture:
      picture.load()
      return picture

  def test_the_logo_is_a_rounded_tile_with_no_tennis_on_it(self):
    with open(os.path.join(IMG, 'logo.svg')) as source:
      svg = source.read()
    self.assertIn('viewBox="0 0 64 64"', svg)
    self.assertRegex(svg, r'<rect width="64" height="64" rx="\d+" fill="#a9e34b"/>')
    self.assertNotIn('<circle', svg)  # the old one was a ball of a tile
    for colour in re.findall(r'#[0-9a-f]{3,6}', svg):
      self.assertIn(
        colour, ('#a9e34b', '#ffc078', '#ffa94d', '#e8590c', '#343a40', '#212529', '#fff')
      )

  def test_logo_pictures_keep_see_through_corners(self):
    for name, size in (('logo-192.png', 192), ('logo-512.png', 512)):
      logo = self.picture(IMG, name).convert('RGBA')
      self.assertEqual(logo.size, (size, size), name)
      self.assertEqual(logo.getpixel((1, 1))[3], 0, name)
      self.assertTrue(near(logo.getpixel((size // 2, 4))[:3], LIME), name)
    share = self.picture(MAIN, 'og', 'logo.png').convert('RGBA')
    self.assertEqual(share.size, (512, 512))
    self.assertEqual(share.getpixel((1, 1))[3], 0)

  def test_app_icons_are_full_squares_a_phone_can_mask(self):
    for name, size in (('icon-192.png', 192), ('icon-512.png', 512), ('apple-touch-icon.png', 180)):
      icon = self.picture(IMG, name)
      self.assertEqual(icon.size, (size, size), name)
      self.assertEqual(icon.mode, 'RGB', name)
      # Lime to every edge, and the potato inside the circle a mask keeps.
      for spot in ((1, 1), (size - 2, 1), (1, size - 2), (size - 2, size - 2), (size // 2, 3)):
        self.assertTrue(near(icon.getpixel(spot), LIME), (name, spot))
      drawn = [
        (x, y)
        for x in range(0, size, 3)
        for y in range(0, size, 3)
        if not near(icon.getpixel((x, y)), LIME, 24)
      ]
      reach = max(((x - size / 2.0) ** 2 + (y - size / 2.0) ** 2) ** 0.5 for x, y in drawn)
      self.assertLess(reach, size * 0.4, name)

  def test_favicon_has_the_three_small_sizes(self):
    with Image.open(os.path.join(IMG, 'favicon.ico')) as icon:
      self.assertEqual(sorted(icon.ico.sizes()), [(16, 16), (32, 32), (48, 48)])

  def test_founder_mark_and_its_club_icon_use_the_same_potato(self):
    with open(os.path.join(IMG, 'logo.svg')) as source:
      shape = re.search(r'<path id="spud" d="([^"]+)"/>', source.read()).group(1)
    for name in ('founder-mark.svg', os.path.join('clubs', 'everything.svg')):
      with open(os.path.join(IMG, name)) as source:
        self.assertIn(shape, source.read(), name)


if __name__ == '__main__':
  unittest.main()
