"""The bands of the Studio (main/studio.py), with ones that nobody has heard of. Their pages, their
pass and what the radio plays of them are in app_test.py and station_test.py."""

from datetime import date
from datetime import datetime
from datetime import timedelta
import os
import sys
from types import SimpleNamespace
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import gigs
import studio

TODAY = date(2026, 5, 2)


def a_song(id, seconds=200):
  return {'id': id, 's': seconds}


class StudioTest(unittest.TestCase):
  def setUp(self):
    self.dates = []

  def plays(self, where, day, **more):
    date = studio.clean({'where': where, 'day': day, **more}, TODAY)
    self.dates = studio.added(self.dates, date, TODAY)

  def test_a_night_moves_by_itself_when_it_is_over(self):
    self.plays('The beach', '2026-07-10', url='tickets.example.com/1')
    self.plays('The roof', '2026-05-02', url='https://tickets.example.com/2')
    self.plays('A kitchen', '2019-03-01', url='https://tickets.example.com/3')
    self.plays('A garage', '2019-12-31')
    self.plays('The roof', '2025-06-01')
    coming = [(one['where'], one['url']) for one in gigs.coming(self.dates, TODAY)]
    self.assertEqual(
      coming,
      [
        ('The roof', 'https://tickets.example.com/2'),
        ('The beach', 'https://tickets.example.com/1'),
      ],
    )
    self.assertEqual(studio.next_date(self.dates, TODAY)['where'], 'The roof')
    years = lambda today: [
      (year, [one['where'] for one in its]) for year, its in studio.by_year(self.dates, today)
    ]
    before = [(2025, ['The roof']), (2019, ['A garage', 'A kitchen'])]
    self.assertEqual(years(TODAY), before)
    # There are no tickets for what is over.
    self.assertEqual({one['url'] for one in gigs.past(self.dates, TODAY)}, {''})
    tomorrow = TODAY + timedelta(days=1)
    self.assertEqual(studio.next_date(self.dates, tomorrow)['where'], 'The beach')
    self.assertEqual(years(tomorrow), [(2026, ['The roof']), *before])
    self.assertIsNone(studio.next_date([], TODAY))

  def test_what_is_no_date(self):
    for wrong in (
      {'day': ''},
      {'day': ' '},
      {'day': '2026-02-30'},
      {'day': '1020-01-01'},
      {'where': '  '},
      {'url': 'javascript:alert(1)'},
    ):
      with self.subTest(wrong), self.assertRaises(gigs.Wrong):
        studio.clean({'where': 'The beach', 'day': '2026-07-10', **wrong}, TODAY)

  def test_the_same_night_twice_is_one(self):
    self.plays('The beach', '2026-07-10')
    self.plays('The beach', '2026-07-10', url='https://tickets.example.com')
    self.plays(' The  beach ', '2026-07-10')
    self.assertEqual([one['url'] for one in self.dates], ['https://tickets.example.com'])
    # But not with one that they have taken down.
    self.dates = gigs.taken_down(self.dates, self.dates[0]['id'], datetime(2026, 5, 2))
    self.plays('The beach', '2026-07-10')
    self.assertEqual(len(gigs.coming(self.dates, TODAY)), 1)

  def test_there_is_room_for_so_many(self):
    night = lambda n, **at: (date(**at) + timedelta(days=n)).isoformat()
    for n in range(studio.MOST):
      self.plays('The beach', night(n, year=2026, month=6, day=1))
    with self.assertRaises(gigs.Wrong):
      self.plays('The roof', '2026-06-01')
    # The ones that are over have a place of their own.
    for n in range(studio.MOST_PAST):
      self.plays('The beach', night(n, year=2020, month=1, day=1))
    with self.assertRaises(gigs.Wrong):
      self.plays('The roof', '2020-01-01')

  def test_when_everybody_sees_a_band(self):
    signed = datetime(2026, 5, 1)
    row = SimpleNamespace(signed=signed, deal={'by': 'band'}, gone=None, created=signed)
    self.assertTrue(studio.is_out(row))
    self.assertFalse(studio.was_on_mtv(row))
    for what in ({'signed': None}, {'deal': None}, {'gone': signed}):
      self.assertFalse(studio.is_out(SimpleNamespace(**vars(row) | what)), what)
    row.created -= timedelta(days=30)
    self.assertTrue(studio.was_on_mtv(row))

  def test_a_band_that_is_there_already(self):
    rows = [SimpleNamespace(name=name) for name in ('Wet Socks', 'Τα Κουμπιά')]
    self.assertIs(studio.same('wet  socks', rows), rows[0])
    self.assertIs(studio.same('ΤΑ ΚΟΥΜΠΙΑ', rows), rows[1])
    self.assertIsNone(studio.same('Dry Socks', rows))

  def test_the_years_of_a_band(self):
    records = [{'year': 2022}, {'year': 0}, {'year': 2019}, {'year': 2015, 'gone': '2026-05-02'}]
    self.assertEqual(studio.years(records), (2019, 2022))
    self.assertIsNone(studio.years([{'year': 0}]))

  def test_what_a_band_has_brought_and_when(self):
    """One record for every day, the newest of that day. The songs that were here before anybody wrote
    the day down are no news."""
    records = [
      {'id': id, 'title': id, 'year': year} for id, year in (('a', 2001), ('b', 2020), ('c', 2010))
    ]
    came = {'a': ['2026-04-01', '2026-05-01'], 'b': ['2026-04-01'], 'c': [None]}
    songs = [
      {'id': '%s%d' % (id, n), 'record': id, 'place': n, **({'came': day} if day else {})}
      for id, days in came.items()
      for n, day in enumerate(days)
    ]
    found = [(day, record['id']) for day, record in studio.arrivals(records, songs)]
    self.assertEqual(found, [('2026-05-01', 'a'), ('2026-04-01', 'b')])
    self.assertEqual(studio.arrivals(records, []), [])

  def test_every_band_has_a_turn_on_the_radio(self):
    songs = [('a', a_song('a%d' % n)) for n in range(20)]
    songs += [('b', a_song('b0')), ('c', a_song('c0')), ('c', a_song('long', studio.LONGEST + 1))]
    played = set()
    for hour in range(100):
      found = studio.on_radio(songs, hour)
      # One of each before the second one of anybody, and no more than its share.
      self.assertEqual({ref for _place, ref, _song in found[:3]}, {'a', 'b', 'c'})
      self.assertEqual([ref for _place, ref, _song in found].count('a'), studio.SHARE)
      ids = [song['id'] for _place, _ref, song in found]
      self.assertEqual(len(ids), len(set(ids)))
      places = [place for place, _ref, _song in found]
      self.assertEqual(places, sorted(set(places)))
      self.assertLess(places[-1], studio.PLACES)
      self.assertEqual(found, studio.on_radio(list(reversed(songs)), hour))
      played.update(ids)
    self.assertEqual(played, {song['id'] for _ref, song in songs} - {'long'})
    self.assertEqual(studio.on_radio([], 1), [])

  def test_many_bands_take_turns_from_hour_to_hour(self):
    songs = [('band%d' % n, a_song('song%d' % n)) for n in range(30)]
    hours = [studio.on_radio(songs, hour) for hour in range(60)]
    self.assertEqual({len(found) for found in hours}, {studio.PLACES})
    self.assertEqual(len({ref for found in hours for _place, ref, _song in found}), 30)

  def test_how_a_song_looks_on_the_radio(self):
    self.assertEqual(studio.picture([]), '5' * studio.PICTURE)
    drawn = studio.picture('0az' * 200)
    self.assertRegex(drawn, r'^\d{%d}$' % studio.PICTURE)
    self.assertGreater(len(set(drawn)), 1)


if __name__ == '__main__':
  unittest.main()
