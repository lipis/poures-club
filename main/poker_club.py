"""Poker club: what its members find at /clubs/poker/ before their first night, five cards
that say what one is like, and the order they are listed in.

Nobody else gets either: the club is a closed casino (poker_store.py has who is in, and
the nights themselves), and all that the others see is its door.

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


def seats(member_dbs, ranked=()):
  """The club's members for the page: the captain, founders, the rest; by
  Poker Elo (ranked: member ids, best first), then by name."""
  place = dict((user_id, i) for i, user_id in enumerate(ranked))
  return clubs.member_order(
    member_dbs, clubs.POKER, rank=lambda db: place.get(db.key.id(), len(place))
  )
