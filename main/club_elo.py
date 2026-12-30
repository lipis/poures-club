"""A member's Elo in every club that keeps one: tennis, chess and poker.

Each club rates its own games and none knows about the others: tennis in
the datastore (User.elo, task.py), chess from the daily games between us
(chess_club.elo) and poker from the closed tournaments (poker_store.elo).
This puts the three side by side for one member: next to each club's tag
on their page, and on the picture of their page when it is shared. The Elo of
a closed club (clubs.CLOSED) is there only for the club, and on no picture.
"""

import flask

import chess_club
import clubs
import config
import model
from once import once
import poker
import poker_store
import poker_tour

CHESS = 'chess'
POKER = 'poker'
# In the order of the clubs everywhere else (clubs.KEYS): tennis first, as ever.
KEYS = tuple(key for key in clubs.KEYS if key in (clubs.TENNIS, CHESS, POKER))


@once
def chess_members():
  """Active chess club members with their chess.com username on the profile."""
  return [db for db in model.User.query(model.User.clubs == CHESS) if db.active and db.chess]


def _tennis(user_db):
  return user_db.elo if user_db.elo > 0 else None


def _chess(user_db):
  if not (user_db.active and (user_db.chess or '').strip()):
    return None
  for row in chess_club.elo_table(chess_club.handles(chess_members())):
    if row['member'].key == user_db.key:
      return row['elo']
  return None


def _poker(user_db):
  return poker_store.elo()[0].get(poker.member_id(user_db.key.id()))


LOOKUP = {clubs.TENNIS: _tennis, CHESS: _chess, POKER: _poker}
START = {
  clubs.TENNIS: lambda: config.START_ELO,
  CHESS: lambda: chess_club.ELO_START,
  POKER: lambda: poker_tour.START,
}


def of(user_db):
  """{club key: Elo} of the clubs where this member has one: tennis once
  they have played a match, chess once a daily game between us is over,
  poker once they have played a tournament. A member with no Elo in a club
  has no entry for it. Chess and poker ask the datastore only for the
  members of those clubs, and once per request."""
  if not user_db or not user_db.key:
    return {}
  found = flask.g.setdefault('club_elos', {}) if flask.has_request_context() else {}
  user_id = user_db.key.id()
  if user_id not in found:
    mine = set(user_db.club_tags_keys())
    elos = {}
    for key in KEYS:
      # Tennis keeps its Elo after leaving the ranking; the others go with the club.
      elo = LOOKUP[key](user_db) if key == clubs.TENNIS or key in mine else None
      if elo is not None:
        elos[key] = elo
    found[user_id] = elos
  return found[user_id]


def moved(user_db):
  """[(club key, Elo)] in KEYS order of the Elos that are no longer at
  their starting value: the ones worth showing off on a shared picture."""
  elos = of(user_db)
  keys = [key for key in clubs.in_public(KEYS) if key in elos]
  return [(key, elos[key]) for key in keys if round(elos[key]) != START[key]()]


def version(user_db):
  """Changes when the chess Elo does, for the address of the shared picture
  (control/player.share_version has the tennis one)."""
  elos = of(user_db)
  keys = [key for key in clubs.in_public(KEYS) if key != clubs.TENNIS and key in elos]
  return '.'.join('%d' % round(elos[key]) for key in keys)
