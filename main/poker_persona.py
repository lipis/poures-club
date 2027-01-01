"""Which character of the Poker club (poker_cast.py) each of its players is. It is all that the
rest of the world gets to see of them: a persona, its Elo and its place (Lipis, 2026-12-30).

Everybody who plays has one: the members of the Poker club, and whoever has a poker Elo
without being in it. They are dealt at random, from the countries with the fewest of us so
far, and whoever wants another one takes it, as long as nobody has it already
(control/poker_persona.py).

Who is who is for the club alone (poker_store.is_member()). The code is public, and an id of
a member may be too, so the luck comes out of the secret of the site: without it nobody can
deal the same ones again.

A GET changes nothing. So whoever has none yet sees the one that they would get now, the
same every time, until settle() writes it down: every morning, and before anybody picks."""

from collections import Counter
from collections import namedtuple
from datetime import datetime
import hashlib
import hmac

from google.appengine.ext import ndb

import clubs
import config
import model
import poker_career
from poker_cast import BY_KEY
from poker_cast import CAST
import poker_stats
import poker_store


class Player(namedtuple('Player', 'persona elo place user stats')):
  """One of the players. elo and place are None until they have played a tournament. For
  the club alone: user, whose persona it is, and stats, their row of poker_stats.elo_table()."""


###############################################################################
# Dealing them
###############################################################################
def _luck(*what):
  secret = config.SECRET_KEY + b'poker_persona'
  return hmac.new(secret, ' '.join(what).encode(), hashlib.sha256).digest()


def _deal(dealt, user_ids):
  """{member id: key} with one for each of these who had none. One more in the club changes
  nothing for the others, but for the odd one who would get the same."""
  dealt = dict(dealt)
  for user_id in sorted(set(user_ids) - set(dealt), key=_luck):
    held = Counter(BY_KEY[key].flag for key in dealt.values())
    left = [persona for persona in CAST if persona.key not in dealt.values()]
    if not left:
      break
    fewest = min(held[persona.flag] for persona in left)
    left = [persona for persona in left if held[persona.flag] == fewest]
    dealt[user_id] = max(left, key=lambda persona: _luck(user_id, persona.key)).key
  return dealt


def _key():
  return ndb.Key(model.PokerPersonas, 'poker')


def _of(personas_db):
  return {user_id: key for user_id, key in personas_db.dealt.items() if key in BY_KEY}


def _saved():
  personas_db = _key().get()
  return _of(personas_db) if personas_db else {}


def _users(table):
  """{member id: User} of whoever has one. table: poker_stats.elo_table()."""
  user_dbs = {db.key.id(): db for db in poker_store.members()}
  others = [ndb.Key(model.User, row['user']) for row in table if row['user'] not in user_dbs]
  user_dbs.update((db.key.id(), db) for db in ndb.get_multi(others) if db and db.active)
  return {str(user_id): db for user_id, db in user_dbs.items()}


###############################################################################
# Reading them
###############################################################################
def players(nights=None):
  """Everybody who plays, the highest Elo first, as in poker_stats.elo_table(), and then
  whoever has none yet, by the name of their persona. nights: poker_store.played(), for
  whoever has them already."""
  nights = poker_store.played() if nights is None else nights
  table = poker_stats.elo_table(nights, *poker_store.elo(nights))
  user_dbs = _users(table)
  dealt = _deal(_saved(), user_dbs)
  ranked = [row for row in table if str(row['user']) in dealt and str(row['user']) in user_dbs]
  found = [
    Player(BY_KEY[dealt[str(row['user'])]], row['elo'], place, user_dbs[str(row['user'])], row)
    for place, row in enumerate(ranked, start=1)
  ]
  rest = set(user_dbs) & set(dealt) - {str(row['user']) for row in ranked}
  new = [Player(BY_KEY[dealt[user_id]], None, None, user_dbs[user_id], None) for user_id in rest]
  return found + sorted(new, key=lambda player: player.persona.hero.name)


def of(user_db, among=None):
  """The Player that a member is, or None. among: players(), for whoever has them already."""
  among = players() if among is None else among
  return next((player for player in among if player.user.key == user_db.key), None)


def owner(among):
  """The persona of the owner of the place, who is the captain of the club. None while there
  is none."""
  players_of = (player for player in among if clubs.POKER in player.user.open_clubs)
  return next((player.persona for player in players_of), None)


def masked(among):
  """The same players for whoever isn't in the club: what isn't there can't get out."""
  return [player._replace(user=None, stats=None) for player in among]


# A line of the table of all time (macro/poker_career.html). user: only for the club.
Great = namedtuple('Great', 'persona user career hand')


def careers(nights, among):
  """{key of a persona: poker_career.Career} of whoever among them has played a tournament.
  nights: poker_store.played(). There is nothing in one that has to be masked()."""
  keys = {player.user.key.id(): player.persona.key for player in among}
  made = poker_career.careers(nights, poker_store.elo(nights)[1], keys, datetime.utcnow())
  return {keys[user_id]: career for user_id, career in made.items()}


def all_time(nights, among, inside=False):
  """The table of all time. inside: whether it is for the club."""
  greats = [
    Great(
      BY_KEY[key],
      next(player.user for player in among if player.persona.key == key) if inside else None,
      career,
      poker_career.hand(BY_KEY[key].hand, career),
    )
    for key, career in careers(nights, among).items()
  ]
  return sorted(greats, key=lambda great: poker_career.greatness(great.career))


# The card room as one of the club sees it (macro/poker_room.html). owner: 'there' when he
# sits across from them, 'me' when it is them, '' while there is none. seats: the personas
# of the others. me: their own, None for an admin who doesn't play.
Table = namedtuple('Table', 'owner seats me')
SEATS = 5  # across the table, the owner too


def across(among, me, coming=()):
  """Who they see at the table: whoever is in for the next night (coming: member ids) and then
  the highest Elo. The owner has a face of his own down there (poker_club.OWNER), so his
  persona isn't one of them."""
  runs_it = [player for player in among if clubs.POKER in player.user.open_clubs]
  mine = of(me, among)
  owner = 'me' if mine in runs_it else 'there' if runs_it else ''
  others = [player for player in among if player is not mine and player not in runs_it]
  others.sort(key=lambda player: player.user.key.id() not in coming)
  seats = [player.persona for player in others[: SEATS - (owner == 'there')]]
  return Table(owner, seats, mine.persona if mine else None)


###############################################################################
# Changing them
###############################################################################
def _change(step):
  """Saves what step() makes of {member id: key} as it is in the datastore now, unless that
  is None. Returns whether it did."""

  def save():
    personas_db = _key().get(use_cache=False) or model.PokerPersonas(key=_key())
    dealt = step(_of(personas_db))
    if dealt is None or dealt == personas_db.dealt:
      return False
    personas_db.dealt = dealt
    personas_db.put()
    return True

  return ndb.transaction(save)


def _ids():
  return [str(player.user.key.id()) for player in players()]


def settle():
  """Writes down whatever everybody sees already. Returns whether there was anything new."""
  user_ids = _ids()
  return _change(lambda dealt: _deal(dealt, user_ids))


def pick(user_db, key):
  """From now on they are this one. Returns whether they are: somebody else may have just
  taken it."""
  user_ids, me = _ids(), str(user_db.key.id())
  mine = []

  def step(dealt):
    dealt = _deal(dealt, user_ids)
    mine[:] = [key in BY_KEY and key not in {dealt[one] for one in dealt if one != me}]
    if not mine[0]:
      return None
    dealt[me] = key
    return dealt

  _change(step)
  return mine[0]


def forget(user_ids, kept=None):
  """These members are on their way out, and their personas are free again. When they become
  part of another one, `kept`, that one takes it over, unless they have their own."""
  user_ids = [str(user_id) for user_id in user_ids]

  def step(dealt):
    for user_id in user_ids:
      key = dealt.pop(user_id, None)
      if key and kept:
        dealt.setdefault(str(kept), key)
    return dealt

  if set(user_ids) & set(_saved()):
    _change(step)
