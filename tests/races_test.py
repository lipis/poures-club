# coding: utf-8
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import clubs  # noqa: E402
import races  # noqa: E402


class RacesTest(unittest.TestCase):
  def test_only_founders_in_warcraft(self):
    self.assertTrue(races.can_have(True, ['tennis', clubs.WARCRAFT]))
    self.assertFalse(races.can_have(True, ['tennis']))
    self.assertFalse(races.can_have(False, [clubs.WARCRAFT]))
    self.assertFalse(races.can_have(True, None))

  def test_clean(self):
    self.assertEqual(races.clean('orc'), 'orc')
    self.assertEqual(races.clean(' Undead '), 'undead')
    self.assertEqual(races.clean('naga'), '')
    self.assertEqual(races.clean(None), '')
    self.assertEqual(races.clean('orc', allowed=False), '')

  def test_get(self):
    self.assertEqual(races.get('nightelf')[2], 'Night Elf')
    self.assertIsNone(races.get(''))
    self.assertIsNone(races.get('naga'))

  def test_keys_unique(self):
    self.assertEqual(len(races.KEYS), len(set(races.KEYS)))
    self.assertEqual([key for key, _ in races.choices()], races.KEYS)


if __name__ == '__main__':
  unittest.main()
