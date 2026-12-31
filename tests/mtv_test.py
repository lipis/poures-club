"""What Poures MTV says about a song while it is on (main/mtv.py), with a band that nobody has
heard of. Its songs are one after the other in mtv_order_test.py, and the page of the channel is
in app_test.py."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import mtv


def song(title, seconds):
  return {'title': title, 's': seconds, 'video': title[:11], 'note': None}


def story(text, title='Something'):
  return {'title': {'en': title}, 'text': {'en': text}, 'source': 'A magazine'}


FILE = {
  'band': 'Wet Socks',
  'records': [
    {'title': 'Alone', 'year': 2020, 'songs': [song('Alone', 200)]},
    {
      'title': 'Laundry',
      'year': 2015,
      'songs': [
        song('Laundry', 180),
        song('One', 95),
        song('The one', 240),
        song('Iron (hot)', 95),
      ],
    },
  ],
  'stories': [
    story('They recorded Laundry in a kitchen.'),
    story('Iron (hot) was played with an iron.'),
    story('Someone fell asleep in the drums.'),
    story('Anyone who hears it wants to wash something.', 'Of Alone'),
  ],
}


class MtvTest(unittest.TestCase):
  def setUp(self):
    self.songs = {one.song['title']: one for one in mtv.songs(FILE)}

  def told(self, title):
    return [one['text']['en'] for one in self.songs[title].stories]

  def test_every_song_is_there_with_its_place(self):
    self.assertEqual(
      [(one.record['title'], one.number, one.song['title']) for one in mtv.songs(FILE)],
      [
        ('Alone', 1, 'Alone'),
        ('Laundry', 1, 'Laundry'),
        ('Laundry', 2, 'One'),
        ('Laundry', 3, 'The one'),
        ('Laundry', 4, 'Iron (hot)'),
      ],
    )
    self.assertEqual([mtv.is_single(one) for one in FILE['records']], [True, False])

  def test_what_is_about_the_song_comes_before_what_is_about_its_record(self):
    self.assertEqual(
      self.told('Iron (hot)'),
      ['Iron (hot) was played with an iron.', 'They recorded Laundry in a kitchen.'],
    )
    # Once, when both of them have the same name.
    self.assertEqual(self.told('Laundry'), ['They recorded Laundry in a kitchen.'])
    self.assertEqual(self.told('Alone'), ['Anyone who hears it wants to wash something.'])

  def test_a_name_inside_another_word_is_no_name(self):
    # Neither «Someone» nor «Anyone» is about the song that is called One.
    self.assertEqual(self.told('One'), ['They recorded Laundry in a kitchen.'])

  def test_what_is_about_none_of_them_is_about_the_band(self):
    self.assertEqual(
      [one['text']['en'] for one in mtv.of_the_band(FILE)], ['Someone fell asleep in the drums.']
    )

  def test_the_longest_and_the_shortest(self):
    self.assertEqual([title for title, one in self.songs.items() if one.is_longest], ['The one'])
    # Two of them are as short as each other, and that is true of both.
    self.assertEqual(
      [title for title, one in self.songs.items() if one.is_shortest], ['One', 'Iron (hot)']
    )
    # Of a few songs it says nothing.
    few = {**FILE, 'records': FILE['records'][:1]}
    self.assertEqual(
      [(one.is_longest, one.is_shortest) for one in mtv.songs(few)], [(False, False)]
    )


if __name__ == '__main__':
  unittest.main()
