"""The bands of Poures MTV and their songs (main/mtv_bands.py), with bands that nobody has heard of.
How they come in and go on the air is in app_test.py."""

from datetime import date
from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import gigs
import mtv_bands
import tracks


def an_mp3(id, title, place=0, seconds=200):
  mp3 = {'id': id, 'bytes': 1000}
  return {'id': id, 'title': title, 's': seconds, 'place': place, 'video': '', 'mp3': mp3}


def a_video(id, title, seconds=210):
  return {'id': id, 'title': title, 's': seconds, 'place': 0, 'video': id, 'mp3': None}


class MtvBandsTest(unittest.TestCase):
  def setUp(self):
    self.records, self.songs = [], []

  def add(self, new, **where):
    self.records, self.songs = mtv_bands.with_song(self.records, self.songs, new, **where)

  def shelf(self):
    return [
      (record['title'], record['year'], [one['title'] for one in songs])
      for record, songs in mtv_bands.in_order(self.records, self.songs)
    ]

  def test_a_whole_record_finds_its_place_by_itself(self):
    # Nobody drops them in the right order.
    self.add(an_mp3('c', 'Iron', 3), record='Laundry', year=2015)
    self.add(an_mp3('a', 'Soap', 1), record='Laundry', year=2015)
    self.add(an_mp3('x', 'Alone'), year=2020)
    self.add(an_mp3('b', 'Water', 2), record='LAUNDRY ', year=2016)
    self.add(an_mp3('d', 'Pegs'), record='Laundry')
    self.assertEqual(
      self.shelf(),
      [('Alone', 2020, ['Alone']), ('Laundry', 2015, ['Soap', 'Water', 'Iron', 'Pegs'])],
    )

  def test_where_they_put_it_comes_before_what_it_says(self):
    self.add(an_mp3('a', 'Soap'), record='Laundry', year=2015)
    laundry = self.records[0]['id']
    self.add(an_mp3('b', 'Water'), at=laundry, record='Best of', year=2024)
    self.assertEqual(self.shelf(), [('Laundry', 2015, ['Soap', 'Water'])])

  def test_a_year_that_cannot_be_is_no_year(self):
    self.add(an_mp3('a', 'Soap'), record='Laundry', year=15)
    self.assertEqual(self.shelf(), [('Laundry', 0, ['Soap'])])

  def test_an_mp3_goes_with_the_video_of_the_same_song(self):
    self.add(a_video('youtube-one', 'Soap (live)'))
    self.add(an_mp3('a', 'soap  LIVE', seconds=190), record='Laundry', year=2015)
    (song,) = self.songs
    self.assertEqual(
      (song['id'], song['video'], song['mp3']['id'], song['s']),
      ('youtube-one', 'youtube-one', 'a', 190),
    )
    # It is where the video was, so no other record was made for it.
    self.assertEqual([record['title'] for record in self.records], ['Soap (live)'])
    self.assertEqual(mtv_bands.has_mp3(self.songs, 'a'), song)
    self.assertIsNone(mtv_bands.has_mp3(self.songs, 'b'))
    # The other way round it is the MP3 that says how long the song is.
    self.add(an_mp3('b', 'Water', seconds=100))
    self.add(a_video('youtube-two', 'Water', seconds=130))
    self.assertEqual((self.songs[1]['video'], self.songs[1]['s']), ('youtube-two', 100))
    # On another record it is another recording.
    self.add(an_mp3('c', 'Iron'), record='Laundry')
    laundry = self.records[0]['id']
    self.add(a_video('youtube-new', 'Water'), at=laundry)
    self.assertIn(('Laundry', 0, ['Iron', 'Water']), self.shelf())

  def test_the_same_one_does_not_come_twice(self):
    self.add(an_mp3('a', 'Soap'))
    with self.assertRaises(gigs.Wrong):
      self.add(an_mp3('a', 'Another name'))
    self.songs = gigs.taken_down(self.songs, 'a', datetime(2026, 5, 1))
    self.add(an_mp3('a', 'Soap'))
    self.assertEqual([one['id'] for one in self.songs], ['a'])

  def writes(self, text):
    found = mtv_bands.read_list(text)
    video_of = lambda link: link[-11:]
    self.records, self.songs = mtv_bands.with_list(self.records, self.songs, found, video_of)

  LIST = """
    Laundry (2019)
    1. Soap  3:45
    2) 99 Shirts (live) (4:10) https://youtu.be/abc_EFG-123
    Water 0:50

    Ironing (Soon)
    Alone (2021)
    Alone 2:00
  """

  def test_a_discography_comes_before_its_mp3s(self):
    for _again in range(2):
      self.writes(self.LIST)
    self.assertEqual(
      self.shelf(),
      [
        ('Alone', 2021, ['Alone']),
        ('Laundry', 2019, ['Soap', '99 Shirts (live)', 'Water']),
        ('Ironing', 0, []),
      ],
    )
    soap, shirts = self.songs[:2]
    self.assertEqual((soap['s'], shirts['s'], shirts['video']), (225, 250, 'abc_EFG-123'))
    self.assertTrue(mtv_bands.is_empty(soap))
    self.assertFalse(mtv_bands.is_empty(shirts))
    # Nobody can play a line, and an MP3 finds its own, whatever record it says that it is on.
    played = lambda: [
      one['title']
      for record in mtv_bands.file_of('Wet Socks', self.records, self.songs, (), True)['records']
      for one in record['songs']
    ]
    self.assertEqual(played(), ['99 Shirts (live)'])
    self.add(an_mp3('a', 'soap', 7, 226) | {'came': '2026-05-01'}, record='Best of', year=2024)
    self.assertEqual(played(), ['Soap', '99 Shirts (live)'])
    (song,) = (one for one in self.songs if one['mp3'])
    self.assertEqual(
      (song['id'], song['s'], song['place'], song['came']), (soap['id'], 226, 1, '2026-05-01')
    )
    with self.assertRaises(gigs.Wrong):
      self.add(an_mp3('a', 'soap', 7, 226))
    # The list again changes nothing of what has come since.
    self.writes(self.LIST)
    self.assertEqual(played(), ['Soap', '99 Shirts (live)'])
    self.assertEqual(len(self.songs), 4)

  def test_what_is_no_discography(self):
    for text in ('', 'Soap 3:45', 'Laundry', 'Laundry (2019)\nSoap', 'Laundry (1019)'):
      with self.subTest(text), self.assertRaises(gigs.Wrong):
        mtv_bands.read_list(text)
    with self.assertRaises(gigs.Wrong) as wrong:
      mtv_bands.read_list('Laundry (2019)\nSoap 3:45\nWater')
    self.assertEqual(wrong.exception.args[1], 'Water')

  def test_what_is_not_out_yet(self):
    self.writes('Ironing (soon)\nLaundry (2019)')
    ironing, laundry = (one['id'] for one in self.records)
    self.add(an_mp3('a', 'Steam'), at=ironing)
    self.add(an_mp3('b', 'Soap'), at=laundry)
    titles = lambda: [one['title'] for one in mtv_bands.songs_out(self.records, self.songs)]
    on = lambda: mtv_bands.file_of('Wet Socks', self.records, self.songs, (), True)['records']
    self.assertEqual((titles(), [one['title'] for one in on()]), (['Soap'], ['Laundry']))
    self.assertTrue(mtv_bands.has_soon(self.records))
    self.records = tracks.changed(self.records, ironing, soon=False)
    self.songs = mtv_bands.came_out(self.songs, ironing, '2026-06-01')
    self.assertFalse(mtv_bands.has_soon(self.records))
    self.assertCountEqual(titles(), ['Steam', 'Soap'])
    self.assertEqual([one.get('came') for one in self.songs], ['2026-06-01', None])

  def test_there_is_an_end_to_it(self):
    for n in range(mtv_bands.MOST):
      self.add(an_mp3('n%d' % n, 'Song %d' % n), record='Everything')
    with self.assertRaises(gigs.Wrong):
      self.add(an_mp3('more', 'One more'), record='Everything')

  def test_what_can_still_come_back_takes_up_room_too(self):
    """Or else a band could put in one song after the other and take them all down again."""
    for n in range(2 * mtv_bands.MOST):
      self.add(an_mp3('n%d' % n, 'Song %d' % n), record='Everything')
      self.songs = tracks.changed(self.songs, 'n%d' % n, gone='2026-12-31T20:00:00')
    with self.assertRaises(gigs.Wrong):
      self.add(an_mp3('more', 'One more'), record='Everything')

  def test_a_pass_opens_one_band(self):
    ways = {mtv_bands.with_pass(b'secret', ref, n) for ref in ('socks', 'shoes') for n in range(3)}
    self.assertEqual(len(ways), 6)
    self.assertNotIn(mtv_bands.with_pass(b'another', 'socks', 0), ways)
    self.assertIn(mtv_bands.with_pass(b'secret', 'socks', 0), ways)  # the same one every time
    for way in (*ways, 'socks-', 'socks'):
      self.assertIn(mtv_bands.ref_of(way), ('socks', 'shoes'))
      self.assertEqual(mtv_bands.is_with_pass(way), way != 'socks')

  def test_no_mp3_plays_before_the_yes(self):
    self.add(an_mp3('a', 'Soap'), record='Laundry', year=2015)
    self.add(a_video('youtube-one', 'Water'))
    self.add(a_video('youtube-two', 'Iron'))
    self.add(an_mp3('b', 'Iron'))
    played = lambda off, yes: [
      (record['title'], [(one['title'], one['mp3']) for one in record['songs']])
      for record in mtv_bands.file_of('Wet Socks', self.records, self.songs, off, yes)['records']
    ]
    # Its video is where the band has put it itself.
    self.assertCountEqual(played((), False), [('Water', [('Water', '')]), ('Iron', [('Iron', '')])])
    self.assertCountEqual(
      played((), True),
      [('Laundry', [('Soap', 'a')]), ('Water', [('Water', '')]), ('Iron', [('Iron', 'b')])],
    )
    self.assertCountEqual(played(('youtube-one', 'a'), True), [('Iron', [('Iron', 'b')])])

  def test_a_song_that_came_out_alone(self):
    self.add(an_mp3('a', 'Soap'))
    self.add(an_mp3('b', 'Water'), record='Laundry')
    alone = lambda n: mtv_bands.is_alone(self.records, self.songs, self.songs[n])
    self.assertEqual([alone(0), alone(1)], [True, False])  # that record is only not all here yet
    self.add(an_mp3('c', 'Iron'), at=self.songs[0]['record'])
    self.assertFalse(alone(0))

  def test_only_a_new_song_has_a_premiere(self):
    today = date(2026, 5, 1)
    for year, is_new in ((0, True), (2027, True), (2026, True), (2025, True), (2024, False)):
      with self.subTest(year):
        self.assertEqual(mtv_bands.is_new(year, today), is_new)

  def test_what_was_taken_down_is_not_there(self):
    now = datetime(2026, 5, 1, 12)
    self.add(an_mp3('a', 'Soap'), record='Laundry')
    self.add(an_mp3('b', 'Water'), record='Laundry')
    self.songs = gigs.taken_down(self.songs, 'a', now)
    self.assertEqual(self.shelf(), [('Laundry', 0, ['Water'])])
    self.assertEqual(mtv_bands.titles(self.songs), ['Water'])
    keep, over = mtv_bands.swept(self.songs, now + timedelta(minutes=30))
    self.assertEqual((len(keep), over), (2, []))
    keep, over = mtv_bands.swept(self.songs, now + timedelta(hours=2))
    self.assertEqual(([one['id'] for one in keep], [one['id'] for one in over]), (['b'], ['a']))

  def test_what_they_write(self):
    for what, text, kept in (
      ('name', '  Wet   Socks ', 'Wet Socks'),
      ('line', 'Turn it up.\nPlease.', 'Turn it up. Please.'),
      ('line', None, ''),
      ('url', 'wetsocks.example.com/music', 'https://wetsocks.example.com/music'),
      ('url', '', ''),
      ('facts', 'One.\n\n  Two.  \n', ['One.', 'Two.']),
      ('facts', '\n'.join('abcdefghijkl'), list('abcdefgh')),
      ('look', 'sofa', 'sofa'),
      ('look', '', ''),
      ('often', '1', True),
      ('is_on', '0', False),
    ):
      with self.subTest(what=what, text=text):
        self.assertEqual(mtv_bands.clean(what, text), kept)
    for what, text in (('name', '  '), ('url', 'javascript:alert(1)')):
      with self.subTest(what=what, text=text), self.assertRaises(gigs.Wrong):
        mtv_bands.clean(what, text)
    # Nobody types these, so it isn't one of them who asks.
    for what, text in (('look', 'kitchen'), ('often', 'yes'), ('yes', '1')):
      with self.subTest(what=what, text=text), self.assertRaises(ValueError):
        mtv_bands.clean(what, text)

  def test_what_a_video_is_called(self):
    for text, title in (
      ('Wet Socks - Soap (Official Video)', 'Soap'),
      ('wet socks – “Soap” [Lyric Video] [HD]', 'Soap'),
      ('Soap (Live at the laundry)', 'Soap (Live at the laundry)'),
      ('Dry Socks - Soap', 'Dry Socks - Soap'),
      ('Wet Socks - Soap - Water', 'Soap - Water'),
      ('Wet Socks', 'Wet Socks'),
      ('(Official Video)', '(Official Video)'),
      ('Soap-Water', 'Soap-Water'),
      ('', ''),
      (None, ''),
    ):
      with self.subTest(text):
        self.assertEqual(mtv_bands.of_video(text, 'Wet Socks'), title)

  def test_years_and_lengths(self):
    self.assertEqual(
      [mtv_bands.year_of(text) for text in ('2019', ' 1999 ', '', None)], [2019, 1999, 0, 0]
    )
    self.assertEqual(
      [mtv_bands.seconds_of(text) for text in ('3:45', ' 0:59', '12:00')], [225, 59, 720]
    )
    for one, text in (
      (mtv_bands.year_of, '19'),
      (mtv_bands.year_of, 'last year'),
      (mtv_bands.seconds_of, '3'),
      (mtv_bands.seconds_of, '3:75'),
      (mtv_bands.seconds_of, '0:05'),
      (mtv_bands.seconds_of, '90:00'),
      (mtv_bands.title_of, ' '),
    ):
      with self.subTest(one=one.__name__, text=text), self.assertRaises(gigs.Wrong):
        one(text)


if __name__ == '__main__':
  unittest.main()
