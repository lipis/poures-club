"""The songs of a band on Poures TV, and what of them may be heard (tracks.py)."""

from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import gigs  # noqa: E402
import tracks  # noqa: E402

NOW = datetime(2027, 3, 10, 18, 30)
FILE = {
  'records': [
    {'title': 'One', 'songs': [{'title': 'So Far', 's': 200, 'video': 'v1'}]},
    {
      'title': 'Two',
      'songs': [
        {'title': "Don't Look", 's': 180, 'video': 'v2'},
        {'title': 'Nein', 's': 190, 'video': 'v3'},
      ],
    },
  ]
}


def a_track(title='So far', on=True, **more):
  id = tracks.id_of(title.encode())
  return {'id': id, 'title': title, 's': 120.5, 'on': on, 'at': NOW.isoformat()} | more


class TracksTest(unittest.TestCase):
  def test_the_name_that_the_band_has_for_it(self):
    titles = ['So Far', "Don't Look", 'Nein']
    for name, called in (
      ('so far', 'So Far'),
      ('SO-FAR', 'So Far'),
      ('Dont look', "Don't Look"),
      ('The Band - So far', 'So Far'),
      ('So far (master v3) [final]', 'So Far'),
      ('The Band – Dont Look (live)', "Don't Look"),
      ('Something  new', 'Something new'),
      ('So far away', 'So far away'),
      ('x' * 100, 'x' * tracks.TITLE),
    ):
      with self.subTest(name):
        self.assertEqual(tracks.called(name, titles), called)

  def test_the_loudness_that_a_browser_sends(self):
    loud = '0z' * 40  # ten seconds
    self.assertEqual(tracks.clean_loud(loud, 10), loud)
    self.assertEqual(tracks.clean_loud(loud + '99', 10), loud)
    self.assertEqual(tracks.clean_loud(loud[:-3], 10), loud[:-3] + '000')
    for wrong in (None, '', loud[:50], loud * 2, loud[:-1] + 'Z', loud[:-1] + '<'):
      with self.subTest(wrong):
        self.assertEqual(tracks.clean_loud(wrong, 10), '')

  def test_the_part_that_the_channel_has(self):
    marks = [second * 100 for second in range(121)] + [12050]
    loud = '1' * 8 * 50 + 'z' * 8 * 30 + '1' * 8 * 40
    self.assertEqual(tracks.loudest(loud, 120.5), 50)
    self.assertEqual(tracks.loudest('5' * 964, 120.5), 0)
    self.assertEqual(tracks.loudest('', 120.5), 30)
    self.assertEqual(tracks.loudest('', 20), 0)
    part = tracks.part_from(50, 120.5, marks, loud)
    self.assertEqual((part['from'], part['cut']), (50, [5000, 8000]))
    self.assertEqual(part['wave'], 'z' * 8 * tracks.PART)
    # Never from so late that there is less of it to hear, and never from before it began.
    self.assertEqual(tracks.part_from(500, 120.5, marks, loud)['from'], 90)
    self.assertEqual(tracks.part_from(-5, 120.5, marks, loud)['from'], 0)
    # All of one that is shorter than that.
    short = [second * 100 for second in range(21)] + [2050]
    part = tracks.part_from(7, 20.5, short, '')
    self.assertEqual((part['from'], part['cut'], part['wave']), (0, [0, 2050], ''))
    self.assertEqual(tracks.length({'s': 20.5}), 20)
    self.assertEqual(tracks.length({'s': 120.5}), tracks.PART)

  def test_in_and_out(self):
    one, other = a_track('One'), a_track('Other')
    both = tracks.added(tracks.added([], one), other)
    self.assertEqual(both, [other, one])
    with self.assertRaises(gigs.Wrong):
      tracks.added(both, a_track('One', on=False))
    # One that was taken away comes back as a new one, without the yes that it had.
    gone = gigs.taken_down(both, one['id'], NOW)
    self.assertIsNone(tracks.by_id(gone, one['id']))
    again = tracks.added(gone, a_track('One', on=False))
    self.assertEqual([row['title'] for row in again], ['One', 'Other'])
    self.assertEqual(tracks.on_air(again), [other])
    many = [a_track(str(n)) for n in range(tracks.MOST)]
    with self.assertRaises(gigs.Wrong):
      tracks.added(many, one)
    self.assertEqual(
      len(tracks.added(gigs.taken_down(many, many[3]['id'], NOW), one)), len(many) + 1
    )
    # For an hour it can be put back, and then nothing of it is kept.
    self.assertEqual(tracks.swept(gone, NOW + timedelta(minutes=59)), (gone, []))
    keep, over = tracks.swept(gone, NOW + timedelta(minutes=61))
    self.assertEqual((keep, [row['title'] for row in over]), ([other], ['One']))

  def test_one_at_a_time(self):
    waits = a_track('Waits', on=False)
    self.assertIsNone(tracks.whose_turn([], NOW))
    self.assertIsNone(tracks.whose_turn([waits], NOW))
    there = [a_track('One'), waits, a_track('Other')]
    turns = [
      tracks.whose_turn(there, NOW + timedelta(minutes=n * tracks.TURN))['title'] for n in range(4)
    ]
    self.assertIn(turns, (['One', 'Other'] * 2, ['Other', 'One'] * 2))

  def test_the_song_of_the_show(self):
    find = lambda there, halftime: tracks.of_show(FILE, there, halftime)
    # Before anything is touched, and for one that has left since then.
    for halftime in ({}, {'song': 'gone'}):
      self.assertEqual(find([], halftime)['video'], 'v1')
    self.assertEqual(find([], {'song': 'v3'})['title'], 'Nein')
    self.assertEqual([record for record, _songs in tracks.for_show(FILE, [])], ['One', 'Two'])
    # One that is on no record can be picked too, once the channel has it.
    new = a_track('New')
    records = tracks.for_show(FILE, [new, a_track('Newer', on=False)])
    self.assertEqual([len(songs) for _record, songs in records], [1, 1, 2])
    self.assertEqual(find([new], {'song': new['id']})['title'], 'New')
    self.assertEqual(find([new | {'on': False}], {'song': new['id']})['video'], 'v1')
    self.assertEqual(find([new], {})['video'], 'v1')

  def test_only_its_maker_gives_all_of_it_to_the_show(self):
    there = [a_track('Dont look')]
    song = tracks.of_show(FILE, there, {'song': 'v2'})
    self.assertEqual((song['video'], song['track']), ('v2', there[0]))
    whole = lambda **halftime: tracks.whole_for_show(song, {'song': 'v2'} | halftime)
    self.assertEqual(whole(own=True), there[0])
    self.assertIsNone(whole(own=False))
    self.assertIsNone(whole())
    song = tracks.of_show(FILE, [there[0] | {'on': False}], {'song': 'v2'})
    self.assertIsNone(whole(own=True))

  def test_the_record_that_a_song_is_on(self):
    self.assertEqual(tracks.record_of('NEIN!', FILE), (1, FILE['records'][1]))
    self.assertIsNone(tracks.record_of('New', FILE))

  def test_the_drawing_of_it(self):
    self.assertEqual(tracks.bars('00zz' + 'hh' * 2, 4), [0, 1, 0.49, 0.49])
    self.assertEqual(tracks.bars('5' * 240, 3), [1, 1, 1])
    self.assertEqual(tracks.bars('0' * 240, 3), [0, 0, 0])
    self.assertEqual(tracks.bars('', 3), [0.3] * 3)
    self.assertEqual(len(tracks.bars('z', 56)), 56)


if __name__ == '__main__':
  unittest.main()
