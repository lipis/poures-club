"""Live matches in the datastore: finding them, who may keep the score, who is
watching, the fans, and how one ends up as a normal match. The rules of the score
are in live_score.py, the pages in control/live.py.

Who does what:
- Anyone can watch, with or without an account. Whoever is in the team of a player
  (teams.py) does nothing else: nobody from a box is the umpire.
- Any member of a club can open a match between two players of the Tennis club.
- The two players, whoever opened it and whoever runs Tennis (its captain, the
  founders and the admins) can always keep the score, each from their own phone,
  also while there is an umpire.
- The umpire's chair has one place, and one of the two players is enough to say who
  sits in it (Lipis, 2026-12-27): they pick a member, or show the QR code of the
  chair, which also works for somebody without an account. Whoever opens a match
  they don't play in only counts, until one of the two makes them the umpire.
- Two phones never count the same point twice: a tap says which score it saw
  (`seen`), and one that saw an older score is refused. A tap sent again because
  the answer never came carries the same `mark`, and counts once.

When a match is over, the sets they finished are saved as a normal match, with
all that follows (Elo, notifications, the Slam). One that nobody has touched for
QUIET hours ends by itself (close_forgotten()).

Whoever watches and isn't in the Tennis club becomes a tennis fan (Lipis,
2026-12-27: "we're gonna start collecting fans"): a number, in the order they
came, and a ticket with it. Their browser remembers it in a signed cookie, and
their account once they sign in. Being a fan makes nobody a member of anything.
"""

from datetime import datetime
from datetime import timedelta
import time
import uuid

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb
import itsdangerous

import club_notify
import clubs
import live_demo
import live_score
import model
import push
import rating
import slam_store
import slams
import task

LIST = 30  # how many finished ones the page lists
QUIET = timedelta(hours=3)  # without a tap, and a match ends by itself
DECIDED = timedelta(minutes=15)  # the same once somebody has won it
TELL_AFTER = timedelta(minutes=3)  # and a finished game: then it is really on
ENCORE = timedelta(minutes=3)  # the winner stays on Poures TV for so long
PRESENT_SECONDS = 12  # a viewer who asked for news this recently is "here"
MAX_PRESENT = 1000  # viewers counted at once
ON_KEY = 'live:on'
LAST_KEY = 'live:last'
SESSION = 'live'  # flask.session[SESSION]: the chair links this browser has opened
FAN_COOKIE = 'fan'
FAN_DAYS = 400  # as long as browsers keep a cookie


###############################################################################
# Finding them
###############################################################################
def on():
  """The matches that are on now, the newest first. Every page asks (the header),
  so their ids stay in memcache until one starts or ends."""
  ids = memcache.get(ON_KEY)
  if ids is None:
    keys = model.LiveMatch.query(model.LiveMatch.status == 'on').fetch(keys_only=True)
    ids = [key.id() for key in keys]
    memcache.set(ON_KEY, ids, time=3600)
  live_dbs = ndb.get_multi([ndb.Key(model.LiveMatch, live_id) for live_id in ids])
  found = [live_db for live_db in live_dbs if live_db and live_db.status == 'on']
  return sorted(
    [live_db for live_db in found if not live_db.demo],
    key=lambda live_db: live_db.created,
    reverse=True,
  )


def forget():
  memcache.delete(ON_KEY)


def just_ended(now):
  """The match that ended a moment ago, for the channel. By its last tap: one that ended
  by itself, hours after they left, is no news."""
  live_id = memcache.get(LAST_KEY)
  live_db = model.LiveMatch.get_by_id(live_id) if live_id else None
  is_new = live_db and live_db.status == 'over' and now - live_db.ended < 2 * ENCORE
  return live_db if is_new else None


def finished():
  query = model.LiveMatch.query().order(-model.LiveMatch.created)
  return [db for db in query.fetch(LIST) if db.status == 'over' and not db.demo]


def demo():
  return model.LiveMatch.query(model.LiveMatch.demo == True).get()  # noqa: E712


def by_ref(ref):
  """The match of an address: its number, or the secret link of the demo."""
  if ref.startswith('demo-'):
    live_db = demo()
    return live_db if live_db and live_db.ref == ref else None
  number = int(ref) if ref.isdecimal() and len(ref) < 10 else 0
  live_db = model.LiveMatch.get_by_id(number) if number else None
  return live_db if live_db and not live_db.demo else None


def score_of(live_db, now=None, chance=None):
  """The match as it is. Only a demo has taps that haven't happened yet."""
  return live_score.replay(live_db.actions, now if live_db.demo else None, chance)


def version(live_db, now):
  """Changes with everything there is to see: every tap, and a demo as it goes on."""
  taps = live_score.live_actions(live_db.actions, now) if live_db.demo else live_db.actions
  return '%d.%d' % (live_db.step, len(taps))


def of_players(player_keys):
  """The match these two have on right now, if any."""
  for live_db in on():
    if set(live_db.player_keys) == set(player_keys):
      return live_db
  return None


###############################################################################
# Who may do what
###############################################################################
def is_member(user_db):
  """An active member of any club: a fan with an account isn't one."""
  return bool(
    user_db and user_db.key and user_db.active and (user_db.admin or user_db.club_tags_keys())
  )


def only_watches(user_db):
  """In somebody's team (teams.py)."""
  return bool(user_db and user_db.outsider)


def runs_club(user_db):
  return bool(user_db and user_db.active and (user_db.admin or clubs.runs(user_db, clubs.TENNIS)))


def in_charge(user_db, live_db):
  """Can always keep the score, and end the match."""
  if not user_db or not user_db.key or not user_db.active:
    return False
  if live_db.demo:
    return runs_club(user_db)
  mine = [live_db.user_key] + live_db.player_keys
  return user_db.key in mine or runs_club(user_db)


def is_umpire(user_db, live_db):
  """In the chair, on this phone."""
  if live_db.umpire_key:
    return bool(user_db and user_db.key == live_db.umpire_key)
  return bool(live_db.umpire and has_link(live_db) and not only_watches(user_db))


def can_appoint(user_db, live_db):
  """Says who sits in the umpire's chair, and empties it: one of the two players."""
  if live_db.demo:
    return runs_club(user_db)
  return bool(user_db and user_db.active and user_db.key in live_db.player_keys)


def can_sit(user_db, live_db):
  """Can take the empty chair: one of the two has shown them its QR code."""
  if live_db.status != 'on' or live_db.has_umpire or only_watches(user_db):
    return False
  return has_link(live_db) or (live_db.demo and runs_club(user_db))


def can_tap(user_db, live_db):
  return in_charge(user_db, live_db) or is_umpire(user_db, live_db)


def remember(live_db):
  """This browser holds the chair's link from now on."""
  held = [token for token in flask.session.get(SESSION) or [] if token != live_db.token]
  flask.session[SESSION] = (held + [live_db.token])[-5:]


def has_link(live_db):
  return bool(live_db.token) and live_db.token in (flask.session.get(SESSION) or [])


###############################################################################
# Numbers: the live matches and the fans have one each, in the order they came
###############################################################################
def put_next(kind, **values):
  """A new one of this model, with the next number for its id."""
  last_db = kind.query().order(-kind.number).get()
  number = (last_db.number or 0) + 1 if last_db else 1
  while True:
    found = _put_number(kind, number, values)
    if found:
      return found
    number += 1  # somebody else got it a moment ago


@ndb.transactional()
def _put_number(kind, number, values):
  key = ndb.Key(kind, number)
  if key.get(use_cache=False):
    return None
  db = kind(key=key, number=number, **values)
  db.put()
  return db


###############################################################################
# Opening one
###############################################################################
def new_token():
  return uuid.uuid4().hex[:12]


def slam_due(player_keys, prefer=None):
  """The Slam place a match of these two would count for: {'id', 'name', 'round',
  'final'} or None."""
  pair = {key.id() for key in player_keys}
  for slam_db, pairs, rounds, _linked in slam_store.for_match_form(None, prefer):
    for a, b, round_index in pairs:
      if {a, b} == pair:
        label, blanks = slams.round_label(rounds, round_index)
        return {
          'id': slam_db.key.id(),
          'name': slam_db.name,
          'round': [label, blanks],
          'final': label == 'Final',
        }
  return None


def set_chance(player_keys):
  """The first one's chance to win a set, by their Elo now."""
  mine, theirs = [db.elo if db else 0 for db in ndb.get_multi(player_keys)]
  return round(rating.probability(theirs, mine), 4)


def create(user_db, player_keys, surface, prefer=None):
  """Opens a match. When somebody else does, the two players hear about it."""
  live_db = put_next(
    model.LiveMatch,
    user_key=user_db.key,
    player1_key=player_keys[0],
    player2_key=player_keys[1],
    surface=surface,
    token=new_token(),
    chance=set_chance(player_keys),
    slam=slam_store.safely(slam_due, player_keys, prefer),
    touched=datetime.utcnow(),
  )
  forget()
  if user_db.key not in player_keys:
    deferred.defer(push.live_opened, live_db.key)
  return live_db


def create_demo(user_db, player_keys, surface):
  """A match that plays itself, in the place of the demo before it."""
  old_db = demo()
  now = datetime.utcnow()
  # Close enough for three sets, whatever their Elo says: a one-sided match shows little,
  # and one worth watching takes long to find.
  chance = min(max(set_chance(player_keys), 0.3), 0.7)
  live_db = model.LiveMatch(
    user_key=user_db.key,
    player1_key=player_keys[0],
    player2_key=player_keys[1],
    surface=surface,
    token=old_db.token if old_db else new_token(),
    demo=True,
    chance=chance,
    actions=live_demo.good_match(now, chance, seed=int(now.timestamp())),
    touched=now,
  )
  if old_db:
    delete(old_db)
  live_db.put()
  return live_db


def delete(live_db):
  """As if it never happened."""
  crowd_key = ndb.Key(model.LiveCrowd, live_db.key.id())
  ndb.delete_multi([live_db.key, crowd_key])
  forget()


###############################################################################
# Changing one
###############################################################################
@ndb.transactional()
def change(live_key, fn):
  """Runs fn(live_db) on the match as it is in the datastore now, and saves it
  unless fn returns an error. Returns (live_db, error)."""
  live_db = live_key.get(use_cache=False)
  if not live_db:
    return None, 'gone'
  error = fn(live_db)
  if error:
    return live_db, error
  live_db.step = (live_db.step or 0) + 1
  live_db.touched = datetime.utcnow()
  live_db.put()
  return live_db, None


def by_of(user_db):
  """Who taps, as the actions keep it: an umpire without an account is 'chair'."""
  return 'u%d' % user_db.key.id() if user_db else 'chair'


def changed(live_db, fn, mark):
  """change() for a tap that may come twice: the second time it is no error."""
  live_db, error = change(live_db.key, fn)
  return live_db, None if error == 'again' else error


def tap(live_db, kind, seen, mark, user_db, **values):
  """One tap on the score. Returns (live_db, error)."""
  now = datetime.utcnow()

  def fn(live_db):
    if live_db.status != 'on':
      return 'over'
    if mark and any(action.get('tap') == mark for action in live_db.actions):
      return 'again'
    if seen != live_db.step:
      return 'moved'
    actions = live_db.actions
    if live_db.demo:
      # From here on somebody plays it, not the match itself.
      actions = live_score.live_actions(actions, now)
    score = live_score.replay(actions)
    action = {
      'n': len(actions) + 1,
      'kind': kind,
      'at': live_score.stamp(now),
      'by': by_of(user_db),
      'tap': mark,
      **values,
    }
    if is_umpire(user_db, live_db):
      action['chair'] = True
    error = live_score.check(score, kind, action)
    if not error:
      live_db.actions = actions + [action]
    return error

  live_db, error = changed(live_db, fn, mark)
  if not error:
    tell_if_on(live_db, now)
  return live_db, error


def undo(live_db, seen, mark):
  """Takes back the last tap, whoever made it."""

  def fn(live_db):
    if live_db.status != 'on':
      return 'over'
    if mark and any(action.get('undone_tap') == mark for action in live_db.actions):
      return 'again'
    if seen != live_db.step:
      return 'moved'
    until = datetime.utcnow() if live_db.demo else None
    actions = live_score.live_actions(live_db.actions, until) if until else live_db.actions
    actions = [dict(action) for action in actions]
    if not live_score.undo(actions):
      return 'no-undo'
    for action in actions:
      if action.get('undone'):
        action.setdefault('undone_tap', mark)
    live_db.actions = actions

  return changed(live_db, fn, mark)


def appoint(live_db, umpire_db):
  """One of the two players puts a member in the umpire's chair, who hears about it."""

  def fn(live_db):
    if live_db.status != 'on':
      return 'over'
    if live_db.has_umpire:
      return 'taken'
    live_db.umpire_key, live_db.umpire = umpire_db.key, ''

  live_db, error = change(live_db.key, fn)
  if not error and not live_db.demo:
    deferred.defer(push.live_umpire, live_db.key)
  return live_db, error


def sit(live_db, user_db, name=''):
  """Somebody with the chair's link takes the umpire's chair."""

  def fn(live_db):
    if live_db.status != 'on':
      return 'over'
    if live_db.has_umpire:
      return 'again' if is_umpire(user_db, live_db) else 'taken'
    live_db.umpire_key = user_db.key if user_db else None
    live_db.umpire = '' if user_db else name

  return changed(live_db, fn, None)


def set_surface(live_db, surface):
  def fn(live_db):
    live_db.surface = surface

  return change(live_db.key, fn)


def stand(live_db):
  """The chair is empty again, and its old link opens nothing any more."""

  def fn(live_db):
    live_db.umpire_key, live_db.umpire = None, ''
    if not live_db.demo:
      live_db.token = new_token()

  return change(live_db.key, fn)


###############################################################################
# The end
###############################################################################
def finish(live_db, user_key=None):
  """The match is over: its finished sets become a normal match, logged by
  whoever ended it. Returns (match_db, the Slam place it counted for, error)."""
  match_id = model.Match.allocate_ids(size=1)[0]
  live_db, error = _finish(live_db.key, match_id)
  forget()
  if error:
    return None, None, error
  if live_db.demo:
    return None, None, None
  memcache.set(LAST_KEY, live_db.key.id(), time=int(ENCORE.total_seconds()))
  score = score_of(live_db)
  mine, theirs = score.sets_won
  match_db = model.Match(
    id=match_id,
    user_key=user_key or live_db.user_key,
    date=slam_store.local_date(score.started),
    player1_key=live_db.player1_key,
    player2_key=live_db.player2_key,
    player1_sets=mine,
    player2_sets=theirs,
    surface=live_db.surface,
    live_key=live_db.key,
  )
  match_db.put()
  club_notify.queue_match_logged(match_db)
  push.queue_club_match(match_db)
  task.task_calculate_day(match_db.date)
  found = slam_store.safely(
    slam_store.match_saved,
    match_db,
    True,
    delay=club_notify.MATCH_DELAY,
    prefer=(live_db.slam or {}).get('id'),
  )
  return match_db, found, None


@ndb.transactional()
def _finish(live_key, match_id):
  live_db = live_key.get(use_cache=False)
  if not live_db or live_db.status != 'on':
    return live_db, 'over'
  score = score_of(live_db, datetime.utcnow())
  if not score.sets:
    return live_db, 'no-set'
  live_db.status = 'over'
  live_db.ended = score.at
  live_db.step += 1
  if not live_db.demo:
    live_db.match_key = ndb.Key(model.Match, match_id)
  live_db.put()
  return live_db, None


def close_forgotten(now):
  """Every hour: the matches nobody has touched for a while. With a finished set
  they are saved, without one they go away. Returns (saved, deleted)."""
  saved = deleted = 0
  for live_db in model.LiveMatch.query(model.LiveMatch.status == 'on').fetch():
    score = score_of(live_db, now)
    last = max(live_db.touched or live_db.created, score.at or live_db.created)
    if now - last < (DECIDED if score.winner is not None else QUIET):
      continue
    if score.sets and not live_db.demo:
      saved += finish(live_db)[2] is None
    else:
      delete(live_db)
      deleted += 1
  return saved, deleted


###############################################################################
# Everybody hears that it is on
###############################################################################
def tell_if_on(live_db, now):
  """Once, when a match is really being played, not only opened."""
  if live_db.demo or live_db.told:
    return
  score = score_of(live_db)
  if score.started and now - score.started >= TELL_AFTER and (score.sets or any(score.games)):
    if _told(live_db.key):
      deferred.defer(push.live_match, live_db.key)


@ndb.transactional()
def _told(live_key):
  live_db = live_key.get(use_cache=False)
  if not live_db or live_db.told:
    return False
  live_db.told = True
  live_db.put()
  return True


###############################################################################
# Who is watching
###############################################################################
def here(live_db, viewer=None, now=None):
  """Who has the page open: {'u<user id>', 'f<fan number>' or 'v:<any text>'}.
  With `viewer`, notes that they do."""
  key = 'live:here:%s' % live_db.key.id()
  seconds = now or time.time()
  seen = memcache.get(key) or {}
  if viewer and (viewer in seen or len(seen) < MAX_PRESENT):
    seen[viewer] = seconds
  seen = {who: at for who, at in seen.items() if seconds - at <= PRESENT_SECONDS}
  if viewer:
    memcache.set(key, seen, time=300)
  return set(seen)


def crowd(live_db):
  return model.LiveCrowd.get_by_id(live_db.key.id()) or model.LiveCrowd(id=live_db.key.id())


@ndb.transactional()
def count_view(live_key, viewer=None, at_once=0):
  """Somebody opened the match: one more view, and one more in the stand if it was
  on. Returns the LiveCrowd."""
  crowd_key = ndb.Key(model.LiveCrowd, live_key.id())
  crowd_db = crowd_key.get(use_cache=False) or model.LiveCrowd(key=crowd_key)
  crowd_db.views += 1
  crowd_db.peak = max(crowd_db.peak, at_once)
  if viewer and viewer not in crowd_db.people:
    crowd_db.people = crowd_db.people + [viewer]
  crowd_db.put()
  return crowd_db


def watched(match_db, user_db):
  """Was this member or fan there while a saved match was live? In the stand, in the
  umpire's chair or keeping the score. Whoever watched without an account counts
  once they sign in with their ticket."""
  live_db = match_db.live_key.get() if match_db.live_key else None
  if not live_db or not user_db or not user_db.key:
    return False
  if user_db.key in (live_db.user_key, live_db.umpire_key):
    return True
  people = crowd(live_db).people
  return 'u%d' % user_db.key.id() in people or bool(user_db.fan and 'f%d' % user_db.fan in people)


###############################################################################
# The fans
###############################################################################
def fans():
  """All of them, by number."""
  return model.Fan.query().order(model.Fan.number).fetch()


def fan_count():
  return model.Fan.query().count()


def _signer():
  return itsdangerous.URLSafeSerializer(flask.current_app.secret_key, salt=FAN_COOKIE)


def cookie_fan():
  """The fan this browser remembers."""
  try:
    number = _signer().loads(flask.request.cookies.get(FAN_COOKIE) or '')
  except itsdangerous.BadData:
    return None
  return model.Fan.get_by_id(number) if isinstance(number, int) else None


def set_fan_cookie(response, fan_db):
  response.set_cookie(
    FAN_COOKIE,
    _signer().dumps(fan_db.number),
    max_age=FAN_DAYS * 24 * 3600,
    httponly=True,
    samesite='Lax',
    secure=flask.request.is_secure,
  )


def my_fan(user_db):
  """The fan on this side of the screen: by account, then by what the browser
  remembers, unless that one is somebody else's by now."""
  if user_db and user_db.fan:
    return model.Fan.get_by_id(user_db.fan)
  fan_db = cookie_fan()
  if user_db and fan_db and fan_db.user_key not in (None, user_db.key):
    return None
  return fan_db


def fan_for(user_db, live_db):
  """The fan who watches this match, a new one if it is their first time. None for
  the Tennis club's own people and in a demo. A match that is over makes no new
  fans: the ticket is for whoever was there."""
  if live_db.demo or (user_db and user_db.is_player):
    return None
  is_on = live_db.status == 'on'
  fan_db = my_fan(user_db) or (put_next(model.Fan) if is_on else None)
  if not fan_db:
    return None
  if user_db and not fan_db.user_key:
    fan_db.user_key = user_db.key
    user_db.fan = fan_db.number
    user_db.put()
  if is_on and live_db.key.id() not in fan_db.matches:
    fan_db.matches = fan_db.matches + [live_db.key.id()]
  fan_db.seen = datetime.utcnow()
  fan_db.put()
  return fan_db
