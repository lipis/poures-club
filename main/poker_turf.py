"""Where the poker places are in the New York of the club (poker_club.py): each in one of
three parts of it, and there on a turf that nobody else has, with the gang that goes with
it (Lipis, 2026-12-30: "Little areas like in New York", "Manhattan or Brooklyn, or even if
you're from New Jersey", "Gangs of New York style").

The part is the one thing that is said with a tap, because it is about the real place: the
centre of a city, a neighbourhood or the suburbs. Until then, and for the turf always, it
is a luck of its own that stays the same.

The names of the gangs are the same in every language, a place of New York and a word of
the table: nobody translates them.

Plain module: no App Engine imports. Tests in tests/poker_turf_test.py.
"""

from collections import namedtuple

import card_backs

# like: what the real place is like, on the button.
Area = namedtuple('Area', 'key name like')
# From west to east, as the street has them (macro/poker_street.html).
AREAS = (
  Area('jersey', 'New Jersey', 'Προάστια'),
  Area('manhattan', 'Manhattan', 'Κέντρο'),
  Area('brooklyn', 'Brooklyn', 'Γειτονιά'),
)
KEYS = tuple(area.key for area in AREAS)

GANGS = {
  'jersey': (
    'Hoboken Hold’ems',
    'Jersey City Jacks',
    'Secaucus Slicks',
    'Bayonne Big Blinds',
    'Newark Nuts',
    'Hackensack Hooks',
    'Weehawken Wild Cards',
    'Paterson Pocket Pairs',
    'Union City Underdogs',
    'Trenton Tens',
    'Fort Lee Four Bets',
    'Asbury Park Antes',
  ),
  'manhattan': (
    'Bowery Bluffers',
    'Five Points Full Houses',
    'Hell’s Kitchen Kings',
    'Harlem High Rollers',
    'Chinatown Chip Leaders',
    'Tribeca Trips',
    'Little Italy Limpers',
    'Chelsea Check-Raisers',
    'Gramercy Gutshots',
    'Alphabet City Aces',
    'SoHo Slowrollers',
    'Inwood All-Ins',
  ),
  'brooklyn': (
    'Red Hook Raisers',
    'Flatbush Flushes',
    'Coney Island Callers',
    'Bushwick Bad Beats',
    'Brighton Beach Boats',
    'Canarsie Cowboys',
    'Sheepshead Bay Sharks',
    'Williamsburg Wheels',
    'Greenpoint Grinders',
    'Bensonhurst Bullets',
    'Park Slope Slowplayers',
    'Midwood Muckers',
  ),
}


def area_of(user_id, said=None):
  """The key of the part of the city where a place is: what is `said` of it, or its luck."""
  return said if said in KEYS else KEYS[card_backs.seed(user_id) // 7 % len(KEYS)]


def gangs(areas):
  """{id: gang} for the places in {id: key of its area}, in the order they came: each has
  the turf of its own number, or the next free one if somebody was there before. So nobody
  who comes later takes theirs. Once they are all taken they are shared."""
  found, taken = {}, set()
  for user_id, area in areas.items():
    names = GANGS[area]
    start = card_backs.seed(user_id) // 31 % len(names)
    after = names[start:] + names[:start]
    found[user_id] = next((name for name in after if name not in taken), after[0])
    taken.add(found[user_id])
  return found
