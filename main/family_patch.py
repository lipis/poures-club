"""The missions of the small ones in a family (family.py). What there is to find around the house
goes by theme, one at a time, and every theme is a mission. Whoever is on one wears a patch on
their suit, as astronauts do. In the beginning it is only drawn on the cloth, and with each thing
that they find a bit more of it is sewn, until it is all theirs.

The first one is space (family_space.py): every rocket that they send off, wherever it stands,
and the two films to the end. What is around the house for a mission stays for as long as it
does, and that is until all of them are done with it, so nobody comes to a house that has
already been cleared away.

All of the house sees how far each of them is, and what they did last: it is for the grown-ups
who are away and can't look over their shoulder. That is written on the page of the small ones
too. Nothing is counted but what they find, there are no points, and nobody comes first.

The patch is two pictures on top of each other, the one in thread and the one in pencil, and the
one in pencil goes away clockwise (family-mission.css). They are in static/img/family/patches/,
with the suit, by the key of the mission.

No App Engine imports here; tests in tests/family_patch_test.py. Who has done what, and the
phones that ring with it, are in family_missions.py.
"""

from collections import namedtuple
from datetime import datetime
from datetime import timedelta

import family_midnight
import family_room
import family_space
from i18n import gettext as _
import panta_rhei

# key: what is saved of it, so it never changes. kind: 'rocket' or 'film'. part: where it is, on
# the page of the mission.
Task = namedtuple('Task', 'key kind title part')
# asks: what it takes, as it is said to whoever is on it. says: the same, to the others. page:
# the endpoint that has all of it.
Patch = namedtuple('Patch', 'key title asks says page tasks')

SPACE = Patch(
  'space',
  'Το διάστημα',
  'Κάθε πύραυλος που στέλνεις και κάθε ταινία που βλέπεις ως το τέλος ράβει λίγο από το σήμα σου.',
  'Κάθε πύραυλος που στέλνουν και κάθε ταινία που βλέπουν ως το τέλος ράβει λίγο από το σήμα τους.',
  'family_space_view',
  (
    *(Task(one.key, 'rocket', one.name, 'steps') for one in family_space.ROCKETS),
    Task('far', 'film', 'Πόσο μικροί είμαστε', 'far'),
    Task('flight', 'film', 'Το Starship πήγε και γύρισε', 'flight'),
  ),
)
PATCHES = (SPACE,)
ICONS = {'rocket': '🚀', 'film': '🎬'}
FRESH = 3  # days that it is news that somebody has finished

# What somebody did last. at: naive UTC.
Deed = namedtuple('Deed', 'at icon text')


def current():
  """The one that they are on now."""
  return PATCHES[-1]


def left(patch, done):
  """What there still is to find, in the order of the page."""
  return [task for task in patch.tasks if task.key not in done]


def finished(patch, done):
  """When they were done with it, or None. done: {the key of a task: when}."""
  return None if left(patch, done) else max(done[task.key] for task in patch.tasks)


def _found(patch, done):
  for task in patch.tasks:
    if task.key in done:
      text = _('Έστειλε πύραυλο: {name}') if task.kind == 'rocket' else _('Είδε ταινία: {name}')
      yield Deed(done[task.key], ICONS[task.kind], text.format(name=_(task.title)))


def _in_the_house(person_db, now):
  """What else they do here. Of a card for the new year nobody hears before it is time, only that
  there is something (family_midnight.py)."""
  for sheet in filter(None, (person_db.drawing, person_db.card)):
    if family_midnight.is_secret(sheet, now):
      yield Deed(family_room.taken(sheet), '🤫', _('Έφτιαξε κάτι κρυφό'))
    else:
      yield Deed(family_room.taken(sheet), '🖍️', _('Ζωγράφισε κάτι καινούριο'))
  if person_db.face:
    at = datetime(1970, 1, 1) + timedelta(milliseconds=person_db.face)
    yield Deed(at, '🤳', _('Έβγαλε selfie'))
  if person_db.came:
    yield Deed(person_db.came, '🔔', _('Μπήκε στο σπίτι'))


def last_deed(patch, done, person_db, now):
  """The latest of all that they have done in the house, or None."""
  deeds = [*_found(patch, done), *_in_the_house(person_db, now)]
  return max(deeds, key=lambda deed: deed.at, default=None)


def days_ago(at, now):
  day = lambda when: panta_rhei.to_local(when).date()
  return (day(now) - day(at)).days
