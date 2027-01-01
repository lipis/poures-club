"""Who follows what on Poures TV, and for whom it rings (Lipis, 2026-12-30: "depending on the
schedule, maybe some people can get notifications, subscribe to a channel or subscribe to a live
match and stuff like that"). The bells and what they say are in control/tv_bells.py.

It takes one tap, also for somebody without an account, and it is about the phone or the computer
that they tap on (model.TvFollower). They can follow:
- a show with an hour of its own (tv_guide.Zone.bell). It rings at that hour by their own clock,
  and only when there is something that they haven't heard.
- tv_guide.LIVE, every match that is played, when it starts and when one set is left.
- one match, MATCH: the same, and after every set, and at the end. Then it is forgotten.
- what a section of the fan club has. RESULTS is the tennis: every match when it starts, when one
  set is left, and what came of it. RECORDS are those of the watches, the new ones, once in the
  morning. MUSIC is what the bands of the Studio have brought, and where they play in the next days,
  in the morning too. They ring for as long as somebody is a fan (fans.py).

Nobody hears the same thing twice, and nobody hears anything that they didn't ask for:
- The members have notifications of their own (push.py), and those say that a match is on. A
  device that has them hears it from there.
- Whoever watches has seen it, and whoever plays knows.
- Following something here turns on nothing else."""

from datetime import timedelta
from datetime import UTC
import re
from zoneinfo import ZoneInfo

from google.appengine.api import memcache
from google.appengine.ext import ndb
import requests

import audience
import fans
import live_store
import model
import push
import slam_store
import tv_guide

MATCH = 'match:%s'  # with its ref
RESULTS, RECORDS, MUSIC = 'fan:tennis', 'fan:garmin', 'fan:studio'
FANS = {RESULTS: fans.TENNIS, RECORDS: fans.GARMIN, MUSIC: fans.STUDIO}  # the section that has it
MOST = 1000  # devices. There is no account in front of this door, so somebody may send robots.
MARKS = 60  # of each thing, the last ones that a device has heard
LASTS = 1800  # seconds that the news of a match are worth waiting for
ENDED = timedelta(hours=1)  # after it a match has nothing more to say
# Where the browsers have their notifications. We knock on no other door, whatever a visitor
# says that their browser is.
SERVICES = (
  'fcm.googleapis.com',
  'jmt17.google.com',
  'push.services.mozilla.com',
  'push.apple.com',
  'notify.windows.com',
)
# With nothing else before the first slash, such as a name in front of it: not every program reads
# those the same way, and then we would knock somewhere else than we think.
HOST = re.compile(r'https://([a-z0-9.-]+)/')


###############################################################################
# What a device follows
###############################################################################
def read(data):
  """What to save of a browser's subscription (push.read()), or None."""
  device = push.read(data)
  found = HOST.match(device['endpoint']) if device else None
  host = '.%s' % found[1] if found else ''
  return device if any(host.endswith('.' + one) for one in SERVICES) else None


def match_of(name):
  """The live match that this is about, if it can still ring, or None."""
  kind, _colon, ref = name.partition(':')
  live_db = live_store.by_ref(ref) if kind == 'match' else None
  return live_db if live_db and live_db.is_open else None


def always():
  """The names that are there for good. The rest are matches."""
  return {tv_guide.LIVE, *FANS, *tv_guide.bells()}


def can_follow(name):
  return name in always() or bool(match_of(name))


def is_full():
  return model.TvFollower.query().count(MOST) >= MOST


@ndb.transactional()
def change(device, on=(), off=(), **about):
  """This device follows more, or less. about: what else we know of it now. Returns it, or None
  when it follows nothing, and then nothing is left of it."""
  key = ndb.Key(model.TvFollower, device['id'])
  old_db = key.get(use_cache=False)
  follows = [name for name in (old_db.follows if old_db else []) if name not in off]
  follows += [name for name in on if name not in follows]
  if not follows:
    if old_db:
      key.delete()
    return None
  saved = {name: device[name] for name in ('endpoint', 'p256dh', 'auth')}
  values = dict(about, follows=follows, **saved)
  if old_db and all(getattr(old_db, name) == value for name, value in values.items()):
    return old_db
  follower_db = old_db or model.TvFollower(key=key)
  follower_db.populate(**values)
  follower_db.put()
  return follower_db


@ndb.transactional()
def has_heard(follower_key, name, marks):
  """It has heard these news, and doesn't again."""
  follower_db = follower_key.get(use_cache=False)
  if follower_db:
    before = [mark for mark in follower_db.told.get(name, []) if mark not in marks]
    follower_db.told = {**follower_db.told, name: [*before, *marks][-MARKS:]}
    follower_db.put()


def forget(name):
  """There is nothing more to hear about it."""
  for follower_db in followers(name):
    change({'id': follower_db.key.id(), **sub_of(follower_db)}, off=[name])


def sub_of(follower_db):
  return {name: getattr(follower_db, name) for name in ('endpoint', 'p256dh', 'auth')}


def sweep(follower_dbs, now):
  """Every hour: the matches that are gone without an end, because nobody had played a set."""
  names = {name for follower_db in follower_dbs for name in follower_db.follows}
  for name in names - always():
    live_db = live_store.by_ref(name.partition(':')[2])
    is_new = live_db and live_db.ended and now - live_db.ended < ENDED
    if not live_db or not (live_db.is_open or is_new):
      forget(name)


###############################################################################
# Who hears it
###############################################################################
def followers(*names):
  """The devices that ring for one of these."""
  follower_dbs = model.TvFollower.query(model.TvFollower.follows.IN(names)).fetch()
  return [one for one in follower_dbs if any(rings_for(one, name) for name in names)]


def fan_of(follower_db):
  """Whoever has this device: (their account, what they are in the fan club), each of them or
  None."""
  user_db = follower_db.user_key.get() if follower_db.user_key else None
  return user_db, fans.of_seat(user_db, follower_db.seat)


def rings_for(follower_db, name):
  """What the fans have asked for is for the fans: not once they have left, or are in the club
  themselves."""
  if name not in follower_db.follows:
    return False
  return name not in FANS or fans.section_of(FANS[name]) in fans.sections_of(*fan_of(follower_db))


def clock_of(follower_db, now):
  """The time where they are."""
  try:
    zone = ZoneInfo(follower_db.zone)
  except KeyError, ValueError, OSError:  # none, or one that nobody has heard of
    zone = slam_store.ATHENS
  return now.replace(tzinfo=UTC).astimezone(zone)


def hears_the_club(phone):
  """Whether a device hears from the club that a match is on. phone: its id. Somebody from a
  player's team (teams.py) hears only of that player."""
  sub_db = model.PushSubscription.get_by_id(phone)
  user_db = sub_db.user_key.get() if sub_db else None
  return bool(user_db and user_db.active and not user_db.outsider)


def ring(follower_db, says, tag, ttl=LASTS, session=None):
  """On one device. says(): the title, the text and the address, in its language. Returns
  whether it took it."""
  with push.in_lang(follower_db):
    title, body, url = says()
  who = 'tv-%s' % follower_db.key.id()[:8]
  return push.deliver([follower_db], who, title, body, url, tag, ttl, again=True, session=session)


def of_members(follower_dbs, members):
  """Which of these devices, by their ids, hear it from the club. members: the keys of everybody
  that it tells."""
  keys = [ndb.Key(model.PushSubscription, db.key.id()) for db in follower_dbs if members]
  return {db.key.id() for db in ndb.get_multi(keys) if db and db.user_key in members}


def in_it(live_db):
  """The keys of the two who play, whoever opened the match and the umpire: they are there."""
  return {*live_db.player_keys, live_db.user_key, live_db.umpire_key} - {None}


def tell_of_match(live_db, says, *names, members=(), of_idol=None):
  """Whoever follows one of these hears something about a match, unless they watch it. members:
  the keys of those who hear it from the club, on every device that they have there. of_idol(): how
  to say it to whoever is a fan of one of the two. Returns the ids of the devices that took it."""
  follower_dbs = followers(*names)
  if not follower_dbs:
    return []
  told = of_members(follower_dbs, members)
  here, asked, heard = audience.of_match(live_db), MATCH % live_db.ref, []
  with requests.Session() as session:
    for follower_db in follower_dbs:
      # They know that it is on, unless they have asked to hear of this one.
      knows = follower_db.user_key in in_it(live_db) and asked not in follower_db.follows
      if follower_db.key.id() in told or follower_db.seat in here or knows:
        continue
      idol_db = fans.idol_of(*fan_of(follower_db)) if of_idol else None
      mine = of_idol if idol_db and idol_db.key in live_db.player_keys else says
      if ring(follower_db, mine, 'live-%s' % live_db.ref, session=session):
        heard.append(follower_db.key.id())
  return heard


###############################################################################
# How a match ended is told once
###############################################################################
def heard_the_end(live_db, phones):
  """These devices know it. The club tells it as well, some minutes later (push.club_match())."""
  if phones:
    memcache.set('tv:end:%s' % live_db.key.id(), phones, time=24 * 3600)


def who_heard_the_end(match_db):
  return memcache.get('tv:end:%s' % match_db.live_key.id()) or [] if match_db.live_key else []


def tell_the_result(match_db, says, members=()):
  """The fans of the tennis hear what came of a match, live or not, and the club has told those
  of its members."""
  follower_dbs = followers(RESULTS)
  told = {*who_heard_the_end(match_db), *of_members(follower_dbs, members)}
  with requests.Session() as session:
    for follower_db in follower_dbs:
      if follower_db.key.id() not in told:
        ring(follower_db, says, 'club-match-%s' % match_db.key.id(), push.TTL, session)
