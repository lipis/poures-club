"""What the newspaper on a match's story picture writes over it (main/headlines.py)."""

import os
import re
import sys
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import headlines
import i18n

DAY = date(2026, 12, 28)


class Key(str):
  """Of a player: a letter is enough here."""

  id = str.__str__


def match(player1, player2, sets1, sets2, ago=0, elo1=1500.0, elo2=1500.0):
  """As the datastore has it, the winner first."""
  return SimpleNamespace(
    player1_key=Key(player1),
    player2_key=Key(player2),
    player1_sets=sets1,
    player2_sets=sets2,
    date=DAY - timedelta(ago),
    elo1=elo1,
    elo2=elo2,
  )


def times(many, *args, **kwargs):
  return [match(*args, **kwargs) for _ in range(many)]


class HeadlinesTest(unittest.TestCase):
  def found(self, match_db, theirs1=(), theirs2=(), **more):
    return headlines.found(match_db, list(theirs1), list(theirs2), **more)

  def test_the_rarest_thing_about_a_match_comes_first(self):
    two_one = match('a', 'b', 2, 1)
    before = times(1, 'b', 'a', 2, 0, ago=20) + times(1, 'a', 'b', 2, 0, ago=40)
    never = times(3, 'b', 'a', 2, 0)
    for kind, match_db, theirs1, theirs2, more in (
      (('first', 0), two_one, [], [], {}),
      (('first', 0), two_one, times(3, 'a', 'c', 2, 0), [], {}),
      (('tight', 3), two_one, before, before, {}),
      (('sweep', 0), match('a', 'b', 2, 0), before, before, {}),
      (('short', 0), match('a', 'b', 1, 0), before, before, {}),
      (('plain', 0), match('a', 'b', 3, 1), before, before, {}),
      (('comeback', 0), two_one, before, before, {'sets': [(4, 6), (6, 3), (6, 2)]}),
      (('tight', 3), two_one, before, before, {'sets': [(6, 4), (3, 6), (6, 2)]}),
      # A year and a day since the last time.
      (('reunion', 0), two_one, *[[match('b', 'a', 2, 0, ago=366)]] * 2, {}),
      (('tight', 3), two_one, *[[match('b', 'a', 2, 0, ago=365)]] * 2, {}),
      # In a row, against the same one or against anybody.
      (('again', 4), two_one, *[times(3, 'a', 'b', 2, 0)] * 2, {}),
      (('tight', 3), two_one, *[times(2, 'a', 'b', 2, 0) + times(1, 'a', 'b', 1, 1)] * 2, {}),
      (('streak', 5), two_one, times(4, 'a', 'c', 2, 0) + before, before, {}),
      (('stopper', 5), two_one, before, times(4, 'b', 'c', 2, 0) + before, {}),
      (('upset', 0), match('a', 'b', 2, 1, 0, 1400.0, 1500.0), before, before, {}),
      (('tight', 3), match('a', 'b', 2, 1, 0, 1401.0, 1500.0), before, before, {}),
      # They had lost the last three of them, and had won once before that or never.
      (('revenge', 3), two_one, *[times(3, 'b', 'a', 2, 0) + before[1:]] * 2, {}),
      (('first_win', 4), two_one, never, never, {}),
      (('first_win', 5), two_one, *[times(3, 'b', 'a', 2, 0) + times(1, 'a', 'b', 1, 1)] * 2, {}),
      (('tight', 3), two_one, *[times(2, 'b', 'a', 2, 0)] * 2, {}),
      # What it was for comes before all that, and only a round of a Slam after most of it.
      (('title', 0), two_one, never, never, {'stake': {'bet': 0, 'title': 0}}),
      (('bet', 0), two_one, never, never, {'stake': {'semi_final': 0, 'bet': 0}}),
      (('bet_point', 2), two_one, times(8, 'a', 'c', 2, 0), before, {'stake': {'bet_point': 2}}),
      (('upset', 0), match('a', 'b', 2, 1, 0, 1400.0), before, before, {'stake': {'through': 0}}),
      (('through', 0), match('a', 'b', 2, 0), before, before, {'stake': {'through': 0}}),
      (('draw', 0), match('a', 'b', 1, 1), [], [], {}),
      (('bet_draw', 0), match('a', 'b', 1, 1), [], [], {'stake': {'bet_draw': 0}}),
    ):
      kinds = self.found(match_db, theirs1, theirs2, **more)
      self.assertEqual(kinds[0], kind, kinds)

  def test_what_a_match_did_for_what_it_was_for(self):
    slam = lambda won_by: dict(final=False, semi_final=False, won_by=won_by)
    bet = lambda *left, winner=None: dict(left=left, winner=winner)
    for sets, slam_label, wager, stake in (
      ((2, 1), None, None, {}),
      # Whoever went on with it.
      ((2, 1), slam('a'), None, {'through': 0}),
      ((2, 1), dict(slam('a'), semi_final=True), None, {'semi_final': 0}),
      ((2, 1), dict(slam('a'), final=True), None, {'title': 0}),
      # In a group nobody does with one match, and a draw is played again.
      ((2, 1), slam(None), None, {}),
      ((1, 1), dict(slam(None), final=True), None, {}),
      # The one of them who can settle the bet with the next match, or could with this one.
      ((2, 1), None, bet(4, 4), {}),
      ((2, 1), None, bet(3, 4), {'bet_point': 3}),
      ((2, 1), None, bet(1, 1), {'bet_point': 1}),
      ((2, 1), None, bet(4, 3), {'bet_alive': 4}),
      ((1, 1), None, bet(3, 1), {}),
      # Whoever won the match got the dinner, or paid for it.
      ((2, 1), None, bet(0, 2, winner=0), {'bet': 0}),
      ((2, 1), None, bet(1, 0, winner=1), {'bet_lost': 0}),
      ((1, 1), None, bet(1, 0, winner=1), {'bet_draw': 0}),
      # Both at once.
      ((2, 1), dict(slam('a'), final=True), bet(0, 2, winner=0), {'title': 0, 'bet': 0}),
    ):
      stake_of = headlines.at_stake(match('a', 'b', *sets), slam_label, wager)
      self.assertEqual(stake_of, stake, (sets, slam_label, wager))

  def test_whoever_is_not_here_any_more_has_no_name_in_it(self):
    names = {'winner': 'Alice', 'loser': 'Bob'}
    kinds = [(kind, 5) for kind in headlines.LINES if kind != 'plain']
    for gone in ([], ['winner'], ['loser'], ['winner', 'loser']):
      here = {who: None if who in gone else name for who, name in names.items()}
      for kind in kinds:
        # A draw stands alone, the rest have the plain one behind them.
        for match_id in range(40):
          line, _n = headlines.pick(
            match_id, [kind, ('plain', 0)][: 1 + (kind[0] not in ('draw', 'bet_draw'))], **here
          )
          for who in gone:
            self.assertNotIn('{%s}' % who, line)

  def test_a_match_keeps_its_headline(self):
    # The ids that the datastore gives out share many of their factors.
    ids = [5000000000000000 + number * 2**20 for number in range(200)]
    for kind, lines in headlines.LINES.items():
      picked = [headlines.pick(match_id, [(kind, 5)], 'Alice', 'Bob') for match_id in ids]
      self.assertEqual({line for line, _n in picked}, set(lines))
      self.assertEqual({n for _line, n in picked}, {5})
      again = [headlines.pick(match_id, [(kind, 5)], 'Alice', 'Bob') for match_id in ids]
      self.assertEqual(again, picked)

  def test_every_headline_is_in_the_other_languages(self):
    for kind, lines in headlines.LINES.items():
      for line in lines:
        self.assertIn(line, i18n.EN)
        # Only these are filled in, and a number where there is one to tell.
        blanks = set(re.findall(r'\{(\w+)\}', line))
        self.assertLessEqual(blanks, {'winner', 'loser', 'n'})
        if 'n' in blanks:
          self.assertIn(
            kind, ('bet_point', 'first_win', 'revenge', 'stopper', 'streak', 'again', 'tight')
          )

  def test_a_name_in_a_headline_is_not_too_long(self):
    self.assertEqual(headlines.short('Alice'), 'Alice')
    self.assertEqual(headlines.short('a' * headlines.NAME), 'a' * headlines.NAME)
    short = headlines.short('Κωνσταντίνος-Αλέξανδρος Παπαχατζής')
    self.assertEqual((len(short), short[-1]), (headlines.NAME, '…'))


if __name__ == '__main__':
  unittest.main()
