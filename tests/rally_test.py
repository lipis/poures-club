"""The rally on the tennis pages: who has one, where its marks are and when it is over."""

import os
import sys
import unittest
from collections import namedtuple
from datetime import date
from datetime import timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import rally  # noqa: E402

TODAY = date(2026, 12, 27)
CLUB = {'ann', 'bob', 'cat', 'dan', 'eve'}

Match = namedtuple('Match', 'key date player1_key player2_key surface')


def ago(days):
  return TODAY - timedelta(days)


def played(**days):
  """Matches of ann, oldest first, by their name: bob_1=900 is one with bob, 900 days ago."""
  match_dbs = [
    Match(name, ago(far), *sorted(['ann', name.split('_')[0]]), 'clay' if far > 500 else 'hard')
    for name, far in days.items()
  ]
  return sorted(match_dbs, key=lambda match_db: match_db.date)


class RallyTest(unittest.TestCase):
  def of(self, match_dbs, *days, club=CLUB, today=TODAY):
    """days: how long ago ann got to each stop, in their order."""
    stops = {stop: ago(day) for stop, day in enumerate(days, 1)}
    return rally.Rally('ann', match_dbs, club, stops, today)

  def marks(self, mine, match_dbs, where='on_match'):
    found = ((match_db.key, getattr(mine, where)(match_db)) for match_db in match_dbs)
    return {key: mark.look for key, mark in found if mark}

  def test_nobody(self):
    for match_dbs in ([], played(gone_1=900)):
      mine = self.of(match_dbs)
      self.assertIsNone(mine.on_ranking())
      self.assertEqual([mine.waits(stop) for stop in range(5)], [False] * 5)
      self.assertEqual(self.marks(mine, match_dbs), {})

  def test_the_first_stop(self):
    match_dbs = played(bob_1=1300, bob_2=900, cat_1=1000, cat_2=20, dan_1=300, gone_1=2000)
    mark = self.of(match_dbs).on_ranking()
    self.assertEqual(mark, rally.Mark('old', 'clay', '900', 1))
    tomorrow = self.of(match_dbs, today=TODAY + timedelta(1)).on_ranking()
    self.assertEqual(tomorrow.text, '901')
    # It is still there after the first tap, with nothing more to note.
    self.assertEqual(self.of(match_dbs, 3).on_ranking(), mark._replace(stop=None))

  def test_one_after_the_other(self):
    match_dbs = played(bob_1=1300, bob_2=900, cat_1=20, bob_3=1)
    for days, waits, marks in (
      ((), [1], {}),
      ((5,), [1, 2], {'bob_2': 'worn'}),
      ((5, 4), [1, 2, 3], {'bob_2': 'worn', 'bob_3': 'new'}),
      ((5, 4, 0), [1, 2, 3], {}),
    ):
      with self.subTest(days):
        mine = self.of(match_dbs, *days)
        self.assertEqual([stop for stop in range(6) if mine.waits(stop)], waits)
        self.assertEqual(self.marks(mine, match_dbs), marks)
        self.assertEqual(mine.is_over, len(days) == 3)

  def test_in_a_list_of_everybody_only_the_last_one_shows(self):
    match_dbs = played(bob_1=900, bob_2=1)
    self.assertEqual(self.marks(self.of(match_dbs, 5), match_dbs, 'on_card'), {})
    self.assertEqual(self.marks(self.of(match_dbs, 5, 4), match_dbs, 'on_card'), {'bob_2': 'new'})

  def test_where_it_starts_stays_put(self):
    # A match on the very day it began, and later ones, don't move it.
    for later in (5, 4, 0):
      mine = self.of(played(bob_1=900, cat_1=700, bob_2=later), 5)
      self.assertEqual(mine.on_ranking().text, '900')
      self.assertEqual([one.match_db.key for one in mine.starts], ['bob_1'])

  def test_two_on_the_same_day(self):
    match_dbs = played(bob_1=900, cat_1=900, dan_1=30, cat_2=2)
    mine = self.of(match_dbs, 5, 4)
    self.assertEqual(
      self.marks(mine, match_dbs), {'bob_1': 'worn', 'cat_1': 'worn', 'cat_2': 'new'}
    )

  def test_which_one_ends_it(self):
    before = dict(bob_1=900, cat_1=700, cat_2=380, dan_1=300)
    for more, gap in (
      (dict(bob_2=3), '897'),
      (dict(cat_3=3), '377'),
      (dict(eve_1=3), ''),
      (dict(dan_2=5, cat_3=3, bob_2=1), '377'),
      (dict(bob_2=10), '890'),
      (dict(dan_2=3), None),
      (dict(cat_3=11), None),
    ):
      with self.subTest(more):
        match_dbs = played(**before, **more)
        marks = [mark for mark in map(self.of(match_dbs, 10, 9).on_card, match_dbs) if mark]
        self.assertEqual([mark.text for mark in marks], [] if gap is None else [gap])

  def test_the_end(self):
    match_dbs = played(bob_1=900, cat_1=20, bob_2=3)
    mine = self.of(match_dbs, 10, 9, 1)
    self.assertEqual(mine.took, 7)
    self.assertEqual(mine.on_ranking(), rally.Mark('can', 'hard', '897', None))
    # It was a mistake and is gone, so it isn't over any more.
    mine = self.of(match_dbs[:-1], 10, 9, 1)
    self.assertIsNone(mine.took)
    self.assertEqual(mine.on_ranking().look, 'old')


if __name__ == '__main__':
  unittest.main()
