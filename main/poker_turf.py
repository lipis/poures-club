"""Where the poker places are in the New York of the club (poker_club.py): each in one of
three parts of it, and there on a turf that nobody else has, with the gang that goes with
it (Lipis, 2026-12-30: "Little areas like in New York", "Manhattan or Brooklyn, or even if
you're from New Jersey", "Gangs of New York style").

The part is the one thing that is said with a tap, because it is about the real place: the
centre of a city, a neighbourhood or the suburbs. Until then it is a luck of its own, and so
is always the turf, which stays theirs for as long as they are in that part.

Plain module: no App Engine imports. Tests in tests/poker_turf_test.py.
"""

from collections import namedtuple

import card_backs

# like: what the real place is like, on the button. gangs: the turfs, from west to east. Their
# names, a place of New York and a word of the table, are the same in every language. Their
# hyphens are the ones that never break a line.
Area = namedtuple('Area', 'key name like gangs')
# From west to east too.
AREAS = (
  Area(
    'jersey',
    'New Jersey',
    'Προάστια',
    (
      'Paterson Pocket Pairs',
      'Trenton Tens',
      'Asbury Park Antes',
      'Newark Nuts',
      'Hackensack Hooks',
      'Secaucus Slicks',
      'Fort Lee Four Bets',
      'Union City Underdogs',
      'Weehawken Wild Cards',
      'Bayonne Big Blinds',
      'Jersey City Jacks',
      'Hoboken Hold’ems',
    ),
  ),
  Area(
    'manhattan',
    'Manhattan',
    'Κέντρο',
    (
      'Inwood All‑Ins',
      'Harlem High Rollers',
      'Hell’s Kitchen Kings',
      'Chelsea Check‑Raisers',
      'Tribeca Trips',
      'SoHo Slowrollers',
      'Little Italy Limpers',
      'Five Points Full Houses',
      'Chinatown Chip Leaders',
      'Gramercy Gutshots',
      'Bowery Bluffers',
      'Alphabet City Aces',
    ),
  ),
  Area(
    'brooklyn',
    'Brooklyn',
    'Γειτονιά',
    (
      'Greenpoint Grinders',
      'Williamsburg Wheels',
      'Bushwick Bad Beats',
      'Red Hook Raisers',
      'Park Slope Slowplayers',
      'Flatbush Flushes',
      'Canarsie Cowboys',
      'Bensonhurst Bullets',
      'Midwood Muckers',
      'Sheepshead Bay Sharks',
      'Brighton Beach Boats',
      'Coney Island Callers',
    ),
  ),
)
BY_KEY = {area.key: area for area in AREAS}


def area_of(user_id, said=None):
  """The part of the city where a place is: what is `said` of it, or its luck."""
  return BY_KEY.get(said) or AREAS[card_backs.seed(user_id) // 7 % len(AREAS)]


def gangs(turfs):
  """{id: gang} for the places in {id: (their Area, the gang they have had there, or None)},
  in the order they came. Whoever has a turf keeps it, and the others get the one of their own
  number, or the next free one. Once they are all taken they are shared."""
  found = {}
  for user_id, (area, gang) in turfs.items():
    if gang in area.gangs and gang not in found.values():
      found[user_id] = gang
  for user_id, (area, _gang) in turfs.items():
    if user_id not in found:
      start = card_backs.seed(user_id) // 31 % len(area.gangs)
      after = area.gangs[start:] + area.gangs[:start]
      found[user_id] = next((name for name in after if name not in found.values()), after[0])
  return found


def street(houses):
  """[(area, the places that are there)], all from west to east, for the street that has them
  all (macro/poker_street.html): nobody moves when another one opens. Those that aren't set up
  have no gang yet, and are at the end of their part."""

  def turf(house):
    gangs = house.area.gangs
    return gangs.index(house.gang) if house.gang else len(gangs)

  return [
    (area, sorted((house for house in houses if house.area == area), key=turf)) for area in AREAS
  ]
