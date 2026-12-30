"""The concerts of a band on Poures TV, its line in chalk and its show at half-time (gigs.py)."""

from datetime import date
from datetime import datetime
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from live_score_test import Court

import gigs  # noqa: E402

TODAY = date(2027, 3, 10)
NOW = datetime(2027, 3, 10, 18, 30)


def a_gig(where='The cellar', day='', stage='pub', url=''):
  values = {'stage': stage, 'where': where, 'day': day, 'url': url}
  return gigs.clean(values, TODAY)


class GigsTest(unittest.TestCase):
  def test_what_goes_on_a_poster(self):
    real = a_gig('  The   cellar ', '2027-03-10', url='tickets.example.com/1')
    self.assertEqual((real['where'], real['day']), ('The cellar', '2027-03-10'))
    self.assertEqual(real['url'], 'https://tickets.example.com/1')
    self.assertEqual(len(a_gig('x' * 100)['where']), gigs.WHERE)
    self.assertNotEqual(a_gig()['id'], a_gig()['id'])
    # Nobody sells tickets for another universe.
    self.assertEqual(a_gig(url='https://example.com/')['url'], '')

  def test_what_does_not(self):
    link = {'day': '2027-04-01'}
    for wrong in (
      {'where': '   '},
      {'stage': 'garage'},
      {'stage': None},
      {'day': '2027-02-30'},
      {'day': 'tomorrow'},
      {'day': '2027-03-09'},
      link | {'url': 'javascript:alert(1)//.'},
      link | {'url': 'http://example.com/'},
      link | {'url': 'https://nowhere'},
      link | {'url': 'https://example.com/a b'},
      link | {'url': 'https://example.com/' + 'a' * 300},
    ):
      with self.subTest(wrong), self.assertRaises(gigs.Wrong):
        gigs.clean({'stage': 'pub', 'where': 'The cellar', 'day': '', 'url': ''} | wrong, TODAY)

  def test_the_wall(self):
    """The real ones by their day, then the rest with the newest first."""
    wall = []
    for one in (
      a_gig('The moon'),
      a_gig('June', '2027-06-01', 'festival'),
      a_gig('Mars', stage='stadium'),
      a_gig('Tonight', '2027-03-10'),
    ):
      wall = gigs.added(wall, one)
    names = lambda found: [one['where'] for one in found]
    self.assertEqual(names(gigs.coming(wall, TODAY)), ['Tonight', 'June', 'Mars', 'The moon'])
    # A real one is over with its day, and nobody has to take it down.
    self.assertEqual(names(gigs.coming(wall, TODAY + timedelta(1))), ['June', 'Mars', 'The moon'])
    # What was taken down can come back for an hour.
    down = gigs.taken_down(wall, wall[0]['id'], NOW)
    self.assertEqual(names(gigs.coming(down, TODAY)), ['Tonight', 'June', 'Mars'])
    self.assertEqual(gigs.put_back(down, wall[0]['id']), wall)
    self.assertEqual(len(gigs.swept(down, TODAY, NOW + timedelta(minutes=59))), 4)
    self.assertEqual(len(gigs.swept(down, TODAY, NOW + timedelta(minutes=61))), 3)

  def test_the_wall_is_only_so_big(self):
    wall = [a_gig(str(n), '2027-03-10') for n in range(gigs.MOST)]
    with self.assertRaises(gigs.Wrong):
      gigs.added(wall, a_gig())
    down = gigs.taken_down(wall, wall[0]['id'], NOW)
    self.assertEqual(len(gigs.added(down, a_gig())), gigs.MOST + 1)
    # What is over takes no place on it.
    self.assertEqual(gigs.swept(wall, TODAY + timedelta(1), NOW), [])

  def test_they_take_turns_on_the_channel(self):
    wall = [a_gig('June', '2027-06-01'), a_gig('Mars'), a_gig('Tonight', '2027-03-10')]

    def in_an_hour(wall, today):
      turns = [NOW + timedelta(minutes=gigs.TURN * n) for n in range(12)]
      return [gigs.on_the_wall(wall, today, now)['where'] for now in turns]

    found = in_an_hour(wall, TODAY - timedelta(1))
    self.assertEqual({name: found.count(name) for name in found}, dict.fromkeys(found, 4))
    # Tonight's has every other turn, and then some.
    found = in_an_hour(wall, TODAY)
    self.assertEqual(
      {name: found.count(name) for name in found}, {'Tonight': 8, 'June': 2, 'Mars': 2}
    )
    self.assertEqual(set(in_an_hour(wall[1:2], TODAY)), {'Mars'})
    self.assertIsNone(gigs.on_the_wall([], TODAY, NOW))

  def test_the_back_of_the_t_shirt(self):
    """Another universe has the days that ours doesn't."""
    wall = [a_gig('June', '2027-06-01'), *(a_gig(str(n)) for n in range(8))]
    days = [day for day, _one in gigs.tour(wall, TODAY)]
    self.assertEqual(days[:3], ['01.06.27', '30.02', '31.04'])
    self.assertEqual(len(days), 9)
    for text in gigs.NEVER:
      day, month = map(int, text.split('.'))
      with self.assertRaises(ValueError):
        date(2028, month, day)

  def test_the_chalk_wipes_itself(self):
    line = {'text': 'Do not erase', 'at': NOW.isoformat(), 'own': True}
    self.assertEqual(gigs.hours_left(line, NOW + timedelta(hours=2)), 22)
    self.assertEqual(gigs.chalk(line, NOW + timedelta(hours=23)), line)
    self.assertIsNone(gigs.chalk(line, NOW + timedelta(hours=24)))
    self.assertIsNone(gigs.chalk(line | {'gone': NOW.isoformat()}, NOW))
    self.assertIsNone(gigs.chalk({}, NOW))
    for idea in gigs.IDEAS:
      self.assertLessEqual(len(idea), gigs.LINE)

  def test_the_song_of_the_show(self):
    records = [{'songs': [{'video': 'a'}, {'video': 'b'}]}, {'songs': [{'video': 'c'}]}]
    self.assertEqual(gigs.song_of({'records': records}, {'song': 'c'})['video'], 'c')
    # One that has left the file since then, and a show that has never been touched.
    for halftime in ({'song': 'gone'}, {}):
      self.assertEqual(gigs.song_of({'records': records}, halftime)['video'], 'a')

  def test_half_time_is_the_first_break_between_two_sets(self):
    court = Court()
    self.assertFalse(gigs.is_half_time(court.score))
    # The break after three games is only for the ends.
    self.assertFalse(gigs.is_half_time(court.games('000').score))
    self.assertTrue(gigs.is_half_time(court.games('000').score))
    self.assertFalse(gigs.is_half_time(court.points('0').score))
    self.assertFalse(gigs.is_half_time(court.games('1' * 6).score))


if __name__ == '__main__':
  unittest.main()
