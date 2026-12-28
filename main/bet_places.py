"""What a bet is about (bets.py): four kinds of food, three restaurants of Thessaloniki for
each, and in each one a whole dinner for two that costs close to LIMIT and never more
(Lipis, 2026-12-27: "a concrete one", not one of 20 or 30). It grows with the table: twice
as much for four, and for an odd one a dinner for one more. Nobody picks a dish. Everybody
says what they drink, and that is one of DRINKS (Lipis, 2026-12-28: "either wine, beer, or
non-alcoholic"). How the order changes from there, and who pays what of the bill, is in
bet_order.py.

The dishes, the drinks and the prices are from the restaurants' own menus (OWN), or from
the menu that they have online for deliveries (HOME), in December 2026, rounded to the
euro. What a restaurant doesn't have there costs about as much as at the others: all the
drinks of Grada Nuevo and Maestranza, the beer of Marea, the glass of wine of the places
that only list bottles, and a soft drink here and there. When they change, only the lists
here do. The phones are the ones they take bookings on.

What each food puts on the boards of the two and on top of their mountain is in FOODS: a
drawing in static/img/bet/, with its png in og/bet/ for the share picture. map.svg there
is the whole city, 3 m to a pixel, and a bet shows the part around its restaurant."""

import collections
import urllib.parse

LIMIT = 100  # euros, for two
OWN, HOME = 'own', 'home'
DRINKS = WINE, BEER, NONE = 'wine', 'beer', 'none'  # none: no alcohol in it

# name: its drawing, or 'nigiri', which has four kinds; left: what a board still has.
Piece = collections.namedtuple('Piece', 'name left_one left')
SHRIMP = Piece('shrimp', 'Ακόμα 1 γαρίδα', 'Ακόμα {n} γαρίδες')
NIGIRI = Piece('nigiri', 'Ακόμα 1 νιγκίρι', 'Ακόμα {n} νιγκίρι')
SARDINE = Piece('sardine', 'Ακόμα 1 σαρδέλα', 'Ακόμα {n} σαρδέλες')
PIZZA = Piece('pizza', 'Ακόμα 1 κομμάτι πίτσα', 'Ακόμα {n} κομμάτια πίτσα')
FARFALLA = Piece('farfalla', 'Ακόμα 1 φαρφάλα', 'Ακόμα {n} φαρφάλες')
CHOP = Piece('chop', 'Ακόμα 1 παϊδάκι', 'Ακόμα {n} παϊδάκια')
STEAK = Piece('steak', 'Ακόμα 1 μπριζόλα', 'Ακόμα {n} μπριζόλες')

# prize: what the bet is for; menu: the small line over the dishes; short: the prize on
# the share picture; pieces: of the one who offered it and of the other; house and
# climbers: the drawings on the mountain; lantern: what the two on its sides say; rule: one
# that only this dinner has.
Food = collections.namedtuple(
  'Food', 'emoji name prize menu short pieces house climbers lantern rule', defaults=('',)
)
FOODS = {
  'sushi': Food(
    emoji='🍣',
    name='Σούσι',
    prize='Δείπνο με σούσι',
    menu='Ιαπωνικό δείπνο',
    short='Για σούσι',
    pieces=(SHRIMP, NIGIRI),
    house='shelter',
    climbers=('climber', 'climber-second'),
    lantern=('寿', '司'),
  ),
  'fish': Food(
    emoji='🐟',
    name='Ψάρι',
    prize='Δείπνο με ψάρι',
    menu='Ψάρι και θαλασσινά',
    short='Για ψάρι',
    pieces=(SHRIMP, SARDINE),
    house='taverna',
    climbers=('hiker', 'hiker-second'),
    lantern=('ΨΑ', 'ΡΙ'),
  ),
  'italian': Food(
    emoji='🍕',
    name='Ιταλικό',
    prize='Ιταλικό δείπνο',
    menu='Ιταλικό δείπνο',
    short='Για ιταλικό',
    pieces=(PIZZA, FARFALLA),
    house='trattoria',
    climbers=('hiker', 'hiker-second'),
    lantern=('PIZ', 'ZA'),
  ),
  'meat': Food(
    emoji='🥩',
    name='Κρέας',
    prize='Δείπνο με κρέας',
    menu='Κρέας στα κάρβουνα',
    short='Για κρέας',
    pieces=(CHOP, STEAK),
    house='steakhouse',
    climbers=('hiker', 'hiker-second'),
    lantern=('ΚΡΕ', 'ΑΣ'),
    rule='Όποιος χάσει κόβει και την πρώτη μπουκιά για τον νικητή.',
  ),
}


def left_text(piece, left):
  """What a board still has: (the Greek text, its words), for gettext."""
  if not left:
    return 'Άδειο πιάτο!', {}
  return (piece.left_one, {}) if left == 1 else (piece.left, {'n': left})


# order: (how many for two, how many for one more, what, the price of one), only the food. A
# name that isn't Greek stays as the menu has it.
# drinks: (what, the price of one) for each of DRINKS, by the glass.
# link: its own page on Google Maps, where we have it; the rest are searched by name.
Place = collections.namedtuple(
  'Place', 'food name address phone lon lat prices order drinks link', defaults=('',)
)
PLACES = {
  'tsuru': Place(
    'sushi',
    'Tsuru Japanese Pub & Grill',
    'Χρυσοστόμου Σμύρνης 1-3',
    '2310 221799',
    22.94554,
    40.62886,
    HOME,
    (
      (1, 0, 'King Shrimp', 11),
      (1, 1, 'King Shrimp Tempura Roll', 13),
      (1, 0, 'Tsuru Roll', 14),
      (1, 1, 'Fresh Salmon Roll', 12),
      (2, 2, 'Nigiri Shrimp', 3),
      (1, 1, 'Sashimi Salmon', 8),
      (1, 0, 'Sashimi Tuna', 8),
      (1, 0, 'Dubao', 10),
    ),
    (('Sake Sho Chiku Bai', 9), ('Asahi', 6), ('Αναψυκτικό', 3)),
    'https://maps.app.goo.gl/T2tewz9BKyi8PVfN7',
  ),
  'empire': Place(
    'sushi',
    'Empire Sushi Bar',
    'Οπλοποιού 3',
    '2310 540495',
    22.93761,
    40.63454,
    OWN,
    (
      (2, 1, 'Miso Soup', 5),
      (1, 0, 'Popcorn Shrimps', 8),
      (1, 1, 'Nigiri Salmon', 7),
      (1, 1, 'Nigiri Shrimp', 7),
      (1, 0, 'Sashimi Salmon', 7),
      (1, 0, 'Sashimi Tuna', 8),
      (1, 1, 'Dragon Roll', 8),
      (1, 0, 'Honey Yuzu Roll', 8),
      (1, 1, 'Samurai Roll', 10),
      (2, 1, 'Mochi', 4),
    ),
    (('Sake', 8), ('Asahi', 6), ('Αναψυκτικό', 3)),
  ),
  'sushija': Place(
    'sushi',
    'Sushija',
    'Μητροπόλεως 70',
    '2310 229000',
    22.94602,
    40.62989,
    OWN,
    (
      (1, 1, 'Edamame', 6),
      (1, 0, 'Shrimp Tempura', 15),
      (1, 1, 'Nigiri Salmon', 15),
      (1, 0, 'Sashimi Tuna', 15),
      (1, 0, 'Rainbow Rolls', 17),
      (1, 1, 'Salmon Shrimp Tempura Rolls', 17),
    ),
    (('Ποτήρι λευκό κρασί', 7), ('Asahi', 7), ('Αναψυκτικό', 3)),
  ),
  'grada': Place(
    'fish',
    'Grada Nuevo',
    'Καλαποθάκη 14',
    '2310 271074',
    22.93947,
    40.63330,
    OWN,
    (
      (1, 0, 'Λευκός και μαύρος ταραμάς', 12),
      (2, 1, 'Λιγκουίνι με γαρίδες', 30),
      (2, 1, 'Σορμπέ λάιμ και δυόσμο', 6),
    ),
    (('Ποτήρι λευκό κρασί', 8), ('Μπύρα', 7), ('Αναψυκτικό', 4)),
  ),
  'thalasses': Place(
    'fish',
    '7 Θάλασσες',
    'Καλαποθάκη 10',
    '2310 233173',
    22.93920,
    40.63335,
    OWN,
    (
      (1, 0, 'Ψωμί ημέρας', 4),
      (1, 1, 'Λευκός ταραμάς', 14),
      (1, 0, 'Χταπόδι σχάρας', 21),
      (1, 0, 'Γαρίδες σαγανάκι', 18),
      (1, 1, 'Κριθαρότο με θαλασσινά', 25),
    ),
    (('Ποτήρι λευκό κρασί', 8), ('Stella Artois', 8), ('Αναψυκτικό', 4)),
  ),
  'marea': Place(
    'fish',
    'Marea Sea Spirit',
    'Μαργαρίτη Λώρη 13',
    '2310 257696',
    22.94754,
    40.62832,
    HOME,
    (
      (2, 1, 'Ψωμί', 2),
      (1, 0, 'Λευκός ταραμάς', 9),
      (1, 0, 'Ελληνική σαλάτα', 12),
      (1, 1, 'Baby καλαμάρι', 14),
      (1, 0, 'Χταπόδι ψητό', 20),
      (1, 1, 'Κριθαρότο με γαρίδες', 23),
    ),
    (('Ποτήρι λευκό κρασί', 7), ('Μπύρα', 5), ('Αναψυκτικό', 3)),
  ),
  'leonardo': Place(
    'italian',
    'Da Leonardo',
    'Φιλίππου 50, Πυλαία',
    '2310 323377',
    22.98369,
    40.60021,
    HOME,
    (
      (1, 0, 'Bruschette di Pomodoro', 8),
      (1, 0, 'Funghi Trifolati', 11),
      (1, 1, 'Insalata di Stagione', 12),
      (1, 0, 'Pappardelle al Ragù di Cinghiale', 18),
      (1, 1, 'Tagliata di Manzo', 23),
      (2, 1, 'Tiramisù', 5),
    ),
    (('Ποτήρι κόκκινο κρασί', 7), ('Menabrea Bionda', 6), ('Αναψυκτικό', 2)),
  ),
  'mangiare': Place(
    'italian',
    'Mangiare',
    'Μητροπόλεως 20',
    '2310 223739',
    22.93971,
    40.63358,
    OWN,
    (
      (1, 0, 'Bruschetta Mista', 7),
      (1, 0, 'Burrata Bloom', 12),
      (1, 0, 'Piatto di Affettati e Formaggi', 15),
      (1, 1, 'Pizza Tartufo', 17),
      (1, 1, 'Ravioli', 15),
      (2, 1, 'Panna Cotta', 6),
    ),
    (('Ποτήρι κόκκινο κρασί', 7), ('Stella Artois', 6), ('Αναψυκτικό', 4)),
  ),
  'padella': Place(
    'italian',
    'Padella',
    '25ης Μαρτίου 13',
    '2311 827777',
    22.95237,
    40.59893,
    HOME,
    (
      (1, 0, 'Μεσογειακά τυριά και αλλαντικά', 19),
      (1, 0, 'Insalata Fragola', 9),
      (1, 1, 'Pizza Burrata', 15),
      (1, 1, 'Agnolotti με αρνάκι γάλακτος', 13),
      (2, 1, 'Semifreddo Tiramisù', 9),
    ),
    (('Ποτήρι κόκκινο κρασί', 7), ('Peroni', 4), ('Αναψυκτικό', 2)),
  ),
  'picanha': Place(
    'meat',
    'Picanha Meat and More',
    'Αιγύπτου 3',
    '2310 555458',
    22.93710,
    40.63498,
    HOME,
    (
      (2, 1, 'Pao de Alho', 5),
      (2, 1, 'Coxinha de Frango', 2),
      (2, 1, 'Pastel', 2),
      (1, 0, 'Σαλάτα Brasileira', 12),
      (1, 0, 'Picanha και alcatra για δύο', 49),
      (0, 1, 'Alcatra Angus Steak 300 g', 28),
    ),
    (('Ποτήρι κόκκινο κρασί', 7), ('Heineken', 4), ('Guarana Antarctica', 4)),
  ),
  'backroom': Place(
    'meat',
    'The Backroom',
    'Λεωφόρος Νίκης 55',
    '2310 257781',
    22.94539,
    40.62904,
    HOME,
    (
      (1, 1, 'Gaucho Pie', 8),
      (1, 1, 'Σαλάτα Toscana', 9),
      (1, 0, 'Tomahawk Black Angus 900 g', 70),
      (0, 1, 'Picanha Black Angus 300 g', 26),
    ),
    (('Ποτήρι κόκκινο κρασί', 6), ('McFarland', 4), ('Αναψυκτικό', 2)),
  ),
  'maestranza': Place(
    'meat',
    'Maestranza',
    'Πτολεμαίων 29Β',
    '2310 555150',
    22.93995,
    40.63893,
    OWN,
    (
      (2, 1, 'Προζυμένιο ψωμί', 2),
      (1, 1, 'Μουχαμάρα', 7),
      (1, 1, 'Μοσχαρίσιο ταρτάρ', 14),
      (0, 1, 'Flatbread με πρόβειο κιμά', 12),
      (1, 0, 'Ribeye Black Angus 400 g', 52),
      (1, 1, 'Πατάτες baby', 5),
    ),
    (('Ποτήρι κόκκινο κρασί', 8), ('Μπύρα', 6), ('Αναψυκτικό', 3)),
  ),
}


def of(food):
  """[(key, place)] of the restaurants for a food."""
  return [(key, place) for key, place in PLACES.items() if place.food == food]


def drinks(place):
  """{one of DRINKS: (what they get, the price of one)}."""
  return dict(zip(DRINKS, place.drinks))


def _has_sake(place):
  """Two of the places serve sake for wine."""
  return 'Sake' in drinks(place)[WINE][0]


def glass(place, kind):
  """How a drink looks on the table."""
  if kind == WINE:
    return '🍶' if _has_sake(place) else '🍷'
  return '🍺' if kind == BEER else '🥤'


def word(place, kind):
  """And what everybody calls it."""
  if kind == WINE:
    return 'Σάκε' if _has_sake(place) else 'Κρασί'
  return 'Μπύρα' if kind == BEER else 'Χωρίς αλκοόλ'


def food_for(place, people, more=0):
  """[(how many, what, the price of one)] of all the dishes for so many people, and for as
  many more who come when the rest are eating already."""
  pairs, ones = people // 2, people % 2 + more
  return [(two * pairs + one * ones, what, price) for two, one, what, price in place.order]


def table(place):
  """The dinner of the two, with a glass of wine each: [(how many, what, the price of one)]."""
  return [row for row in food_for(place, 2) if row[0]] + [(2, *drinks(place)[WINE])]


def bill(place):
  return sum(many * price for many, _what, price in table(place))


def share(place):
  """About what it is for each."""
  return (bill(place) + 1) // 2


def call_url(place):
  """Calls the restaurant."""
  return 'tel:+30' + place.phone.replace(' ', '')


def url(place):
  """The restaurant on Google Maps."""
  if place.link:
    return place.link
  words = '%s, %s, Θεσσαλονίκη' % (place.name, place.address)
  return 'https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote_plus(words)


###############################################################################
# The map
###############################################################################
MAP = (3340, 2960)
WINDOW = (2000, 1440)  # the part of it that a bet shows
PIN = (50, 56)  # where in it the restaurant is, in %

# What to write on it: the text, where, and on which side of the spot.
LABELS = (
  ('Λευκός Πύργος', 22.94838, 40.62637, ''),
  ('Αριστοτέλους', 22.9409, 40.6325, 'left'),
  ('Ροτόντα', 22.9529, 40.6333, 'right'),
  ('Τούμπα', 22.9735, 40.6120, ''),
  ('Πυλαία', 22.9890, 40.5945, ''),
  ('Καλαμαριά', 22.9490, 40.5835, ''),
  ('Θερμαϊκός', 22.9330, 40.6215, 'sea'),
  ('Θερμαϊκός', 22.9335, 40.6020, 'sea'),
)
BEHIND = (8, 16)  # %: a label that near to the pin, at its sides or over its tip, is hidden


def on_map(lon, lat):
  return 1264 + (lon - 22.94554) * 28161, 1218 - (lat - 40.62886) * 37044


def window(place):
  """The part of the map around a restaurant: (its viewBox, [(text, left %, top %, side)])."""
  x, y = on_map(place.lon, place.lat)
  width, height = WINDOW
  left, top = round(x - width * PIN[0] / 100), round(y - height * PIN[1] / 100)
  labels = []
  for text, lon, lat, side in LABELS:
    x, y = on_map(lon, lat)
    at = (x - left) * 100 / width, (y - top) * 100 / height
    in_sight = 8 < at[0] < 92 and 5 < at[1] < 95
    behind = abs(at[0] - PIN[0]) < BEHIND[0] and -BEHIND[1] < at[1] - PIN[1] < 3
    if in_sight and not behind:
      labels.append((text, round(at[0], 1), round(at[1], 1), side))
  return '%d %d %d %d' % (left, top, width, height), labels
