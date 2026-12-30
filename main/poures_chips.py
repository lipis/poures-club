"""Poures Chips, the club's own poker chips, on their page (control/poures_chips.py): what each
one tastes of, how many of each are in the case, and where to buy what a place is missing.

They are drawn by bin/poker_chips.py, and docs/chips/README.md says how they are made. How
many of each a stack has is in poker_tour.chips_for(). The shops are nobody's we know: the
club gets nothing for a link to them and sells nothing itself. The prices are what they asked
on SEEN, so whoever changes one looks at the others too and changes the day.

No Flask here."""

from collections import namedtuple
from datetime import date

# {what it is worth: what it tastes of}
FLAVOURS = {25: 'Πάπρικα', 100: 'Αλάτι', 500: 'Ρίγανη', 1000: 'Τρούφα'}
# {what it is worth: how many}: a case of 300, the size every shop has.
CASE = {25: 100, 100: 100, 500: 50, 1000: 50}
# Everybody starts with eight of each of the two small ones.
PLAYERS = 12

SEEN = date(2026, 12, 30)
# key: as in house_rules.SUPPLIES. euros: about how much. other: a cheaper shop, for when it
# has any again.
Shop = namedtuple('Shop', 'name euros url')
Thing = namedtuple('Thing', 'key what why shop other', defaults=(None,))
MISSING = (
  Thing(
    'deck',
    'KEM Arrow, φαρδιά, super jumbo',
    'Με αυτήν παίζουμε πάντα. Δύο στο κουτί, μία μπλε και μία κόκκινη.',
    Shop('all-cart.com', 77, 'https://all-cart.com/kem-pokerjumbo-en'),
    Shop('aladin.gr', 55, 'https://www.aladin.gr/product/trapoyla-kem-1-kk-13611/'),
  ),
  Thing(
    'chips',
    '300 σε βαλίτσα, χωρίς νούμερα',
    'Μέχρι να έρθουν οι δικές μας. Κόκκινες 25, άσπρες και μπλε 100, πράσινες 500, μαύρες 1000.',
    Shop(
      'Skroutz',
      37,
      'https://www.skroutz.gr/s/55651231/Set-300-Markes-Poker-39mm-se-Valitsa-me-3-Trapoules-AT023528.html',
    ),
  ),
  Thing(
    'mat',
    'Πράσινη, 2 × 1,5 μέτρα',
    'Στρώνεται σε όποιο τραπέζι έχεις.',
    Shop(
      'pokeritems.com',
      35,
      'https://pokeritems.com/product/%cf%84%cf%83%cf%8c%cf%87%ce%b1-%ce%bc%ce%b5-%cf%81%ce%ad%ce%bb%ce%b9-%cf%80%cf%81%ce%ac%cf%83%ce%b9%ce%bd%ce%b7-1-50m-x-2-00m/',
    ),
  ),
)
