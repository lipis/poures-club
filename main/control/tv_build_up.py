"""The last hours before a night of the Poker club on Poures TV (Lipis, 2026-12-31: "the build
up for all, after ten and until it starts: where, how many people, rejected, who actually saw
the invite, who never uploaded a new photo"): what everybody said about it, in numbers.

1. Numbers, and never whose. One that would point at a single person of the list is asked of
   the whole club instead (without_a_photo).
2. Every number is true. Whoever has answered has seen their invitation. For the rest somebody
   has to have noted it (poker_store.opened()), and that began in the middle of a night, so
   it says "at least".
3. All of us see it, from three hours before the first hand (BEFORE) until somebody deals. A
   visitor hears nothing of poker, here either (tv_reunion.tonight).
4. Whoever has the night itself on their TV gets the same pages in it, between the papers
   (poker_press.TALLY).

A hand of poker has a word for each of them: whoever comes has called, whoever doesn't has
folded, and whoever is still thinking is in the tank. The pictures are in tv/build_up.html and
the looks in tv-build-up.css."""

import collections
from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.ext import ndb

import clubs
from i18n import gettext as _
import model
from once import once
import poker_store

from .tv_reunion import about
from .tv_reunion import tonight
from .tv_shows import from_spot
from .tv_shows import show
from .tv_spots import spot

BEFORE = timedelta(hours=3)
# Whoever sits down at a final table has a name together: in Las Vegas it was the November Nine.
SPELLED = 'ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE'.split()

# asked: how many have an invitation, or a chair already. called, folded, tank: how many of them
# come, don't, and haven't said. looked: how many of the last ones have opened it, that we know
# of. faceless: how many have no photo that they put up themselves. of_club: that one is about
# the whole club.
Count = collections.namedtuple('Count', 'asked called folded tank looked faceless of_club')


@once
def count():
  """What everybody has said by now."""
  night_db = poker_store.special_night()
  # Whoever hasn't been told yet can't have an answer.
  rows = [row for row in poker_store.invited_rows(night_db) if row['told'] or row['state'] == 'no']
  folded = [row for row in rows if row['state'] == 'no']
  tank = [str(row['user'].key.id()) for row in rows if row['state'] == 'asked']
  called = len(night_db.players)
  looked = len(set(tank) & set(poker_store.who_opened(night_db)))
  faceless, of_club = without_a_photo(night_db, [row['user'] for row in rows])
  return Count(
    called + len(folded) + len(tank),
    called,
    len(folded),
    len(tank),
    looked if len(tank) > 1 else 0,  # of the last one it would be no number any more
    faceless,
    of_club,
  )


def without_a_photo(night_db, asked):
  """(how many, whether it is of the whole club). One of tonight's would be somebody."""
  seated = [ndb.Key(model.User, int(one['user'])) for one in night_db.players if one['user']]
  tonights = {db.key: db for db in [*asked, *ndb.get_multi(seated)] if db}
  found = sum(1 for db in tonights.values() if not db.photo)
  if found > 1:
    return found, False
  return sum(1 for db in model.User.members() if not db.photo), True


def eve(viewer):
  """(from when, until when) all of it is about the night, for the guide, or None."""
  if not tonight(viewer):
    return None
  starts = poker_store.special_night().starts_at
  return tuple('%sZ' % at.isoformat() for at in (starts - BEFORE, starts))


def counted(viewer):
  """(the night, the numbers), or two times None when it isn't time for them yet."""
  night = tonight(viewer)
  if not night or datetime.utcnow() < poker_store.special_night().starts_at - BEFORE:
    return None, None
  return night, count()


###############################################################################
# One page for each
###############################################################################
@spot('field', clubs.POKER, 'THE COUNT', 'Πόσοι έρχονται', seconds=15)
def field(viewer):
  """A card for each of them: open, thrown away, or still face down."""
  night, said = counted(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί μετρήσαμε δύο φορές, και βγήκε το ίδιο.'),
    _(
      'Στο τραπέζι {called}, πάσο {folded}, το σκέφτονται {tank}',
      called=said.called,
      folded=said.folded,
      tank=said.tank,
    ),
    count=said,
    spelled=SPELLED[said.called] if 1 < said.called < len(SPELLED) else '',
  )


@spot('muck', clubs.POKER, 'THE MUCK', 'Πόσοι πήγαν πάσο', seconds=12)
def muck(viewer):
  night, said = counted(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί κάποιος πρέπει να μετράει και τα πάσο.'),
    _('Πάσο: {count}. Ονόματα δεν λέμε.', count=said.folded)
    if said.folded
    else _('Κανένα πάσο ακόμα. Ούτε εμείς το πιστεύουμε.'),
    count=said,
  )


@spot('tank', clubs.POKER, 'IN THE TANK', 'Πόσοι το σκέφτονται ακόμα', seconds=14)
def tank(viewer):
  """Whoever takes long at the table is in the tank. This one has water in it."""
  night, said = counted(viewer)
  if not night or not said.tank:
    return None
  return about(
    night,
    _('Το βλέπεις γιατί είναι ερώτηση με δύο απαντήσεις, και κάποιοι ζήτησαν χρόνο.'),
    _('Είδαν την πρόσκληση και δεν είπαν τίποτα: {count}, τουλάχιστον', count=said.looked)
    if said.looked
    else _('Το σκέφτονται ακόμα: {count}. Είναι ένα ναι ή ένα όχι.', count=said.tank),
    url=door_of(viewer),
    count=said,
  )


@spot('yearbook', clubs.POKER, 'NOT PICTURED', 'Χωρίς φωτογραφία', seconds=14)
def yearbook(viewer):
  night, said = counted(viewer)
  if not night or said.faceless < 2:
    return None
  return about(
    night,
    _('Το βλέπεις γιατί η φωτογραφία προφίλ δεν ανεβαίνει μόνη της.'),
    _('Χωρίς δική τους φωτογραφία: {count}. Τους ζωγραφίσαμε από μνήμης.', count=said.faceless),
    url=flask.url_for('profile') if viewer.user_db and not viewer.user_db.photo else '',
    count=said,
  )


def door_of(viewer):
  """Where it leads whoever still owes an answer, and nobody else is told that they do."""
  night_db = poker_store.special_night()
  is_theirs = viewer.user_db and poker_store.invitation_state(viewer.user_db, night_db) == 'asked'
  return flask.url_for('poker_night', ref=night_db.ref) if is_theirs else ''


# All of them, for the programme, and what comes after the numbers when it is all together: what
# is coming to the table (tv_bar.py), who might be there and what is next.
NAMES = ('field', 'muck', 'tank', 'yearbook')
LATER = ('bottles', 'contender', 'hours')


###############################################################################
# All of it together
###############################################################################
@show('buildup', 'Ως την πρώτη μοιρασιά', 'THE BUILD-UP', 'hourglass-split', is_closed=True)
def build_up(viewer):
  """When, where, who said what, who might be there, and what is next. It is on the list all
  day long, so that the guide under the set can say when it begins (tv_guide.py)."""
  night = tonight(viewer)
  if not night:
    return
  for name in ('reunion', 'coming', 'field', 'muck', 'tank', 'yearbook', *LATER):
    yield from from_spot(name, viewer)
