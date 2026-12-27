import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import band


def records(*lists):
  """Records with these songs, from the newest, as a file has them."""
  return {'records': [{'songs': [{'video': name} for name in names]} for names in lists]}


class MusicTest(unittest.TestCase):
  def video(self, data):
    return band.music(data)['video']

  def test_the_one_the_file_chose(self):
    data = records(['new'], ['old'], ['a', 'b', 'c'])
    data['records'][2]['songs'][1]['music'] = True
    self.assertEqual(self.video(data), 'b')

  def test_or_the_first_single(self):
    self.assertEqual(self.video(records(['new'], ['old'], ['a', 'b'])), 'old')

  def test_or_any_song_at_all(self):
    self.assertEqual(self.video(records(['a', 'b'], ['c', 'd'])), 'd')

  def test_what_is_kept_of_a_song(self):
    row = {'title': 'A', 's': 60, 'video': 'abc-EFG_123'}
    self.assertFalse(band.song(row)['music'])
    self.assertTrue(band.song(row | {'music': True})['music'])


if __name__ == '__main__':
  unittest.main()
