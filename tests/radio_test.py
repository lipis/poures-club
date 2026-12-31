"""The dial of a DJ with a radio (radio.py), and everything else that they put on it."""

from datetime import date
from datetime import datetime
import os
import sys
import unittest

MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import dj
import gigs
import i18n
import radio

TODAY = date(2027, 3, 10)
NOW = datetime(2027, 3, 10, 22, 30)


def a_set(name, **more):
  url = 'https://www.mixcloud.com/somebody/%s/' % name
  return {'id': name, 'site': 'mixcloud', 'url': url, 'what': 'x', 'title': name} | more


def with_sets(*names, chance=0.5):
  data = radio.EMPTY
  for name in names:
    data = radio.with_set(data, a_set(name), chance)
  return data


class RadioTest(unittest.TestCase):
  def test_a_new_station_is_where_it_is_quiet(self):
    """No two of them are at the same place, however many there are."""
    for chance in (0, 0.31, 0.5, 0.999):
      data = with_sets(*map(str, range(dj.SETS)), chance=chance)
      found = [one['at'] for one in data['sets']]
      self.assertEqual(len(set(found)), dj.SETS)
      self.assertTrue(radio.LOW < min(found) and max(found) < radio.HIGH)
    # The first ones go where the old songs were, and the next one between two of them.
    found = []
    for song in radio.SONGS.values():
      found.append(radio.free(found, 0.5))
      self.assertEqual(found[-1], song.at)
    self.assertEqual(sorted(found), [888, 933, 980, 1024, 1066])
    self.assertEqual([radio.free(found, chance) for chance in (0, 0.5, 1)], [952, 957, 961])
    self.assertEqual([radio.shown(at) for at in (880, 942, 1079)], ['88.0', '94.2', '107.9'])

  def test_it_plays_by_itself_until_there_are_sets(self):
    playing = lambda data: [name for name, _song in radio.songs(dj.there(data['sets']))]
    still = ['satie', 'bizet', 'seikilos', 'grieg', 'bach']  # as they are on the dial
    data = radio.EMPTY
    self.assertEqual(playing(data), still)
    # One of them leaves for every set, and the oldest one is the last to go.
    for name in ('grieg', 'bizet', 'bach', 'satie', 'seikilos'):
      data = radio.with_set(data, a_set(name), 0.5)
      still.remove(name)
      self.assertEqual(playing(data), still)
    # A set that is taken off has its old song back.
    data = dj.taken_down(data, 'sets', 'bizet', NOW)
    self.assertEqual(playing(data), ['bizet'])
    # Nobody plays over a set that is almost there.
    self.assertEqual(playing({'sets': [{'at': 942}, {'at': 989}]}), ['satie', 'grieg', 'bach'])

  def test_everything_that_it_says_and_plays_is_there(self):
    texts = [text for song in radio.SONGS.values() for text in (song.title, song.by, song.says)]
    for words in i18n.WORDS.values():
      self.assertLessEqual({*texts, *sum(radio.ANSWERS, ())}, set(words))
    script = os.path.join(MAIN, 'static', 'src', 'script', 'site', 'radio-songs.ts')
    with open(script, encoding='utf-8') as source:
      played = source.read().split('export const SONGS', 1)[1].split('{', 1)[1].split('}', 1)[0]
    self.assertEqual(set(played.replace(',', ' ').split()), set(radio.SONGS))

  def test_a_station_stays_where_it_is(self):
    data = with_sets('early', 'late', 'later')
    at = {one['title']: one['at'] for one in data['sets']}
    # The same link again is the same station, on top of the list and back if it was off.
    data = dj.taken_down(data, 'sets', 'early', NOW)
    again = radio.with_set(data, a_set('early', id='other'), 0.1)
    self.assertEqual([one['title'] for one in dj.there(again['sets'])], ['early', 'later', 'late'])
    self.assertEqual({one['title']: one['at'] for one in again['sets']}, at)
    # Nobody else gets the place of one that may come back.
    more = radio.with_set(data, a_set('more'), 0.5)
    self.assertNotIn(more['sets'][0]['at'], at.values())
    with self.assertRaises(gigs.Wrong):
      radio.with_set(with_sets(*map(str, range(dj.SETS))), a_set('one more'), 0.5)

  def test_there_is_room_for_a_title_between_two_stations(self):
    self.assertEqual(radio.wide([]), radio.wide([980]))
    mhz, title = radio.wide([980, 942, 970])
    self.assertEqual((mhz, title), (radio.TITLE, radio.TITLE - 12))
    # Never so much that a thumb gives up, and then a title is as long as the way to the next.
    self.assertEqual(radio.wide([980, 981]), (1700, 158))
    # What it plays by itself is far enough from each other for a dial that goes by quickly.
    self.assertEqual(radio.wide([song.at for song in radio.SONGS.values()]), (64, 256))

  def test_the_name_and_the_music(self):
    named = lambda **values: [radio.named(radio.EMPTY, values)[key] for key in ('name', 'music')]
    self.assertEqual(
      named(name='  Some \n body ', music='Funk,, Italo   disco\nFunk, house'),
      ['Some body', ['Funk', 'Italo disco', 'house']],
    )
    self.assertEqual(named(), ['', []])
    name, music = named(name='x' * 99, music=','.join('%d' % n + 'y' * 99 for n in range(9)))
    self.assertEqual((len(name), len(music)), (dj.NAME, radio.MUSIC))
    self.assertEqual({len(one) for one in music}, {radio.KIND})
    # On a card there is room for one or two, and it is never empty.
    self.assertEqual(radio.few(['Funk', 'Disco', 'House']), ['Funk', 'Disco'])
    self.assertEqual(radio.few(['Drum and bass', 'Disco']), ['Drum and bass'])
    self.assertEqual(radio.few([]), ['FM'])

  def test_the_best_one_comes_last(self):
    typed = ' A-ha - Take  On Me\n\n Somebody – Something - Live\nNo name\n4 — 4\n5 - 5\n6 - 6'
    data = radio.with_top(radio.EMPTY, typed)
    self.assertEqual(
      radio.countdown(data['top']),
      [
        (5, '5', '5'),
        (4, '4', '4'),
        (3, '', 'No name'),
        (2, 'Somebody', 'Something - Live'),
        (1, 'A-ha', 'Take On Me'),
      ],
    )
    self.assertEqual(radio.countdown(radio.with_top(data, None)['top']), [])

  def test_the_interview(self):
    typed = 'Why? Because.\nΓιατί; Έτσι; Έτσι.\nΤι\u037e Αυτό.\nAnd that is all.\nReally?'
    data = radio.with_talk(radio.EMPTY, typed)
    self.assertEqual(
      [radio.asked(line) for line in data['talk']],
      [
        ('Why?', 'Because.'),
        ('Γιατί;', 'Έτσι; Έτσι.'),
        ('Τι\u037e', 'Αυτό.'),
        ('', 'And that is all.'),
        ('', 'Really?'),
      ],
    )
    many = radio.with_talk(data, '\n'.join(['x' * 999] * 99))['talk']
    self.assertEqual((len(many), len(many[0])), (radio.TALK, radio.LINE))

  def test_there_is_one_photo_in_the_speaker(self):
    data = radio.with_photo(radio.EMPTY, {'id': 'one'}, NOW)
    data = radio.with_photo(data, {'id': 'two'}, NOW)
    self.assertEqual([one['id'] for one in dj.there(data['photos'])], ['two'])
    # The one before it can still come back.
    data = dj.put_back(dj.taken_down(data, 'photos', 'two', NOW), 'photos', 'one')
    self.assertEqual([one['id'] for one in dj.there(data['photos'])], ['one'])

  def test_a_file_is_of_a_radio_or_of_nothing(self):
    whole = {'name': ' Some  Body ', 'called': 'DJ', 'sets': [], 'top': ['A - B']}
    self.assertEqual(radio.name_in(whole), 'Some Body')
    self.assertEqual(radio.name_in({'name': 'Some Body'}), 'Some Body')
    for wrong in (
      {},
      {'called': 'DJ'},
      {'name': 'Some Body', 'records': []},  # that is a band
      {'name': 'Some Body', 'music': 'Funk'},
    ):
      with self.subTest(wrong), self.assertRaises(ValueError):
        radio.name_in(wrong)

  def test_a_file_adds_to_what_is_there(self):
    night = {'where': 'The roof', 'day': '2027-03-12'}
    data = with_sets('early')
    data = radio.named(data, {'name': 'DJ', 'music': 'Funk'})
    data = dj.with_night(radio.with_talk(data, 'Said before.'), dj.night(night, TODAY))
    file = {
      'name': 'Some Body',
      'music': ['Disco', 'House'],
      'nights': [night, {'where': 'The cellar', 'day': '2027-03-12', 'url': ''}],
      'top': ['A - B', 'C - D'],
    }
    new = radio.with_file(data, file, [a_set('last'), a_set('first')], TODAY, 0.5)
    self.assertEqual([one['title'] for one in new['sets']], ['last', 'first', 'early'])
    self.assertEqual(new['sets'][2], data['sets'][0])
    self.assertEqual((new['name'], new['music']), ('DJ', ['Disco', 'House']))
    self.assertEqual((new['top'], new['talk']), (['A - B', 'C - D'], ['Said before.']))
    # The same night isn't there twice.
    self.assertEqual([one['where'] for one in new['nights']], ['The roof', 'The cellar'])
    again = radio.with_file(new, file, [a_set('last')], TODAY, 0.9)
    self.assertEqual(again['sets'], new['sets'])
    self.assertEqual(len(again['nights']), 2)
    self.assertEqual(radio.with_file(new, {'called': 'X'}, [], TODAY, 0)['name'], 'X')
    with self.assertRaises(gigs.Wrong):
      radio.with_file(new, {'nights': [{'where': 'x', 'day': 'soon'}]}, [], TODAY, 0)


if __name__ == '__main__':
  unittest.main()
