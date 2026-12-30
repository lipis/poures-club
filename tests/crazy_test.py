"""What it takes to be one of the crazy ones (main/crazy.py), with people that nobody knows."""

from collections import namedtuple
from datetime import date
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import crazy  # noqa: E402
import garmin_club  # noqa: E402

Member = namedtuple('Member', 'key')
DAY = date(2026, 5, 3)


def row(who, value, **more):
  return {'member': Member(who), 'value': value, 'date': DAY, 'name': '', **more}


def feats_of(**kinds):
  """{who: the kinds of what they did}, as feats that are all enough."""
  return [
    crazy.Feat(kind, (who,), crazy.ENOUGH.get(kind, 10_000))
    for who, theirs in kinds.items()
    for kind in theirs
  ]


class CrazyTest(unittest.TestCase):
  def test_a_marathon_under_three_hours(self):
    limit = garmin_club.THREE_HOURS
    rows = [row('ann', limit - 60.4, name='City Marathon'), row('ben', limit), row('cat', 14_000)]
    [feat] = crazy.sub_3s([{'key': '10k', 'rows': []}, {'key': 'marathon', 'rows': rows}])
    self.assertEqual(feat, (crazy.SUB_3, ('ann',), limit - 60, DAY, 'City Marathon'))
    # The first one who did it stays the first one.
    quick = [row('dan', 9_000, date=date(2026, 6, 7)), row('eve', 9_500, date=None), rows[0]]
    found = crazy.sub_3s([{'key': 'marathon', 'rows': quick}])
    self.assertEqual([feat.who for feat in found], [('ann',), ('dan',), ('eve',)])

  def test_a_long_run_is_only_a_long_run(self):
    board = {'rows': [row('ann', 90_000), row('ben', 50_000), row('cat', 42_195)]}
    found = crazy.in_ranking(crazy.RUN, board)
    self.assertEqual([feat.who for feat in found], [('ann',), ('ben',)])
    self.assertGreater(found[0].value, crazy.TWO_MARATHONS)
    # The total of somebody has no day.
    [feat] = crazy.in_ranking(crazy.EARTH, {'rows': [{'member': Member('ann'), 'value': 40_100}]})
    self.assertEqual((feat.value, feat.day), (40_100, None))

  def test_what_the_records_say(self):
    top = lambda *values: [{'players': ['ann', 'ben'], 'value': value} for value in values]
    groups = [
      ('players', [{'key': 'win_streak', 'top': top(22, 14)}, {'key': 'wins', 'top': top(900)}]),
      ('matches', [{'key': 'upset', 'top': [{**top(512)[0], 'date': DAY, 'match': 7}]}]),
      ('players', [{'key': 'days_played', 'top': top(299)}]),
    ]
    self.assertEqual(
      crazy.in_records(groups),
      [(crazy.STREAK, ('ann',), 22, None, None), (crazy.UPSET, ('ann',), 512, DAY, 7)],
    )

  def test_a_game_of_chess_that_nobody_finishes(self):
    game = {
      'White': 'Ann64',
      'Black': 'ben',
      'Result': '1/2-1/2',
      'UTCDate': '2026.01.01',
      'EndDate': '2026.05.03',
    }
    quick = dict(game, EndDate='2026.01.09')
    stranger = dict(game, White='somebody')
    nobody = dict(game, UTCDate='????.??.??')
    members = {'ann64': 'ann', 'ben': 'ben'}
    found = crazy.in_chess([game, quick, stranger, nobody], members)
    self.assertEqual(found, [(crazy.CHESS, ('ann', 'ben'), 122, DAY, True)])

  def test_everybody_has_a_turn_before_anybody_has_two(self):
    feats = feats_of(
      ann=[crazy.RUN, crazy.EARTH, crazy.RIDE],
      ben=[crazy.RIDE],
      cat=[crazy.RIDE, crazy.STREAK],
      dan=[crazy.SUB_3, crazy.COURT],
    )
    for day in range(40):
      picked = crazy.chosen(feats, random.Random(day), most=5)
      who = [feat.who[0] for feat in picked]
      self.assertEqual((who[0], picked[0].kind), ('dan', crazy.SUB_3))
      self.assertEqual({*who[:4]}, {'ann', 'ben', 'cat', 'dan'})
      self.assertEqual(len({*map(str, picked)}), 5)
      # And the same thing doesn't come twice in a row when there is something else.
      self.assertLess([feat.kind for feat in picked].count(crazy.RIDE), 3)
    self.assertEqual(len(crazy.chosen(feats, random.Random(1), most=50)), len(feats))
    self.assertEqual(crazy.chosen([], random.Random(1)), [])

  def test_another_day_has_others(self):
    feats = feats_of(**{name: [crazy.RUN] for name in ('ann', 'ben', 'cat', 'dan', 'eve')})
    days = {str(crazy.chosen(feats, random.Random(day), most=2)) for day in range(20)}
    self.assertGreater(len(days), 5)


if __name__ == '__main__':
  unittest.main()
