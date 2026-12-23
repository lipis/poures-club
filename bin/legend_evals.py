#!/usr/bin/env python3
"""Fill in main/chess/legend_evals.json: Stockfish's evaluation of every
position of the famous games on the hidden tributes (Game in legends.py), for
the evaluation bar next to their boards.

Run it by hand after adding or changing a game; needs what
bin/chess_evals.py needs. Each game has a list, the start first, of the same
entries as evals.json.

  python3 bin/legend_evals.py            all of them
  python3 bin/legend_evals.py reykjavik  only this one, the rest stay
"""

import argparse
import concurrent.futures
import json
import os
import shutil
import sys

import chess
import chess.engine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'main'), os.path.join(ROOT, 'bin')]
import legends  # noqa: E402
from chess_evals import evaluate  # noqa: E402


def evaluate_game(game, path, depth):
  board = chess.Board()
  entries = []
  with chess.engine.SimpleEngine.popen_uci(path) as engine:
    entries.append(evaluate(board, engine, depth))
    for san in legends.sans(game):
      board.push_san(san)
      entries.append(evaluate(board, engine, depth))
  return entries


def main():
  parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
  parser.add_argument('keys', nargs='*', help='the games to do (default all)')
  parser.add_argument('--depth', type=int, default=20, help='search depth (default 20)')
  parser.add_argument('--engine', default=shutil.which('stockfish') or '/usr/games/stockfish')
  args = parser.parse_args()
  games = legends.all_games()
  todo = [game for game in games if not args.keys or game.key in args.keys]
  with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
    found = pool.map(lambda game: evaluate_game(game, args.engine, args.depth), todo)
    entries = {**legends.evals(), **{game.key: one for game, one in zip(todo, found)}}
  lines = [
    '%s: %s' % (json.dumps(game.key), json.dumps(entries[game.key]))
    for game in games
    if game.key in entries
  ]
  with open(legends.EVALS_PATH, 'w', encoding='utf-8') as data:
    data.write('{\n' + ',\n'.join(lines) + '\n}\n')


if __name__ == '__main__':
  main()
