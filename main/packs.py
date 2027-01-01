"""The regular nights of the Bulldogs: different people have different days, and every group of
them has its own.

1. Any member starts a group: its name, the day of the week and the hour. It is always at our pub.
2. The others sign up with one tap and leave with another. Once the last one has left the group
   isn't there any more, and a tap brings it back.
3. Its night is the evening of that day, as any other one (bulldogs.py), so nobody has to come
   and it is on as soon as somebody says so. Then the rest of the group hears of it, and only
   they do (bulldogs_notify.py). Its reason is the name of the group. An evening is of every
   group with that day that has somebody in it, and it stays theirs when they change their day.
4. Everybody has an Elo for how regular they are: one for all the evenings at the pub, from the
   first one that they came to, and one in each group, from the day that they signed up. At every
   evening whoever came beats whoever didn't (scores). Nothing of it is saved: it is read out of
   the evenings, as the levels are, so it is right again when somebody puts one right.
5. Nobody runs a group, not even whoever started it. To change something somebody suggests it,
   one suggestion at a time, and the group votes for VOTE. A vote weighs as much as their Elo in
   that group. It changes by itself: once the votes that are missing can't matter any more, or at
   the end of the week if the yes weighs more than the no. The one who suggests it never decides
   on the spot, unless nobody else is in the group."""

import collections
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import bulldogs
import config
import model

NAME = 40  # letters
VOTE = timedelta(days=7)
FIELDS = ('name', 'weekday', 'at')  # what a suggestion can change

# What the votes weigh, and how many have voted of how many.
Votes = collections.namedtuple('Votes', 'yes no all voted crew')


###############################################################################
# Their nights
###############################################################################
def next_day(pack_db, now):
  """The day of their next night. Tonight is the next one until it's over."""
  first = bulldogs.tonight(now)
  return first + timedelta(days=(pack_db.weekday - first.weekday()) % 7)


def of_day(pack_dbs, day, user_db):
  """The groups of theirs that have that day."""
  return [db for db in pack_dbs if db.weekday == day.weekday() and user_db.key in db.crew_keys]


def who_hears(evening_db, pack_dbs):
  """The keys of whoever hears that it is on: those of its groups when it has the name of one,
  None when it's news for all of us."""
  ours = [db for db in pack_dbs if db.key in evening_db.pack_keys]
  if evening_db.why not in [db.name for db in ours]:
    return None
  return {key for db in ours for key in db.crew_keys}


def alive(pack_dbs):
  """The ones that somebody is in, through the week from Monday on."""
  found = [db for db in pack_dbs if db.crew_keys]
  return sorted(found, key=lambda db: (db.weekday, db.at, db.name))


###############################################################################
# How regular everybody is
###############################################################################
def scores(nights, since):
  """{key: Elo}. nights: [(day, the keys of whoever came)], the first one first. since: {key: the
  day that they count from}. At each one everybody plays everybody, for K_FACTOR in all: whoever
  came wins against whoever didn't, and the rest of them have no game."""
  elo = dict.fromkeys(since, float(config.START_ELO))
  for day, there in nights:
    players = [key for key, first in since.items() if first <= day]
    came = [key for key in players if key in there]
    missed = [key for key in players if key not in there]
    won = collections.Counter()
    for winner in came:
      for loser in missed:
        sure = 1 / (1 + 10 ** ((elo[loser] - elo[winner]) / 400))
        points = config.K_FACTOR * (1 - sure) / (len(players) - 1)
        won[winner] += points
        won[loser] -= points
    for key, points in won.items():
      elo[key] += points
  return {key: round(points) for key, points in elo.items()}


def nights_of(older_dbs, pack_db=None):
  """Their evenings, or all of them. older_dbs: as bulldogs.older() has them."""
  return [
    (bulldogs.day_of(db), {*db.going_keys})
    for db in reversed(older_dbs)
    if not bulldogs.is_food(db) and (not pack_db or pack_db.key in db.pack_keys)
  ]


def overall(older_dbs, member_dbs):
  """{key: Elo} of whoever of us has ever come."""
  nights, since = nights_of(older_dbs), {}
  ours = {user_db.key for user_db in member_dbs}
  for day, there in nights:
    for key in there & ours:
      since.setdefault(key, day)
  return scores(nights, since)


def in_pack(pack_db, older_dbs, member_dbs):
  """{key: Elo} of everybody in a group. Whoever has left the club isn't in there any more."""
  ours = {user_db.key for user_db in member_dbs}
  since = {key: day for key, day in joined(pack_db).items() if key in ours}
  return scores(nights_of(older_dbs, pack_db), since)


def joined(pack_db):
  return dict(zip(pack_db.crew_keys, pack_db.crew_since))


###############################################################################
# In the group and out of it
###############################################################################
def start(book, user_db, now, **values):
  pack_db = model.Pack(
    user_key=user_db.key,
    crew_keys=[user_db.key],
    crew_since=[bulldogs.tonight(now)],
    created=now,
    **values,
  )
  book.put_pack(pack_db)
  return pack_db


def change(book, pack_id, fn):
  """fn(the group), all of it or nothing. Returns (the group, what fn does), (None, None) when
  there is no such group."""

  def write():
    pack_db = book.pack(pack_id)
    if not pack_db:
      return None, None
    result = fn(pack_db)
    book.put_pack(pack_db)
    return pack_db, result

  return book.write(write)


def join(book, pack_id, user_db, now):
  def fn(pack_db):
    if user_db.key not in pack_db.crew_keys:
      pack_db.crew_keys.append(user_db.key)
      pack_db.crew_since.append(bulldogs.tonight(now))

  return change(book, pack_id, fn)[0]


def leave(book, pack_id, user_db, now, elo):
  """What they have voted goes with them, and that can settle it. Returns (the group, what has
  changed)."""

  def fn(pack_db):
    since = joined(pack_db)
    since.pop(user_db.key, None)
    pack_db.populate(crew_keys=list(since), crew_since=list(since.values()))
    if not since or user_db.key == pack_db.idea_key:
      forget_idea(pack_db)
    return settle(pack_db, now, elo)

  return change(book, pack_id, fn)


###############################################################################
# The vote. elo: that of everybody in the group (in_pack)
###############################################################################
def differs(pack_db, values):
  """What a suggestion would change, as it is kept."""
  return {name: text(values[name]) for name in FIELDS if values[name] != getattr(pack_db, name)}


def text(value):
  return value.strftime('%H:%M') if hasattr(value, 'strftime') else value


def read(idea):
  """And back: the values of a group."""
  return {
    name: datetime.strptime(value, '%H:%M').time() if name == 'at' else value
    for name, value in idea.items()
  }


def suggest(book, pack_id, user_db, now, values, elo):
  """They want these, and that is the first yes. Returns (the group, what has changed already).
  Nothing happens while another suggestion is open."""

  def fn(pack_db):
    idea = differs(pack_db, values)
    if user_db.key not in pack_db.crew_keys or pack_db.idea or not idea:
      return None
    pack_db.populate(
      idea=idea, idea_key=user_db.key, idea_at=now, yes_keys=[user_db.key], no_keys=[]
    )
    return settle(pack_db, now, elo)

  return change(book, pack_id, fn)


def vote(book, pack_id, user_db, now, yes, asked_at, elo):
  """Yes or no to the suggestion of asked_at, and not to a newer one. No from whoever had the
  idea takes it back. Returns (the group, what has changed)."""

  def fn(pack_db):
    if stamp(pack_db) != asked_at or user_db.key not in pack_db.crew_keys:
      return None
    if not yes and user_db.key == pack_db.idea_key:
      forget_idea(pack_db)
      return None
    if now < pack_db.idea_at + VOTE:
      for name, said in (('yes_keys', yes), ('no_keys', not yes)):
        keys = [key for key in getattr(pack_db, name) if key != user_db.key]
        setattr(pack_db, name, [*keys, user_db.key] if said else keys)
    return settle(pack_db, now, elo)

  return change(book, pack_id, fn)


def close(book, pack_id, asked_at, now, elo):
  """The week is over. Returns (the group, what has changed)."""
  return change(book, pack_id, lambda db: settle(db, now, elo) if stamp(db) == asked_at else None)


def stamp(pack_db):
  """Which suggestion it is, for whoever votes. None without one."""
  return pack_db.idea_at.isoformat() if pack_db.idea else None


def count(pack_db, elo):
  """Whoever has left the group or the club doesn't count."""
  crew = [key for key in pack_db.crew_keys if key in elo]
  yes, no = ([key for key in crew if key in keys] for keys in (pack_db.yes_keys, pack_db.no_keys))
  weigh = lambda keys: sum(elo[key] for key in keys)
  return Votes(weigh(yes), weigh(no), weigh(crew), len(yes) + len(no), len(crew))


def settle(pack_db, now, elo):
  """Changes the group or drops the suggestion, if it is time. Returns {field: value} of what has
  changed, None when nothing did."""
  if not pack_db.idea:
    return None
  votes, over = count(pack_db, elo), now >= pack_db.idea_at + VOTE
  if not over and votes.voted < min(2, votes.crew):
    return None
  if votes.yes * 2 > votes.all or over and votes.yes > votes.no:
    idea = pack_db.idea
    pack_db.populate(**read(idea))
    forget_idea(pack_db)
    return idea
  if over or votes.no * 2 >= votes.all:
    forget_idea(pack_db)
  return None


def forget_idea(pack_db):
  pack_db.populate(idea=None, idea_key=None, idea_at=None, yes_keys=[], no_keys=[])


def move(kept_key, gone_keys):
  """The accounts that were merged into another one: it was them all along."""
  gone, moved = set(gone_keys), []
  now_is = lambda key: kept_key if key in gone else key
  for pack_db in model.Pack.query():
    if not gone.intersection([pack_db.user_key, *pack_db.crew_keys]):
      continue
    since = {}
    for key, day in joined(pack_db).items():
      since[now_is(key)] = min(day, since.get(now_is(key), day))
    yes = list(dict.fromkeys(map(now_is, pack_db.yes_keys)))
    no = [key for key in dict.fromkeys(map(now_is, pack_db.no_keys)) if key not in yes]
    pack_db.populate(
      user_key=now_is(pack_db.user_key),
      idea_key=now_is(pack_db.idea_key),
      crew_keys=list(since),
      crew_since=list(since.values()),
      yes_keys=yes,
      no_keys=no,
    )
    moved.append(pack_db)
  ndb.put_multi(moved)
