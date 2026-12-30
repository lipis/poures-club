from datetime import date
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import chess_club
import flags

PGN = """[Event "Let's Play!"]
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
"""


NAMES = ['lipis', 'samanat', 'trooper8', 'chris-top', 'itsouk', 'dr_s_prime']


class Member:
  def __init__(self, nickname, chess):
    self.nickname, self.chess = nickname, chess


def members(names=NAMES):
  return [Member(name.title(), name) for name in names]


class ChessClubTest(unittest.TestCase):
  def test_the_end_of_a_game_step_by_step(self):
    """The board of an ad on Poures TV: every piece keeps its number while it moves."""

    def after(moves, count=6):
      """Where each of the pieces that are left stands, as {square: piece}."""
      end = chess_club.ending(moves, count)
      board = {n: list(piece) for n, piece in enumerate(end['pieces'])}
      for step in end['steps']:
        if step['gone'] is not None:
          del board[step['gone']]
        for n, row, column in step['walks']:
          board[n][1:] = row, column
        if step['new']:
          board[step['walks'][0][0]][0] = step['new']
      return {'abcdefgh'[column] + str(8 - row): name for name, row, column in board.values()}

    mate = '1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7# 1-0'
    end = chess_club.ending(mate, 3)
    self.assertEqual([step['san'] for step in end['steps']], ['Qh5', 'Nf6', 'Qxf7#'])
    self.assertEqual(len(end['pieces']), 32)
    board = after(mate)
    self.assertEqual((board['f7'], board['c4'], len(board)), ('wQ', 'wB', 31))
    # Two of them move when castling, and en passant takes a pawn from the square behind.
    board = after('1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. O-O *')
    self.assertEqual((board['g1'], board['f1'], 'h1' in board), ('wK', 'wR', False))
    board = after('1. d4 d5 2. Nc3 Nc6 3. Bf4 Bf5 4. Qd2 Qd7 5. O-O-O O-O-O *', 2)
    self.assertEqual([board[at] for at in ('c1', 'd1', 'c8', 'd8')], ['wK', 'wR', 'bK', 'bR'])
    board = after('1. e4 a6 2. e5 d5 3. exd6 *')
    self.assertEqual((board['d6'], 'd5' in board, len(board)), ('wP', False, 31))
    # A pawn turns into something better.
    board = after('1. a4 b5 2. axb5 a6 3. bxa6 Nf6 4. a7 Ng8 5. axb8=N *', 1)
    self.assertEqual(board['b8'], 'wN')
    # A game that is as short as it gets, and texts that are no game.
    self.assertEqual(len(chess_club.ending('1. e4 0-1')['steps']), 1)
    for moves in (None, '', '*', '1. Ke4 *'):
      self.assertIsNone(chess_club.ending(moves), moves)

  def test_summary_counts_finished_games_between_us(self):
    stats = chess_club.summary(chess_club.parse(PGN), NAMES)
    self.assertEqual(stats['games'], 2)
    self.assertEqual(stats['first'], date(2013, 5, 2))
    self.assertEqual(stats['last'], date(2020, 1, 10))
    self.assertEqual(stats['h2h']['lipis']['samanat'], [0, 0, 1])
    self.assertEqual(stats['h2h']['samanat']['lipis'], [1, 0, 0])
    self.assertEqual(stats['h2h']['trooper8']['lipis'], [0, 1, 0])
    self.assertEqual(stats['h2h']['lipis']['chris-top'], [0, 0, 0])

  def test_table_orders_by_score(self):
    rows = chess_club.table(
      chess_club.summary(chess_club.parse(PGN), NAMES), chess_club.handles(members())
    )
    self.assertEqual(rows[0]['username'], 'samanat')
    self.assertEqual(rows[0]['score'], 100)
    lipis = [r for r in rows if r['username'] == 'lipis'][0]
    self.assertEqual(lipis['total'], (0, 1, 1))
    self.assertEqual(lipis['score'], 25)

  def test_only_members_with_a_username(self):
    kostas, nikos = Member('Kostas', 'TROOPER8'), Member('Nikos', 'stranger')
    players = chess_club.handles([kostas, nikos, Member('Copy', 'trooper8'), Member('None', '')])
    self.assertEqual(players, [('stranger', None, nikos), ('TROOPER8', None, kostas)])
    self.assertEqual(chess_club.usernames([kostas, nikos]), ['stranger', 'trooper8'])
    names = [handle.lower() for handle, _, _ in players]
    rows = chess_club.table(chess_club.summary(chess_club.parse(PGN), names), players)
    self.assertEqual(
      [(r['username'], r['member'], r['total']) for r in rows], []
    )  # no games between them
    rows = chess_club.table(
      chess_club.summary(chess_club.parse(PGN), names + ['lipis']),
      players + [('lipis', None, Member('L', 'lipis'))],
    )
    stranger = [r for r in rows if r['username'] == 'stranger'][0]
    self.assertEqual((stranger['member'], stranger['total']), (nikos, (0, 0, 1)))
    # Without games, no row.
    self.assertEqual(chess_club.table(chess_club.summary([]), players), [])

  def test_lookup_knows_the_spelling_and_the_flag_of_chess_com(self):
    from unittest import mock
    import requests

    def answer(status, name='', place=''):
      response = mock.Mock(status_code=status)
      url = 'https://www.chess.com/member/' + name
      country = 'https://api.chess.com/pub/country/' + place
      response.json.return_value = {'url': url, 'country': country}
      return mock.patch.object(requests, 'get', return_value=response)

    # The places with a code of chess.com's own have a flag too, and some codes are no place.
    for place, flag in (('CH', 'ch'), ('XE', 'gb-eng'), ('XC', 'es-ct'), ('XX', ''), ('', '')):
      with answer(200, 'Chris-Top', place):
        self.assertEqual(chess_club.lookup('chris-top'), ('Chris-Top', flag))
    with answer(404):
      self.assertIsNone(chess_club.lookup('nobody'))
    # It says nothing about their flag, which isn't the same as having none.
    with answer(503):
      self.assertEqual(chess_club.lookup('chris-top'), ('chris-top', None))
    with mock.patch.object(requests, 'get', side_effect=requests.ConnectionError()):
      self.assertEqual(chess_club.lookup('Chris-top'), ('Chris-top', None))

  def test_every_place_of_chess_com_has_a_flag(self):
    for key in chess_club.PLACES.values():
      self.assertEqual(flags.clean(key), key)

  def test_results_of_each_of_them(self):
    with mock.patch.object(chess_club, '_games', chess_club.parse(PGN)):
      found = chess_club.results(['lipis', 'samanat', 'trooper8', 'chris-top'])
    lost, drew = date(2013, 5, 2), date(2020, 1, 10)
    self.assertEqual(
      found,
      {
        'lipis': [(lost, False), (drew, None)],
        'samanat': [(lost, True)],
        'trooper8': [(drew, None)],
        'chris-top': [],  # theirs isn't over
      },
    )

  def test_who_loses_to_the_clock(self):
    game = '[White "%s"]\n[Black "%s"]\n[Result "%s"]\n[Termination "%s"]\n\n1. e4 *\n\n'
    games = (
      ('Lipis', 'samanat', '0-1', 'samanat won by checkmate'),
      ('samanat', 'Lipis', '1-0', 'samanat won on time'),
      ('trooper8', 'lipis', '1-0', 'trooper8 won on time'),
      ('lipis', 'samanat', '1-0', 'Lipis won on time'),
      ('lipis', 'samanat', '1/2-1/2', 'Game drawn by timeout vs insufficient material'),
      ('lipis', 'stranger', '0-1', 'stranger won on time'),
      ('lipis', 'samanat', '*', ''),
    )
    pgn = ''.join(game % one for one in games)
    with mock.patch.object(chess_club, '_games', chess_club.parse(pgn)):
      self.assertEqual(chess_club.defeats('lipis', NAMES), (1, 2))
      self.assertEqual(chess_club.defeats('samanat', NAMES), (0, 1))
      self.assertEqual(chess_club.defeats('itsouk', NAMES), (0, 0))

  def test_elo_rates_daily_games_one_at_a_time(self):
    def game(white, black, result, day, control='1/259200'):
      return {
        'White': white,
        'Black': black,
        'Result': result,
        'EndDate': day,
        'TimeControl': control,
      }

    games = [
      game('Lipis', 'samanat', '1-0', '2020.01.02'),
      game('samanat', 'lipis', '1/2-1/2', '2020.01.03'),
      game('lipis', 'samanat', '0-1', '2020.01.04', control='600'),  # live: not rated
      game('lipis', 'stranger', '0-1', '2020.01.05'),  # not one of us
      game('lipis', 'samanat', '*', '2020.01.06'),  # still on
    ]
    ratings = chess_club.elo(games, NAMES)
    self.assertEqual(ratings['lipis']['games'], 2)
    self.assertAlmostEqual(
      ratings['lipis']['elo'], 1500 + 16 + 32 * (0.5 - 1 / (1 + 10 ** (-32 / 400.0))), places=6
    )
    self.assertAlmostEqual(ratings['lipis']['elo'] + ratings['samanat']['elo'], 3000)
    self.assertEqual(ratings['lipis']['peak'], 1516)
    self.assertEqual(ratings['samanat']['last'], date(2020, 1, 3))
    self.assertNotIn('chris-top', ratings)

  def test_elo_same_day_games_each_count(self):
    """Per game, not per day like tennis: the second game of the day is
    rated from the Elo the first one left."""
    games = [
      {
        'White': 'lipis',
        'Black': 'samanat',
        'Result': '1-0',
        'EndDate': '2020.01.02',
        'EndTime': '10:00:00',
        'TimeControl': '1/259200',
      },
      {
        'White': 'lipis',
        'Black': 'samanat',
        'Result': '1-0',
        'EndDate': '2020.01.02',
        'EndTime': '18:00:00',
        'TimeControl': '1/259200',
      },
    ]
    ratings = chess_club.elo(games, NAMES)
    second = 32 * (1 - 1 / (1 + 10 ** (-32 / 400.0)))
    self.assertEqual(ratings['lipis']['games'], 2)
    self.assertAlmostEqual(ratings['lipis']['elo'], 1516 + second, places=6)
    self.assertLess(second, 16)

  def test_last_move_squares_and_notation(self):
    self.assertEqual(
      chess_club.last_move('1. e4 e5 2. Nf3 {[%clk 1:00:00]} Nc6 *'), ((0, 1), (2, 2), 'Nc6')
    )  # b8 -> c6
    self.assertEqual(chess_club.last_move('1. e4 1-0'), ((6, 4), (4, 4), 'e4'))
    self.assertIsNone(chess_club.last_move(''))
    self.assertIsNone(chess_club.last_move('1. e5 *'))  # not a legal move
    games = chess_club.parse(PGN)
    self.assertEqual(games[0]['_moves'], '1. e4 e5 0-1')
    self.assertEqual(games[1]['White'], 'trooper8')

  def test_board_from_fen(self):
    rows = chess_club.board('rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1')
    self.assertEqual(len(rows), 8)
    self.assertEqual(rows[0][4], ('bK', 'b'))  # black king on e8
    self.assertEqual(rows[4][4], ('wP', 'w'))  # white pawn on e4
    self.assertIsNone(rows[3][0])
    self.assertIsNone(chess_club.board(''))

  def test_running_keeps_games_between_us(self):
    from unittest import mock
    import requests

    games = {
      'games': [
        {
          'white': 'https://api.chess.com/pub/player/samanat',
          'black': 'https://api.chess.com/pub/player/Lipis',
          'fen': '8/8/8/8/8/8/8/K6k w - - 0 31',
          'turn': 'white',
          'url': 'u1',
          'time_control': '1/259200',
          'start_time': 5,
          'move_by': 1798600000,
        },
        {
          'white': 'https://api.chess.com/pub/player/samanat',
          'black': 'https://api.chess.com/pub/player/stranger',
          'fen': '8/8/8/8/8/8/8/K6k w - - 0 1',
          'url': 'u2',
        },
      ]
    }
    response = mock.Mock(status_code=200)
    response.json.return_value = games
    with mock.patch.object(requests, 'get', return_value=response):
      found = chess_club.running(['samanat', 'lipis'])
    self.assertEqual(
      [(g['white'], g['black'], g['days'], g['number'], g['until']) for g in found],
      [('samanat', 'lipis', 3, 31, 1798600000)],
    )
    # On vacation the clock stands still.
    games['games'][0]['move_by'] = 0
    with mock.patch.object(requests, 'get', return_value=response):
      self.assertIsNone(chess_club.running(['samanat', 'lipis'])[0]['until'])
    with (
      mock.patch.object(requests, 'get', side_effect=requests.ConnectionError()),
      self.assertLogs() as logs,
    ):
      self.assertEqual(chess_club.running(['samanat']), [])
    self.assertEqual(logs.output, ['WARNING:root:chess.no_answer reason=ConnectionError'])

  def test_running_games_stay_when_chess_com_does_not_answer(self):
    from unittest import mock
    import requests

    def game(white, black, move):
      fen = '8/8/8/8/8/8/8/K6k w - - 0 %d' % move
      return {'white': white, 'black': black, 'fen': fen, 'url': white + black, 'start_time': 9}

    def ask(before, **said):
      """said: what chess.com says for each of them, one time after the other, which is their
      games or the code of an answer without any."""
      said = {name: list(answers) for name, answers in said.items()}

      def get(url, **_):
        found = said[url.split('/')[-2]].pop(0)
        is_code = isinstance(found, int)
        return mock.Mock(status_code=found if is_code else 200, json=lambda: {'games': found})

      with mock.patch.object(requests, 'get', get), mock.patch.object(chess_club.time, 'sleep'):
        found = chess_club.running(['ann', 'ben', 'cat'], before=before)
      self.assertEqual([answers for answers in said.values() if answers], [])
      return found

    def moves(games):
      return {one['url']: one['number'] for one in games}

    first, second = game('ann', 'ben', 30), game('ben', 'cat', 20)
    before = ask((), ann=[[first]], ben=[[first, second]], cat=[[second]])
    self.assertEqual(moves(before), {'annben': 30, 'bencat': 20})
    # It answers for nobody: they are as they were, if anything is known of them.
    with self.assertLogs():
      self.assertEqual(ask(before, ann=[500], ben=[500], cat=[500]), before)
      self.assertEqual(ask((), ann=[500], ben=[500], cat=[500]), [])
      # One answer is enough: Ann's game is over, and Ben's other one is as it was.
      self.assertEqual(moves(ask(before, ann=[[]], ben=[500], cat=[500])), {'bencat': 20})
      later = game('ben', 'cat', 21)
      self.assertEqual(
        moves(ask(before, ann=[500], ben=[500], cat=[[later]])), {'annben': 30, 'bencat': 21}
      )
    # Whoever is refused is asked about once more, and a name that is gone has no games.
    self.assertEqual(
      moves(ask(before, ann=[429, [first]], ben=[[first]], cat=[404])), {'annben': 30}
    )

  def test_recent_games_newest_first(self):
    games = chess_club.recent(['lipis', 'samanat', 'trooper8', 'chris-top', 'itsouk', 'dr_s_prime'])
    self.assertEqual(len(games), 4)
    self.assertGreaterEqual(games[0]['date'], games[-1]['date'])
    self.assertTrue(chess_club.board(games[0]['fen']))
    self.assertTrue(all(g['last'] for g in games))
    self.assertTrue(all(g['eval'] for g in games))

  def test_the_move_that_a_position_waits_for(self):
    self.assertEqual(chess_club.move_number('8/8/8/8/8/8/8/K6k b - - 3 57'), 57)
    for fen in ('', None, '8/8/8/8/8/8/8/K6k'):
      self.assertIsNone(chess_club.move_number(fen))

  def test_what_each_has_on_the_board(self):
    start = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
    self.assertEqual(chess_club.material(start), 0)
    self.assertEqual(chess_club.material(start.replace('q', '1', 1)), 9)
    self.assertEqual(chess_club.material(start.replace('RNBQ', '1N1Q')), -8)
    self.assertEqual(chess_club.material(None), 0)
    self.assertEqual(chess_club.share(0), 50)
    self.assertAlmostEqual(chess_club.share(300) + chess_club.share(-300), 100)

  def test_eval_bar(self):
    self.assertIsNone(chess_club.eval_bar(None))
    self.assertEqual(chess_club.eval_bar({'cp': 0}), {'white': 50.0, 'text': '0.0'})
    even = chess_club.eval_bar({'cp': 140})
    self.assertEqual(even['text'], '+1.4')
    self.assertTrue(50 < even['white'] < 70)
    self.assertEqual(chess_club.eval_bar({'cp': -30})['text'], '-0.3')
    self.assertLess(chess_club.eval_bar({'cp': -900})['white'], 5)
    self.assertEqual(chess_club.eval_bar({'mate': 3}), {'white': 100, 'text': 'M3'})
    self.assertEqual(chess_club.eval_bar({'mate': -2}), {'white': 0, 'text': '-M2'})
    self.assertEqual(chess_club.eval_bar({'mate': 0}, '1-0'), {'white': 100, 'text': '#'})
    self.assertEqual(chess_club.eval_bar({'mate': 0}, '0-1'), {'white': 0, 'text': '#'})

  def test_every_finished_game_has_an_eval(self):
    games = chess_club.parse(open(chess_club.PGN_PATH, encoding='utf-8').read())
    done = {
      g['Link'] for g in games if g.get('Link') and g.get('Result') in ('1-0', '0-1', '1/2-1/2')
    }
    missing = done - set(chess_club.readings())
    self.assertLessEqual(len(missing), 1, 'run bin/chess_evals.py')

  def test_repo_pgn_is_consistent(self):
    stats = chess_club.load(NAMES)
    wins = sum(r[0] for row in stats['h2h'].values() for r in row.values())
    draws = sum(r[1] for row in stats['h2h'].values() for r in row.values())
    self.assertEqual(wins + draws // 2, stats['games'])


if __name__ == '__main__':
  unittest.main()
