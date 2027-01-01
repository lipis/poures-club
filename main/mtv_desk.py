"""The desk of Poures MTV, the one channel with somebody of its own to run it. Its bands are in
mtv_bands.py. Here is what is about the whole channel:

- touch(): something on it is different, and every set that is on hears of it in some seconds
  (tv_programme.pulse()).
- premiere(): a song plays from its first second to its last, for everybody at the same moment.
  Every channel says so from the time that it is set, and there is one at a time.

It is another one than the desk of the whole TV (tv_desk.py), so nobody who empties that one takes
the premiere of a band with it. Who may touch it is for whoever calls these to know."""

from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import model
from once import once

ID = 'mtv'
# One that is for now begins in so long, when every set has heard of it and its curtain is up
# (site/mtv-order.ts, CURTAIN).
SOON = timedelta(seconds=40)
AHEAD = timedelta(hours=24)  # nobody waits for longer


@once
def _desk():
  return model.TvDesk.get_by_id(ID)


def step():
  """Another number with every change."""
  desk_db = _desk()
  return desk_db.step if desk_db else 0


@ndb.transactional()
def change(what):
  """Saves what(changes) makes of what is on the desk."""
  desk_db = model.TvDesk.get_by_id(ID) or model.TvDesk(id=ID)
  desk_db.changes, desk_db.step = what(desk_db.changes), desk_db.step + 1
  desk_db.put()


def touch():
  change(lambda old: old)


def premiere(now=None):
  """{'band': its ref, 'song': its id, 'at': when it begins, in UTC, 's': how long it is, 'by'}, or
  None. It is there until it is over."""
  desk_db = _desk()
  found = desk_db.changes.get('premiere') if desk_db else None
  if not found:
    return None
  ends = datetime.fromisoformat(found['at']) + timedelta(seconds=found['s'])
  return found if (now or datetime.utcnow()) < ends else None


def announce(ref, song, at, user_db):
  """at: in UTC, or None for as soon as everybody is there. One that comes sooner than that or in
  more than a day is for nobody: ValueError."""
  now = datetime.utcnow().replace(microsecond=0)
  at = (at or now + SOON).replace(microsecond=0)
  if not now + SOON <= at <= now + AHEAD:
    raise ValueError(at)
  found = dict(band=ref, song=song['id'], at=at.isoformat(), s=song['s'], by=user_db.key.id())
  change(lambda old: {**old, 'premiere': found})


def call_off():
  change(lambda old: {key: value for key, value in old.items() if key != 'premiere'})
