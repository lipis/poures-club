"""Slams in the datastore: who may do what, the sign-ups, the clock of the
draw night, and keeping each bracket in step with the matches behind it.

The rules are plain Python in slams.py; the pages are control/slam.py; the
notifications are slam_notify.py. Times are kept in UTC and shown in Athens
time (to_local / to_utc).

The Poures Finals are a Slam with finals_year set: the best of that year's
Race (slam_race.py) hold its places instead of the top of the ranking, and
nobody else signs up. A Slam that is still on carries on beside them."""

from datetime import datetime
from datetime import timedelta
from datetime import UTC
import logging
import time
from zoneinfo import ZoneInfo

from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import clubs
import config
import former
import match_cache
import model
from once import once
import reasons
import seasons
import slam_race
import slams

ATHENS = ZoneInfo('Europe/Athens')
CACHE_KEY = 'slams:v1'
SHOW_DAYS = 14  # a finished Slam keeps the header link this long
PRESENT_SECONDS = 12  # a viewer who asked for news this recently is "here"
MAX_PRESENT = 500  # viewers kept at once; past that only signed-in ones
FAR_AHEAD = timedelta(days=25)  # tasks can't be queued further ahead than 30
SMALL_HOURS = timedelta(hours=5)  # until then a match was played the evening before
# The drop-out "reason" of a member who was deleted: (key, emoji, Greek text).
# Nobody picks it; member_gone() sets it.
GONE = 'gone'
GONE_REASON = (GONE, '👋', 'Δεν είναι πια μέλος')


###############################################################################
# Time
###############################################################################
def to_local(value):
  """Naive UTC (as the datastore keeps it) -> Athens time."""
  return value.replace(tzinfo=UTC).astimezone(ATHENS) if value else None


def to_utc(value):
  """Naive Athens time (as typed in a form) -> naive UTC."""
  return value.replace(tzinfo=ATHENS).astimezone(UTC).replace(tzinfo=None) if value else None


def local_date(value):
  return to_local(value).date() if value else None


def stamp(value):
  """UTC time for the browser: 2027-05-01T18:00:00Z."""
  return value.replace(microsecond=0).isoformat() + 'Z' if value else None


def fine_stamp(value):
  """The same to the millisecond, for the clocks of the draw room: a
  countdown that reaches zero finds its name drawn."""
  return value.isoformat(timespec='milliseconds') + 'Z' if value else None


###############################################################################
# Reading
###############################################################################
def safely(what, *args, **kwargs):
  """For the places outside the Slam pages that tell a Slam something (a
  match was logged or deleted, a member was deleted): a Slam problem must
  never break those. It's logged, and the Slam page brings the bracket in
  step on its next visit (catch_up)."""
  try:
    return what(*args, **kwargs)
  except Exception:
    logging.exception('slam.hook failed what=%s', getattr(what, '__name__', what))
    return None


def forget():
  memcache.delete(CACHE_KEY)


@once
def all_slams():
  """Every Slam, newest first, from memcache."""
  slam_dbs = memcache.get(CACHE_KEY)
  if slam_dbs is None:
    slam_dbs = model.Slam.query().fetch()
    slam_dbs.sort(key=lambda slam_db: slam_db.created or datetime.min, reverse=True)
    memcache.set(CACHE_KEY, slam_dbs, time=10 * 60)
  return slam_dbs


def real_slams():
  return [slam_db for slam_db in all_slams() if not slam_db.demo]


def running():
  """The Slam that is on (sign-ups, draw or matches): one at a time. The
  Poures Finals have a place of their own (running_finals)."""
  for slam_db in real_slams():
    if slam_db.status != 'finished' and not slam_db.finals_year:
      return slam_db
  return None


def running_finals():
  """The Poures Finals that are on."""
  for slam_db in real_slams():
    if slam_db.status != 'finished' and slam_db.finals_year:
      return slam_db
  return None


def finals(year, demo=False):
  """The Poures Finals of a year's Race, once they are set up (demo: the
  rehearsal of them, if the one demo is that)."""
  for slam_db in all_slams():
    if slam_db.finals_year == year and bool(slam_db.demo) == demo:
      return slam_db
  return None


def until(at, now=None):
  """How far a moment is, for a countdown: {stamp, local, days, at}, or None
  when there is none or it has passed."""
  now = now or datetime.utcnow()
  if not at or at <= now:
    return None
  return {'stamp': stamp(at), 'local': to_local(at), 'days': (at - now).days, 'at': at}


def look_of(slam_db, surface=None):
  """What the Slam looks like on Poures TV (seasons.LOOKS), and with a surface what a match of
  it on that one does. None without a Slam: any other match has a normal court."""
  if not slam_db:
    return None
  if slam_db.finals_year:
    return seasons.FINALS
  look = seasons.slam_look(local_date(slam_db.draw_at or slam_db.created))
  return seasons.look_on(look, surface) if surface else look


def finals_name(year):
  return '%s Finals %d' % (config.BRAND_NAME.split()[0], year)


def current(now=None):
  """What the header links to: the Finals once their Race has closed, else
  the Slam that is on, else the last of either for SHOW_DAYS after its
  final."""
  day = local_date(now) if now else today()
  now = now or datetime.utcnow()
  finals_db = running_finals()
  if finals_db and race_closed(finals_db.finals_year, day):
    return finals_db
  slam_db = running()
  if slam_db:
    return slam_db
  for slam_db in real_slams():
    if slam_db.finished and slam_db.finished > now - timedelta(days=SHOW_DAYS):
      return slam_db
  return None


def demo():
  """The one demo Slam, if there is one."""
  for slam_db in all_slams():
    if slam_db.demo:
      return slam_db
  return None


def by_ref(ref):
  """A Slam from its address: the id of a real one or the token of the demo."""
  ref = ref or ''
  if ref.isdigit():
    slam_db = model.Slam.get_by_id(int(ref))
    return slam_db if slam_db and not slam_db.demo else None
  if ref.startswith('demo-') and len(ref) > 5:
    slam_db = model.Slam.query(model.Slam.token == ref[5:]).get()
    return slam_db if slam_db and slam_db.demo else None
  return None


def last_champion_id(slam_db=None):
  """The champion of the last finished Slam (not this one), or None."""
  for other_db in real_slams():
    if slam_db is not None and other_db.key == slam_db.key:
      continue
    if other_db.status == 'finished' and other_db.champion_key:
      return other_db.champion_key.id()
  return None


def titles(user_key):
  """The Slams a player won, newest first: the trophies on their page."""
  return [
    slam_db
    for slam_db in real_slams()
    if slam_db.status == 'finished' and slam_db.champion_key == user_key
  ]


###############################################################################
# Who may do what
###############################################################################
def is_captain(user_db):
  """The Tennis club's own captain: who hears what a Slam needs done, with the
  admins. The founders can do all of it too, but aren't called for it."""
  return bool(user_db and user_db.key and user_db.active and clubs.TENNIS in user_db.open_clubs)


def can_manage(user_db):
  """Admins and whoever runs the Tennis club (its captain, the founders) create
  Slams, a demo too, and can do anything a player could do for themselves."""
  if not user_db or not user_db.key or not user_db.active:
    return False
  return bool(user_db.admin or clubs.runs(user_db, clubs.TENNIS))


def can_delete(user_db, slam_db):
  """Before the draw whoever runs it can call it off; after it only an admin.
  A demo can go at any time: there is only one, and a new one waits for that."""
  if not can_manage(user_db):
    return False
  return bool(slam_db.status == 'open' or slam_db.demo or user_db.admin)


def is_called(user_db):
  """Who gets the notifications for whoever runs the Slams."""
  return bool(is_captain(user_db) or (user_db.active and user_db.admin))


def can_play(user_db):
  """On the Tennis ranking, the same as for the bets."""
  return bool(user_db and user_db.key and user_db.active and user_db.is_player)


def seed_key(user_db):
  return (
    user_db.rank or config.MAX_PLAYERS,
    -(user_db.elo or 0),
    (user_db.nickname or user_db.name or '').lower(),
    user_db.key.id(),
  )


def ranking():
  """Ids of the players with a place on the ranking, best first."""
  return [user_db.key.id() for user_db in model.User.ranked() if user_db.active]


def users(ids):
  """{id: user_db} of the ids that still exist."""
  ids = [user_id for user_id in dict.fromkeys(ids) if user_id is not None]
  found = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids])
  return dict((user_db.key.id(), user_db) for user_db in found if user_db)


def people(ids):
  """{id: user_db} for showing a Slam: like users(), with the "Former
  member" stand-in (former.py) in the place of every member who was
  deleted since."""
  found = users(ids)
  for user_id in ids:
    if user_id is not None and user_id not in found:
      found[user_id] = former.FormerMember(ndb.Key(model.User, user_id))
  return found


def reason(key):
  """(emoji, Greek text) of a drop-out reason: one of reasons.py, or the
  one of a member who was deleted."""
  if key == GONE:
    return GONE_REASON[1:]
  return reasons.reason(key)


def race_closed(year, day=None):
  """True once a year's Race is over: its standings are final."""
  return slam_race.phase(year, day or today()) == 'closed'


def race_order(year):
  """Ids of a year's Race, best first, of whoever can still play: the order
  the places of its Finals go by."""
  ids = [entry['player'].id() for entry in race(year)]
  found = users(ids)
  return [user_id for user_id in ids if can_play(found.get(user_id))]


def default_order(slam_db):
  """Ids, best first, of who a place by right goes to: down the ranking in
  a Slam, down the Race of their year in the Finals."""
  return race_order(slam_db.finals_year) if slam_db.finals_year else ranking()


def default_count(slam_db):
  """How many places go by right: the top of the ranking in a Slam, every
  place in the Finals."""
  if slam_db.finals_year:
    return slam_db.places or slam_race.PLACES[0]
  return slams.DEFAULT_PLACES


def holders(slam_db, order=None):
  """Who holds a place by right as things stand, best first: whoever said
  no passed theirs down."""
  order = default_order(slam_db) if order is None else order
  return slams.default_places(order, slam_db.declined, default_count(slam_db))


def draw_ready(slam_db):
  """False for the Finals of a Race that is still on: their places can
  change hands until it closes, so there is nothing to draw yet. (A demo
  takes the Race as it stands.)"""
  return not slam_db.finals_year or slam_db.demo or race_closed(slam_db.finals_year)


def entrant_dbs(slam_db):
  """Who is in and can still play, in seed order. A Slam: whoever signed
  up, by the ranking. The Finals: whoever holds a place and confirmed it, in
  the order of the Race."""
  found = users(slam_db.signed)
  if slam_db.finals_year:
    return [
      found[user_id]
      for user_id in holders(slam_db)
      if user_id in found and can_play(found[user_id])
    ]
  return sorted((user_db for user_db in found.values() if can_play(user_db)), key=seed_key)


###############################################################################
# Signing up (until the draw time)
###############################################################################
def is_open(slam_db, now=None):
  """Until the draw time; with no date for the draw yet, until it gets one."""
  return slam_db.status == 'open' and not draw_time(slam_db, now)


def draw_time(slam_db, now=None):
  """True once the draw time has come."""
  return bool(slam_db.draw_at) and (now or datetime.utcnow()) >= slam_db.draw_at


def join(slam_key, user_id, now=None):
  """Signs a player up, or confirms their place by right. False once the
  draw time has come, and in the Finals for whoever holds no place."""
  cached_db = slam_key.get()
  order = default_order(cached_db) if cached_db and cached_db.finals_year else None

  def txn():
    slam_db = slam_key.get()
    if not slam_db or not is_open(slam_db, now):
      return False
    if slam_db.finals_year and user_id not in holders(slam_db, order):
      return False
    if user_id not in slam_db.signed:
      slam_db.signed.append(user_id)
      note_left(slam_db, user_id)
      slam_db.put()
    return True

  done = ndb.transaction(txn)
  forget()
  return done


def note_left(slam_db, user_id, reason=None):
  """Keeps why a player withdrew before the draw; no reason clears it."""
  left = dict(slam_db.left or {})
  left.pop(str(user_id), None)
  if reason:
    left[str(user_id)] = reason
  slam_db.left = left


def left_dbs(slam_db):
  """[(user_db, reason)] of whoever withdrew before the draw and said why."""
  left = dict((int(user_id), why) for user_id, why in (slam_db.left or {}).items())
  return [(user_db, left[user_id]) for user_id, user_db in users(left).items()]


def leave(slam_key, user_id, now=None, reason=None):
  """Pulls a player out before the draw. Giving up a place by right passes
  it to the next player down the ranking (down the Race, in the Finals),
  who is told."""
  cached_db = slam_key.get()
  order = default_order(cached_db) if cached_db else []

  def txn():
    slam_db = slam_key.get()
    if not slam_db or not is_open(slam_db, now):
      return None
    if user_id in holders(slam_db, order) and user_id not in slam_db.declined:
      slam_db.declined.append(user_id)
    if user_id in slam_db.signed:
      slam_db.signed.remove(user_id)
    if user_id in slam_db.wildcards:
      slam_db.wildcards.remove(user_id)
    note_left(slam_db, user_id, reason)
    slam_db.put()
    return slam_db

  slam_db = ndb.transaction(txn)
  forget()
  if slam_db:
    invite_defaults(slam_db.key, order)
  return bool(slam_db)


def take_back(slam_key, user_id, now=None):
  """Whoever runs it takes a player's "no" back (a slip, usually): they
  hold their place again, so the last place goes back up the list. True if
  there was a "no" to take back."""

  def txn():
    slam_db = slam_key.get()
    if not slam_db or not is_open(slam_db, now) or user_id not in slam_db.declined:
      return False
    slam_db.declined.remove(user_id)
    note_left(slam_db, user_id)
    slam_db.put()
    return True

  done = ndb.transaction(txn)
  forget()
  return done


def uninvited(slam_db, order=None):
  """Who holds a place by right, hasn't confirmed it and was never told:
  whoever invite_defaults() would tell now. The Finals wait for their Race
  to close: until then a place can still change hands, and nobody is called
  for one."""
  if slam_db.status != 'open' or not draw_ready(slam_db):
    return []
  return [
    user_id
    for user_id in holders(slam_db, order)
    if user_id not in slam_db.signed and user_id not in slam_db.invited
  ]


def invite_defaults(slam_key, order=None):
  """Tells whoever holds a place by right and wasn't told yet (uninvited)."""
  cached_db = slam_key.get()
  if not cached_db or not draw_ready(cached_db):
    return []
  order = default_order(cached_db) if order is None else order

  def txn():
    slam_db = slam_key.get()
    if not slam_db or slam_db.status != 'open':
      return None, []
    fresh = [
      user_id
      for user_id in holders(slam_db, order)
      if user_id not in slam_db.signed and user_id not in slam_db.invited
    ]
    if fresh:
      slam_db.invited.extend(fresh)
      slam_db.put()
    return slam_db, fresh

  slam_db, fresh = ndb.transaction(txn)
  if fresh:
    forget()
    if not slam_db.demo:
      import slam_notify

      slam_notify.queue(slam_db, 'default', fresh)
  return fresh


###############################################################################
# The draw night
###############################################################################
def presence_key(slam_db):
  return 'slam:here:%s' % slam_db.key.id()


def ping(slam_db, viewer, now=None):
  """Notes that a viewer has the page open: a user id, or any text for a
  visitor who isn't signed in. Returns who is here now."""
  now_seconds = time.mktime(now.timetuple()) if now else time.time()
  seen = memcache.get(presence_key(slam_db)) or {}
  if viewer is not None:
    seen[viewer] = now_seconds
  seen = dict((who, at) for who, at in seen.items() if now_seconds - at <= PRESENT_SECONDS)
  if len(seen) > MAX_PRESENT:
    # Far more than the club has members: visitors aren't counted any more.
    seen = dict((who, at) for who, at in seen.items() if isinstance(who, int))
  memcache.set(presence_key(slam_db), seen, time=5 * 60)
  return set(seen)


def honour_order(slam_db):
  """Ids who may get the Draw button, best first. Sign-ups are closed by
  the time anyone asks, so it's kept for a little while."""
  key = 'slam:honour:%s:%s' % (slam_db.key.id(), slam_db.draw_at.isoformat())
  order = memcache.get(key)
  if order is None:
    entrants = entrant_dbs(slam_db)
    streaks = dict((user_db.key.id(), user_db.streak or 0) for user_db in entrants)
    order = slams.honour_order(
      last_champion_id(slam_db), [user_db.key.id() for user_db in entrants], streaks
    )
    memcache.set(key, order, time=30)
  return order


def may_press(slam_db, user_db, here=None):
  """Before the show: whoever holds the button, or a manager. During it:
  whoever started it, or a manager."""
  if not user_db or not user_db.key:
    return False
  if can_manage(user_db):
    return True
  if slam_db.draw_started:
    return slam_db.draw_by == user_db.key
  return slams.button_holder(honour_order(slam_db), here or set()) == user_db.key.id()


def start_alone_at(slam_db):
  """When the show starts by itself if nobody presses the Draw button: as
  late as it can and still draw every name in time, so it depends on how
  many are in. Sign-ups are closed by the time anyone asks, so that number
  is kept for a little while."""
  key = 'slam:count:%s:%s' % (slam_db.key.id(), slam_db.draw_at.isoformat())
  count = memcache.get(key)
  if count is None:
    count = len(entrant_dbs(slam_db))
    memcache.set(key, count, time=30)
  return slams.start_alone_at(slam_db.draw_at, count)


def advance(slam_key, now=None, press=None, seen=None):
  """Moves the draw night along: starts the show when the button is pressed
  (press is that user's key) or when the site can't wait any longer, draws
  the next name on a press or when time is running out, brings the last
  name by itself and ends it. Safe to call any time. `seen` is how many
  steps the presser's page showed: a press draws the name after those."""
  now = now or datetime.utcnow()
  slam_db = slam_key.get(use_cache=False)
  if not slam_db or slam_db.status not in ('open', 'draw') or not draw_time(slam_db, now):
    return slam_db
  order = None
  start = now
  if not slam_db.draw_started:
    if not draw_ready(slam_db):
      return slam_db  # the Finals of a Race that is still on: nothing to draw yet
    if press is None and now < start_alone_at(slam_db):
      return slam_db
    order = [user_db.key.id() for user_db in entrant_dbs(slam_db)]
    if len(order) < slams.MIN_PLAYERS:
      return slam_db
    alone = slams.start_alone_at(slam_db.draw_at, len(order))
    if now >= alone:
      # The site was due to start it, and did at that moment: a beat or a
      # press that comes late doesn't push the end past the draw's time.
      press, start = None, alone
    elif press is None:
      return slam_db
  slam_db, done = ndb.transaction(lambda: _advance(slam_key, now, press, order, start, seen))
  forget()
  if done:
    logging.info('slam.drawn slam=%s players=%d', slam_key.id(), len(slam_db.entrants))
    if not slam_db.demo:
      import slam_notify

      slam_notify.queue(slam_db, 'drawn')
  return slam_db


def _advance(slam_key, now, press, order, start, seen=None):
  slam_db = slam_key.get()
  if not slam_db or slam_db.status not in ('open', 'draw'):
    return slam_db, False
  changed = False
  pressed = press is not None
  if not slam_db.draw_started:
    if order is None:
      return slam_db, False
    # The format is settled here, by how many are in.
    draw = slams.draw_for(slams.resolve_format(slam_db.format, len(order)), order)
    draw['entrants'] = order
    slam_db.populate(
      draw=draw,
      draw_started=start,
      draw_by=press,
      draw_revealed=1,
      draw_step_at=start,
      draw_auto=not pressed,
      status='draw',
    )
    # The press that starts the show places the seeds; names come next.
    pressed = False
    changed = True
  elif pressed and seen is not None and seen != slam_db.draw_revealed:
    # A press is for the name its presser saw as the next one: a second tap
    # or another device that comes after it draws nothing.
    pressed = False
  total = len(slam_db.steps)
  # What the site was due to do by now comes first, at the time it was due.
  while slam_db.draw_revealed < total:
    due = slams.next_reveal_at(
      slam_db.draw_at, slam_db.draw_step_at, slam_db.draw_revealed, total, slam_db.draw_auto
    )
    if now < due:
      break
    slam_db.populate(draw_revealed=slam_db.draw_revealed + 1, draw_step_at=due, draw_auto=True)
    # The site was there first: a press that comes after it is late.
    pressed = False
    changed = True
  # A press draws the next name. Not the last one: nobody draws that, the
  # button is locked for it.
  if (
    pressed and slam_db.draw_revealed < total and not slams.is_finale(slam_db.draw_revealed, total)
  ):
    slam_db.populate(draw_revealed=slam_db.draw_revealed + 1, draw_step_at=now, draw_auto=False)
    changed = True
  done = False
  if slam_db.draw_revealed >= total and not slam_db.draw_done:
    rounds = slams.build_draw(slam_db.draw)
    slam_db.populate(
      draw_done=slam_db.draw_step_at,
      status='playing',
      snapshot=slams.snapshot(rounds, {}, slam_db.draw_step_at),
    )
    done = changed = True
  if changed:
    slam_db.put()
  return slam_db, done


def due(slam_db, now=None):
  """True when advance() has something to do right now."""
  now = now or datetime.utcnow()
  if slam_db.status == 'open':
    return draw_time(slam_db, now) and now >= start_alone_at(slam_db)
  if slam_db.status == 'draw':
    return now >= slams.next_reveal_at(
      slam_db.draw_at,
      slam_db.draw_step_at,
      slam_db.draw_revealed,
      len(slam_db.steps),
      slam_db.draw_auto,
    )
  return False


def schedule(slam_db, now=None):
  """Queues the clock of the draw night for a real Slam: the reminder an
  hour before, the draw time and the end of the draw, when the site has
  drawn whatever nobody did (also with nobody looking: the steps get the
  time they were due). A demo has no clock: it moves when someone looks at
  it, and neither has a Slam with no date yet."""
  if slam_db.demo or slam_db.status != 'open' or not slam_db.draw_at:
    return
  now = now or datetime.utcnow()
  mark = slam_db.draw_at.isoformat()
  first = slam_db.draw_at - timedelta(seconds=slams.REMINDER)
  if first - now > FAR_AHEAD:
    # Too far for the task queue: plan again closer to the day.
    at = now + FAR_AHEAD
    deferred.defer(replan, slam_db.key, mark, at, _countdown=FAR_AHEAD.total_seconds())
    return
  for seconds in (-slams.REMINDER, 0, slams.DRAW_WINDOW):
    wait = (slam_db.draw_at + timedelta(seconds=seconds) - now).total_seconds()
    deferred.defer(tick, slam_db.key, mark, _countdown=max(0, int(wait) + 1))


def replan(slam_key, mark, planned):
  slam_db = slam_key.get()
  # Only when it really ran on its day (the tests run tasks at once).
  if (
    slam_db
    and slam_db.draw_at
    and slam_db.draw_at.isoformat() == mark
    and datetime.utcnow() >= planned - timedelta(minutes=5)
  ):
    schedule(slam_db)


def tick(slam_key, mark):
  """One beat of the draw night's clock. A beat of a draw time that was
  changed since does nothing."""
  import club_notify

  club_notify.ensure_config()
  slam_db = slam_key.get()
  if not slam_db or slam_db.demo or not slam_db.draw_at or slam_db.draw_at.isoformat() != mark:
    return
  clock(slam_db)


def clock(slam_db, now=None):
  """Sends what is due of the draw night's notifications, once each, and
  moves the draw along."""
  import slam_notify

  now = now or datetime.utcnow()
  if slam_db.status == 'open' and slam_db.draw_at and not slam_db.demo:
    reminder = slam_db.draw_at - timedelta(seconds=slams.REMINDER)
    if not slam_db.reminded and reminder <= now < slam_db.draw_at:
      if _mark_sent(slam_db.key, 'reminded', now):
        slam_notify.queue(slam_db, 'reminder')
    if not slam_db.called and now >= slam_db.draw_at:
      if _mark_sent(slam_db.key, 'called', now):
        short = len(entrant_dbs(slam_db)) < slams.MIN_PLAYERS
        slam_notify.queue(slam_db, 'short' if short else 'draw')
  return advance(slam_db.key, now)


def _mark_sent(slam_key, field, now):
  """True for the one caller that gets to send it."""

  def txn():
    slam_db = slam_key.get()
    if not slam_db or getattr(slam_db, field):
      return False
    setattr(slam_db, field, now)
    slam_db.put()
    return True

  return ndb.transaction(txn)


def can_date(user_db, slam_db):
  """Who can set the date of a draw that has none: whoever is in, and
  whoever runs the Slam."""
  return bool(can_manage(user_db) or (can_play(user_db) and user_db.key.id() in slam_db.signed))


def suggested_draw(now=None):
  """A good evening for a draw, in Athens time as a form takes it: next
  Saturday at nine, a week ahead at least."""
  local = to_local(now or datetime.utcnow()) + timedelta(days=7)
  local += timedelta(days=(5 - local.weekday()) % 7)
  return local.replace(hour=21, minute=0, second=0, microsecond=0, tzinfo=None)


def set_date(slam_key, draw_at, by_id, now=None):
  """Sets the draw time of a Slam that has none, and tells the players.
  None when it can't: somebody set one first, or it isn't open any more."""
  import slam_notify

  def txn():
    slam_db = slam_key.get()
    if not slam_db or slam_db.status != 'open' or slam_db.draw_at:
      return None
    slam_db.populate(draw_at=draw_at, reminded=None, called=None)
    slam_db.put()
    return slam_db

  slam_db = ndb.transaction(txn)
  forget()
  if slam_db:
    logging.info('slam.date slam=%s by=%s', slam_key.id(), by_id)
    slam_notify.queue(slam_db, 'dated', by=by_id)
    schedule(slam_db, now)
  return slam_db


def start_now(slam_key, now=None):
  """Whoever runs the Slam doesn't wait for the draw time: it becomes this
  moment. Sign-ups close and the draw night goes as it would have then: the
  players are called and the draw has its minutes.
  None when there's nothing to bring forward: the draw time has come
  already, or too few are in for a draw."""
  now = (now or datetime.utcnow()).replace(microsecond=0)
  slam_db = slam_key.get(use_cache=False)
  if not slam_db or not is_open(slam_db, now) or not draw_ready(slam_db):
    return None
  if len(entrant_dbs(slam_db)) < slams.MIN_PLAYERS:
    return None

  def txn():
    fresh_db = slam_key.get()
    if not fresh_db or not is_open(fresh_db, now):
      return None
    fresh_db.populate(draw_at=now, reminded=None, called=None)
    fresh_db.put()
    return fresh_db

  slam_db = ndb.transaction(txn)
  forget()
  if slam_db:
    logging.info('slam.start_now slam=%s', slam_key.id())
    # The beats queued for the old time do nothing: they carry its mark.
    schedule(slam_db, now)
  return slam_db


###############################################################################
# The bracket and the matches behind it
###############################################################################
def matches_by_id():
  return match_cache.cached('by_id', lambda: dict((m.key.id(), m) for m in match_cache.matches()))


def linked_ids(slam_db):
  return set(match_id for match_ids in (slam_db.links or {}).values() for match_id in match_ids)


def linked_slot(slam_db, match_id):
  for key, match_ids in (slam_db.links or {}).items():
    if match_id in match_ids:
      return key
  return None


def first_day(slam_db):
  """Matches count from the day of the draw on. After a draw past midnight the day
  before counts too: the match form used to be a few hours behind, and what was logged
  right after such a draw has that day."""
  drawn = slam_db.draw_done or slam_db.draw_started or slam_db.draw_at
  return min(local_date(drawn), drawn.date())


def played(slam_db, by_id=None):
  """What was played for each place of the bracket, oldest first:
  ({slot: [(player1, player2, sets1, sets2)]}, {slot: [match ids]}).
  A demo has its own pretend results and no matches."""
  if slam_db.demo:
    return dict(
      (key, [tuple(row[:4]) for row in rows]) for key, rows in (slam_db.results or {}).items()
    ), {}
  by_id = matches_by_id() if by_id is None else by_id
  since = first_day(slam_db)
  rows, ids = {}, {}
  for key, match_ids in (slam_db.links or {}).items():
    match_dbs = [by_id.get(match_id) for match_id in match_ids]
    match_dbs = [
      m for m in match_dbs if m and m.date and m.date >= since and m.player1_key and m.player2_key
    ]
    match_dbs.sort(key=match_cache.match_order)
    rows[key] = [
      (m.player1_key.id(), m.player2_key.id(), m.player1_sets or 0, m.player2_sets or 0)
      for m in match_dbs
    ]
    ids[key] = [m.key.id() for m in match_dbs]
  return rows, ids


def bracket(slam_db, by_id=None):
  """slams.build_draw() for a drawn Slam (its rounds, whatever the format);
  each slot also gets match_ids, the matches that made its score."""
  rows, ids = played(slam_db, by_id)
  rounds = slams.build_draw(slam_db.field, rows, slam_db.dropped)
  for slot in slams.all_slots(rounds):
    slot['match_ids'] = (
      [ids[slot['key']][index] for index in slot['counted']] if slot['key'] in ids else []
    )
  return rounds


def story(slam_db):
  """The Slam as it went, for the replay: slams.timeline() of its matches
  and drop-outs in the order they happened. Each frame after the first also
  gets `day`, the date of what happened in it."""
  moves = []
  if slam_db.demo:
    for key, rows in (slam_db.results or {}).items():
      for index, row in enumerate(rows):
        at = _moment(row[4] if len(row) > 4 else None)
        moves.append((_order(at, index), _day(at), ('match', key, tuple(row[:4]))))
  else:
    by_id = matches_by_id()
    since = first_day(slam_db)
    for key, match_ids in (slam_db.links or {}).items():
      for match_id in match_ids:
        m = by_id.get(match_id)
        if m and m.date and m.date >= since and m.player1_key and m.player2_key:
          row = (m.player1_key.id(), m.player2_key.id(), m.player1_sets or 0, m.player2_sets or 0)
          moves.append(((m.date, m.created or datetime.min, match_id), m.date, ('match', key, row)))
  for user_id, entry in (slam_db.dropouts or {}).items():
    at = _moment((entry or {}).get('at'))
    moves.append(
      (
        _order(at, int(user_id)),
        _day(at),
        ('out', int(user_id), bool((entry or {}).get('group'))),
      )
    )
  for index, change in enumerate(slam_db.changes or []):
    at = _moment(change.get('at'))
    move = (
      ('swap', change['out'], change['player'])
      if change['kind'] == slams.SWAP
      else ('in', change['player'])
    )
    # Two at the same moment stay in the order they were made.
    moves.append((_order(at, index), _day(at), move))
  moves.sort(key=lambda move: move[0])
  frames = slams.timeline(slam_db.field, [move for _, _, move in moves])
  for frame in frames:
    frame['day'] = moves[frame['move']][1] if frame['move'] is not None else None
  return frames


def _moment(text):
  """The time kept as text with a pretend result or a drop-out."""
  try:
    return datetime.fromisoformat(text).replace(tzinfo=None)
  except TypeError, ValueError:
    return datetime.min


def _order(moment, last):
  """What a moment sorts by among the matches, which go by the day they were played and
  then by when they were logged."""
  return _day(moment) or moment.date(), moment, last


def _day(moment):
  """The day in Greece of a moment kept in UTC; None when it isn't known."""
  return local_date(moment) if moment.year > 1 else None


def update(slam_key, change=None, match_ids=(), now=None, delay=0, quiet=()):
  """Applies change(slam_db, rounds, matches) to a drawn Slam, if given, and
  brings its status, champion and payments in step with the bracket
  (matches: its own, {id: match}, read before the transaction, for a change
  that works the bracket out again). Returns (slam_db, events); the
  events are sent as notifications from here, after `delay` seconds (a
  match just logged may still be fixed), or not at all when it is None.
  quiet: players who hear what happened some other way, and get no
  "you play ..." from here."""
  now = now or datetime.utcnow()
  for _ in range(5):
    slam_db = slam_key.get(use_cache=False)
    if not slam_db or not slam_db.draw_done:
      return slam_db, []
    known = linked_ids(slam_db) | set(match_ids)
    found = ndb.get_multi([ndb.Key(model.Match, match_id) for match_id in known])
    by_id = dict((m.key.id(), m) for m in found if m)
    result = ndb.transaction(
      lambda by_id=by_id, known=known: _update(slam_key, change, by_id, known, now)
    )
    if result is not None:
      slam_db, events = result
      forget()
      if events and not slam_db.demo and delay is not None:
        import slam_notify

        slam_notify.queue_events(slam_db, events, delay, quiet)
      return slam_db, events
  raise RuntimeError('slam.update slam=%s: it kept changing' % slam_key.id())


def _update(slam_key, change, by_id, known, now):
  slam_db = slam_key.get()
  if not linked_ids(slam_db) <= known:
    return None  # another match was linked meanwhile: read again
  if change is not None and change(slam_db, bracket(slam_db, by_id), by_id) is False:
    return slam_db, []
  # Matches that were deleted leave the bracket.
  links = {}
  for key, match_ids in (slam_db.links or {}).items():
    kept = [match_id for match_id in match_ids if match_id in by_id]
    if kept:
      links[key] = kept
  slam_db.links = links
  rounds = bracket(slam_db, by_id)
  before = slam_db.snapshot or {}
  after = slams.snapshot(rounds, before, now)
  events = slams.events(before, after, slam_db.dropped, slam_db.field['stands'])
  slam_db.snapshot = after
  if slams.is_over(rounds):
    champion_id, runner_up_id = slams.champion(rounds), slams.runner_up(rounds)
    champion_key = ndb.Key(model.User, champion_id) if champion_id is not None else None
    if slam_db.status != 'finished' or slam_db.champion_key != champion_key:
      slam_db.finished = now
    slam_db.status = 'finished'
    slam_db.champion_key = champion_key
    slam_db.runner_up_key = ndb.Key(model.User, runner_up_id) if runner_up_id is not None else None
  else:
    slam_db.populate(status='playing', finished=None, champion_key=None, runner_up_key=None)
  # Confirmations of payments that aren't due any more go.
  due_keys = set(slams.payment_key(payer, receiver) for payer, receiver, _ in settlement(slam_db))
  slam_db.payments = dict(
    (key, marks) for key, marks in (slam_db.payments or {}).items() if key in due_keys
  )
  slam_db.put()
  return slam_db, events


def drawn_order(prefer=None):
  """The real Slams that were drawn, the first drawn first. A Slam that is
  still on and the Finals can be played side by side: when two players are
  due to meet in both, their match counts for the one that was drawn first
  and their next match for the other. prefer: the id of the one whose page
  the match is logged from, which then comes first."""
  slam_dbs = [slam_db for slam_db in real_slams() if slam_db.status in ('playing', 'finished')]
  return sorted(
    slam_dbs,
    key=lambda slam_db: (
      slam_db.key.id() != prefer,
      slam_db.draw_done or datetime.max,
      slam_db.key.id(),
    ),
  )


def match_saved(match_db, count=True, delay=0, prefer=None):
  """Call after a match is logged or changed. A match between two players
  who are due to meet counts for their place in the bracket, unless count
  is False (a friendly); count None leaves it as it was (an edit that says
  nothing about it). It counts for one Slam only: the one it counts for
  already, else the first of drawn_order(prefer) where the two are due to
  meet. Returns (slam_db, slot key, [a, b, state, winner, since]) when it
  counts, else None. Notifications wait `delay` seconds, and None is for a
  match that comes back: everybody has heard of it."""
  if not match_db.player1_key or not match_db.player2_key:
    return None
  match_id = match_db.key.id()
  pair = {match_db.player1_key.id(), match_db.player2_key.id()}
  drawn = drawn_order(prefer)
  home = [slam_db for slam_db in drawn if linked_slot(slam_db, match_id) is not None]
  rest = [
    slam_db
    for slam_db in drawn
    if slam_db.status == 'playing' and linked_slot(slam_db, match_id) is None
  ]
  for cached_db in home + rest:

    def change(slam_db, rounds, matches):
      links = dict((key, list(match_ids)) for key, match_ids in (slam_db.links or {}).items())
      key = linked_slot(slam_db, match_id)
      counts = (key is not None) if count is None else count
      # Only matches played from the draw day on can count.
      counts = bool(counts and match_db.date and match_db.date >= first_day(slam_db))
      if key is not None:
        slot = next(slot for slot in slams.all_slots(rounds) if slot['key'] == key)
        # A match of a player whose place an alternate took over since
        # counts for the place, so it is still "theirs".
        stands = slam_db.field['stands']
        if counts and {slot['a'], slot['b']} == set(stands.get(p, p) for p in pair):
          return True  # still theirs: the score is read again
        links[key].remove(match_id)
      if counts:
        slot = slams.find_slot(rounds, *pair) if len(pair) == 2 else None
        if slot:
          links.setdefault(slot['key'], []).append(match_id)
      if links == (slam_db.links or {}):
        return False
      slam_db.links = links
      return True

    slam_db, _ = update(cached_db.key, change, [match_id], delay=delay)
    key = linked_slot(slam_db, match_id) if slam_db and slam_db.draw_done else None
    spot = (slam_db.snapshot or {}).get(key) if key else None
    if spot and {spot[0], spot[1]} == pair:
      return slam_db, key, spot
  return None


def home_of(match_id):
  """The Slam that a match counts for, or None."""
  for slam_db in real_slams():
    if slam_db.status in ('playing', 'finished') and linked_slot(slam_db, match_id) is not None:
      return slam_db
  return None


def match_deleted(match_id, delay=0):
  """Call after a match is deleted: it leaves the bracket."""
  slam_db = home_of(match_id)
  if slam_db:
    update(slam_db.key, delay=delay)


def for_match_form(match_id=None, prefer=None):
  """What the match form needs to say "this one counts for the Slam": a
  list of (slam_db, [(player a, player b, round index)], the rounds, linked)
  for every Slam with pairs, in the order a match would count for them
  (match_saved, with the same prefer). The pairs are the ones due to meet
  now, plus the pair of the match being edited when it already counts
  (linked is True then). Empty: no Slam is being played."""
  found = []
  for slam_db in drawn_order(prefer):
    linked = linked_slot(slam_db, match_id) if match_id else None
    if slam_db.status == 'finished' and linked is None:
      continue
    rounds = bracket(slam_db)
    pairs = [
      (slot['a'], slot['b'], slot['round'])
      for slot in slams.all_slots(rounds)
      if slot['state'] in slams.OPEN_STATES or slot['key'] == linked
    ]
    if pairs:
      found.append((slam_db, pairs, rounds, linked is not None))
  # The Slam the match counts for already comes first.
  return sorted(found, key=lambda entry: not entry[3])


def in_step(slam_db, rounds):
  """False when the bracket moved without update() hearing of it (a match
  changed some other way): the page then brings the Slam in step itself."""
  snapshot = slam_db.snapshot or {}
  for slot in slams.all_slots(rounds):
    spot = snapshot.get(slot['key'])
    if not spot or spot[:4] != [slot['a'], slot['b'], slot['state'], slot['winner']]:
      return False
  return True


def link(slam_key, slot_key, match_id):
  """A manager marks a match as the Slam match of a place in the bracket."""

  def change(slam_db, rounds, matches):
    links = dict(
      (key, [m for m in match_ids if m != match_id])
      for key, match_ids in (slam_db.links or {}).items()
    )
    links.setdefault(slot_key, []).append(match_id)
    slam_db.links = links

  return update(slam_key, change, [match_id])


def unlink(slam_key, match_id):
  def change(slam_db, rounds, matches):
    slam_db.links = dict(
      (key, [m for m in match_ids if m != match_id])
      for key, match_ids in (slam_db.links or {}).items()
    )

  return update(slam_key, change)


def candidates(slam_db, slot):
  """Matches of the slot's two players since the draw that aren't in the
  bracket yet, newest first: what a manager can mark as the Slam match."""
  if slam_db.demo or slot['a'] is None or slot['b'] is None:
    return []
  pair = {slot['a'], slot['b']}
  taken = linked_ids(slam_db)
  since = first_day(slam_db)
  return [
    m
    for m in reversed(match_cache.matches())
    if m.date >= since
    and m.key.id() not in taken
    and m.player1_key
    and m.player2_key
    and {m.player1_key.id(), m.player2_key.id()} == pair
  ]


###############################################################################
# Dropping out
###############################################################################
def drop_out(slam_key, user_id, reason, by_id, now=None):
  """A player who is still in leaves the Slam; whoever is across goes
  through. True if it happened."""
  now = now or datetime.utcnow()
  done = []

  def change(slam_db, rounds, matches):
    if slam_db.status != 'playing' or user_id not in slams.alive(rounds, slam_db.dropped):
      return False
    dropouts = dict(slam_db.dropouts or {})
    # Leaving while your group is still being played: you can't go through
    # from it, the next one down does (slams.group_table).
    dropouts[str(user_id)] = dict(
      reason=reason, at=now.isoformat(), by=by_id, group=slams.group_open(rounds, user_id)
    )
    slam_db.dropouts = dropouts
    done.append(True)

  update(slam_key, change, now=now)
  return bool(done)


def undo_drop_out(slam_key, user_id):
  """A manager brings a player back (a mistake, usually)."""
  done = []

  def change(slam_db, rounds, matches):
    dropouts = dict(slam_db.dropouts or {})
    if str(user_id) not in dropouts:
      return False
    del dropouts[str(user_id)]
    slam_db.dropouts = dropouts
    done.append(True)

  update(slam_key, change)
  return bool(done)


def queue_member_gone(user_id):
  """Call when a member is deleted (User._post_delete_hook)."""
  if any(slam_db.status != 'finished' for slam_db in all_slams()):
    deferred.defer(member_gone, user_id)


def member_gone(user_id, now=None):
  """A deleted member leaves every Slam that is still on. Before the draw
  they're simply out of the sign-ups, and a default place they held passes
  down the ranking. After it they drop out: whoever is across goes through,
  and they still owe their fee (they were in at the draw)."""
  for cached_db in all_slams():
    if cached_db.status == 'open':

      def txn(slam_key=cached_db.key):
        slam_db = slam_key.get()
        if not slam_db or slam_db.status != 'open':
          return False
        lists = (slam_db.signed, slam_db.declined, slam_db.invited, slam_db.wildcards)
        if not any(user_id in ids for ids in lists):
          return False
        for ids in lists:
          if user_id in ids:
            ids.remove(user_id)
        slam_db.put()
        return True

      if ndb.transaction(txn):
        forget()
        invite_defaults(cached_db.key)
    elif cached_db.status == 'playing':
      drop_out(cached_db.key, user_id, GONE, None, now)


def catch_up(slam_db):
  """Brings a drawn Slam in step with what changed without telling it: a
  member who was deleted, a match changed some other way. The Slam page
  calls this, so nothing is ever stuck for long."""
  if not slam_db.draw_done:
    return slam_db
  rounds = bracket(slam_db)
  here = users(slam_db.entrants)
  gone = [user_id for user_id in slams.alive(rounds, slam_db.dropped) if user_id not in here]
  for user_id in gone:
    drop_out(slam_db.key, user_id, GONE, None)
  if gone:
    return slam_db.key.get(use_cache=False)
  if not in_step(slam_db, rounds):
    return update(slam_db.key)[0] or slam_db
  return slam_db


###############################################################################
# Wildcards and alternates
###############################################################################
def spare(slam_db):
  """Players of the ranking with no place in the Slam, best first: who can
  get a wildcard or stand by as an alternate."""
  taken = set(slam_db.everyone if slam_db.draw else slam_db.signed)
  return sorted(
    (u for u in model.User.players() if u.active and u.key.id() not in taken), key=seed_key
  )


def wildcard(slam_key, user_id, by_id, now=None):
  """Whoever runs the Slam gives a player a wildcard. Before the draw the
  player is signed up with it. After it they take a free place
  (slams.late_place): an empty line of the bracket, or a place in a group.
  The Finals have none: their places come from the Race.

  Returns 'in', or why not: 'taken' (they have a place already), 'full'
  (the draw has no free place), 'closed' (the draw is on, or it is over)."""
  now = now or datetime.utcnow()
  cached_db = slam_key.get()
  if not cached_db or cached_db.finals_year or cached_db.status not in ('open', 'playing'):
    return 'closed'
  if cached_db.status == 'open':

    def txn():
      slam_db = slam_key.get()
      if not slam_db or not is_open(slam_db, now):
        return 'closed'
      if user_id in slam_db.signed:
        return 'taken'
      slam_db.signed.append(user_id)
      if user_id not in slam_db.wildcards:
        slam_db.wildcards.append(user_id)
      note_left(slam_db, user_id)
      slam_db.put()
      return 'in'

    done = ndb.transaction(txn)
    forget()
    if done == 'in' and not cached_db.demo:
      import slam_notify

      slam_notify.queue(cached_db, 'wildcard', [user_id])
    return done

  done = []

  def change(slam_db, rounds, matches):
    del done[:]
    if slam_db.status != 'playing':
      done.append('closed')
      return False
    if user_id in slam_db.everyone:
      done.append('taken')
      return False
    rows, _ = played(slam_db, matches)
    found = slams.late_place(slam_db.draw, slam_db.changes, user_id, rows, slam_db.dropped)
    if not found:
      done.append('full')
      return False
    slam_db.changes = list(slam_db.changes or []) + [dict(found, at=now.isoformat(), by=by_id)]
    if user_id not in slam_db.wildcards:
      slam_db.wildcards.append(user_id)
    if user_id in slam_db.alternates:
      slam_db.alternates.remove(user_id)
    done.append('in')

  slam_db, _ = update(slam_key, change, now=now, quiet=[user_id])
  if done == ['in'] and not slam_db.demo:
    import slam_notify

    slam_notify.queue(slam_db, 'wildcard', [user_id])
  return done[0] if done else 'closed'


def has_room(slam_db):
  """True when a wildcard given now would find a free place."""
  if slam_db.status != 'playing' or slam_db.finals_year:
    return False
  rows, _ = played(slam_db)
  return bool(slams.late_place(slam_db.draw, slam_db.changes, 0, rows, slam_db.dropped))


def stand_by(slam_key, user_id, on=True):
  """Puts a player on the list of alternates (at its end), or takes them
  off it. The list is there while the Slam is played, for whoever has no
  place in its draw. True if something changed."""

  def txn():
    slam_db = slam_key.get()
    if not slam_db or slam_db.status != 'playing':
      return False
    if on and (user_id in slam_db.alternates or user_id in slam_db.everyone):
      return False
    if not on and user_id not in slam_db.alternates:
      return False
    if on:
      slam_db.alternates.append(user_id)
    else:
      slam_db.alternates.remove(user_id)
    slam_db.put()
    return True

  done = ndb.transaction(txn)
  forget()
  return done


def can_give(slam_db, rounds):
  """Ids of whoever has a place an alternate could take over: the players
  still in, and the ones who dropped out."""
  dropped = slam_db.dropped
  alive = slams.alive(rounds, dropped)
  return [user_id for user_id in slam_db.entrants if user_id in alive or user_id in dropped]


def _dropped(dropouts):
  return dict(
    (int(user_id), bool((entry or {}).get('group'))) for user_id, entry in dropouts.items()
  )


def take_over(slam_key, out_id, user_id, reason, by_id, now=None):
  """An alternate takes a player's place over for the rest of the Slam, at
  any point of it. What the player played stands and counts for the place;
  what is left the alternate plays. The entry fee is the alternate's from
  then on: they are the entrant, so the player owes nothing and the pot is
  what it was. A player who had dropped out is no drop-out any more: who
  went through without a match plays the alternate instead.

  Returns 'in', or why not: 'taken' (the alternate has a place already),
  'gone' (the player has no place to give: they went out on court), 'late'
  (whoever went through has played on since), 'closed'."""
  now = now or datetime.utcnow()
  done = []

  def change(slam_db, rounds, matches):
    del done[:]
    if slam_db.status != 'playing':
      done.append('closed')
      return False
    if user_id in slam_db.everyone:
      done.append('taken')
      return False
    if out_id not in can_give(slam_db, rounds):
      done.append('gone')
      return False
    dropouts = dict(slam_db.dropouts or {})
    entry = dropouts.pop(str(out_id), None)
    changes = list(slam_db.changes or []) + [
      dict(
        kind=slams.SWAP,
        out=out_id,
        player=user_id,
        # Why the place was free: the player's own word comes first.
        reason=(entry or {}).get('reason') or reason,
        dropout=entry,  # as it was, for undo_change()
        at=now.isoformat(),
        by=by_id,
      )
    ]
    rows, _ = played(slam_db, matches)
    after = slams.build_draw(slams.field(slam_db.draw, changes), rows, _dropped(dropouts))
    if not slams.keeps_play(rounds, after):
      done.append('late')
      return False
    slam_db.populate(changes=changes, dropouts=dropouts)
    if user_id in slam_db.alternates:
      slam_db.alternates.remove(user_id)
    done.append('in')

  slam_db, _ = update(slam_key, change, now=now, quiet=[user_id])
  if done == ['in'] and not slam_db.demo:
    import slam_notify

    slam_notify.queue(slam_db, 'alternate', [user_id], out=out_id)
    slam_notify.queue(slam_db, 'replaced', [out_id], player=user_id)
  return done[0] if done else 'closed'


def undo_change(slam_key):
  """Whoever runs the Slam takes the last change to its field back (a
  mistake, usually): the late wildcard leaves their place, or the player
  has the place again and the alternate is first on the list. Not once the
  newcomer has played. True if it was taken back."""
  done = []

  def change(slam_db, rounds, matches):
    del done[:]
    changes = list(slam_db.changes or [])
    if slam_db.status != 'playing' or not changes:
      return False
    last = changes.pop()
    player = last['player']
    # The newcomer leaves the drop-outs, if they are there; a player who
    # had dropped out before the alternate came is a drop-out again.
    dropouts = dict(
      (user_id, entry)
      for user_id, entry in (slam_db.dropouts or {}).items()
      if user_id != str(player)
    )
    if last.get('dropout'):
      dropouts[str(last['out'])] = last['dropout']
    rows, _ = played(slam_db, matches)
    after = slams.build_draw(slams.field(slam_db.draw, changes), rows, _dropped(dropouts))
    if not slams.keeps_play(rounds, after):
      return False
    slam_db.populate(changes=changes, dropouts=dropouts)
    if last['kind'] == slams.SWAP:
      slam_db.alternates = [player] + [other for other in slam_db.alternates if other != player]
    elif player in slam_db.wildcards:
      slam_db.wildcards.remove(player)
    done.append(True)

  update(slam_key, change)
  return bool(done)


###############################################################################
# A demo's pretend results
###############################################################################
def pretend(slam_key, slot_key, player1, player2, sets1, sets2, now=None):
  """Adds a pretend match to a place of a demo's bracket. True if it fits:
  the two are due to meet there."""
  now = now or datetime.utcnow()
  done = []

  def change(slam_db, rounds, matches):
    slot = slams.find_slot(rounds, player1, player2)
    if not slam_db.demo or not slot or slot['key'] != slot_key or not (sets1 or sets2):
      return False
    results = dict((key, list(rows)) for key, rows in (slam_db.results or {}).items())
    results.setdefault(slot_key, []).append([player1, player2, sets1, sets2, now.isoformat()])
    slam_db.results = results
    done.append(True)

  update(slam_key, change)
  return bool(done)


###############################################################################
# Settling up
###############################################################################
def settlement(slam_db):
  """[(payer, receiver, euros)] once there is a champion."""
  if slam_db.status != 'finished' or not slam_db.champion_key:
    return []
  return slams.settlement(
    slam_db.entrants,
    slam_db.champion_key.id(),
    slam_db.runner_up_key.id() if slam_db.runner_up_key else None,
    slam_db.fee or 0,
    slam_db.prize,
  )


def payments(slam_db):
  """The payments with what was confirmed so far:
  [dict(key, payer, receiver, amount, state)]."""
  marks = slam_db.payments or {}
  rows = []
  for payer, receiver, amount in settlement(slam_db):
    key = slams.payment_key(payer, receiver)
    rows.append(
      dict(
        key=key,
        payer=payer,
        receiver=receiver,
        amount=amount,
        state=slams.payment_state(marks.get(key)),
      )
    )
  return rows


def mark_payment(slam_key, payer, receiver, mark, by_id, now=None):
  """mark 'paid': the payer says they paid. 'got': the receiver says they
  got it, which settles it. 'undo' clears both (managers). Returns the
  payment row after the change, or None if there's no such payment."""
  now = now or datetime.utcnow()
  key = slams.payment_key(payer, receiver)

  def txn():
    slam_db = slam_key.get()
    if not slam_db or key not in [row['key'] for row in payments(slam_db)]:
      return None
    marks = dict(slam_db.payments or {})
    entry = dict(marks.get(key) or {})
    if mark == 'undo':
      entry = {}
    elif mark in ('paid', 'got') and not entry.get(mark):
      entry[mark] = now.isoformat()
      entry[mark + '_by'] = by_id
    marks[key] = entry
    slam_db.payments = marks
    slam_db.put()
    return next(row for row in payments(slam_db) if row['key'] == key)

  row = ndb.transaction(txn)
  forget()
  return row


###############################################################################
# The Race to the Poures Finals
###############################################################################
def today():
  """The day in Greece."""
  return local_date(datetime.utcnow())


def match_day():
  """The day that a match logged now starts with. At half past midnight it was played in the
  evening, so that is still the day before."""
  return local_date(datetime.utcnow() - SMALL_HOURS)


def race_results():
  """[(the day it ended, slam_db, {user key: place})] of the real Slams
  that are over, oldest first: what slam_race.standings() adds its bonuses
  from. A Slam ended on the day of its final, as the match says it; with no
  match in the final (a walkover), on the day the site saw it end. The
  Finals are where the Race leads to: they add nothing to any Race."""
  slam_dbs = [
    slam_db
    for slam_db in real_slams()
    if slam_db.status == 'finished' and slam_db.draw_done and not slam_db.finals_year
  ]
  mark = tuple((slam_db.key.id(), slam_db.modified) for slam_db in slam_dbs)

  def compute():
    by_id = matches_by_id()
    found = []
    for slam_db in slam_dbs:
      try:
        rounds = bracket(slam_db, by_id)
        days = [
          by_id[match_id].date for match_id in slams.final(rounds)['match_ids'] if match_id in by_id
        ]
        places = dict(
          (ndb.Key(model.User, user_id), place)
          for user_id, place in slam_race.placings(rounds).items()
        )
      except Exception:
        # A Slam problem never takes the standings down: it adds no bonus.
        logging.exception('race.slam failed slam=%s', slam_db.key.id())
        continue
      if places:
        found.append((max(days) if days else local_date(slam_db.finished), slam_db, places))
    return sorted(found, key=lambda result: (result[0] or datetime.min.date(), result[1].key.id()))

  return match_cache.cached('race:slams', compute, extra=mark)


def race(year):
  """The Race of a year, slam_race.standings(): every match of the year
  and the bonuses of its Slams. Worked out once per change to the matches,
  the Slams or the K factor."""
  results = race_results()
  k = config.K_FACTOR
  mark = (k, tuple((slam_db.key.id(), slam_db.modified) for _, slam_db, _ in results))
  return match_cache.cached(
    'race:%d' % year, lambda: slam_race.standings(match_cache.rows(), year, k, results), extra=mark
  )


def race_years(day=None):
  """The years with a Race to show, oldest first."""
  day = day or today()
  return match_cache.cached(
    'race:years', lambda: slam_race.years(match_cache.rows(), day), extra=day.year
  )


###############################################################################
# The run-up to the Poures Finals: one beat a day
###############################################################################
def daily(day=None):
  """What the Slams do once a day (the cron of /admin/cron/slam/). On the
  days of the run-up, whoever still has a match to play in a Slam hears
  that the Finals are coming. Once the Race has closed, whoever holds a
  place in its Finals is called to confirm it. And while nobody has set
  the Finals up, whoever runs the Slams is asked to. Returns how many heard
  of each, for the log."""
  import slam_notify

  day = day or today()
  done = dict(nudged=0, called=0, asked=0)
  if day in slam_race.nudge_days(day.year):
    for slam_db in real_slams():
      if slam_db.status == 'playing' and not slam_db.finals_year:
        done['nudged'] += len(nudge(slam_db, day))
  for finals_db in real_slams():
    if finals_db.finals_year and finals_db.status == 'open':
      done['called'] += len(invite_defaults(finals_db.key))
  year = slam_race.season(day)
  if year and not finals(year) and day in slam_race.setup_days(year):
    # Once a day, however often the cron comes.
    if memcache.add('slam:setup:%s' % day.isoformat(), 1, time=3 * 24 * 3600):
      done['asked'] = slam_notify.queue_setup(year)
  return done


def nudge(slam_db, day):
  """Tells whoever still has a match to play in a Slam to get on with it:
  the Finals start when the Race closes. Once a day at most. Returns who
  was told."""
  rounds = bracket(slam_db)
  ids = sorted(
    set(player for slot in slams.open_slots(rounds) for player in (slot['a'], slot['b']))
  )
  if not ids:
    return []

  def txn():
    fresh_db = slam_db.key.get()
    if not fresh_db or fresh_db.status != 'playing' or fresh_db.nudged == day:
      return False
    fresh_db.nudged = day
    fresh_db.put()
    return True

  if not ndb.transaction(txn):
    return []
  forget()
  import slam_notify

  slam_notify.queue(slam_db, 'hurry', ids)
  return ids


###############################################################################
# Labels on matches
###############################################################################
def labels():
  """{match id: (slam_db, round's name, what goes in its braces, won_by)} of
  every match that counts for a real Slam: the little Slam label on match
  lists. The name is as slams.round_label() gives it. won_by: the id of
  whoever went on with this match, None if that takes more than it."""
  slam_dbs = [slam_db for slam_db in real_slams() if slam_db.draw_done and slam_db.links]
  mark = tuple((slam_db.key.id(), slam_db.modified) for slam_db in slam_dbs)

  def compute():
    found = {}
    for slam_db in slam_dbs:
      rounds = bracket(slam_db)
      for slot in slams.all_slots(rounds):
        label = slams.round_label(rounds, slot['round'])
        for match_id in slot['match_ids']:
          # A draw is played again, and in a group nobody goes on with one match.
          last = match_id == slot['match_ids'][-1] and slot['part'] != 'group'
          found[match_id] = (slam_db, *label, slot['winner'] if last else None)
    return found

  return match_cache.cached('slam_labels', compute, extra=mark)
