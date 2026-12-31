"""What the random segments of Poures TV are drawn from (main/segments.py), with people that nobody
knows."""

from datetime import date
from datetime import timedelta
import os
import random
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import i18n  # noqa: E402
import seasons  # noqa: E402
import segments  # noqa: E402

DAY = date(2026, 5, 13)


def row(day, one, other, sets, other_sets):
  """As in match_cache.rows(): the rest of it is the Elo."""
  return (day, one, other, sets, other_sets, 1500.0, 1500.0, 10.0, -10.0)


ROWS = [
  row(date(2025, 3, 2), 'ann', 'ben', 2, 0),
  row(DAY, 'ben', 'ann', 2, 1),
  row(DAY, 'ann', 'cat', 1, 1),
  row(date(2026, 5, 20), 'cat', 'dan', 0, 2),
]


class SegmentsTest(unittest.TestCase):
  def test_the_ranking_of_an_old_day(self):
    history = {
      'ann': [('2025-03-02', 1516), ('2026-05-13', 1530)],
      'ben': [('2025-03-02', 1484), ('2026-05-13', 1540)],
      'cat': [('2026-05-20', 1700)],
    }
    find = lambda *day: segments.standing(history, date(*day), active_days=100)
    self.assertEqual(find(2025, 3, 2), [('ann', 1516), ('ben', 1484)])
    self.assertEqual(find(2026, 5, 13), [('ben', 1540), ('ann', 1530)])
    # Before anybody had played, and after they had all stopped.
    self.assertEqual(find(2025, 3, 1), [])
    self.assertEqual(find(2026, 2, 1), [])

  def test_the_numbers_of_all_the_matches(self):
    self.assertEqual(segments.days_of(ROWS)[DAY], [1, 2])
    found = segments.counts(ROWS)
    self.assertEqual((found.matches, found.sets, found.won, found.sweeps), (4, 9, 3, 2))
    # Whoever won on the thirteenth. Nobody did in the one that they left at one set each.
    self.assertEqual(found.unlucky, 1)
    self.assertEqual(dict(found.weekdays), {6: 1, 2: 3})
    self.assertEqual(segments.played(ROWS)['ann'], (3, date(2025, 3, 2)))
    self.assertEqual(segments.played(ROWS)['dan'], (1, date(2026, 5, 20)))
    met = segments.met(ROWS)
    self.assertEqual(met[frozenset(('ben', 'ann'))], 2)
    self.assertEqual(segments.only_first(met), frozenset(('ann', 'ben')))
    for nobody in ({}, {'ann': 3, 'ben': 3, 'cat': 1}):
      self.assertIsNone(segments.only_first(segments.Counter(nobody)))
    self.assertEqual(segments.counts([]).weekdays, {})

  def test_the_moves_of_a_game(self):
    text = '1. e4 {[%clk 0:02:59]} 1... e5 {hm} 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0'
    moves = ['e4', 'e5', 'Bc4', 'Nc6', 'Qh5', 'Nf6', 'Qxf7#']
    self.assertEqual(segments.moves_in(text), moves)
    self.assertEqual(segments.moves_in(None), [])
    self.assertTrue(segments.is_mate({'_moves': text}))
    self.assertFalse(segments.is_mate({'_moves': text, 'FEN': '8/8/8/8/8/8/8/8 w - - 0 1'}))
    self.assertFalse(segments.is_mate({'_moves': '1. e4 e5 1/2-1/2'}))
    self.assertFalse(segments.is_mate({}))

  def test_four_answers_and_one_of_them_is_right(self):
    for right in (4, 7, 19, 20, 21, 101, 912, 30_125):
      for seed in range(40):
        found, at = segments.among_numbers(right, random.Random(seed))
        self.assertEqual(found[at], right)
        self.assertEqual(found, sorted(set(found)))
        self.assertEqual(len(found), segments.ANSWERS)
        self.assertGreater(found[0], 0)
    years = range(2015, 2026)
    seen = set()
    for seed in range(40):
      found, at = segments.among(2020, years, random.Random(seed), order=lambda year: year)
      self.assertEqual((found[at], len(set(found)), found), (2020, 4, sorted(found)))
      found, at = segments.among('ann', 'ann ben cat dan eve'.split(), random.Random(seed))
      self.assertEqual((found[at], len(set(found))), ('ann', 4))
      seen.add(at)
    self.assertEqual(seen, {0, 1, 2, 3})  # nobody learns where it is
    # There aren't four of them.
    self.assertIsNone(segments.among('ann', ['ann', 'ben', 'ben', 'cat'], random.Random(1)))

  def test_every_way_that_a_match_can_end(self):
    self.assertEqual(segments.scores((1, 2)), [(2, 0), (2, 1), (0, 2), (1, 2)])
    for sets in ((2, 0), (3, 1), (0, 3)):
      self.assertIn(sets, segments.scores(sets))

  def test_the_riddles(self):
    for one in (*segments.RIDDLES, *segments.SLAM_RIDDLES):
      self.assertEqual(len({*one.answers}), segments.ANSWERS, one.text)
      self.assertIn(one.right, range(segments.ANSWERS), one.text)
      self.assertTrue(one.more, one.text)
    # What a right answer wins only goes up.
    self.assertEqual(list(segments.PRIZES), sorted({*segments.PRIZES}))

  def test_everything_is_said_in_every_language(self):
    texts = list(segments.all_the_jokes())
    self.assertGreater(len(texts), 200)
    greek = [text for text in texts if re.search('[α-ω]', text)]
    for lang, words in i18n.WORDS.items():
      self.assertEqual([text for text in greek if not words.get(text)], [], lang)
    # It is for the whole table, and nothing of a card table is on every TV.
    for text in texts:
      for said in (text, *(words.get(text, '') for words in i18n.WORDS.values())):
        self.assertNotRegex(said.lower(), 'poker|πόκερ|покер')
        self.assertNotIn('None', said)  # app_test looks for one that got out

  def test_the_cups_of_the_next_seasons(self):
    for month in range(1, 13):
      cups = segments.cups_ahead(date(2027, month, 28))
      # One of each season, and the first is the one that the draw of today would have.
      self.assertEqual({season for _name, season in cups}, set(seasons.SLAM_NAMES))
      self.assertEqual(cups[0][0], seasons.slam_name(date(2027, month, 28)))
      self.assertEqual({*segments.TRIPS}, set(seasons.SLAM_NAMES))
      self.assertEqual({*segments.DELAYS}, set(seasons.SLAM_NAMES))
    names = [name for name, _season in segments.cups_ahead(date(2026, 12, 31))]
    self.assertEqual(
      names, ['Pouralian Open 2027', 'Poures Garros 2027', 'Wimblemash 2027', 'Us Open 2027']
    )
    # The one that is on the site has its own date.
    left = segments.cups_ahead(date(2026, 12, 31), known=['Pouralian Open 2027'])
    self.assertEqual([name for name, _season in left], names[1:])

  def test_the_signs_of_the_stars(self):
    first = date(2024, 1, 1)
    days = [first + timedelta(n) for n in range(366)]
    turns = [segments.sign_of(day) for day in days]
    self.assertEqual({*turns}, set(range(12)))
    # Each is one piece of the year, and the last day of one is the one before the next.
    changes = [day for day, one, other in zip(days, turns, turns[1:]) if one != other]
    self.assertEqual(len(changes), 12)
    for day in changes:
      number = segments.sign_of(day)
      self.assertEqual(segments.last_day(number), (day.month, day.day))
    self.assertEqual(segments.sign_of(date(2026, 12, 31)), segments.sign_of(date(2027, 1, 1)))


if __name__ == '__main__':
  unittest.main()
