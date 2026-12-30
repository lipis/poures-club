#!/usr/bin/env python3
"""Fill in main/chess/evals.json: what Stockfish says about every position of
every finished game in main/chess/games.pgn, and what the board says about it
(main/chess_reading.py has the format).

The chess page draws the last position as the evaluation bar next to the
finished boards, and the profiles of the players count how each of them plays.
Games already in the file are skipped, so the weekly run only looks at the new
ones: about ten seconds each. Each line is keyed by the game's chess.com link.

  sudo apt-get install stockfish      # or brew install stockfish
  pip install chess
  python3 bin/chess_evals.py
  python3 bin/chess_evals.py --depth 16 --last 22 --engine /path/to/stockfish

.github/workflows/chess.yml runs it after bin/chess_update.py.
"""

import argparse
import json
import os
import shutil
import sys

import chess
import chess.engine

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'main'))
import chess_club  # noqa: E402
import chess_reading  # noqa: E402

RESULTS = ('1-0', '0-1', '1/2-1/2')


def evaluate(board, engine, depth):
  """What a position is worth, from White's side."""
  if board.is_checkmate():
    return chess_reading.value({'mate': 0})
  if board.is_stalemate() or board.is_insufficient_material():
    return 0
  score = engine.analyse(board, chess.engine.Limit(depth=depth))['score'].white()
  return chess_reading.value({'mate': score.mate()} if score.is_mate() else {'cp': score.score()})


def reading(game, engine, depth, last):
  """The line of a game, or None when its moves can't be read."""
  found = chess_club.moves_of(game)
  if not found:
    return None
  start, moves = found
  board, values = start.copy(), []
  for move in moves:
    values.append(evaluate(board, engine, depth))
    board.push(move)
  values.append(evaluate(board, engine, last))
  return chess_reading.read(start, moves, values, game['Result'])


def save(lines):
  # One game a line, so the weekly diff shows just the new games.
  text = lambda value: json.dumps(value, separators=(',', ':'))
  with open(chess_club.EVALS_PATH, 'w', encoding='utf-8') as data:
    data.write(
      '{\n%s\n}\n' % ',\n'.join('%s:%s' % (text(link), text(lines[link])) for link in sorted(lines))
    )


def main():
  parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
  parser.add_argument('--depth', type=int, default=14, help='search depth (default 14)')
  parser.add_argument('--last', type=int, default=20, help='of the last position (default 20)')
  parser.add_argument(
    '--engine',
    default=shutil.which('stockfish') or '/usr/games/stockfish',
    help='path to the Stockfish binary',
  )
  args = parser.parse_args()

  if not os.path.exists(args.engine):
    sys.exit('No Stockfish at %s: install it or pass --engine.' % args.engine)

  lines = chess_club.readings()
  with open(chess_club.PGN_PATH, encoding='utf-8') as pgn:
    games = chess_club.parse(pgn.read())
  todo = [
    game
    for game in games
    if game.get('Link')
    and game.get('Result') in RESULTS
    and 'evals' not in lines.get(game['Link'], {})
  ]
  print(len(todo), 'new games to look at')

  engine = chess.engine.SimpleEngine.popen_uci(args.engine)
  try:
    for game in todo:
      line = reading(game, engine, args.depth, args.last)
      if line:
        lines[game['Link']] = line
  finally:
    engine.quit()

  save(lines)
  print(len(lines), 'games in', os.path.relpath(chess_club.EVALS_PATH, ROOT))


if __name__ == '__main__':
  main()
