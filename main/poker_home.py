"""The house of a poker place, as it is drawn (macro/poker_home.html): what stands in it is
what its owner has already said of it (house_rules.py), each thing in its own spot, so that
nobody picks anything more (Lipis, 2026-12-30: "Based on the house rules of every Yavka,
make sure that you have a unique house style"). Behind it is its part of New York
(poker_turf.py), and the season is the one outside. What it is built like is a luck of its
own, and its two colours are those of its owner's deck, which nobody else has together
(card_backs.py). So no two are the same.

On the page of a night the house fills up: whoever says yes is inside, with their face.

Plain module: no App Engine imports. Tests in tests/poker_home_test.py.
"""

from collections import namedtuple

import card_backs

# What a house is built like, as the parts of the drawing call them.
KINDS = ('cottage', 'chalet', 'townhouse', 'flats', 'temple', 'island', 'castle')
# The coats of the pets: the light one and the dark one of each.
COATS = (
  ('#ffa94d', '#e8590c'),
  ('#adb5bd', '#868e96'),
  ('#495057', '#343a40'),
  ('#f8f9fa', '#ced4da'),
  ('#e9c08a', '#a47551'),
)

# How high the top of its chimney is, and where a cat sits on its roof.
CHIMNEYS = {
  'cottage': 26,
  'chalet': 28,
  'townhouse': 12,
  'flats': 32,
  'temple': 24,
  'island': 30,
  'castle': 24,
}
TILES = {
  'cottage': (236, 32),
  'chalet': (236, 33),
  'townhouse': (196, 20),
  'flats': (222, 57),
  'temple': (236, 34),
  'island': (240, 55),
  'castle': (214, 45),
}

# Where somebody is in the drawing: the middle of their face.
Seat = namedtuple('Seat', 'x y')
# The chairs around the table, from the middle one out, and then the roof: there is no
# more room.
CHAIRS = tuple(Seat(x, 161) for x in (160.5, 185.5, 135.5, 210.5, 110.5, 235.5))
ROOF = tuple(Seat(x, 52) for x in (128, 206, 104, 230))
SEATS = CHAIRS + ROOF

# What the drawing asks of a house: what it is built like, what there is in it, in the
# words of its parts, and the two of the above that go with the first.
Look = namedtuple('Look', 'kind holds coat chimney tiles')


def look(house):
  """A thing that nobody has said anything about yet is there."""
  seed = card_backs.seed(house.user.key.id())
  kind = KINDS[seed // 97 % len(KINDS)]
  # A rule is there with its topic too, as some of the parts only ask for that.
  holds = {word for rule in house.rules for word in (rule.key, rule.key.split('-')[0])}
  holds |= {supply.key for supply in house.supplies if supply.has is not False}
  holds |= {word for word in ('fire', 'balcony', 'kids') if getattr(house, word)}
  holds.add(house.area.key)
  return Look(kind, holds, COATS[seed // 11 % len(COATS)], CHIMNEYS[kind], TILES[kind])


def shows(when, holds):
  """Whether a part of the drawing is there: `when` is the words that have to be in
  `holds`, and after a "!" the ones that may not."""
  return all((word[0] == '!') != (word.lstrip('!') in holds) for word in when.split())


def seats(people, house):
  """[(their seat, who)] for as many as fit: whoever lives there is in the middle of the
  table, and the others go next to them in the order they said yes."""
  home = 'u%d' % house.user.key.id()
  people = sorted(people, key=lambda who: who['id'] != home)
  return list(zip(SEATS, people, strict=False))
