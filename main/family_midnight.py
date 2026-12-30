"""New Year's Eve in the family (family.py): what each of them has to do until the year
changes, and what is there when it has.

On top of the page Santa is on his way already (family_space.py). Right under him, in the
last days of a year (eve()):

- The grown-ups have the film of their years (family_years.py, site/summit-film.ts). On the
  last evening it goes round and round, with the time that is left in a corner, and its last
  round is over just as the year is: ten, nine, eight, and then the wish
  (site/family-midnight.ts).
- The small ones have a countdown of their own, with things to count
  (macro/kids_countdown.html), and a secret: a card for the new year, that they draw at
  their own table (family_room.py) and put in an envelope. Nobody sees it before midnight,
  not even whoever runs their card and gave them the phone. Then it draws itself at the end
  of the film, in front of everybody, and from that moment on it is a drawing on the fridge
  like all the others.

It is midnight in Greece, wherever somebody watches from: all of them see the same second.
It goes by the date and by the family, so it comes back every year, for each of them. The
keeper can see the last minute before the night, with somebody else's drawing.

Plain module: no App Engine imports. The page with the cards is in
control/family_midnight.py, the looks in family-midnight.css. Tests in
tests/family_midnight_test.py.
"""

from collections import namedtuple
from datetime import date

import family_room
import panta_rhei

OPENS = (12, 28)  # month, day: from then on there is something to do for that night

# at: when the year changes, in naive UTC. year: the one that comes.
Eve = namedtuple('Eve', 'at year')


def begins(year):
  """The first moment of a year in Greece, in naive UTC."""
  return panta_rhei.midnight(date(year, 1, 1))


def eve(now):
  """The night that is coming, in the last days of a year. None on every other day."""
  today = panta_rhei.to_local(now).date()
  if (today.month, today.day) < OPENS:
    return None
  return Eve(begins(today.year + 1), today.year + 1)


def is_secret(sheet, now):
  """Whether a drawing is a card for a year that isn't here yet."""
  year = family_room.for_year(sheet)
  return bool(year) and now < begins(year)


def opened(sheet):
  """The moment since when everybody may see a drawing, in naive UTC."""
  year, taken = family_room.for_year(sheet), family_room.taken(sheet)
  return max(taken, begins(year)) if year else taken


def order(sheet):
  """What puts drawings in a row, the latest last. At midnight that is the card, whatever
  else they have made since."""
  return opened(sheet), family_room.taken(sheet)
