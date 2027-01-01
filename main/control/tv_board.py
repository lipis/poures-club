"""The blackboard outside the pub of the Bulldogs, an ad of Poures TV: what is on tonight.

Whoever may see their evenings (bulldogs.py) reads the next one, or whatever is next at the
small door: the day, the hour and why, as on their page. Never who comes or where it is, and one about
a summit is an evening like the rest, because a TV can hang on a wall. When nobody has called one
it says how little that takes.

Everybody else reads the special of the day, one for each day of the week. No such evening was
ever called, and it shows: that there are real ones, or when, is nothing for out here."""

from datetime import datetime
from datetime import timedelta

import flask

import bulldogs
import clubs
from i18n import gettext as _
import seasons

from .tv_spots import ME
from .tv_spots import spot

# What is drawn on the board (templates/tv/chalk.html), the special and a word about it, from
# Monday on.
SPECIALS = (
  ('moon', 'Ησυχία', 'Μέχρι να έρθει ο πρώτος.'),
  ('quiz', 'Βραδιά quiz', 'Πρώτη ερώτηση: ποιος κερνάει;'),
  ('ball', 'Έχει μπάλα', 'Μικρή, κίτρινη, με χνούδι.'),
  ('tally', 'Μόνο για ένα', 'Έτσι λέμε κάθε Πέμπτη.'),
  ('beers', 'Παρασκευή', 'Τι άλλο θες;'),
  ('mic', 'Live μουσική', 'Μετά την τρίτη, τραγουδάμε όλοι.'),
  ('dog', 'Γενέθλια σκύλου', 'Κάποιου πάντα είναι.'),
)
# And the days that don't care which one of the week they are.
BIG_DAYS = {
  (12, 31): ('clock', 'Αντίστροφη μέτρηση', 'Ξεκινάμε από τις έξι, για σιγουριά.'),
  (1, 1): ('fizz', 'Καλή χρονιά', 'Πείτε το σιγά, παρακαλώ.'),
}
# What the real ones have, by their beer mat (bulldogs.label).
DRAWN = {
  bulldogs.PARTY: 'dog',
  bulldogs.BONE: 'dog',
  bulldogs.MEETING: 'notes',
  bulldogs.BRUNCH: 'egg',
  bulldogs.LUNCH: 'burger',
  bulldogs.BURGER: 'burger',
  bulldogs.COFFEE: 'coffee',
  bulldogs.WORK: 'notes',
}


def special_of(day):
  return BIG_DAYS.get((day.month, day.day)) or SPECIALS[day.weekday()]


def real_one(evening_db, viewer, now):
  when = bulldogs.when_text(evening_db, now)
  hour = f'{bulldogs.to_local(evening_db.starts_at):%H:%M}'
  mat, reason = bulldogs.label(evening_db, bulldogs.members(), now, hush=True)
  if viewer.member_db and viewer.member_db.key in evening_db.going_keys:
    foot = _('Είσαι μέσα.')
  elif bulldogs.door_of(evening_db) == bulldogs.FOOD:
    foot = _('Πάτα το burger σου και είσαι μέσα.')
  elif bulldogs.door_of(evening_db) == bulldogs.COFFEE:
    foot = _('Πάτα το φλιτζάνι σου και είσαι μέσα.')
  elif bulldogs.door_of(evening_db) == bulldogs.LUNCH:
    foot = _('Πάτα το τηγάνι σου και είσαι μέσα.')
  elif bulldogs.door_of(evening_db) == bulldogs.WORK:
    foot = _('Ένα πάτημα και είσαι μέσα.')
  else:
    foot = _('Πάτα το ποτήρι σου και είσαι μέσα.')
  return dict(
    news='Bulldogs: %s, %s. %s' % (when, hour, reason),
    when=when,
    hour=hour,
    title=reason,
    foot=foot if clubs.BULLDOGS in viewer.clubs else '',
    drawn=DRAWN.get(mat, 'beers'),
  )


@spot('tonight', clubs.BULLDOGS, 'ON TONIGHT', 'Έξω από την πόρτα')
def tonight(viewer):
  sees = bulldogs.can_see(viewer.member_db)
  now = datetime.utcnow()
  evening_db = bulldogs.next_up(now, heard=True) if sees else None
  why = _('Το βλέπεις γιατί ο πίνακας είναι έξω από την πόρτα.')
  if clubs.BULLDOGS in viewer.clubs:
    why = _('Το βλέπεις γιατί είσαι από τους θαμώνες.')
  if evening_db:
    show = real_one(evening_db, viewer, now)
  elif sees:
    show = dict(
      drawn='empty', title=_('Τίποτα ακόμα'), line=_('Ένα ποτήρι φτάνει για να γίνει κάτι.')
    )
  else:
    drawn, title, line = special_of(viewer.today)
    after = special_of(viewer.today + timedelta(days=1))[1]
    show = dict(drawn=drawn, title=_(title), line=_(line), foot=_('Αύριο: {what}', what=_(after)))
  return dict(
    {'news': '', 'when': _('Απόψε'), 'hour': '', 'line': '', 'foot': ''} | show,
    near=ME if evening_db else viewer.near(club=clubs.BULLDOGS),
    url=flask.url_for('club_bulldogs'),
    why=why,
    lights=seasons.christmas(viewer.today),
  )
