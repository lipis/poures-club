"""The Bulldogs: the ones of us who are regulars at the same pub (Lipis, 2026-12-30: "we're
regulars there, and friends of the bar. Special connection. We always celebrating stuff
there, beers, meetings, summits, whatever. It's so they have a special dedicated thing").

1. An evening is a get-together there, one a day at most. One tap on a day is all it takes:
   whoever is first calls it, the next ones are in. Nobody is asked, not even whoever runs
   the club.
2. It needs no reason. The site has one: somebody's birthday, somebody's birthday as a dog, or
   else that it's a Thursday. Whoever wants to says what it is (WHAT) and why. A dog has seven
   birthdays a year, and so does each of us: our own and every seventh of a year after it
   (worlds.DOG_DAYS). They come out of the day and the month alone, so they give no age away.
3. The others hear of it after QUIET, so a slip is never news. Whoever is in hears it when
   the hour changes, and when it's off or back on (bulldogs_notify.py).
4. The tap that puts somebody in takes them out too. An evening with nobody in it isn't one,
   so when the last one leaves it is gone.
5. The night belongs to the day before: until SMALL_HOURS tonight is still last night, and
   its evening is still on. Till then any member changes its hour, what it is and why.
6. Whoever called it and whoever runs the club call it off, and can take that back. From its
   start on they also say who is there, and whoever is there writes on the back of its beer
   mat what was said or decided.
7. For LATE after it, whoever forgot says that they were there too. After that only the two
   of rule 6 put it right.
8. Everybody has a glass on the shelf. It is as full as the LAST evenings saw them.
9. The same people have a smaller door on the right, with food (Lipis, 2026-12-31: "actually
   not restaurant, but they have a really good food for burgers and brunch and lunch"). A meal
   there is one more page in the book, one a day at most, with a pub that day or without one.
   All of the above goes for it too, but for the shelf, which is for beers. It takes a tap and
   no question: it is an hour before the beers, or else when it was the last time, and that
   hour says what it is (MEALS). Coffee, brunch and a workspace for whoever brings a laptop are
   at the same door, each with a tap and a page of its own, so a day can have all of them
   (DOORS). They don't go by the beers, but only by the last time. Brunch is breakfast and the
   meal after it, so there is no other name until the burgers.
   Nobody says how long they stay. All of a day is on the page until it ends, and what has
   started goes gray, the sooner the more there is after it (faded).
10. The pub has a drink of ours, with one of us in its name. Whoever runs the club types what
   it's called and, as soon as somebody tells us, what's in it. It is on a poster there, and
   whoever has their name in it has that on the shelf in the place of a beer.
11. The evenings take us up, level by level, "until you graduate and become local to know
   everyone" (Lipis, 2026-12-31). LEVELS has how many each one takes. The last of them, the
   local, has also been there at least once with everybody who comes these days. Nobody gives
   anybody a level: they are read out of the evenings, from the first one on, so whoever has
   graduated stays a local, however many new faces come after that. Above the local is the god
   of the Bulldogs, and no evening leads there: it is whoever has their name in our drink. A meal
   takes nobody up: as on the shelf, it is the beers that count.
12. All of it is for the members, and for the admins who see everything. Where the pub is
   too: whoever runs the club types that in its room, and it is nowhere in the code, and
   nor is the drink, or the food with what they cook. The rest of us, founders or not, find
   the front of the two (control/bulldog.py).
13. Some of us have a night of their own every week, and a group for it: packs.py.
14. What isn't for all of us is a last-minute one, by invitation: meetups.py. That one even rule
    12 doesn't open."""

import collections
from datetime import datetime
from datetime import time
from datetime import timedelta
import re
import urllib.parse
import uuid

from google.appengine.ext import ndb

import clubs
import greek
import i18n
from i18n import gettext as _
import meetings
import model
import slam_store
import util
import worlds

CLUB = clubs.BULLDOGS
OPENS = time(21, 0)  # the hour of the first one. The next ones learn theirs from it (usual).
EVENING = time(18, 0)  # before that it is today and not tonight
LAST_HOUR = time(23, 30)  # the latest that one of them starts
WEEK = 7  # the days that are one tap away
AHEAD = 366  # and how far the form goes, in days
STILL_ON = timedelta(hours=6)
SMALL_HOURS = slam_store.SMALL_HOURS
QUIET = timedelta(minutes=2)
LATE = timedelta(days=7)
LAST = 10

# The evenings that each level takes: one more than what the level before it took. The last one
# also takes knowing everyone.
LEVELS = (0, 1, 3, 6, 10)
LOCAL = len(LEVELS)
GOD = LOCAL + 1

# What it can be, (key, name). The first one is what we do when nobody says.
BEERS, PARTY, MEETING, SUMMIT = 'beers', 'party', 'meeting', 'summit'
WHAT = ((BEERS, 'Μπίρες'), (PARTY, 'Γιορτή'), (MEETING, 'Meeting'), (SUMMIT, 'Summit'))
BONE = 'bone'  # the beer mat of somebody's birthday as a dog
# And next door, by the hour that it starts: (key, name, until).
BRUNCH, BURGER = 'brunch', 'burger'
MEALS = (
  (BRUNCH, 'Brunch', time(18, 0)),
  (BURGER, 'Burger', None),
)
# What a tap is for, which is also what the form calls it and the end of the id of its page. The
# beers have no end.
PUB, FOOD, COFFEE, WORK = '', 'food', 'coffee', 'work'
DOORS = (PUB, FOOD, COFFEE, BRUNCH, WORK)
MEAL = timedelta(hours=3)  # how long it's news, the rest of them too
FADES = timedelta(hours=4)  # until it is all gray on the page
BEFORE_BEERS = timedelta(hours=1)
# The hour of the first one: at the weekend, and on the other days.
FIRST = {
  FOOD: (time(20, 0), time(20, 0)),
  COFFEE: (time(11, 0), time(17, 0)),
  BRUNCH: (time(12, 0), time(12, 0)),
  WORK: (time(12, 0), time(10, 0)),
}
WHY = 60  # letters
NOTE = 120
DRINK = 60
RECIPE = 400
DOOR = 60  # the name over the small door
MENU = 6000

to_local = slam_store.to_local
to_utc = slam_store.to_utc

# A regular and their glass: came is how many of the last evenings they were at, of how many.
Glass = collections.namedtuple('Glass', 'user came of')
# How far somebody has come. came: all the evenings they were at, without the meals. since: the
# day that they graduated, None before that. strangers: whoever comes these days and has never been
# there on the same evening.
Standing = collections.namedtuple('Standing', 'user level came since strangers')
# Where it all happens. url: on Google Maps.
Pub = collections.namedtuple('Pub', 'name url')
# Our own drink there. of: whoever of us has their name in it, None when it's nobody's.
# inside: what's in it, one by one. Nothing for as long as we don't know.
Drink = collections.namedtuple('Drink', 'name of inside')
# What they cook next door. name: over its door, '' until somebody has typed it. groups: [(what
# they are, [dish])]. links: where that is from, and day: when it was like that. text: all of it,
# as it is typed.
Menu = collections.namedtuple('Menu', 'name groups links day text')


###############################################################################
# Who may do what
###############################################################################
def is_member(user_db):
  return meetings.is_member(user_db, CLUB)


def can_see(user_db):
  return bool(user_db and user_db.active) and bool(user_db.admin or is_member(user_db))


def runs(user_db):
  """Whoever runs the club, and the admins. A founder too, but only one of us."""
  return can_see(user_db) and meetings.runs(user_db, CLUB)


def lasts(evening_db):
  """For how long after its start it is happening now."""
  return STILL_ON if is_beers(evening_db) else MEAL


def is_coming(evening_db, now):
  """Ahead of us, or of this day and its night, however long that gets."""
  return day_of(evening_db) >= tonight(now)


def is_news(evening_db, now):
  """Whether somebody who isn't on the page still wants to hear of it. Next door that is over
  sooner than at the pub."""
  return is_coming(evening_db, now) and (is_beers(evening_db) or now < evening_db.starts_at + MEAL)


def faded(evening_db, evening_dbs, now):
  """How far behind us it is, from 0 to 1. We only say when one starts and never until when, so
  it fades from then on, and it's all gray once the next one of that day has started."""
  if not has_started(evening_db, now):
    return 0
  day, start = day_of(evening_db), evening_db.starts_at
  if any(start < db.starts_at <= now and day_of(db) == day for db in evening_dbs):
    return 1
  return round(min(1, (now - start) / FADES), 2)


def has_started(evening_db, now):
  return evening_db.starts_at <= now


def can_answer(user_db, evening_db, now):
  """In or out of one that is to come, or that was a few days ago. An old one that somebody
  has just put up is as good as from yesterday."""
  until = max(evening_db.starts_at, evening_db.created or now) + LATE
  return is_member(user_db) and now <= until


def can_fix(user_db, evening_db):
  """Whoever called it, whoever runs the club and the admins."""
  return runs(user_db) or (can_see(user_db) and evening_db.user_key == user_db.key)


def can_change(user_db, evening_db, now):
  """Its hour, what it is and why."""
  if is_coming(evening_db, now):
    return can_see(user_db)
  return can_fix(user_db, evening_db)


def can_tick(user_db, evening_db, now):
  """Who is there, or was."""
  return has_started(evening_db, now) and can_fix(user_db, evening_db)


def can_write(user_db, evening_db, now):
  """On the back of its beer mat."""
  if not has_started(evening_db, now):
    return False
  return can_fix(user_db, evening_db) or (
    is_member(user_db) and user_db.key in evening_db.going_keys
  )


###############################################################################
# The book of the evenings
###############################################################################
def page_of(day, door=PUB):
  """The name of a page: 2027-01-08 for the beers, and 2027-01-08-food for a meal."""
  return day.isoformat() + (door and '-' + door)


def key_of(day, door=PUB):
  return ndb.Key(model.Evening, page_of(day, door))


def read_page(text):
  """(day, door) of the name of a page. A ValueError when it isn't one."""
  door = next((door for door in DOORS if door and text.endswith('-' + door)), PUB)
  return datetime.strptime(text.removesuffix('-' + door), '%Y-%m-%d').date(), door


def day_of(evening_db):
  return read_page(evening_db.key.id())[0]


def door_of(evening_db):
  return read_page(evening_db.key.id())[1]


def is_beers(evening_db):
  return door_of(evening_db) == PUB


class Book:
  """Where they are kept: a page a day for each of DOORS. A page that was called off
  is still in it, for whoever takes that back."""

  def get(self, day, door=PUB):
    return key_of(day, door).get(use_cache=False)

  def put(self, evening_db):
    evening_db.put()

  def drop(self, evening_db):
    evening_db.key.delete()

  def all(self):
    return model.Evening.query().fetch()

  def packs(self):
    """The groups with a night of their own (packs.py)."""
    return model.Pack.query().fetch()

  def pack(self, pack_id):
    return model.Pack.get_by_id(pack_id, use_cache=False)

  def put_pack(self, pack_db):
    pack_db.put()

  def meetups(self, now):
    """The last-minute ones (meetups.py), without those of long ago."""
    return model.Meetup.query(model.Meetup.starts_at > now - timedelta(days=2)).fetch()

  def meetup(self, meetup_id):
    return model.Meetup.get_by_id(meetup_id, use_cache=False)

  def put_meetup(self, meetup_db):
    meetup_db.put()

  def write(self, fn):
    """All that fn does, or nothing. Two of them never write over each other."""
    return ndb.transaction(fn)


def everything(book):
  """The ones that are on or were. They are one a week or so: sorted in Python."""
  return [evening_db for evening_db in book.all() if not evening_db.off_key]


def get(book, day, door=PUB):
  """The evening of a day, or what there is at another door. None if there is none."""
  evening_db = book.get(day, door)
  return evening_db if evening_db and not evening_db.off_key else None


def next_up(now, heard=False):
  """The one that is on or comes next, None when nobody has said anything. On a day with more
  of them it is the one that we haven't gone to yet, and by the end the last one. heard: only one
  that the others know of by now."""
  recent = model.Evening.query(model.Evening.starts_at > now - timedelta(days=2))
  ahead = [db for db in coming(recent, now) if not db.off_key and is_news(db, now)]
  if heard:
    ahead = [db for db in ahead if now >= (db.created or now) + QUIET]
  that_day = [db for db in ahead if day_of(db) == day_of(ahead[0])]
  later = [db for db in that_day if not has_started(db, now)]
  return next(iter(later or that_day[-1:]), None)


def coming(evening_dbs, now):
  """The next one first."""
  return sorted((db for db in evening_dbs if is_coming(db, now)), key=lambda db: db.starts_at)


def older(evening_dbs, now):
  """The last one first."""
  found = (db for db in evening_dbs if not is_coming(db, now))
  return sorted(found, key=lambda db: db.starts_at, reverse=True)


def members():
  return [user_db for user_db in model.User.query(model.User.clubs == CLUB) if user_db.active]


def admins():
  """They see everything, so they are in there too."""
  found = model.User.query(model.User.admin == True)  # noqa: E712
  return [user_db for user_db in found if user_db.active]


###############################################################################
# Calling one, in and out
###############################################################################
def tonight(now):
  """The day whose evening it is."""
  return to_local(now - SMALL_HOURS).date()


def usual(evening_dbs, day):
  """The hour that one starts, when nobody says: that of the last one on the same day of the
  week, or else the one that most of the last ones had."""
  beers = [db for db in evening_dbs if is_beers(db)]
  last = sorted(beers, key=lambda db: db.starts_at, reverse=True)
  hours = [to_local(db.starts_at).time() for db in last[:LAST]]
  same = [db for db in last if day_of(db).weekday() == day.weekday()]
  if same:
    return to_local(same[0].starts_at).time()
  return max(hours, key=hours.count, default=OPENS)


def mealtime(evening_dbs, day, door):
  """And the hour of anything else: that of the last one of the same door on the same day of the
  week. Food is before the beers, when there are any that day."""
  beers = next((db for db in evening_dbs if day_of(db) == day and is_beers(db)), None)
  if beers and door == FOOD:
    return to_local(beers.starts_at - BEFORE_BEERS).time()
  same = [db for db in evening_dbs if door_of(db) == door and day_of(db).weekday() == day.weekday()]
  if same:
    return to_local(max(db.starts_at for db in same)).time()
  weekend, other = FIRST[door]
  return weekend if day.weekday() >= 5 else other


def start_of(day, at, now):
  """When the evening of a day starts (UTC). Later than that on the day itself, somebody is
  there already: it is on since the last half hour."""
  start = datetime.combine(day, at)
  local = to_local(now).replace(tzinfo=None)
  if day == tonight(now) and start < local:
    half = local.replace(minute=local.minute // 30 * 30, second=0, microsecond=0)
    start = max(start, min(half, datetime.combine(day, LAST_HOUR)))
  return to_utc(start)


def come(book, day, user_db, start, now, what='', why='', door=PUB, packs=()):
  """They are in, and the first one calls it with these. packs: the keys of their groups that
  have this day, so it is a night of theirs too. Returns (the evening, whether they
  called it), or (None, False) when it's too late for that one."""

  def fn():
    evening_db = get(book, day, door)
    if not evening_db:
      evening_db = model.Evening(
        key=key_of(day, door),
        user_key=user_db.key,
        starts_at=start,
        what=what,
        why=why,
        going_keys=[user_db.key],
        pack_keys=list(packs),
        created=now,
      )
      book.put(evening_db)
      return evening_db, True
    if user_db.key not in evening_db.going_keys:
      if not can_answer(user_db, evening_db, now):
        return None, False
      evening_db.going_keys.append(user_db.key)
      evening_db.pack_keys += [key for key in packs if key not in evening_db.pack_keys]
      book.put(evening_db)
    return evening_db, False

  return book.write(fn)


def leave(book, day, user_db, now, door=PUB):
  """They are out. The last one takes the evening with them."""

  def fn():
    evening_db = get(book, day, door)
    if not evening_db or user_db.key not in evening_db.going_keys:
      return
    if not can_answer(user_db, evening_db, now):
      return
    evening_db.going_keys.remove(user_db.key)
    if evening_db.going_keys:
      book.put(evening_db)
    else:
      book.drop(evening_db)

  book.write(fn)


def change(book, day, values, came=(), missed=(), door=PUB):
  """The form: what it says now takes the place of what was there. came and missed: the keys
  of whoever they have ticked and unticked. Somebody always stays. Returns (the evening, the
  start it had), (None, None) when it is gone."""

  def fn():
    evening_db = get(book, day, door)
    if not evening_db:
      return None, None
    started_at = evening_db.starts_at
    evening_db.populate(**values)
    keys = [key for key in evening_db.going_keys if key not in missed]
    keys += [key for key in came if key not in keys]
    evening_db.going_keys = keys or evening_db.going_keys
    book.put(evening_db)
    return evening_db, started_at

  return book.write(fn)


def call_off(book, day, user_db, now, door=PUB):
  """It isn't there any more, until they take that back. Returns the evening, None if it was
  gone already."""

  def fn():
    evening_db = get(book, day, door)
    if evening_db:
      evening_db.populate(off_key=user_db.key, off_at=now)
      book.put(evening_db)
    return evening_db

  return book.write(fn)


def back_on(book, day, user_db, now, door=PUB):
  """The Undo of that, for whoever did it. Returns (the evening, whether the others have heard
  by now that it was off), (None, False) when there is nothing to bring back."""

  def fn():
    evening_db = book.get(day, door)
    if not evening_db or evening_db.off_key != user_db.key:
      return None, False
    heard = bool(evening_db.off_at) and now >= evening_db.off_at + QUIET
    evening_db.populate(off_key=None, off_at=None)
    book.put(evening_db)
    return evening_db, heard

  return book.write(fn)


def move(kept_key, gone_keys):
  """The accounts that were merged into another one: it was them all along."""
  gone, moved = set(gone_keys), []
  for evening_db in model.Evening.query():
    if evening_db.user_key in gone or gone.intersection(evening_db.going_keys):
      keys = [kept_key if key in gone else key for key in evening_db.going_keys]
      evening_db.going_keys = list(dict.fromkeys(keys))
      if evening_db.user_key in gone:
        evening_db.user_key = kept_key
      moved.append(evening_db)
  ndb.put_multi(moved)


###############################################################################
# What the page makes of them
###############################################################################
def birthdays_on(day, member_dbs):
  """Whoever of us has one that day."""
  return [db for db in member_dbs if db.birthday and db.next_birthday(day) == day]


def dog_birthdays_on(day, member_dbs):
  """Whoever has one as a dog that day. On our real one we are people."""
  since = [day - timedelta(days=days) for days in worlds.DOG_DAYS[1:]]
  return [db for db in member_dbs if any(birthdays_on(one, [db]) for one in since)]


def said(evening_db, hush=False):
  """What they have said about it: (what, why, note). hush: for whoever doesn't hear of the
  summits, so one that was about them is an evening like the rest."""
  if hush and evening_db.what == SUMMIT:
    return '', '', ''
  return evening_db.what, evening_db.why, evening_db.note


def meal_of(evening_db):
  """(key, name) of anything but the beers. The hour of a meal says what it is."""
  door, at = door_of(evening_db), to_local(evening_db.starts_at).time()
  if door == COFFEE:
    return COFFEE, 'Καφές'
  if door == WORK:
    return WORK, 'Workspace'
  # However late they have brunch, it is no burger.
  return next((key, name) for key, name, until in MEALS if not until or at < until or key == door)


def kind_of(evening_db, member_dbs, hush=False):
  """What it is. When nobody has said: a party on somebody's birthday, or else beers."""
  if not is_beers(evening_db):
    return meal_of(evening_db)[0]
  what = said(evening_db, hush)[0]
  if what:
    return what
  return PARTY if birthdays_on(day_of(evening_db), member_dbs) else BEERS


def label(evening_db, member_dbs, now, hush=False):
  """(its beer mat, why we go). The reason is in their words, or else in ours and in the
  language of whoever reads it. The mat is that of what it is, or BONE when the reason is
  somebody's birthday as a dog."""
  why, mat = said(evening_db, hush)[1], kind_of(evening_db, member_dbs, hush)
  if why:
    return mat, why
  if not is_beers(evening_db):
    return mat, _(meal_of(evening_db)[1])
  day, coming = day_of(evening_db), is_coming(evening_db, now)
  if mat in (BEERS, PARTY):
    born = birthdays_on(day, member_dbs)
    if born:
      return mat, _('Γενέθλια: {names}', names=util.names_of(born))
    # Once it's over it takes a dog that was there, or whoever joins the club would find their
    # name on the beer mats of old.
    there = set(evening_db.going_keys)
    dogs = dog_birthdays_on(day, [db for db in member_dbs if coming or db.key in there])
    if dogs:
      return BONE, _('Σκυλίσια γενέθλια: {names}', names=util.names_of(dogs))
  if mat != BEERS:
    return mat, _(dict(WHAT)[mat])
  weekday = i18n.WEEKDAYS[i18n.get_lang()][day.weekday()]
  if coming:
    return mat, _('Επειδή είναι {weekday}', weekday=weekday)
  return mat, _('Επειδή ήταν {weekday}', weekday=weekday)


def reason(evening_db, member_dbs, now, hush=False):
  """Why we go."""
  return label(evening_db, member_dbs, now, hush)[1]


def short_day(day):
  """Fri, as the blackboard has it."""
  return i18n.WEEKDAYS_SHORT[i18n.get_lang()][day.weekday()]


def day_text(day, now):
  """A day of the week ahead, at the start of a line: Tonight, Tomorrow, Friday."""
  away = (day - tonight(now)).days
  if away < 2:
    return _('Αύριο') if away else _('Απόψε')
  return i18n.WEEKDAYS[i18n.get_lang()][day.weekday()].capitalize()


def when_text(evening_db, now):
  """The day, as somebody would say it: tonight, tomorrow, Friday 8 January."""
  day, first = day_of(evening_db), tonight(now)
  if evening_db.starts_at <= now < evening_db.starts_at + lasts(evening_db):
    return _('Τώρα')
  if day == first:
    return _('Απόψε') if to_local(evening_db.starts_at).time() >= EVENING else _('Σήμερα')
  if day == first + timedelta(days=1):
    return _('Αύριο')
  return i18n.format_date(day, 'weekday' if day.year == first.year or day > first else 'full')


def shelf(member_dbs, older_dbs):
  """A glass for everybody, in the order of the club: whoever runs it, the founders, the rest,
  and among them the fullest first."""
  last = [db for db in older_dbs if is_beers(db)][:LAST]
  came = {
    user_db.key: sum(user_db.key in evening_db.going_keys for evening_db in last)
    for user_db in member_dbs
  }
  order = clubs.member_order(member_dbs, CLUB, rank=lambda db: -came[db.key])
  return [Glass(user_db, came[user_db.key], len(last)) for user_db in order]


def standings(member_dbs, older_dbs, god_db=None):
  """Where each of us stands, in the order of the club and the ones who came most first. god_db:
  whoever has their name in our drink, who can be an admin that isn't a regular."""
  ours = {user_db.key for user_db in member_dbs}
  came, knows, since = collections.Counter(), collections.defaultdict(set), {}
  last, regulars = [], set()
  for evening_db in reversed([db for db in older_dbs if is_beers(db)]):
    there = ours.intersection(evening_db.going_keys)
    last = [*last, there][-LAST:]
    regulars = set().union(*last)  # whoever came to one of those
    came.update(there)
    for key in there:
      knows[key] |= there
      if came[key] >= LEVELS[-1] and regulars <= knows[key]:
        since.setdefault(key, day_of(evening_db))

  def stand(user_db):
    key = user_db.key
    level = LOCAL if key in since else sum(came[key] >= takes for takes in LEVELS[:-1])
    if god_db and key == god_db.key:
      level = GOD
    strangers = [db for db in member_dbs if db.key in regulars - knows[key] - {key}]
    return Standing(user_db, level, came[key], since.get(key), strangers)

  people = {user_db.key: user_db for user_db in (*member_dbs, god_db) if user_db}
  order = clubs.member_order(people.values(), CLUB, rank=lambda db: -came[db.key])
  return [stand(user_db) for user_db in order]


def pub(text=None):
  """The pub, None until somebody has typed it: its name, a comma and where it is."""
  text = model.Config.get_master_db().bulldogs_pub if text is None else text
  if not text:
    return None
  url = 'https://www.google.com/maps/search/?api=1&query=' + urllib.parse.quote_plus(text)
  return Pub(text.split(',')[0].strip(), url)


POSTER_SIZES = 'full', 'small'  # of the poster: to look at, and for the page


def poster():
  """What hangs at the top of the page: {'version', 'width', 'height'}, None without one."""
  return model.Config.get_master_db().bulldogs_poster or None


def hang(full, small, size):
  """In the place of the one before. full, small: its JPEGs. size: of the full one, in pixels."""
  version = uuid.uuid4().hex
  # The pictures first: one that hangs can always be shown.
  images = zip(poster_keys(version), (full, small), strict=True)
  ndb.put_multi([model.BulldogsPoster(key=key, data=data) for key, data in images])
  _swap_poster({'version': version, 'width': size[0], 'height': size[1]})


def take_down():
  _swap_poster({})


def _swap_poster(one):
  config_db = model.Config.get_master_db()
  before, config_db.bulldogs_poster = config_db.bulldogs_poster, one
  config_db.put()
  if before:
    ndb.delete_multi(poster_keys(before['version']))


def poster_keys(version):
  return [ndb.Key(model.BulldogsPoster, '%s-%s' % (version, size)) for size in POSTER_SIZES]


def poster_image(version, size):
  """The JPEG of the one that hangs there, None for any other."""
  one = poster()
  if not one or one['version'] != version:
    return None
  image_db = model.BulldogsPoster.get_by_id('%s-%s' % (version, size))
  return image_db and image_db.data


def drink(member_dbs, name=None, recipe=''):
  """Our own drink there, None until somebody has typed what it's called. What's in it is a line
  each, or all in one with commas. It can have the name of an admin who isn't a regular in it."""
  if name is None:
    config_db = model.Config.get_master_db()
    name, recipe = config_db.bulldogs_drink, config_db.bulldogs_recipe
  if not name:
    return None
  of = named_in(name, member_dbs) or named_in(name, admins())
  parts = recipe.splitlines() if '\n' in recipe else recipe.split(',')
  return Drink(name, of, [part.strip() for part in parts if part.strip()])


def named_in(text, member_dbs):
  """Whoever of us has their name in it, however each of the two is written: Λάικα is Laika."""
  words = greek.sounds(text)
  for user_db in member_dbs:
    name = greek.sounds(user_db.nickname)
    if name and name <= words:
      return user_db
  return None


###############################################################################
# The door on the right
###############################################################################
def menu(name=None, text='', day=None):
  """What they cook next door, as whoever runs the club has typed it: a group of dishes, an empty
  line, the next one. The first line of a group is what they are, and a line that is a link says
  where they are from. None until there is something."""
  if name is None:
    config_db = model.Config.get_master_db()
    name, text = config_db.bulldogs_food, config_db.bulldogs_menu
    day = config_db.bulldogs_menu_day
  if not name and not text:
    return None
  groups = []
  for block in re.split(r'\n\s*\n', text.strip()):
    lines = [line.strip() for line in block.splitlines()]
    lines = [line for line in lines if line and not is_link(line)]
    if lines[1:]:
      groups.append((lines[0], lines[1:]))
  links = dict.fromkeys(line.strip() for line in text.splitlines() if is_link(line.strip()))
  return Menu(name, groups, list(links), day, text)


def is_link(line):
  return line.startswith(('https://', 'http://'))


def on_two_lines(name):
  """A name for a board that is higher than the one over the pub: cut where its two lines come
  out most alike."""
  words = name.split()
  cuts = [(' '.join(words[:n]), ' '.join(words[n:])) for n in range(1, len(words))]
  return min(cuts, key=lambda lines: max(map(len, lines)), default=(name, ''))
