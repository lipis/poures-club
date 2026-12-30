"""The numbers, the mountain and the file of the hidden page of the champion."""

import collections
from datetime import date
from datetime import timedelta
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import champ

ME, ANN, BEN = 'me', 'ann', 'ben'
FIRST, TODAY = date(2021, 1, 4), date(2021, 6, 30)  # a Monday, and a Wednesday


def story(*results):
  """(day, one, two, sets, sets, Elo that one wins) as match_cache.rows() has them."""
  elos, rows = collections.defaultdict(lambda: 1500), []
  for day, one, two, sets1, sets2, diff in results:
    rows.append((day, one, two, sets1, sets2, elos[one], elos[two], diff, -diff))
    elos[one] += diff
    elos[two] -= diff
  return rows


ROWS = story(
  (FIRST, ME, ANN, 3, 0, 20),
  (date(2021, 1, 10), ANN, ME, 1, 3, -10),
  (date(2021, 2, 1), ANN, BEN, 3, 2, 10),
  (date(2021, 2, 2), ME, ANN, 2, 3, -40),
  (date(2021, 2, 3), BEN, ME, 0, 3, -20),
  (date(2021, 2, 10), ME, ANN, 3, 1, 25),
  (date(2021, 2, 10), ME, BEN, 3, 0, 5),
  (date(2021, 6, 1), ANN, ME, 3, 0, 15),
  (date(2021, 6, 2), ANN, ME, 2, 2, 0),
)


class ChampTest(unittest.TestCase):
  def numbers(self, rows=ROWS, me=ME, today=TODAY):
    return champ.numbers(rows, me, today, 365)

  def test_matches_from_their_side_of_the_net(self):
    matches = champ.matches_of(ROWS, ME)
    self.assertEqual([match.index for match in matches], [0, 1, 3, 4, 5, 6, 7, 8])
    self.assertEqual(matches[1], (1, date(2021, 1, 10), ANN, 3, 1, 1520, 10))
    self.assertEqual(champ.score(matches), (19, 10))
    self.assertIsNone(self.numbers(me='nobody'))

  def test_numbers(self):
    numbers = self.numbers()
    for key, value in {
      'first': FIRST,
      'matches': 8,
      'won': 5,
      'lost': 2,
      'sets': 19,
      'against': 10,
      'whitewashes': 3,
      'court_days': 7,
      'clean_days': 4,
      'answers': [1, 0, 1],
      'most_lost': 1,
      'on_top': True,
      'days': 29 + 140,
      'others_days': 8,
      'passed': {},
      'under': [],
      'last_great': None,
      'years': [],
      'years_in_a_row': 0,
    }.items():
      self.assertEqual(numbers[key], value, key)
    self.assertEqual([match.index for match in numbers['streak']], [4, 5, 6])
    self.assertEqual(numbers['unbeaten']['days'], (date(2021, 6, 1) - date(2021, 2, 2)).days)
    self.assertEqual(numbers['unbeaten']['end'].index, 7)
    self.assertAlmostEqual(numbers['odds'], 10 / 29)
    # The year counts once it is over.
    self.assertEqual(self.numbers(today=date(2022, 1, 1))['years'], [2021])
    self.assertEqual(self.numbers(today=date(2022, 1, 1))['years_in_a_row'], 1)

  def test_rivals(self):
    ann, ben = self.numbers()['rivals']
    self.assertEqual((ann['who'], ann['matches'], ann['sets']), (ANN, 6, 10))
    self.assertEqual([match.index for match in ann['wins']], [3, 7])
    self.assertEqual((ben['who'], ben['matches'], ben['wins']), (BEN, 2, []))
    # What each of them took home, and it adds up to all that the champion won.
    self.assertEqual((ann['given'], ben['given']), (3, 2))
    self.assertEqual(ann['given'] + ben['given'], self.numbers()['won'])

  def test_the_shelves_of_the_garage(self):
    given = {'a': 2, 'b': 0, 'c': 9, 'd': 1, 'e': 4}
    rows = [{'who': who, 'given': cars} for who, cars in given.items()]
    for me, shown in (
      (None, 'cead'),  # the most cars first, and none for whoever never lost
      ('d', 'dcea'),  # whoever is looking has theirs in front
      ('b', 'cead'),
    ):
      with self.subTest(me=me):
        self.assertEqual(''.join(row['who'] for row in champ.shelves(rows, me)), shown)

  def test_weeks(self):
    visits = self.numbers()['visits']
    (year, weeks), *more = visits['rows']
    self.assertEqual((year, more, visits['total'], len(weeks)), (2021, [], 26, 26))
    self.assertEqual(visits['came'], 4)
    self.assertEqual(
      {week['week']: week['state'] for week in weeks if week['state']},
      {1: 'won', 5: 'lost', 6: 'won', 22: 'lost'},  # one defeat is enough
    )
    # A week belongs to the year of its Thursday, also around New Year.
    rows = story((date(2024, 12, 31), ME, ANN, 3, 0, 10))
    visits = self.numbers(rows, today=date(2025, 1, 6))['visits']
    self.assertEqual([(year, len(weeks)) for year, weeks in visits['rows']], [(2025, 2)])

  def test_ladder(self):
    self.assertEqual(champ.ladder(7 * 300)[:3], [*champ.GREATS[:2], (None, 300)])
    self.assertEqual(champ.ladder(0)[-1], (None, 0))
    for days, name, left in (
      (286 * 7, 'Pete Sampras', 7),  # as many weeks: above, and past them in the next one
      (287 * 7 - 1, 'Pete Sampras', 1),
      (287 * 7, 'Roger Federer', 24 * 7),
    ):
      ladder = [name for name, _weeks in champ.ladder(days)]
      self.assertEqual(ladder.index(None), 2)
      self.assertEqual(champ.next_great(days, TODAY), (name, TODAY + timedelta(left)))
    self.assertIsNone(champ.next_great(429 * 7, TODAY))

  def test_the_day_they_went_past_each_of_them(self):
    week = timedelta(7)
    day = lambda weeks: FIRST + weeks * week
    # 150 weeks on top, 10 of somebody else, and again until now.
    reigns = lambda today: [
      (ANN, FIRST - week, FIRST, 7),
      (ME, FIRST, day(150), 150 * 7),
      (BEN, day(150), day(160), 70),
      (ME, day(160), today, (today - day(160)).days),
    ]
    greats = {'Andre Agassi': day(102), 'Björn Borg': day(110)}
    self.assertEqual(champ.passed(reigns(day(180)), ME), greats)
    self.assertEqual(champ.passed(reigns(day(181)), ME), greats | {'John McEnroe': day(181)})
    self.assertEqual(champ.passed(reigns(day(181)), ANN), {})
    # With a match today, today counts already.
    early = [(ME, FIRST, day(102) - timedelta(1), 102 * 7)]
    self.assertEqual(champ.passed(early, ME), {'Andre Agassi': day(102) - timedelta(1)})
    # It is the day that next_great() said.
    for weeks in (100, 180, 209):
      name, then = champ.next_great(weeks * 7 + 3, TODAY)
      days = weeks * 7 + 3 + (then - TODAY).days
      reign = (ME, then - timedelta(days), then, days)
      self.assertEqual(champ.passed([reign], ME)[name], then)

  def test_whose_days_are_under_theirs(self):
    passed = {'John McEnroe': FIRST, champ.RAFA: FIRST + timedelta(300)}
    under = lambda days: champ.under(passed, FIRST + timedelta(days))
    self.assertEqual(champ.under({}, TODAY), [])
    self.assertEqual(under(300), [(champ.RAFA, 1463, True)])
    self.assertEqual(under(306), [(champ.RAFA, 1463, True)])
    self.assertEqual(under(307), [(champ.RAFA, 1463, False)])
    # Whoever else it is, they are there for a week.
    passed['Pete Sampras'] = FIRST + timedelta(900)
    self.assertEqual(under(906), [('Pete Sampras', 2002, True), (champ.RAFA, 1463, False)])
    self.assertEqual(under(907), [(champ.RAFA, 1463, False)])

  def test_years_in_a_row(self):
    years = [2020, 2022, 2023]
    for last, count in ((2023, 2), (2024, 0), (2020, 1)):
      self.assertEqual(champ.in_a_row(years, last), count, last)

  def test_moments(self):
    moments = {moment['kind']: moment for moment in self.numbers()['moments']}
    self.assertEqual(
      list(moments), ['first', 'worst', 'away', 'streak', 'peak', 'back', 'quiet', 'today']
    )
    self.assertEqual((moments['worst']['n'], moments['worst']['won']), (40, False))
    self.assertEqual((moments['away']['who'], moments['away']['n']), (ANN, 8))
    self.assertEqual((moments['back']['day'], moments['back']['n']), (date(2021, 2, 10), 140))
    self.assertEqual((moments['peak']['elo'], moments['peak']['others']), (1540, 1520))
    self.assertEqual((moments['streak']['n'], moments['streak']['sets']), (3, (9, 1)))
    self.assertEqual((moments['quiet']['who'], moments['quiet']['since']), (ANN, date(2021, 2, 2)))
    self.assertEqual((moments['today']['elo'], moments['today']['gap']), (1525, 15))
    # Somebody else is on top, and the first day was the only one.
    other = self.numbers(me=BEN)
    self.assertFalse(other['on_top'])
    self.assertIsNone(other['next_great'])
    self.assertLess(other['moments'][-1]['gap'], 0)
    alone = self.numbers(story((TODAY, ME, ANN, 3, 0, 20)))
    self.assertEqual([moment['kind'] for moment in alone['moments']], ['first', 'peak', 'today'])
    # Whoever was on top before their first match is none of their days.
    later = self.numbers(story((FIRST, ANN, BEN, 3, 0, 5), (date(2021, 3, 1), ME, ANN, 3, 0, 20)))
    self.assertEqual([moment['kind'] for moment in later['moments']], ['first', 'peak', 'today'])
    self.assertEqual((later['others_days'], later['on_top']), (56, True))

  def test_mountain(self):
    numbers = self.numbers()
    theirs, others = numbers['mountain']['theirs'], numbers['mountain']['others']
    for line in (theirs, others):
      self.assertEqual((line[0][0], line[-1][0]), (-champ.MARGIN, champ.WIDTH + champ.MARGIN))
      self.assertEqual(sorted(line), line)
      self.assertTrue(all(0 < y < champ.HEIGHT for _x, y in line))
    # Every flag stands on it, the first and the last one inside of it, and it turns only
    # now and then between them.
    corners = {(round(x / 10, 6), round(y / 4, 6)) for x, y in theirs}
    for moment in numbers['moments']:
      self.assertIn((round(moment['x'], 6), round(moment['y'], 6)), corners, moment['kind'])
    self.assertEqual((numbers['moments'][0]['x'], numbers['moments'][-1]['x']), (6, 94))
    days = {moment['day'] for moment in numbers['moments']}
    self.assertLessEqual(len(theirs), 2 + len(days) + (TODAY - FIRST).days // champ.TURN + 1)
    self.assertGreater(numbers['mountain']['snow'], min(y for _x, y in theirs))
    # The first day: no way to go yet.
    alone = self.numbers(story((TODAY, ME, ANN, 3, 0, 20)))
    self.assertEqual({moment['x'] for moment in alone['moments']}, {6})

  def test_file(self):
    words = dict.fromkeys(champ.WORDS, ' some words ') | {'total': '{n} balls'}
    good = {
      'match': '12',
      'at': '2021-02-10T09:30',
      'each': 80,
      'words': dict.fromkeys(champ.LANGS, words),
    }
    file = champ.clean(good | {'more': 'of it'})
    self.assertEqual(sorted(file), ['at', 'each', 'match', 'words'])
    self.assertEqual((file['match'], file['at']), (12, '2021-02-10T09:30:00'))
    self.assertEqual(file['words']['da']['story'], 'some words')
    without = {key: value for key, value in words.items() if key != 'end'}
    for wrong in (
      None,
      [],
      {},
      good | {'match': 'x'},
      good | {'at': '10 February'},
      good | {'each': -1},
      good | {'words': {'el': words}},
      good | {'words': dict.fromkeys(champ.LANGS, without)},
      good | {'words': dict.fromkeys(champ.LANGS, words | {'end': ' '})},
      good | {'words': dict.fromkeys(champ.LANGS, words | {'total': 'a lot'})},
    ):
      with self.assertRaises(ValueError):
        champ.clean(wrong)


if __name__ == '__main__':
  unittest.main()
