# coding: utf-8

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import chess_club

PGN = '''[Event "Let's Play!"]
[White "Lipis"]
[Black "samanat"]
[Result "0-1"]
[EndDate "2013.05.02"]

1. e4 e5 0-1

[Event "Let's Play!"]
[White "trooper8"]
[Black "lipis"]
[Result "1/2-1/2"]
[EndDate "2020.01.10"]

1. d4 d5 1/2-1/2

[Event "Let's Play!"]
[White "lipis"]
[Black "Chris-Top"]
[Result "*"]

1. c4 *

[Event "Let's Play!"]
[White "lipis"]
[Black "stranger"]
[Result "1-0"]
[EndDate "2021.01.01"]

1. f4 1-0
'''


class ChessClubTest(unittest.TestCase):
  def test_summary_counts_finished_games_between_us(self):
    stats = chess_club.summary(chess_club.parse(PGN))
    self.assertEqual(stats['games'], 2)
    self.assertEqual(stats['first'], date(2013, 5, 2))
    self.assertEqual(stats['last'], date(2020, 1, 10))
    self.assertEqual(stats['h2h']['lipis']['samanat'], [0, 0, 1])
    self.assertEqual(stats['h2h']['samanat']['lipis'], [1, 0, 0])
    self.assertEqual(stats['h2h']['trooper8']['lipis'], [0, 1, 0])
    self.assertEqual(stats['h2h']['lipis']['chris-top'], [0, 0, 0])

  def test_table_orders_by_score(self):
    rows = chess_club.table(chess_club.summary(chess_club.parse(PGN)))
    self.assertEqual(rows[0]['username'], 'samanat')
    self.assertEqual(rows[0]['score'], 100)
    lipis = [r for r in rows if r['username'] == 'lipis'][0]
    self.assertEqual(lipis['total'], (0, 1, 1))
    self.assertEqual(lipis['score'], 25)

  def test_members_match_players_and_add_new_ones(self):
    class Member(object):
      def __init__(self, nickname, chess):
        self.nickname, self.chess = nickname, chess
    kostas, nikos = Member('Kostas', 'TROOPER8'), Member('Nikos', 'stranger')
    players = chess_club.handles([kostas, nikos, Member('Copy', 'trooper8')])
    self.assertEqual(players[2], ('trooper8', u'Κώστας', kostas))
    self.assertEqual(players[-1], ('stranger', None, nikos))
    self.assertIn('stranger', chess_club.usernames([nikos]))
    names = [handle.lower() for handle, _, _ in players]
    rows = chess_club.table(chess_club.summary(chess_club.parse(PGN), names), players)
    stranger = [r for r in rows if r['username'] == 'stranger'][0]
    self.assertEqual((stranger['member'], stranger['total']), (nikos, (0, 0, 1)))
    trooper = [r for r in rows if r['username'] == 'trooper8'][0]
    self.assertIs(trooper['member'], kostas)
    # Without games, no row.
    self.assertNotIn('chris-top', [r['username'] for r in chess_club.table(chess_club.summary([]), players)])

  def test_repo_pgn_is_consistent(self):
    stats = chess_club.load()
    wins = sum(r[0] for row in stats['h2h'].values() for r in row.values())
    draws = sum(r[1] for row in stats['h2h'].values() for r in row.values())
    self.assertEqual(wins + draws // 2, stats['games'])


if __name__ == '__main__':
  unittest.main()
