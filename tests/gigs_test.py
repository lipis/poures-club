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


def names(found):
  return [one['where'] for one in found]


class GigsTest(unittest.TestCase):
  def test_what_goes_on_a_poster(self):
    real = a_gig('  The   cellar ', '2027-03-10', url='tickets.example.com/1')
    self.assertEqual((real['where'], real['day']), ('The cellar', '2027-03-10'))
    self.assertEqual(real['url'], 'https://tickets.example.com/1')
    self.assertEqual(len(a_gig('x' * 100)['where']), gigs.WHERE)
    self.assertNotEqual(a_gig()['id'], a_gig()['id'])
    # Nobody sells tickets for another universe, nor for the past.
    self.assertEqual(a_gig(url='https://example.com/')['url'], '')
    old = a_gig('The garage', '2015-06-20', url='https://example.com/')
    self.assertEqual((old['day'], old['url']), ('2015-06-20', ''))

  def test_what_does_not(self):
    link = {'day': '2027-04-01'}
    for wrong in (
      {'where': '   '},
      {'stage': 'garage'},
      {'stage': None},
      {'day': '2027-02-30'},
      {'day': 'tomorrow'},
      {'day': '1954-07-04'},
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
      wall = gigs.added(wall, one, TODAY)
    self.assertEqual(names(gigs.coming(wall, TODAY)), ['Tonight', 'June', 'Mars', 'The moon'])
    # A real one is over with its day, and nobody has to take it down.
    self.assertEqual(names(gigs.coming(wall, TODAY + timedelta(1))), ['June', 'Mars', 'The moon'])
    # What was taken down can come back for an hour.
    down = gigs.taken_down(wall, wall[0]['id'], NOW)
    self.assertEqual(names(gigs.coming(down, TODAY)), ['Tonight', 'June', 'Mars'])
    self.assertEqual(gigs.put_back(down, wall[0]['id']), wall)
    self.assertEqual(len(gigs.swept(down, NOW + timedelta(minutes=59))), 4)
    self.assertEqual(len(gigs.swept(down, NOW + timedelta(minutes=61))), 3)

  def test_the_wall_is_only_so_big(self):
    wall = [a_gig(str(n), '2027-03-10') for n in range(gigs.MOST)]
    with self.assertRaises(gigs.Wrong):
      gigs.added(wall, a_gig(), TODAY)
    down = gigs.taken_down(wall, wall[0]['id'], NOW)
    self.assertEqual(len(gigs.added(down, a_gig(), TODAY)), gigs.MOST + 1)
    # What is over takes no place on it, and history has a lot more of them.
    self.assertEqual(len(gigs.added(wall, a_gig(), TODAY + timedelta(1))), gigs.MOST + 1)
    self.assertEqual(len(gigs.added(wall, a_gig('Before', '2020-01-01'), TODAY)), gigs.MOST + 1)
    old = [a_gig(str(n), '2020-01-01') for n in range(gigs.MOST_PAST)]
    with self.assertRaises(gigs.Wrong):
      gigs.added(old, a_gig('Before', '2020-01-02'), TODAY)
    self.assertEqual(len(gigs.added(old, a_gig(), TODAY)), gigs.MOST_PAST + 1)

  def test_the_same_one_twice_is_one(self):
    wall = [a_gig('June', '2027-06-01')]
    self.assertEqual(gigs.added(wall, a_gig('June', '2027-06-01'), TODAY), wall)
    for other in (a_gig('July', '2027-06-01'), a_gig('June', '2027-06-02'), a_gig('June')):
      self.assertEqual(len(gigs.added(wall, other, TODAY)), 2)

  def test_what_is_over_is_history(self):
    wall = [
      a_gig('June', '2027-06-01'),
      a_gig('The garage', '2015-06-20'),
      a_gig('Mars'),
      a_gig('The cellar', '2021-07-23'),
      a_gig('Tonight', '2027-03-10'),
    ]
    self.assertEqual(names(gigs.past(wall, TODAY)), ['The cellar', 'The garage'])
    self.assertEqual(names(gigs.coming(wall, TODAY)), ['Tonight', 'June', 'Mars'])
    tomorrow = TODAY + timedelta(1)
    self.assertEqual(names(gigs.past(wall, tomorrow)), ['Tonight', 'The cellar', 'The garage'])
    # It stays, however long ago it was. One that was taken out can come back for an hour.
    self.assertEqual(gigs.swept(wall, NOW + timedelta(days=3650)), wall)
    out = gigs.taken_down(wall, wall[1]['id'], NOW)
    self.assertEqual(names(gigs.past(out, TODAY)), ['The cellar'])
    self.assertEqual(gigs.put_back(out, wall[1]['id']), wall)
    self.assertEqual(len(gigs.swept(out, NOW + timedelta(minutes=61))), 4)
    # It never comes up on the channel again.
    turns = [NOW + timedelta(minutes=gigs.TURN * n) for n in range(24)]
    shown = {gigs.on_the_wall(wall, TODAY, now)['where'] for now in turns}
    self.assertEqual(shown, {'Tonight', 'June', 'Mars'})

  def test_what_the_file_of_the_band_knows(self):
    """Until somebody has said yes to it, or has written one for the same day themselves."""
    row = lambda where, day: {'stage': 'pub', 'where': where, 'day': day}
    file = {'gigs': [row('The garage', '2015-06-20'), row('The cellar', '2021-07-23')]}
    self.assertEqual(names(gigs.known(file, [])), ['The cellar', 'The garage'])
    wall = [a_gig('In the cellar, at last', '2021-07-23')]
    self.assertEqual(names(gigs.known(file, wall)), ['The garage'])
    self.assertEqual(len(gigs.known(file, gigs.taken_down(wall, wall[0]['id'], NOW))), 2)
    self.assertEqual(gigs.known({}, wall), [])

  def test_whoever_goes_says_so_once(self):
    wall = [a_gig('June', '2027-06-01'), a_gig('The garage', '2015-06-20'), a_gig('Mars')]
    june, garage, mars = (one['id'] for one in wall)
    for id, who in ((june, 7), (june, 8), (june, 7), (garage, 7), (mars, 7), ('nothing', 7)):
      wall = gigs.told(wall, id, who, True)
    # Nobody goes to another universe. Whoever says it again is there once.
    self.assertEqual([one.get('fans') for one in wall], [[8, 7], [7], None])
    # One that is coming is on nobody's back yet.
    self.assertEqual(gigs.nights(wall, 7, TODAY), [(date(2015, 6, 20), 'The garage')])
    self.assertEqual(gigs.nights(wall, 8, TODAY), [])
    later = gigs.nights(wall, 7, date(2027, 6, 2))
    self.assertEqual([where for _day, where in later], ['June', 'The garage'])
    wall = gigs.told(wall, june, 7, False)
    self.assertEqual([one.get('fans') for one in wall], [[8], [7], None])
    self.assertEqual(gigs.told(wall, june, 7, False), wall)
    # What was taken out is on no back either.
    self.assertEqual(gigs.nights(gigs.taken_down(wall, garage, NOW), 7, TODAY), [])

  def test_whoever_was_coming_stays_when_it_is_only_written_better(self):
    wall = gigs.told([a_gig('Jnue', '2027-06-01')], None, 7, True)
    wall = gigs.told(wall, wall[0]['id'], 7, True)
    # While both are up, each has its own.
    self.assertNotIn('fans', gigs.added(wall, a_gig('June', '2027-06-01'), TODAY)[-1])
    down = gigs.taken_down(wall, wall[0]['id'], NOW)
    self.assertEqual(gigs.added(down, a_gig('June', '2027-06-01'), TODAY)[-1]['fans'], [7])
    self.assertNotIn('fans', gigs.added(down, a_gig('June', '2027-06-02'), TODAY)[-1])
    dream = gigs.taken_down([a_gig('Mars')], None, NOW)
    self.assertNotIn('fans', gigs.added(dream, a_gig('Venus'), TODAY)[-1])

  def test_accounts_that_are_gone(self):
    fans = lambda wall: [one.get('fans') for one in wall]
    wall = [
      a_gig('June', '2027-06-01') | {'fans': [1, 2, 3]},
      a_gig('The garage', '2015-06-20') | {'fans': [2]},
      a_gig('Mars'),
    ]
    self.assertEqual(fans(gigs.without(wall, {2})), [[1, 3], [], None])
    # Two accounts of one person: the one that stays has all of their nights, and none twice.
    self.assertEqual(fans(gigs.without(wall, {2}, kept=1)), [[1, 3], [1], None])
    self.assertEqual(fans(gigs.without(wall, {2, 3}, kept=9)), [[1, 9], [9], None])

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
    # What has been comes first, and only the last few nights of it.
    old = [a_gig(str(year), '%d-05-04' % year) for year in range(2000, 2020)]
    found = gigs.tour([*wall, *old], TODAY)
    self.assertEqual(
      [one['where'] for _day, one in found[: gigs.LATELY + 1]],
      [*map(str, range(2012, 2020)), 'June'],
    )
    self.assertEqual(found[0][0], '04.05.12')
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
