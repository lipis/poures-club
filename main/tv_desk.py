"""The desk of Poures TV: whatever somebody has changed on it by hand (Lipis, 2026-12-30: "what
goes in, what goes out, ads, moods"). With an empty desk the channels run by themselves, by the
guide (tv_guide.py), and that is how they are most of the time.

What there is on it:
- turn(): a show or an ad that is out is nowhere, not even in a line along the bottom, until
  somebody lets it in again.
- set_mood(): what the first channel is dressed for. By itself that is the Slam or the Finals
  that are on.
- pick_replay(): the match that is played again. By itself it is another one every day, the
  finals of the Slams first (replays.py).
- put_on(): a show, now, on every set that is on its channel. It is on once, and then all goes
  on by the clock. back() ends it before that.
- reset(): an empty desk, and restore() for whoever didn't mean it.

Who may touch it is for whoever calls these to know: there is no page here. The names of the
shows and of the ads are the ones of control/tv_shows.py and control/tv_spots.py, and what a
page asks for is in control/tv_desk.py. A set hears of a change in some seconds, with the red
light in its corner (tv_programme.pulse())."""

from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import model
from once import once
import seasons
import tv_guide

ID = 'tv'
SHOW, SPOT = 'show', 'spot'
# The channel of the kids and the one with the music have no ads, so without these there would be
# nothing on them.
ALWAYS = ('bed', 'midnight', 'tuning')
PLAIN = 'plain'  # the mood of a day without a cup
MOODS = (seasons.FINALS, *seasons.LOOKS.values(), PLAIN)
# A show that somebody puts on begins in so many seconds, when every set has heard of it.
SOON = timedelta(seconds=20)
LONGEST = timedelta(minutes=30)  # and after that nobody turns to it any more


###############################################################################
# What is on it
###############################################################################
@once
def changes():
  desk_db = model.TvDesk.get_by_id(ID)
  return desk_db.changes if desk_db else {}


def step():
  """Another number with every change."""
  desk_db = model.TvDesk.get_by_id(ID)
  return desk_db.step if desk_db else 0


def is_on(kind, name):
  """Whether a show or an ad is in. kind: SHOW or SPOT."""
  return name not in changes().get(kind, {})


def mood():
  """One of MOODS, or '' when it goes by itself."""
  return changes().get('mood', {}).get('mood', '')


def look(own):
  """What the first channel looks like. own: how it would look by itself."""
  chosen = mood()
  return None if chosen == PLAIN else chosen or own


def replay():
  """The match that somebody has picked, by its ref, or ''."""
  return changes().get('replay', {}).get('ref', '')


def special(now=None):
  """The show that somebody has put on: {'show', 'channel', 'start': in UTC}, or None."""
  found = changes().get('special')
  if not found or not is_on(SHOW, found['show']):
    return None
  now = now or datetime.utcnow()
  return found if now < datetime.fromisoformat(found['start']) + LONGEST else None


def channel_of(name):
  """The first channel that has this show at some hour, or None."""
  return next(
    (channel for channel in tv_guide.CHANNELS if any(name in zone.shows for zone in channel.zones)),
    None,
  )


###############################################################################
# What somebody does with it
###############################################################################
@ndb.transactional()
def change(what):
  """Saves what(changes) makes of it, and returns how it was before."""
  desk_db = model.TvDesk.get_by_id(ID) or model.TvDesk(id=ID)
  before = desk_db.changes
  after = what(before)
  if after != before:
    desk_db.changes, desk_db.step = after, desk_db.step + 1
    desk_db.put()
  return before


def signed(user_db, **values):
  now = datetime.utcnow().replace(microsecond=0)
  return dict(values, by=user_db.key.id(), at=now.isoformat())


def without(values, name):
  return {key: value for key, value in values.items() if key != name}


def turn(kind, name, is_in, user_db):
  """Lets a show or an ad in, or takes it out."""
  if kind not in (SHOW, SPOT) or name in ALWAYS:
    raise ValueError(name)

  def what(old):
    out = without(old.get(kind, {}), name)
    if not is_in:
      # The first one who took it out stays.
      out[name] = old.get(kind, {}).get(name) or signed(user_db)
    return {**without(old, kind), **({kind: out} if out else {})}

  return change(what)


def put(what, value):
  return change(lambda old: {**without(old, what), **({what: value} if value else {})})


def set_mood(mood, user_db):
  """'': by itself."""
  if mood and mood not in MOODS:
    raise ValueError(mood)
  return put('mood', signed(user_db, mood=mood) if mood else None)


def pick_replay(ref, user_db):
  """'': by itself."""
  return put('replay', signed(user_db, ref=ref) if ref else None)


def put_on(name, user_db):
  """This show, in a moment, on the first channel that has it."""
  channel = channel_of(name)
  if not channel or not is_on(SHOW, name):
    raise ValueError(name)
  start = (datetime.utcnow() + SOON).replace(microsecond=0)
  return put('special', signed(user_db, show=name, channel=channel.key, start=start.isoformat()))


def back(user_db):
  """What somebody has put on is over, and the channel goes on by the clock."""
  return put('special', None)


def reset(user_db):
  """All of it by itself again. Returns what was there, for restore()."""
  return change(lambda old: {})


def restore(before, user_db):
  return change(lambda old: before)
