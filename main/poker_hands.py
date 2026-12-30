"""The hands of the poker places (poker_house.py) and of the personas (poker_career.py):
what five cards are worth, how they are shown, and the weak ones a place starts with.

A card is its rank and the first letter of its suit: 'As', '10h', '7c'.
Plain module: no App Engine imports. Tests in tests/poker_hands_test.py.
"""

from collections import Counter
from collections import namedtuple
import itertools

import i18n

RANKS = ('2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A')
SUITS = {
  'spade': '{rank} μπαστούνι',
  'heart': '{rank} κούπα',
  'diamond': '{rank} καρό',
  'club': '{rank} σπαθί',
}
HAND = 5
# The whole deck, the aces first, as the swap page lays it out.
DECK = tuple(rank + suit[0] for rank in reversed(RANKS) for suit in SUITS)

HIGH, PAIR, TWO_PAIR, THREE, STRAIGHT, FLUSH, FULL, FOUR, STRAIGHT_FLUSH, ROYAL = range(10)
# One of a rank, and more: 'άσος', 'άσοι'.
RANK_NAMES = (
  ('δυάρι', 'δυάρια'),
  ('τριάρι', 'τριάρια'),
  ('τεσσάρι', 'τεσσάρια'),
  ('πεντάρι', 'πεντάρια'),
  ('εξάρι', 'εξάρια'),
  ('εφτάρι', 'εφτάρια'),
  ('οχτάρι', 'οχτάρια'),
  ('εννιάρι', 'εννιάρια'),
  ('δεκάρι', 'δεκάρια'),
  ('βαλές', 'βαλέδες'),
  ('ντάμα', 'ντάμες'),
  ('ρήγας', 'ρηγάδες'),
  ('άσος', 'άσοι'),
)
NAMES = {
  HIGH: 'Ψηλό φύλλο, {a}',
  PAIR: 'Ζευγάρι {a}',
  TWO_PAIR: 'Δύο ζευγάρια, {a} και {b}',
  THREE: 'Τρία {a}',
  STRAIGHT: 'Κέντα',
  FLUSH: 'Χρώμα',
  FULL: 'Φουλ, {a} και {b}',
  FOUR: 'Καρέ {a}',
  STRAIGHT_FLUSH: 'Κέντα χρώμα',
  ROYAL: 'Φλος ρουαγιάλ',
}
ACE = len(RANKS) - 1
JACK = RANKS.index('J')
WHEEL = [ACE, 3, 2, 1, 0]  # A 2 3 4 5, where the ace is the low one

Face = namedtuple('Face', 'rank suit red name')


def face(card):
  """What a page draws, and its name for whoever hears it instead."""
  suit = next(suit for suit in SUITS if suit[0] == card[-1])
  name = i18n.gettext(SUITS[suit], rank=card[:-1])
  return Face(card[:-1], suit, suit in ('heart', 'diamond'), name)


def _read(cards):
  """(what it is, its ranks with the ones that make it first)."""
  groups = sorted(
    Counter(RANKS.index(card[:-1]) for card in cards).items(),
    key=lambda group: (group[1], group[0]),
    reverse=True,
  )
  ranks = [rank for rank, _many in groups]
  shape = tuple(many for _rank, many in groups if many > 1)
  if len(ranks) == HAND:
    suited = len(set(card[-1] for card in cards)) == 1
    if ranks == WHEEL:
      ranks = ranks[1:] + ranks[:1]
    elif ranks[0] - ranks[-1] != HAND - 1:
      return FLUSH if suited else HIGH, ranks
    if not suited:
      return STRAIGHT, ranks
    return ROYAL if ranks[0] == ACE else STRAIGHT_FLUSH, ranks
  kind = {(2,): PAIR, (2, 2): TWO_PAIR, (3,): THREE, (3, 2): FULL, (4,): FOUR}
  return kind.get(shape, HIGH), ranks


def worth(cards):
  """The better of two hands is the bigger of these. Fewer than five cards can't be a
  straight or a flush yet."""
  kind, ranks = _read(cards)
  # Two straights are told apart by the card on top.
  return kind, tuple(ranks[:1] if kind in (STRAIGHT, STRAIGHT_FLUSH) else ranks)


def best(cards):
  """The best hand in these, as at a table: five of them, or all while there aren't more."""
  hands = itertools.combinations(cards, min(HAND, len(cards)))
  return in_order(max(hands, key=worth))


def in_order(cards):
  """The way a hand is laid on the table: what makes it first, then the rest
  from the top."""
  ranks = _read(cards)[1]
  suits = [suit[0] for suit in SUITS]
  return sorted(
    cards, key=lambda card: (ranks.index(RANKS.index(card[:-1])), suits.index(card[-1]))
  )


def name(cards):
  """'Ζευγάρι εφτάρια', in the language of the moment."""
  kind, ranks = _read(cards)
  if kind == HIGH:
    return i18n.gettext(NAMES[HIGH], a=i18n.gettext(RANK_NAMES[ranks[0]][0]))
  a, b = ([i18n.gettext(RANK_NAMES[rank][1]) for rank in ranks[:2]] + [''])[:2]
  # Greek counts the people of the deck another way than its numbers.
  text = 'Τρεις {a}' if kind == THREE and ranks[0] >= JACK else NAMES[kind]
  return i18n.gettext(text, a=a, b=b)


def swapped(cards, out, card):
  return in_order([held for held in cards if held != out] + [card])


def weak(free, rng):
  """The first five cards of a place: nothing at all, out of the lowest cards
  that are free, so that the good ones stay in the deck to be won. Late in the
  deck the worst that can be made of what is left. None when it has run out."""
  if len(free) < HAND:
    return None
  suits = {}
  for card in free:
    suits.setdefault(RANKS.index(card[:-1]), []).append(card)
  hands = [
    ranks
    for ranks in itertools.combinations(sorted(suits, reverse=True), HAND)
    if list(ranks) != WHEEL and ranks[0] - ranks[-1] != HAND - 1
  ]
  if hands:
    top = min(ranks[0] for ranks in hands)
    ranks = rng.choice([ranks for ranks in hands if ranks[0] == top])
    dealt = [
      cards
      for cards in itertools.product(*(suits[rank] for rank in ranks))
      if len(set(card[-1] for card in cards)) > 1
    ]
    if dealt:
      return in_order(rng.choice(dealt))
  return in_order(min(itertools.combinations(free, HAND), key=worth))
