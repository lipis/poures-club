#!/usr/bin/env python3
"""Fill in main/chess/evals.json: Stockfish's evaluation of the last
position of every finished game in main/chess/games.pgn.

The chess page draws it as the evaluation bar next to the finished boards.
Games already in the file are skipped, so the weekly run only looks at the
new ones. Each entry is keyed by the game's chess.com link and is
{"cp": centipawns} or {"mate": moves}, always from White's side; a
checkmate on the board is {"mate": 0}.

  sudo apt-get install stockfish      # or brew install stockfish
  pip install chess
  python3 bin/chess_evals.py
  python3 bin/chess_evals.py --depth 22 --engine /path/to/stockfish

.github/workflows/chess.yml runs it after bin/chess_update.py.
"""

import argparse
import io
import json
import os
import shutil
import sys

import chess
import chess.engine
import chess.pgn

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'main'))
import chess_club  # noqa: E402

RESULTS = ('1-0', '0-1', '1/2-1/2')


def last_position(moves):
  """The board after the last move of a game's move text, or None."""
  try:
    game = chess.pgn.read_game(io.StringIO(moves or ''))
  except Exception:
    return None
  if not game or game.errors:
    return None
  return game.end().board()


def evaluate(board, engine, depth):
  """The evals.json entry of a position."""
  if board.is_checkmate():
    return {'mate': 0}
  if board.is_stalemate() or board.is_insufficient_material():
    return {'cp': 0}
  info = engine.analyse(board, chess.engine.Limit(depth=depth))
  score = info['score'].white()
  if score.is_mate():
    return {'mate': score.mate()}
  return {'cp': score.score()}


def main():
  parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
  parser.add_argument('--depth', type=int, default=20, help='search depth (default 20)')
  parser.add_argument(
    '--engine',
    default=shutil.which('stockfish') or '/usr/games/stockfish',
    help='path to the Stockfish binary',
  )
  args = parser.parse_args()

  if not os.path.exists(args.engine):
    sys.exit('No Stockfish at %s: install it or pass --engine.' % args.engine)

  evals = {}
  if os.path.exists(chess_club.EVALS_PATH):
    with open(chess_club.EVALS_PATH, encoding='utf-8') as data:
      evals = json.load(data)

  with open(chess_club.PGN_PATH, encoding='utf-8') as pgn:
    games = chess_club.parse(pgn.read())
  todo = [
    g for g in games if g.get('Link') and g.get('Result') in RESULTS and g['Link'] not in evals
  ]
  print(len(todo), 'new positions to evaluate')

  engine = chess.engine.SimpleEngine.popen_uci(args.engine)
  try:
    for game in todo:
      board = last_position(game.get('_moves'))
      if board is None:
        continue
      evals[game['Link']] = evaluate(board, engine, args.depth)
  finally:
    engine.quit()

  with open(chess_club.EVALS_PATH, 'w', encoding='utf-8') as data:
    # One game a line, so the weekly diff shows just the new games.
    lines = ['%s: %s' % (json.dumps(link), json.dumps(evals[link])) for link in sorted(evals)]
    data.write('{\n' + ',\n'.join(lines) + '\n}\n')
  print(len(evals), 'evaluations in', os.path.relpath(chess_club.EVALS_PATH, ROOT))


if __name__ == '__main__':
  main()
