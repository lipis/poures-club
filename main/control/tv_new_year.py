"""The change of the year on Poures TV (Lipis, 2026-12-31: "new year countdown, around different
clubs in one segment of 2-3 minutes, 23:58 - 00:01"): two minutes in which the TV goes from one
club to the next, each with a clock of its own, and one minute of wishes.

It is on every channel at once, and whatever was on stops for it. Only the kids (tv_kids.py) and
the music (site/mtv-drop.ts) have a midnight of their own. The set does that by itself, by the
clock of whoever watches (site/tv-programme.ts), so it is midnight when it is midnight where they
are, and it needs no signal by then. The pictures are in macro/clubs_midnight.html, and what is on
at which second in site/clubs-midnight.ts. A night that has a square of its own goes round the clubs first and is
at the square for the last seconds (tv/night/panels.html, site/poker-tv.ts).

Poker is in it for us, and a visitor goes round all the others (clubs.CLOSED). And at midnight,
when there is a big night of the Poker club, the TV goes over to the place that it is at: "live
from", the house as its owner has set it up, and big fireworks over it (Lipis, the same day). In
the night's own show too (macro/live_from.html). It says of the place what tv_houses.py may say."""

import collections

import clubs
from i18n import gettext as _
import poker_store

from .tv_houses import seen
from .tv_kids import midnights
from .tv_kids import next_year
from .tv_reunion import house_of
from .tv_shows import CLUB_NAMES
from .tv_shows import scene
from .tv_shows import show

# Seconds. BEFORE and AFTER are in site/clubs-midnight.ts too.
BEFORE, AFTER = 120, 60
HELLO = 6  # what it is, before the first club
WALL = 18  # and before midnight all of them are on the screen together

# key: of clubs.py. name: how the club is called. start: seconds before midnight that it comes on.
Stop = collections.namedtuple('Stop', 'key name start line wish')

# In the order that the TV gets there: (the club, what it is about, what it wishes).
STOPS = (
  (
    clubs.TENNIS,
    'Το {old} σερβίρει. Match point για το {year}.',
    'Καλή χρονιά. Δεύτερο σερβίς δεν έχει.',
  ),
  (
    clubs.CHESS,
    'Το {old} έχει το ρολόι, και του πέφτει η σημαία.',
    'Καλή χρονιά. Παίζουν τα λευκά.',
  ),
  (
    clubs.MARATHON,
    'Τελευταία ευθεία. Κανείς δεν θυμάται γιατί ξεκίνησε.',
    'Καλή χρονιά. Το πρώτο χιλιόμετρο είναι πάντα εύκολο.',
  ),
  (
    clubs.CYCLING,
    'Τελευταίο χιλιόμετρο. Τώρα θέλουν όλοι να πάνε μπροστά.',
    'Καλή χρονιά, και ούτε ένα λάστιχο.',
  ),
  (
    clubs.TRAILS,
    '{old} μέτρα και κάτι. Η κορυφή είναι στα {year}.',
    'Καλή χρονιά από ψηλά. Φαίνεται όλη.',
  ),
  (
    clubs.SNOW,
    'Κατεβαίνει το {old}. Φρένα δεν έβαλε.',
    'Καλή χρονιά. Έπεσε φρέσκο, και δεν το έχει πατήσει κανείς.',
  ),
  (
    clubs.AGENTS,
    'Χτίζουν το {year} από το πρωί. Τρέχουν ακόμα τα τεστ.',
    'Καλή χρονιά. 0 errors, 365 warnings.',
  ),
  (
    'padel',
    'Χτυπάει στο τζάμι και γυρίζει. Το {old} δεν γυρίζει.',
    'Καλή χρονιά. Κι από το τζάμι μετράει.',
  ),
  (
    'beach-volley',
    'Ό,τι γράφει {old}, το παίρνει το κύμα.',
    'Καλή χρονιά. Το καλοκαίρι είναι πια φέτος.',
  ),
  (
    '3on3',
    'Έφυγε το σουτ. Θα μπει στις δώδεκα ακριβώς.',
    'Καλή χρονιά. Μπήκε με ταμπλό.',
  ),
  (
    clubs.BULLDOGS,
    'Τελευταία παραγγελία. Το ποτήρι γεμίζει στην ώρα του.',
    'Καλή χρονιά. Κερνάει το μαγαζί. Πλάκα κάνει.',
  ),
  (
    clubs.STUDIO,
    'Τελευταία λήψη για το {old}. Το {year} μπαίνει στο ρεφρέν.',
    'Καλή χρονιά. Κρατήσαμε την πρώτη λήψη.',
  ),
  (
    clubs.WARCRAFT,
    'Χτίζεται το {year}. Θέλει κι άλλο ξύλο, όπως πάντα.',
    'Καλή χρονιά. Το {year} χτίστηκε. Περίσσεψε και μία σανίδα.',
  ),
  (
    clubs.POKER,
    'Ο νέος χρόνος μοίρασε {first} και {second}. Με χειρότερα έχουμε μπει.',
    'Καλή χρονιά. Νέα μοιρασιά, ίδια μούτρα.',
  ),
)


def stops(year, in_crew):
  """The clubs that whoever watches hears of, with the same seconds for each."""
  found = [stop for stop in STOPS if in_crew or stop[0] not in clubs.CLOSED]
  each = (BEFORE - HELLO - WALL) / len(found)
  first, second = str(year)[-2:]
  says = dict(year=year, old=year - 1, first=first, second=second)
  return [
    Stop(key, _(CLUB_NAMES[key]), BEFORE - HELLO - n * each, _(line, **says), _(wish, **says))
    for n, (key, line, wish) in enumerate(found)
  ]


def round_of(year, in_crew):
  """All that macro/clubs_midnight.html asks for."""
  return dict(
    year=year,
    stops=stops(year, in_crew),
    title=_('Δύο λεπτά για το {year}. Τα περνάμε σε όλα τα clubs.', year=year),
    label=_('Αντίστροφη μέτρηση για το {year}, από όλα τα clubs', year=year),
    wall=WALL,
  )


def place_of(night_db):
  """The place of a big night, as macro/live_from.html asks for it, or None without one."""
  if not night_db or not night_db.official or night_db.tournament:
    return None
  house = house_of(night_db)
  return seen(house) if house else None


@show('change', 'Η χρονιά αλλάζει παντού', 'LIVE', 'stars')
def change(viewer):
  """It has no hour of its own in the guide: it has a minute."""
  if midnights(viewer.today):
    year = next_year(viewer.today)
    place = place_of(poker_store.special_night()) if viewer.in_crew else None
    yield scene(
      'change', BEFORE + AFTER, line='', place=place, **round_of(year, viewer.in_crew)
    )  # fmt: skip
