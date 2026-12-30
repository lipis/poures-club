"""Poker club: where it plays and whose place that is, what its members find at
/clubs/poker/ before their first night, five cards that say what one is like, and the
order they are listed in.

It is New York in the first years of the century, everybody has just learned Texas Hold'em,
and the old gang is back at a table in the basement of a shop with potatoes (Lipis,
2026-12-30). The club is a closed one: poker_store.py has who is in, and the nights
themselves, and all that the others see is its door (templates/poker/door.html).

Plain module: no App Engine imports.
"""

from collections import namedtuple

import clubs

# Whose basement it is: a character of our own, a New Yorker of the second generation, and
# whoever runs the club is him down there. He is for the club alone: up in the street they
# are only in potatoes (macro/persona.html).
Owner = namedtuple('Owner', 'first nick last')
OWNER = Owner('Dmitry', 'Kartoshka', 'Pureyev')
# The pub on the corner of Avenue P, right over the basement. It knows nothing.
PUB = 'O’Poures'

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
