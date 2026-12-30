import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import family_deep


class FamilyDeepTest(unittest.TestCase):
  def test_all_of_it_as_one_day(self):
    self.assertEqual(
      [family_deep.clock(age.ago) for age in family_deep.AGES], ['17:06', '08:20', '00:00']
    )
    self.assertAlmostEqual(family_deep.seconds(80), 0.03, places=3)

  def test_the_deeper_the_longer_ago(self):
    ago = [age.ago for age in family_deep.AGES]
    self.assertEqual(ago, sorted(ago))
    self.assertEqual(family_deep.FIRST, max(ago))

  def test_everybody_is_as_tall_as_they_are(self):
    tall = [family_deep.tall(age) for age in (0, 2, 5, 8, 12, 15, 16, 80)]
    self.assertEqual(tall, sorted(tall))
    self.assertEqual(family_deep.tall(None), family_deep.GROWN)

  def test_each_has_a_picture_and_room_for_somebody_next_to_it(self):
    images = os.path.join(
      os.path.dirname(__file__), '..', 'main', 'static', 'img', 'family', 'dinosaurs'
    )
    for age in family_deep.AGES:
      for one in age.dinosaurs:
        self.assertTrue(os.path.exists(os.path.join(images, one.key + '.svg')), one.key)
        self.assertGreater(family_deep.wide(one), one.metres + 1)


if __name__ == '__main__':
  unittest.main()
