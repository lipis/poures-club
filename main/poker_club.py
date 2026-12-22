"""Poker club: the coming soon page, until the poker nights are built.

The nights (cash games, freezeouts and rebuy tournaments, live from every
player's phone) are planned, not built. Until they are, the Poker club gets
a short sneak peek at /clubs/poker/, open to everyone. Who is in the club
shows only to its members and admins (Lipis, 2026-12-20: "for public until
we launch it show the current intro but show the members hidden to them").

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
  """Who sees who is in the club: its active members, and admins."""
  if not user_db or not getattr(user_db, 'active', False):
    return False
  return bool(user_db.admin or clubs.POKER in user_db.club_tags_keys())


def seats(member_dbs, ranked=()):
  """The club's members for the page: the captain, founders, the rest,
  Prospects; by Poker Elo (ranked: member ids, best first), then by name."""
  place = dict((user_id, i) for i, user_id in enumerate(ranked))
  return clubs.member_order(
    member_dbs, clubs.POKER, rank=lambda db: place.get(db.key.id(), len(place))
  )
