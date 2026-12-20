"""Poker club: the coming soon page, until the poker nights are built.

The nights (cash games, freezeouts and rebuy tournaments, live from every
player's phone) are planned, not built. Until they are, the Poker club gets
a short sneak peek at /history/poker/. Only the club's members and admins
see the page and the links to it (Lipis, 2026-12-20: "like a sneak surprise
and just show the club members"); for everyone else nothing changes.

Plain module: no App Engine imports.
"""

import clubs

# The sneak peek, dealt as five cards of one suit, ace to ten (a royal
# flush): (rank, title, text). Greek source text with English in i18n.EN.
SUIT = 'heart'
PEEK = [
  ('A', 'Τρία είδη βραδιάς', 'Cash game, freezeout και rebuy. Πάντα Texas Hold’em.'),
  (
    'K',
    'Όλα από το κινητό σου',
    'Buy-in, rebuy, add-on και «έξω» με ένα πάτημα. Το pot μετριέται μόνο του.',
  ),
  (
    'Q',
    'Ένα ρολόι για όλο το τραπέζι',
    'Blinds και χρόνος σε κάθε κινητό. Όποιος παίζει μπορεί να το σταματήσει.',
  ),
  (
    'J',
    'Θέσεις και πληρωμές',
    'Ποιος βγήκε πότε και τι παίρνει κάθε θέση, χωρίς χαρτί και μολύβι.',
  ),
  ('10', 'Poker Elo', 'Τα τουρνουά μετράνε για Elo. Τα cash games όχι.'),
]


def can_see(user_db):
  """Who gets the sneak peek: active members of the Poker club, and admins."""
  if not user_db or not getattr(user_db, 'active', False):
    return False
  return bool(user_db.admin or clubs.POKER in user_db.club_tags_keys())


def seats(member_dbs, owner_db=None):
  """The club's members for the page: the owner first, then by name."""
  owner_key = owner_db.key if owner_db else None
  return sorted(
    member_dbs,
    key=lambda db: (
      db.key != owner_key,
      (db.nickname or db.name or '').lower(),
    ),
  )
