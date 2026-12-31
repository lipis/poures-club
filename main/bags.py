"""What everybody has in their bag, on a poker night where they bring their own drinks: a
bottle or two, and a tablet if they have one (Lipis, 2026-12-30).

- Four kinds of drinks, and three bottles of each from one shop: a good one, a better one
  and the best. Two taps say which one somebody brings, "easy options like tap tap tap", and
  the others see it. Nothing is ordered or paid here, and whoever says nothing brings
  whatever they like.
- The prices are the shop's own, from its page in December 2026. When they change, or the
  shop does, only the lists here do.
- Or they bring their own, from anywhere, and then they only say what it is (Lipis,
  2026-12-31: "they should still choose [...] their kind for the glass"). Of these there are
  more kinds.
- A tablet is for the clock and for Poures TV: "if they don't mind", and "the more the
  better".
- LAST_HOURS has the days on which the shops close early. Without one the page only says when
  the shop closes on any week.

- On the table everybody has a glass of it in front of them (Lipis, 2026-12-31: "just put a
  glass of whatever the drinks they chose on the invitation, and if they haven't, they
  should"). Whoever brings nothing says with one tap what they drink, and water is a drink.

A night keeps {player id: [keys]} in `bags` and {player id: kind} in `glasses`, and nobody gets a
message about either."""

import collections
from datetime import date, timedelta

TABLET = 'tablet'

# closes: on each day of the week, from Monday on.
Shop = collections.namedtuple('Shop', 'name url phone closes')
SHOP = Shop(
  'Κάβα Διόνυσος', 'https://cavadionysos.gr/', '2310 938811', (22, 22, 22, 22, 23, 23, 22)
)

# The hour that the shops close, and the supermarkets.
Hours = collections.namedtuple('Hours', 'shops markets')
LAST_HOURS = {date(2026, 12, 31): Hours(18, 20)}

LEVELS = ('Καλό', 'Πιο καλό', 'Το πιο καλό')
# glass, cap, label and band: the colours of its drawing (macro/poker_bags.html).
Bottle = collections.namedtuple('Bottle', 'key kind level name cents glass cap label band')
KINDS = {'rum': 'Ρούμι', 'whiskey': 'Ουίσκι', 'vodka': 'Βότκα', 'wine': 'Κρασί'}
_SHELF = {
  'rum': (
    ('havana-3', 'Havana Club 3 años', 1900, 'yellow-0', 'red-7', 'gray-0', 'red-7'),
    (
      'chairmans-spiced',
      'Chairman’s Reserve Spiced',
      3150,
      'orange-6',
      'gray-9',
      'gray-9',
      'red-6',
    ),
    (
      'diplomatico',
      'Diplomático Reserva Exclusiva',
      3900,
      'green-9',
      'yellow-7',
      'yellow-1',
      'green-7',
    ),
  ),
  'whiskey': (
    ('jameson', 'Jameson', 2100, 'green-8', 'red-8', 'yellow-1', 'green-9'),
    ('monkey-shoulder', 'Monkey Shoulder', 3600, 'orange-5', 'gray-8', 'gray-0', 'yellow-6'),
    ('glenfiddich-15', 'Glenfiddich 15 Solera', 6000, 'yellow-7', 'gray-9', 'red-9', 'yellow-5'),
  ),
  # Three of those that the best bars of the world sell the most (Drinks International, 2026).
  'vodka': (
    ('absolut', 'Absolut', 1800, 'blue-0', 'gray-4', 'white', 'blue-8'),
    ('belvedere', 'Belvedere', 4200, 'indigo-1', 'gray-5', 'white', 'indigo-8'),
    ('grey-goose', 'Grey Goose', 4650, 'blue-3', 'blue-9', 'gray-0', 'blue-6'),
  ),
  'wine': (
    ('paranga', 'Παράγκα, κόκκινο', 950, 'green-9', 'red-8', 'gray-0', 'red-8'),
    (
      'malagousia',
      'Μαλαγουζιά Γεροβασιλείου, λευκό',
      1800,
      'lime-4',
      'yellow-6',
      'gray-0',
      'lime-7',
    ),
    ('magiko-vouno', 'Μαγικό Βουνό, κόκκινο', 2750, 'gray-8', 'gray-9', 'yellow-2', 'grape-8'),
  ),
}
BOTTLES = {
  key: Bottle(key, kind, LEVELS[place], *rest)
  for kind, shelf in _SHELF.items()
  for place, (key, *rest) in enumerate(shelf)
}
FAVOURITE = 'chairmans-spiced'  # of the house

# Their own have no price and no name but that of their kind.
OWN = 'own-'
OTHERS = {'gin': 'Τζιν', 'tequila': 'Τεκίλα', 'tsipouro': 'Τσίπουρο', 'beer': 'Μπύρα'}
_PLAIN = {
  'rum': ('orange-4', 'gray-8', 'gray-0', 'orange-7'),
  'whiskey': ('yellow-6', 'gray-8', 'gray-0', 'orange-8'),
  'vodka': ('blue-0', 'red-7', 'gray-0', 'red-7'),
  'wine': ('green-9', 'red-9', 'gray-0', 'red-9'),
  'gin': ('teal-1', 'teal-7', 'gray-0', 'teal-7'),
  'tequila': ('yellow-3', 'green-8', 'gray-0', 'green-8'),
  'tsipouro': ('gray-0', 'blue-7', 'gray-0', 'blue-7'),
  'beer': ('orange-9', 'yellow-5', 'gray-0', 'yellow-7'),
}
OWN_BOTTLES = {
  OWN + kind: Bottle(OWN + kind, kind, '', name, 0, *_PLAIN[kind])
  for kind, name in (KINDS | OTHERS).items()
}
ALL = BOTTLES | OWN_BOTTLES

# What goes in a glass, and in which colour: that of its kind, or of the bottle that has one of
# its own.
DRINKS = KINDS | OTHERS | {'water': 'Νερό'}
Glass = collections.namedtuple('Glass', 'kind colour name')
COLOURS = {
  'rum': 'orange-8', 'whiskey': 'yellow-6', 'vodka': 'blue-1', 'wine': 'red-9', 'water': 'cyan-2',
  'gin': 'cyan-1', 'tequila': 'yellow-3', 'tsipouro': 'blue-0', 'beer': 'yellow-5',
  'havana-3': 'yellow-2', 'diplomatico': 'orange-9', 'glenfiddich-15': 'orange-6',
  'malagousia': 'yellow-3', 'magiko-vouno': 'grape-9',
}  # fmt: skip
CIGAR = timedelta(hours=6)  # of poker, and the one on the table is a stub


def known(thing):
  return thing == TABLET or thing in ALL


def pack(bags, player_id, thing, yes):
  """One thing into the bag of a player, or out of it. A second tap changes nothing."""
  bags = dict(bags or {})
  bag = {key for key in bags.pop(player_id, ()) if key != thing} | ({thing} if yes else set())
  if bag:
    bags[player_id] = in_order(bag)
  return bags


def in_order(bag):
  """The bottles as they stand on the shelf, then their own, and the tablet last. Whatever isn't
  on the shelf any more isn't in the bag either."""
  return [key for key in (*ALL, TABLET) if key in bag]


def poured(glasses, player_id, thing, yes):
  """A bottle of their own goes in their glass too, whatever they said before, and out of it when
  it stays at home. Those of the shop don't: a glass goes by them anyway (glass())."""
  if thing not in OWN_BOTTLES:
    return glasses or {}
  kind, glasses = OWN_BOTTLES[thing].kind, dict(glasses or {})
  if yes:
    glasses[player_id] = kind
  elif glasses.get(player_id) == kind:
    del glasses[player_id]
  return glasses


def pours(bags):
  """What they can have in their glass: what the shop has, whatever else somebody at the table
  brings, and water."""
  brought = {ALL[key].kind for bag in (bags or {}).values() for key in bag if key in ALL}
  return [kind for kind in DRINKS if kind not in OTHERS or kind in brought]


def glass(bag, said=''):
  """What somebody at the table has in front of them: what they said, or else what comes out of
  their first bottle. None is an empty one."""
  if said in DRINKS:
    return Glass(said, COLOURS[said], DRINKS[said])
  bottle = next((ALL[key] for key in in_order(bag or ()) if key != TABLET), None)
  if not bottle:
    return None
  kind = bottle.kind
  return Glass(kind, COLOURS.get(bottle.key) or COLOURS[kind], DRINKS[kind])


def burnt(began, now):
  """How much of the cigar is ash since the cards were dealt: 0 to 1, in eighths."""
  return min(int((now - began) / CIGAR * 8), 8) / 8 if began and now > began else 0


def names(bag):
  """What is in it, in words."""
  return ['Τάμπλετ' if key == TABLET else ALL[key].name for key in in_order(bag or ())]


def who_brings(bags, thing, views):
  """Those of the table (their `views` by id) who bring it."""
  return [view for key, view in views.items() if thing in (bags or {}).get(key, ())]


def closing(day):
  """(when the shop closes on this day, when all the others do if it is one of those on which
  they close early, or None)."""
  return SHOP.closes[day.weekday()], LAST_HOURS.get(day)
