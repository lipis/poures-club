"""The sauna of the Poures Academy (Billy, 2027-01-01: "it's gonna be used by the special members
of the academy").

1. Everybody reads that the Academy has one. Who the special members are, when it is hot and who
   is in is only for themselves and for whoever runs the Academy: the others find a door
   (academy/sauna.html) that says none of it.
2. Whoever has the runners and the riders picks them, out of whoever runs, rides, plays tennis or
   goes to the snow. Nobody asks to get in and nobody hears that they weren't picked. Whoever was
   picked can leave by themselves.
3. It is hot once at a time. Whoever runs it says when and for how many, and "I'm in" is one tap
   until the benches are full. The next one starts from the last one, a week later.
4. The phones of its members hear of it once, after the ten minutes of all such news
   (invites.QUIET). That it moved, or that it's off, is only for whoever is in.
5. It is over some hours after the start, and that evening or the next one (cron.yaml) the site
   forgets who was in."""

from datetime import datetime
from datetime import time
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import academy
import club_notify
import clubs
import i18n
from invites import QUIET
import model
import outings
import push
import slam_store

CLUBS = (*academy.CLUBS, clubs.TENNIS, clubs.SNOW)  # the sports of the Academy
LINE = 140  # letters
FEWEST, SEATS, MOST = 2, 6, 12
FIRST = 4, time(20)  # Friday at 20:00, for the very first one
OVER = timedelta(hours=3)  # after the start: nobody lasts longer than that
TAG = 'sauna'

KEY = ndb.Key(model.Sauna, 'sauna')


def room():
  return KEY.get() or model.Sauna(key=KEY)


@ndb.transactional()
def _save(step):
  """step() changes it as it is at this moment, so that of two taps at once the second finds
  what the first one did, or returns False to leave it. None when it was left."""
  room_db = KEY.get(use_cache=False) or model.Sauna(key=KEY)
  if step(room_db) is False:
    return None
  room_db.put()
  return room_db


###############################################################################
# Whoever has a place in it
###############################################################################
def is_member(user_db):
  return bool(user_db and user_db.in_crew and user_db.key in room().member_keys)


def enters(user_db):
  """Whether they see what is in there."""
  return academy.runs_garmin(user_db) or is_member(user_db)


def _crew(keys):
  """Without whoever has left the crew since."""
  return [db for db in ndb.get_multi(keys) if db and db.in_crew]


def members():
  return _crew(room().member_keys)


def candidates():
  """Whoever could be picked, by name."""
  taken, found = set(room().member_keys), {}
  for club in CLUBS:
    for user_db in model.User.query(model.User.clubs == club):
      if user_db.in_crew and user_db.key not in taken:
        found[user_db.key] = user_db
  return sorted(found.values(), key=lambda db: outings.name_of(db).casefold())


def pick(user_db, by_db):
  """They hear of it in a while, unless it was a slip."""

  def step(room_db):
    if user_db.key in room_db.member_keys:
      return False
    room_db.member_keys.append(user_db.key)

  if _save(step) and user_db.key != by_db.key:
    deferred.defer(welcome, user_db.key, by_db.key, _countdown=int(QUIET.total_seconds()))


def let_go(user_key):
  """They leave, or whoever runs it takes them out. Nobody hears of it."""

  def step(room_db):
    if user_key not in room_db.member_keys:
      return False
    room_db.member_keys.remove(user_key)
    room_db.who_keys = [key for key in room_db.who_keys if key != user_key]

  return _save(step)


###############################################################################
# When it is hot
###############################################################################
def is_coming(room_db, now):
  """Whether there is one that isn't over, also when it is off."""
  return bool(room_db.starts_at and now < room_db.starts_at + OVER)


def is_on(room_db, now):
  return is_coming(room_db, now) and room_db.starts_at <= now and not room_db.off


def suggested(room_db, now):
  """(when, for how many): the last one, a week later."""
  here = slam_store.to_local(now).replace(tzinfo=None)
  if room_db.starts_at:
    at = slam_store.to_local(room_db.starts_at).replace(tzinfo=None)
  else:
    weekday, hour = FIRST
    at = datetime.combine(here.date() + timedelta((weekday - here.weekday()) % 7), hour)
  while at <= here:
    at += timedelta(7)
  return slam_store.to_utc(at), room_db.seats


def light(by_db, at, seats, line, now):
  """Somebody says when it is hot, and is the first one in, or changes that until it starts.
  at: UTC. None when something is missing."""
  line = outings.clean(line, LINE)
  if not at or not now < at < now + outings.FAR or not seats or not FEWEST <= seats <= MOST:
    return None

  def step(room_db):
    if is_on(room_db, now):
      return False
    if not is_coming(room_db, now) or room_db.off:
      room_db.populate(who_keys=[by_db.key], off=False, asked=False, told='')
    # Nobody who is in loses their place.
    room_db.populate(starts_at=at, seats=max(seats, len(room_db.who_keys)), line=line)
    room_db.changed_at = now

  return _queue_news(_save(step), by_db, now)


def call_off(by_db, now, off=True):
  """off=False is the Undo."""

  def step(room_db):
    if not room_db.starts_at or room_db.starts_at <= now or room_db.off == off:
      return False
    room_db.off, room_db.changed_at = off, now

  return _queue_news(_save(step), by_db, now)


def answer(user_db, going, now):
  """Gives them a place on the bench, or takes it back. Twice is once. Returns False when there
  was no room for them."""
  full = []

  def step(room_db):
    is_in = user_db.key in room_db.who_keys
    if not is_coming(room_db, now) or going == is_in:
      return False
    if not going:
      room_db.who_keys.remove(user_db.key)
    elif room_db.off:
      return False
    elif len(room_db.who_keys) >= room_db.seats:
      full.append(True)
      return False
    else:
      room_db.who_keys.append(user_db.key)

  _save(step)
  return not full


def those_in(room_db):
  return _crew(room_db.who_keys)


def when_text(room_db, now):
  return i18n.gettext('Καίει τώρα') if is_on(room_db, now) else outings.when_text(room_db, now)


###############################################################################
# On their phones
###############################################################################
def _says(room_db):
  """What somebody has to know to be there."""
  return outings.OFF if room_db.off else '%s | %s' % (room_db.starts_at.isoformat(), room_db.line)


def _queue_news(room_db, by_db, now):
  """In ten minutes, or that long before the start when it is closer than that."""
  if room_db:
    wait = max(timedelta(0), min(QUIET, room_db.starts_at - QUIET - now))
    stamp = room_db.changed_at.isoformat()
    deferred.defer(news, stamp, by_db.key, _countdown=int(wait.total_seconds()))
  return room_db


def welcome(user_key, by_key):
  """To somebody who was picked, if they still are. Returns whether they heard."""
  club_notify.ensure_config()
  user_db = user_key.get()
  if not is_member(user_db):
    return False
  with push.in_lang(user_db):
    title = i18n.gettext('Έχεις θέση στη σάουνα')
    body = i18n.gettext('Είσαι στα ξεχωριστά μέλη της Ακαδημίας. Φέρε πετσέτα.')
    url = flask.url_for('academy_sauna')
  return push.send(user_db, title, body, url, tag=TAG + '-place', by=by_key)


def news(stamp, by_key, now=None):
  """What the last change means for the others, unless something changed after it: a question to
  its members the first time, and what is new to whoever is in. Returns how many heard."""
  club_notify.ensure_config()
  now, room_db = now or datetime.utcnow(), room()
  if not room_db.starts_at or room_db.changed_at.isoformat() != stamp or room_db.starts_at <= now:
    return 0
  was, says, off = room_db.told, _says(room_db), room_db.off
  if was == says:
    return 0
  _, inside, asks = i18n.gettext, those_in(room_db), not off and not room_db.asked

  def step(room_db):
    room_db.told, room_db.asked = says, room_db.asked or asks

  _save(step)

  def all_of_it():
    return '\n'.join(filter(None, [outings.day_and_time(room_db), room_db.line]))

  def change():
    if off:
      return _('Η σάουνα δεν ανάβει τελικά'), outings.day_and_time(room_db)
    return _('Η σάουνα ανάβει τελικά') if was == outings.OFF else _('Άλλαξε η σάουνα'), all_of_it()

  def question():
    return _('Ανάβει η σάουνα. Έρχεσαι;'), all_of_it()

  told = [db for db in inside if db.key != by_key] if was or off else []
  known = {by_key, *room_db.who_keys}
  asked = [db for db in _crew(room_db.member_keys) if db.key not in known] if asks else []
  return _tell(room_db, told, change, now) + _tell(room_db, asked, question, now)


def _tell(room_db, user_dbs, write, now):
  """write() gives (title, body) in the language of each."""
  sent, ttl = 0, push.ttl_until(room_db.starts_at, now)
  for user_db in user_dbs:
    with push.in_lang(user_db):
      title, body = write()
      url = flask.url_for('academy_sauna')
    sent += bool(push.send(user_db, title, body, url, tag=TAG, ttl=ttl, again=True))
  return sent


###############################################################################
# When it is over
###############################################################################
def forget_old(now):
  """Every evening: who was in, and what was said of it. When it was stays, for the next one.
  Returns how many they were."""
  gone = []

  def step(room_db):
    if is_coming(room_db, now) or not (room_db.who_keys or room_db.line):
      return False
    gone.extend(room_db.who_keys)
    room_db.populate(who_keys=[], line='', told='')

  return len(gone) if _save(step) else 0


def forget(user_keys, kept=None):
  """These members are gone, or are one with somebody else from now on: kept is that one's
  key."""
  user_keys = set(user_keys)

  def without(keys):
    found = [kept if key in user_keys else key for key in keys]
    return list(dict.fromkeys(key for key in found if key))

  def step(room_db):
    if not user_keys & {*room_db.member_keys, *room_db.who_keys}:
      return False
    room_db.member_keys = without(room_db.member_keys)
    room_db.who_keys = without(room_db.who_keys)

  _save(step)
