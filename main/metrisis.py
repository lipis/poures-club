"""Metrisis, the friend of the Academy that measures athletes, in the stadium next door (Billy,
2027-01-01: "do something magic").

1. It is the first of the friends (academy_friends.py), and there from the start. Whoever runs the
   Academy changes it or takes it off like any other, and without it there is no page either.
2. Its page (control/metrisis.py) is for everybody: what they measure in each of our four sports,
   what somebody has to know before they go, and the way there. All of that is from their own site,
   read on 2027-01-01, and a link leads to it. Nobody of theirs is on it by name.
3. What the road says, and what the mask says: the page works out a VO2 max from a time in a race
   (site/vo2.ts, with the formula of Daniels and Gilbert), and it says that this is no measurement.
   One of us who has records finds their own there. Only they see it: the records are for everybody,
   but what they say about a body isn't.
4. Whoever has been measured can write their number next to that. It stays on their device, and
   never comes here.
5. Going there together is an outing (outings.MEASURE), and nothing says what came out of it."""

import collections
from datetime import datetime
from datetime import time
from datetime import timedelta

import garmin_club

ID = 'metrisis'  # of the friend, in academy_friends.read()
NAME = 'Metrisis'
LINE = 'Μετράνε αθλητές, στο Καυτανζόγλειο της Θεσσαλονίκης.'
SITE = 'https://metrisislab.gr/'
MAP = 'https://maps.app.goo.gl/hKMAnW4rwkw38yjYA'
PHONE = '2310 477360'
TEL = 'tel:+302310477360'
WHERE = 'Metrisis, Καυτανζόγλειο, Θύρα 5'  # for an outing

# key: as in macro/academy_crew.html. slug: of their page about it. count: how many things they
# measure for it. some: four of those.
Sport = collections.namedtuple('Sport', 'key name slug count line some')
SPORTS = (
  Sport(
    'running',
    'Τρέξιμο',
    'athletics',
    21,
    'Πόσο αέρα έχεις, και πόσο γρήγορα τον ξοδεύεις.',
    ('Αερόβια ικανότητα', 'Δρομική ταχύτητα', 'Συχνότητα διασκελισμών', 'Ισοκινητική αξιολόγηση'),
  ),
  Sport(
    'riding',
    'Ποδήλατο',
    'cycling',
    12,
    'Αν φταίνε τα πόδια ή το ποδήλατο. Ετοιμάσου για την απάντηση.',
    ('Αερόβια ικανότητα', 'Αναερόβια ισχύς', 'Δύναμη στα πόδια', 'Λιπομέτρηση'),
  ),
  Sport(
    'tennis',
    'Τένις',
    'tennis',
    20,
    'Πόσο σφίγγεις τη ρακέτα. Στο 5‑5 σφίγγεις παραπάνω.',
    ('Δύναμη χειρολαβής', 'Επιτάχυνση', 'Αλτικότητα', 'Άνοιγμα χεριών'),
  ),
  Sport(
    'snow',
    'Χιόνι',
    'skiing',
    14,
    'Πόσο κρατάνε τα πόδια πριν ζητήσουν σαλέ.',
    ('Δύναμη στα πόδια', 'Αναερόβια ισχύς', 'Αλτικότητα', 'Κινητικότητα στο ισχίο'),
  ),
)

# Before they go: (icon, what).
BEFORE = (
  ('moon-stars', 'Την προηγούμενη μέρα προπόνηση χαλαρή. Εκεί θα τα δώσεις όλα.'),
  ('bag', 'Αθλητικά ρούχα και παπούτσια. Έχει αποδυτήρια και ντους.'),
  ('clock', 'Δευτέρα με Παρασκευή, 10:00 με 20:30. Πάρε πρώτα ένα τηλέφωνο.'),
  ('file-earmark-text', 'Φεύγεις με οδηγίες για την προπόνησή σου, γραμμένες.'),
)

# What a VO2 max feels like: (from, in words). The page shows the last one that it has reached.
FEELS = (
  (0, 'Καναπές με προοπτικές.'),
  (35, 'Ανεβαίνεις τις σκάλες και μιλάς κιόλας.'),
  (43, 'Σε παίρνουν τηλέφωνο για τρέξιμο, και το σηκώνεις.'),
  (50, 'Οι φίλοι σου ζητάνε να κόψεις λίγο.'),
  (58, 'Ο σκύλος σου κουράζεται πρώτος.'),
  (67, 'Ξαναδές το χρονόμετρο. Αν είναι σωστό, πάρε μάνατζερ.'),
)

# The distances that the page asks for: {type of the record: (metres, name)}.
RACES = {
  type_id: (garmin_club.LENGTHS[type_id], name)
  for type_id, _key, name, _kind in garmin_club.RECORDS[garmin_club.MARATHON]
  if 5000 <= garmin_club.LENGTHS.get(type_id, 0)
}


def friend():
  """As it is in academy_friends.read() until somebody changes it."""
  return {'id': ID, 'name': NAME, 'line': LINE, 'url': SITE, 'people': [], 'paper': None}


def times_of(garmin_id, data=None):
  """[[metres, seconds]] of the races that somebody has a record in, for their eyes only."""
  data = garmin_club.load() if data is None else data
  records = (data.get('people') or {}).get((garmin_id or '').lower()) or {}
  found = ((meters, records.get(str(type_id))) for type_id, (meters, _name) in RACES.items())
  return [[meters, record['value']] for meters, record in found if record]


def next_day(here):
  """When to go, for the form: a week from now in the afternoon, and never on a weekend, when
  they are closed. here: the time in Greece."""
  day = here.date() + timedelta(7)
  while day.weekday() > 4:
    day += timedelta(1)
  return datetime.combine(day, time(18))
