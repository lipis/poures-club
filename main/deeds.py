"""Something good that an athlete did, for the page that they get for it (athlete_pages.py).

1. A deed is one of their records, or everything they have done so far. Nobody types it: it is
   one of what the pages of the two clubs show to everybody (garmin_club.py), and it says what
   that says today. Whoever goes further has gone further here too.
2. The first one of the list (deeds) is the one that whoever picks them has in front of them: a
   new record before the rest, and then what they are about, as the coach sees them (coach.py).
3. The page plays it again (stage): how far, in how long, and what there is on the way.
4. Whoever has done better since then races the one they were on that day (ghost).
5. The coach has a line for each of them (LINES), for when nobody has written a better one. It
   is on a page about somebody that others read too, so it says neither "you" nor "he" or "she".

The texts are Greek source text. All of it is pure."""

import collections
import math

import coach
import garmin_club
import trails

from coach import CLIMB
from coach import FAR_RIDE
from coach import FAR_RUN
from coach import FORTY_K
from coach import HALF
from coach import LENGTHS
from coach import MARATHON

KM, MILE = 1, 2
ALL = 'all'  # the key of everything that they have done so far
LONGEST = 160  # letters of what somebody writes on the blackboard

# key: what is kept of it, the id of a record or ALL. type_id: None for ALL. value: seconds or
# metres. metres, seconds: how far, and in how long, None when a clock has no say in it.
Deed = collections.namedtuple('Deed', 'key type_id value metres seconds date race')

# From the small ones to the big ones, for whoever has nothing else to tell them apart.
ORDER = KM, MILE, coach.FIVE_K, coach.TEN_K, FORTY_K, HALF, FAR_RUN, CLIMB, FAR_RIDE, MARATHON
SAME_RUN = {FAR_RUN: (HALF, MARATHON)}  # the furthest one was often a race, and that says more


def of_record(type_id, record):
  metres = LENGTHS.get(type_id, record.value)
  seconds = record.value if type_id in LENGTHS else None
  return Deed(str(type_id), type_id, record.value, metres, seconds, record.date, record.race)


def is_new(deed, today):
  return bool(deed.date and today - coach.NEW <= deed.date <= today)


def deeds(athlete, places, today):
  """Everything of theirs that a page can be for, the best first. athlete: a coach.Athlete.
  places: {the id of a record: their place among ours}."""
  records = athlete.records
  about = coach.WHY.get(next((kind.key for kind in coach.kinds(athlete)), ''), ('', None))[1]
  found = []
  for type_id, record in records.items():
    races = [records[one] for one in SAME_RUN.get(type_id, ()) if one in records]
    if record.date and record.date in [race.date for race in races]:
      continue
    deed = of_record(type_id, record)
    order = (type_id != about, places.get(type_id, 0), -ORDER.index(type_id))
    found.append((not is_new(deed, today), *order, deed))
  rows = [row[-1] for row in sorted(found, key=lambda row: row[:-1])]
  if athlete.km:
    metres = athlete.km * 1000
    rows.append(Deed(ALL, None, metres, metres, None, None, False))
  return rows


def on_wheels(key):
  """Whether it is the key of something that they did on a bike."""
  return key in map(str, coach.RIDES)


def is_ride(deed):
  return on_wheels(deed.key)


###############################################################################
# Once more, from the start
###############################################################################
# kind: 'run', 'ride', 'climb' or 'all'. to: how far, in metres. seconds: as in the Deed. signs:
# [(metres, a name or '')] along the way. wall: whether there is one, as every marathon has.
Stage = collections.namedtuple('Stage', 'kind to seconds signs wall')
WALL = 30000  # metres: where the legs find out
SIGNS = 5  # about as many of them on the way
PEAKS = 3  # and of the mountains, which have names: the highest ones
ROOM = 0.06  # of the way: any closer to the end, and a sign would be in the finish line


def step_of(length):
  """How far apart the signs are: a round number."""
  rough = length / SIGNS
  power = 10 ** math.floor(math.log10(rough))
  return min((power * n for n in (1, 2, 5, 10)), key=lambda step: abs(step - rough))


def stage(deed):
  kind = 'all' if deed.key == ALL else 'climb' if deed.type_id == CLIMB else 'run'
  if is_ride(deed) and kind != 'climb':
    kind = 'ride'
  last, step = deed.metres * (1 - ROOM), step_of(deed.metres)
  signs = [(step * n, '') for n in range(1, SIGNS * 3) if step * n <= last]
  if kind == 'climb':
    # The mountains that are not as high, with the top of the last one always in sight.
    peaks = [(min(high, last), name) for high, name in trails.PEAKS if high <= deed.metres]
    signs = peaks[-PEAKS:] or signs
  return Stage(kind, deed.metres, deed.seconds, signs, deed.type_id == MARATHON)


def ghost(deed, was):
  """How far on the way, in parts of it, whoever they were is when they get to the end of it, or
  None for whoever hasn't done better since. was: the value that it had on that day."""
  first, then = (deed.value, was) if is_time(deed) else (was, deed.value)
  return first / then if was and first < then else None


def is_the_day(deed, today):
  """Whether it was on this day, some year ago."""
  day = deed.date
  return bool(day and day.year < today.year and (day.month, day.day) == (today.month, today.day))


###############################################################################
# What the coach says
###############################################################################
LINES = {
  KM: 'Ένα χιλιόμετρο. Τελειώνει πριν προλάβει κανείς να το μετανιώσει.',
  MILE: 'Το μίλι το έβγαλαν οι Άγγλοι. Το λαχάνιασμα είναι παντού το ίδιο.',
  coach.FIVE_K: 'Στα πέντε χιλιόμετρα δεν μένει τίποτα για μετά. Δεν έχει μετά.',
  coach.TEN_K: 'Στο όγδοο χιλιόμετρο όλοι θέλουν να σταματήσουν. Εδώ δεν σταμάτησε κανείς.',
  HALF: 'Μισός μαραθώνιος στα χαρτιά. Τα πόδια τον μέτρησαν ολόκληρο.',
  MARATHON: 'Ως τα σαράντα τρέχουν τα πόδια. Τα τελευταία δύο τα τρέχει το κεφάλι.',
  FAR_RUN: 'Όλο αυτό με τα πόδια. Και υπήρχε λεωφορείο.',
  FAR_RIDE: 'Μια βόλτα με το ποδήλατο, είπαμε. Δεν είπαμε ως πού.',
  CLIMB: 'Όλη αυτή η ανηφόρα για μια θέα. Άξιζε.',
  FORTY_K: 'Σαράντα χιλιόμετρα με τον αέρα απέναντι. Έκανε στην άκρη ο αέρας.',
  None: 'Το κοντέρ γράφει χιλιόμετρα. Τα πρωινά με βροχή δεν τα γράφει πουθενά.',
}
# For whoever shows no records: what they did only somebody who was there can say.
NOTHING = 'Κάτι καλό έγινε εδώ. Το είδαμε, και το γράψαμε στον πίνακα.'


def line_of(deed):
  return LINES[deed.type_id] if deed else NOTHING


def clean(text):
  """What somebody typed for the blackboard, on one line."""
  return ' '.join((text or '').split())[:LONGEST].strip()


def names():
  """What each of them is called: {the id of a record, or None: Greek source text}."""
  return {**coach.NAMES, None: 'Στο κοντέρ'}


def is_time(deed):
  return deed.type_id is not None and coach.KIND_OF[deed.type_id] == garmin_club.TIME
