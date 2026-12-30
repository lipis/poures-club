"""What Stockfish and the board say about a game of ours that is over, all in one line of
chess/evals.json: bin/chess_evals.py writes it once a week, so that the pages only have to
count (chess_style.py), and nothing on the site ever thinks about a game that is still on.

  evals    what every position is worth from White's side, the first one before any move: in
           tenths of a pawn, or '#3' for a mate in three ('#-3' when it's Black's), and '#'
           for a mate on the board
  queens   how many moves, of the two together, until the last queen was gone, 0 for never
  ending   the same for the endgame, once what stands next to the pawns is worth ENDING
  attack   how many moves White and Black made next to the other king, two squares away or less
  gems     which moves were real sacrifices, each as its place in evals (gems())"""

import chess

import chess_club

# What the pieces of the two are worth together when the endgame starts: a rook and a
# minor piece each, and some.
ENDING = 26
# What a sacrifice is: at least so many pawns, by somebody who has CHANCE of 100 or more after
# it, loses less than SLIP by it, and hadn't won already (WON, or AHEAD pawns up).
GIVES, CHANCE, SLIP, WON, AHEAD = 2, 60, 4, 97, 7

WORTH = {
  chess.Piece.from_symbol(letter).piece_type: worth for letter, worth in chess_club.WORTH.items()
}


def value(entry):
  """A position out of {'cp': hundredths of a pawn} or {'mate': moves}, as evals has it."""
  if 'mate' in entry:
    return '#%d' % entry['mate'] if entry['mate'] else '#'
  return round(entry['cp'] / 10)


def entry(value):
  """The other way around, for chess_club.eval_bar()."""
  if isinstance(value, str):
    return {'mate': int(value[1:] or 0)}
  return {'cp': 10 * value}


def chance(value, won=None):
  """How much White has of 100 there. won: the result of the game, for a mate on the board."""
  return chess_club.eval_bar(entry(value), won)['white']


def balance(board):
  """How much more White has, in pawns."""
  return sum(
    WORTH.get(piece.piece_type, 0) * (1 if piece.color else -1)
    for piece in board.piece_map().values()
  )


def read(board, moves, values, won):
  """The line of a game: where it starts, its moves, what every position is worth (value())
  and its result."""
  board = board.copy()
  first, balances = board.turn, [balance(board)]
  attack, queens, ending = {chess.WHITE: 0, chess.BLACK: 0}, 0, 0
  for at, move in enumerate(moves, 1):
    if chess.square_distance(move.to_square, board.king(not board.turn)) <= 2:
      attack[board.turn] += 1
    board.push(move)
    balances.append(balance(board))
    pieces = [piece.piece_type for piece in board.piece_map().values()]
    if not queens and chess.QUEEN not in pieces:
      queens = at
    if not ending and sum(WORTH.get(one, 0) for one in pieces if one != chess.PAWN) <= ENDING:
      ending = at
  return {
    'evals': values,
    'queens': queens,
    'ending': ending,
    'attack': [attack[chess.WHITE], attack[chess.BLACK]],
    'gems': gems(moves, [chance(one, won) for one in values], balances, first),
  }


def gems(moves, chances, balances, first=chess.WHITE):
  """The real sacrifices, as places in evals: a piece goes where the other one takes it at
  once, it doesn't come back within the next moves, and whoever gave it still stands better.
  What they had already won, or what only cost them, is none."""
  found = []
  for at in range(len(moves) - 1):
    if moves[at + 1].to_square != moves[at].to_square:
      continue
    white = (at % 2 == 0) == (first == chess.WHITE)
    side = 1 if white else -1
    before, after = (one if white else 100 - one for one in chances[at : at + 2])
    had = side * balances[at]
    later = [side * one for one in balances[at + 2 : at + 5]]
    if (
      had <= AHEAD
      and max(later) <= had - GIVES
      and after >= CHANCE
      and before - after < SLIP
      and before < WON
    ):
      found.append(at + 1)
  return found
