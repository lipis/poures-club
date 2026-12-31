"""The bands of Poures MTV (mtv_acts.py) on the other channels of the TV, between their shows
(Lipis, 2026-12-31: "advertise him in a very special way", "how the bands want to advertise").

- One band after the other, a few minutes each: its newest record, the set that it has on the
  channel, and what the presenter says before it. So a band that has picked how it is on the
  channel has picked its poster as well, and nobody writes anything twice. One that plays twice as
  often there has two turns here too.
- A premiere that is ahead (mtv_desk.py), with a clock that counts down to it. That one comes again
  after a few others (site/tv-turns.ts), and runs along the bottom of every channel.

Both open the channel itself. They are gone together with the music, when somebody has taken
that off the air."""

import time

from i18n import gettext as _
import mtv_bands
import tv_desk
import tv_guide

from . import mtv_acts
from . import tv_mtv
from .tv_programme import channel_url
from .tv_spots import REST
from .tv_spots import SOON
from .tv_spots import spot

TURN = 5 * 60  # seconds, and then it is the next band's
COVERS = 3  # of its records, one on the other
PAINTS = 5  # as many as the channel has (style/mtv.css)


def is_on():
  return tv_desk.is_on(tv_desk.SHOW, tv_mtv.NAME)


def about(acts, act, turn=0):
  """What both of them say of a band."""
  records = act.file['records']
  n = next(n for n, one in enumerate(acts) if one.ref == act.ref)
  looks = [look for look in mtv_bands.LOOKS if look]
  return {
    'band': act.file['band'],
    'paint': n % PAINTS,
    'look': act.row.look or looks[turn % len(looks)],
    'covers': [record['picture'] for record in records if record['picture']][:COVERS],
    'number': tv_guide.number_of(tv_guide.BY_KEY[tv_guide.MTV]),
  }


def channel():
  return channel_url(tv_guide.BY_KEY[tv_guide.MTV])


@spot('mtv', None, 'POURES MTV', 'Μουσική χωρίς διάλειμμα', seconds=13)
def band_of_the_moment(_viewer):
  acts = mtv_acts.acts() if is_on() else []
  if not acts:
    return None
  turns = [act for act in acts for _time in range(2 if act.row.often else 1)]
  turn = int(time.time() // TURN)
  act = turns[turn % len(turns)]
  name = act.file['band']
  return dict(
    about(acts, act, turn // len(turns)),
    near=REST,
    url=channel(),
    why=_('Το βλέπεις γιατί στο Poures MTV παίζουν και τώρα που μιλάμε.'),
    news=_('{band}, χωρίς διάλειμμα στο Poures MTV', band=name),
    line=act.row.line,
    songs=len(mtv_acts.songs_of(act)),
  )


@spot('premiere', None, 'WORLD PREMIERE', 'Παγκόσμια πρεμιέρα', seconds=13)
def premiere(_viewer):
  found = tv_mtv.premiere() if is_on() else None
  if not found:
    return None
  act, song, at = found
  name = act.file['band']
  return dict(
    about(mtv_acts.acts(), act),
    near=SOON,
    url=channel(),
    why=_('Το βλέπεις γιατί θα το ακούσουμε όλοι την ίδια στιγμή.'),
    news=_('Παγκόσμια πρεμιέρα στο Poures MTV: {title}, {band}', title=song['title'], band=name),
    title=song['title'],
    until=at.isoformat() + 'Z',
  )
