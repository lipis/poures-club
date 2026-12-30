"""The box of a Sunday, for the ideas of the small ones of a family (family.py). It is there
all day, before anything else on their page, and their good morning leads to it
(family_morning.py). Whoever goes along their road asks them something easy, they write a few
words on a piece of paper, and it goes in.

Each of them has a few of these papers for the day (PAPERS), and every one asks something else
(SPARKS), so that nobody has to look at an empty one. What they write doesn't have to be about
that: it is only there to start with. It is kept with it, because "pizza" says nothing alone.

Only their uncles and aunts read them (kin.uncles_of), and the box says who these are. Nobody
else in the house does: not the parents, not whoever keeps it, and not whoever has a key to it.
A small one without an uncle or an aunt in the house has no box.

For a moment (SLIP) they can take the paper out again, with their words still on it. After
that it is with their uncles: it rings on their phones, and what the small ones wrote on the
last Sunday is on their page all week. The older ones are behind a tap, and all of them are
kept.

Whoever is too small to have an account writes on the page of a parent (family.wakes). The
keeper of the house can try the box out on any day, as the small ones see it, and nothing that
is written in that one goes anywhere.

Plain module: no App Engine imports. Who writes, who reads and whose phones ring is in
family_notes.py, the page in control/family_box.py, how it looks in macro/family_box.html and
family-box.css, and what a tap does in site/family-box.ts. Tests in tests/family_box_test.py.
"""

from collections import namedtuple
from datetime import timedelta

from i18n import gettext as _
import panta_rhei

SUNDAY = 6
PAPERS = 5  # of each of them, every Sunday
LONGEST = 100  # letters on one of them
SLIP = timedelta(seconds=60)
LATE = timedelta(hours=1)  # for what was still on the paper when the day was over
WEEK = timedelta(days=7)

Spark = namedtuple('Spark', 'key text')
# On the first Sunday of a year.
YEAR = Spark('year', 'Τι να κάνουμε όλοι μαζί το {year};')
# Their number has nothing in common with that of the papers, so every Sunday starts with
# another one.
SPARKS = (
  Spark('go', 'Πού να πάμε όλοι μαζί;'),
  Spark('eat', 'Τι να φάμε την επόμενη φορά;'),
  Spark('learn', 'Τι θέλεις να μάθεις;'),
  Spark('play', 'Τι να παίξουμε όλοι μαζί;'),
  Spark('page', 'Τι να βάλουμε σε αυτή τη σελίδα;'),
  Spark('make', 'Τι να φτιάξουμε με τα χέρια μας;'),
  Spark('animal', 'Ποιο ζώο να πάμε να δούμε;'),
  Spark('surprise', 'Σε ποιον να κάνουμε έκπληξη;'),
  Spark('watch', 'Ποια ταινία να δούμε;'),
  Spark('sport', 'Ποιο άθλημα να δοκιμάσουμε;'),
  Spark('rain', 'Τι να κάνουμε όταν βρέχει;'),
  Spark('invent', 'Τι να εφεύρουμε;'),
  Spark('song', 'Ποιο τραγούδι να βάλουμε στο αμάξι;'),
  Spark('holidays', 'Τι να κάνουμε στις διακοπές;'),
)
BY_KEY = {spark.key: spark for spark in (YEAR, *SPARKS)}


def sunday(now, late=timedelta(0)):
  """The day of the box that is open, or None. late: and for so long after it is over."""
  at = panta_rhei.to_local(now)
  return next((day for day in (at.date(), (at - late).date()) if day.weekday() == SUNDAY), None)


def next_sunday(now):
  """The day of the one that is open, or of the next one."""
  today = panta_rhei.to_local(now).date()
  return today + timedelta(days=SUNDAY - today.weekday())


def sparks(day):
  """What the papers of that Sunday ask, one after the other. The next Sunday goes on from
  where this one ends."""
  week = day.toordinal() // WEEK.days
  some = [SPARKS[(week * PAPERS + number) % len(SPARKS)] for number in range(PAPERS)]
  is_first = day.month == 1 and day.day <= WEEK.days
  return [YEAR, *some[1:]] if is_first else some


def asks(key, day):
  """The same as they read it, in the language of the moment."""
  return _(BY_KEY[key].text, year=day.year)


def read(text):
  """What somebody has written, on one line and as much as fits. '' when it is nothing."""
  return ' '.join(text.split())[:LONGEST].strip() if isinstance(text, str) else ''
