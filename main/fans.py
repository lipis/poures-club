"""The Poures Fan Club (Lipis, 2026-12-31: "introduce poures fun club", "so people could join so
they get special treatment for tennis", "we have sections even for fans"). Its pages are in
control/fan.py.

One tap and they are in, with an account or without one, and nobody has to say yes. A fan is no
member of anything and never on the ranking. Each has a number, in the order they came, and it is
theirs for good (the 27th: "we're gonna start collecting fans"). Their browser remembers it in a
signed cookie, and their account once they sign in: keep().

It has sections, each behind a gate with a number of its own, as in a stadium, and somebody can be
in more than one of them:
- Gate 40, the tennis: 40 as in 40–0. Whoever watches a live match comes in through it.
- Gate 42, whatever our watches write down, the runs, the rides and the mountains ("fans of
  garmin"): 42 as the kilometres of a marathon.

Whoever is in the clubs that a section looks at isn't a fan of it, but one of those that the fans
come to see: is_inside(). Once they leave the club they are in their old seat again.

What a fan gets for it:
- The set in the header is never empty (control/tv_header.py). With no match on, it has the last
  result, or the last record.
- Their phone rings when a match begins and when it has a result, or when somebody breaks a record
  (tv_follows.py). They turn that on by themselves.
- Those of the tennis start with more of the free chips (chips.py), have the countdown to the next
  draw, and with an account but no club the site opens on the ranking for them (club_home.py).
- A scarf, on their card and in the stand.
- An idol: one of those that they came to see, whoever they pick. The page of that one has the stand
  with all that came for them (bit/fan_bench.html), and that is also a way in.

Who they are is only for the members, as with whoever watches a match, and everybody else reads how
many they are."""

import collections
from datetime import datetime

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb
import itsdangerous

import clubs
import live_store
import model
import slam_store

COOKIE = 'fan'
DAYS = 400  # as long as browsers keep a cookie
COUNTS = 'fans:counts'

TENNIS, GARMIN = clubs.TENNIS, 'garmin'

# gate: its number. name: what they are fans of, on their card. clubs: the ones that it looks at.
Section = collections.namedtuple('Section', 'key gate name clubs')

SECTIONS = (
  Section(TENNIS, 40, 'Tennis', (clubs.TENNIS,)),
  Section(GARMIN, 42, 'Garmin', clubs.GARMIN),
)


def section_of(key):
  return next((section for section in SECTIONS if section.key == key), None)


###############################################################################
# Who they are
###############################################################################
def _signer():
  return itsdangerous.URLSafeSerializer(flask.current_app.secret_key, salt=COOKIE)


def of_browser():
  """The fan this browser remembers."""
  try:
    number = _signer().loads(flask.request.cookies.get(COOKIE) or '')
  except itsdangerous.BadData:
    return None
  return model.Fan.get_by_id(number) if isinstance(number, int) else None


def remember(response, fan_db):
  response.set_cookie(
    COOKIE,
    _signer().dumps(fan_db.number),
    max_age=DAYS * 24 * 3600,
    httponly=True,
    samesite='Lax',
    secure=flask.request.is_secure,
  )


def of_account(user_db):
  return model.Fan.get_by_id(user_db.fan) if user_db and user_db.fan else None


def find(user_db):
  """The fan on this side of the screen: by account, then by what the browser remembers, unless
  that one is somebody else's by now."""
  if user_db and user_db.fan:
    return of_account(user_db)
  fan_db = of_browser()
  if user_db and fan_db and fan_db.user_key not in (None, user_db.key):
    return None
  return fan_db


def of_seat(user_db, seat):
  """The same for a device that isn't here now, by what the TV knows of it (audience.who_asks())."""
  if user_db:
    return of_account(user_db)
  return model.Fan.get_by_id(int(seat[1:])) if seat.startswith('f') else None


def is_inside(user_db, section):
  """They are in one of the clubs that these fans come to see."""
  return bool(user_db) and not set(section.clubs).isdisjoint(user_db.club_tags_keys())


def days_of(fan_db):
  """{section: the day that they came in, or None once they have left}."""
  if fan_db.joined is None:
    return {TENNIS: slam_store.local_date(fan_db.created).isoformat()}
  return fan_db.joined


def sections_of(user_db, fan_db):
  """The sections that this fan is in now."""
  days = days_of(fan_db) if fan_db else {}
  return [one for one in SECTIONS if days.get(one.key) and not is_inside(user_db, one)]


def in_section(user_db, key):
  """Whoever is looking, as a fan of this section, or None."""
  fan_db = find(user_db)
  return fan_db if section_of(key) in sections_of(user_db, fan_db) else None


def idol_of(user_db, fan_db):
  """Whoever this fan came for, as long as both are still where they were: the one in the club, and
  the other in the section that looks at it. Or None."""
  idol_db = fan_db.idol.get() if fan_db and fan_db.idol else None
  mine = sections_of(user_db, fan_db)
  return idol_db if any(is_inside(idol_db, section) for section in mine) else None


def label(user_db, fan_db):
  """'Tennis & Garmin fan No. 7', or '' for whoever is in no section."""
  mine = sections_of(user_db, fan_db)
  names = ' & '.join(section.name for section in mine)
  return '%s fan No. %d' % (names, fan_db.number) if mine else ''


###############################################################################
# Coming in, and leaving
###############################################################################
def _today():
  return slam_store.today().isoformat()


def _give(fan_db, user_db):
  """The number is of this account from now on. The caller saves both."""
  fan_db.user_key = user_db.key
  user_db.fan = fan_db.number


def _of(user_db):
  """Theirs, or a new one."""
  fan_db = find(user_db) or live_store.put_next(model.Fan, joined={})
  if user_db and not fan_db.user_key:
    _give(fan_db, user_db)
    user_db.put()
  fan_db.seen = datetime.utcnow()
  return fan_db


def join(user_db, section, idol_db=None):
  """Through its gate, and for one of those behind it if they have picked one. Another tap changes
  nothing."""
  fan_db = _of(user_db)
  days = days_of(fan_db)
  fan_db.joined = {**days, section.key: days.get(section.key) or _today()}
  if idol_db:
    fan_db.idol = idol_db.key
  fan_db.put()
  memcache.delete(COUNTS)
  return fan_db


def leave(user_db, section):
  """Out again. The number stays theirs, for when they come back."""
  fan_db = find(user_db)
  if fan_db:
    fan_db.joined = {**days_of(fan_db), section.key: None}
    fan_db.put()
    memcache.delete(COUNTS)
  return fan_db


def unpick(user_db):
  """They are here for nobody in particular any more, and stay where they are."""
  fan_db = find(user_db)
  if fan_db:
    fan_db.idol = None
    fan_db.put()
  return fan_db


def watches(user_db, live_db):
  """The fan who watches this match, a new one if it is their first time. None for the Tennis
  club's own people, in a demo and off the tour. A match that is over makes no new fans: the ticket is for
  whoever was there. It brings back nobody who has left."""
  if not live_db.counts or (user_db and user_db.is_player):
    return None
  is_on = live_db.status == 'on'
  if not is_on and not find(user_db):
    return None
  fan_db = _of(user_db)
  if is_on:
    fan_db.joined = {TENNIS: _today(), **days_of(fan_db)}
    if live_db.key.id() not in fan_db.matches:
      fan_db.matches = fan_db.matches + [live_db.key.id()]
    memcache.delete(COUNTS)
  fan_db.put()
  return fan_db


def keep(user_db):
  """They have just signed in: whatever this browser is a fan of is theirs from now on, on every
  phone. Whoever has a number already keeps that one. The caller saves the account."""
  fan_db = of_browser()
  if not fan_db or fan_db.user_key:
    return
  mine_db = of_account(user_db)
  if mine_db:
    came, before = days_of(fan_db), days_of(mine_db)
    days = {key: before.get(key) or came.get(key) for key in {**came, **before}}
    mine_db.joined, fan_db.joined = days, {}
    mine_db.idol = mine_db.idol or fan_db.idol
    ndb.put_multi([mine_db, fan_db])
  else:
    _give(fan_db, user_db)
    fan_db.put()
  memcache.delete(COUNTS)


###############################################################################
# All of them
###############################################################################
# A fan, with their account if they have one.
One = collections.namedtuple('One', 'fan user')


def everybody(*filters):
  """All that have ever had a number, in the order they came."""
  fan_dbs = sorted(model.Fan.query(*filters), key=lambda fan_db: fan_db.number)
  keys = [fan_db.user_key for fan_db in fan_dbs if fan_db.user_key]
  user_dbs = {user_db.key: user_db for user_db in ndb.get_multi(keys) if user_db}
  return [One(fan_db, user_dbs.get(fan_db.user_key)) for fan_db in fan_dbs]


def who_came_for(idol_db):
  """The fans that have picked them, in the order they came."""
  ones = everybody(model.Fan.idol == idol_db.key)
  return [one for one in ones if idol_of(one.user, one.fan)]


def in_stand(section, ones):
  """Those of everybody() who are in this section now."""
  return [one for one in ones if section in sections_of(one.user, one.fan)]


def counts():
  """{section: how many are in it}."""
  found = memcache.get(COUNTS)
  if found is None:
    ones = everybody()
    found = {section.key: len(in_stand(section, ones)) for section in SECTIONS}
    memcache.set(COUNTS, found, time=600)
  return found
