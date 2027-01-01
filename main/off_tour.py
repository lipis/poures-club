"""Off the tour: all the tennis that counts for nothing, because it's all about training.

1. A match off the tour is a live one (live_store.py), with its chair, its stand, its place on
   Poures TV and everything else that is around a match. People bet on it too (slips.py), for
   real. A player of the club plays it with somebody of their box, with another player, or with a
   guest, who needs no account. It never becomes a saved match, so the Elo, the ranking, the
   records, the Slams, the dinners and the head-to-heads don't know that it was played.
2. A training (model.Practice) is a player, a day and an hour, and whoever is there with them: the
   first coach or the second one, the fitness coach, the partner, another player or a guest. What
   they do is clear from who it is, so nobody fills that in. Nobody bets on one, no fan hears of
   it, and it isn't on the channel.
3. All of it is public, before and after: who with whom, and when. Not where, not what they worked
   on, and never that somebody is hurt. There is no box to write any of that in.
4. Whoever comes from outside hasn't asked to be on the site, so a guest is a first name and
   nothing else (first_name()).
5. A training is over by itself, and nobody has to say that it happened. What didn't is taken
   out with one tap, and one more brings it back.
6. It has pages of its own, all of it and that of each player, and the tour has only a link to
   them."""

import collections
from datetime import timedelta
import re

from google.appengine.ext import ndb

import former
import model
import teams

# Who trains with a player out of their box. The agent and the PR have other things to do.
TRAINERS = 'main', 'second', 'fitness', 'partner'
GYM = 'fitness'
NAME_MAX = 20  # letters of a guest
MOST = 4  # with one player at once
LONG = timedelta(hours=2)  # and it is over
AHEAD = timedelta(days=60)
BACK = timedelta(days=30)  # somebody writes it down afterwards
WEEK = timedelta(days=7)

# What goes wrong with the form, in Greek.
WHO = 'Διάλεξε με ποιον.'
WHEN = 'Θέλει μέρα και ώρα, ως δύο μήνες από τώρα.'
TWICE = 'Έχεις ήδη προπόνηση εκείνη την ώρα.'

# Somebody there: who (a model.User or a former stand-in) and their teams.Role, or None.
There = collections.namedtuple('There', 'who role')


###############################################################################
# Who
###############################################################################
def can(user_db):
  """Whoever is in the Tennis club."""
  return bool(user_db and user_db.key and user_db.active and user_db.is_player)


def first_name(text):
  """Only the first word of what somebody typed, and only its letters."""
  words = (text or '').split()
  name = re.sub(r"[^\w'’-]|[\d_]", '', words[0])[:NAME_MAX].strip("-'’") if words else ''
  return name[:1].upper() + name[1:]


def box(user_db):
  """[There]: whoever of their box trains with them, the first coach first."""
  return [There(job.worker, job.role) for job in teams.box(user_db) if job.role.key in TRAINERS]


def players(user_db):
  """The other players of the club, but for those of the box."""
  known = {user_db.key, *(one.who.key for one in box(user_db))}
  return [db for db in model.User.by_rank() if db.active and db.key not in known]


def picked(user_db, ids, name):
  """[(key, role or '')] of whoever somebody picked and the guest they typed. Nobody that they
  can't pick is in it, and nobody is twice."""
  found = {one.who.key: one.role.key for one in box(user_db)}
  found.update({db.key: '' for db in players(user_db)})
  some = [(key, role) for key, role in found.items() if key.id() in ids]
  guest = first_name(name)
  return [*some, (former.guest_key(guest), '')] if guest else some


###############################################################################
# The trainings
###############################################################################
def is_over(practice_db, now):
  return practice_db.starts_at + LONG <= now


def is_on(practice_db, now):
  return practice_db.starts_at <= now and not is_over(practice_db, now)


def there(practice_db):
  """[There]: whoever trains with them. Somebody whose account is closed has no name."""
  keys, roles = practice_db.with_keys, practice_db.roles
  return [
    There(_who(key, db), _role(role)) for key, role, db in zip(keys, roles, ndb.get_multi(keys))
  ]


def _who(key, user_db):
  return user_db if user_db and user_db.active else former.stand_in(key)


def _role(key):
  return teams.role_of(key) if key else None


def is_gym(practice_db):
  """With nobody but the fitness coach there is no ball."""
  return set(practice_db.roles) == {GYM}


def everything(since=None):
  """All of them, the newest first. since: a time in UTC."""
  query = model.Practice.query()
  if since:
    query = query.filter(model.Practice.starts_at > since)
  return _sorted(query)


def of_player(user_db):
  """Theirs, and those of the others that they were in, the newest first."""
  mine = model.Practice.query(model.Practice.user_key == user_db.key)
  others = model.Practice.query(model.Practice.with_keys == user_db.key)
  return _sorted([*mine, *others])


def _sorted(query):
  found = {db.key: db for db in query if not db.off}
  return sorted(found.values(), key=lambda db: db.starts_at, reverse=True)


def problem(user_db, at, people, now):
  """What is wrong with a new one, or None."""
  if not people or len(people) > MOST:
    return WHO
  if not at or not now - BACK < at < now + AHEAD:
    return WHEN
  if any(db.starts_at == at and db.user_key == user_db.key for db in of_player(user_db)):
    return TWICE
  return None


def add(user_db, at, people):
  practice_db = model.Practice(
    user_key=user_db.key,
    starts_at=at,
    with_keys=[key for key, _role_key in people],
    roles=[role for _key, role in people],
  )
  practice_db.put()
  return practice_db


def move(kept_key, gone_keys):
  """The accounts that were merged into another one. Nobody trains with themselves."""
  gone, moved = set(gone_keys), []
  now_is = lambda key: kept_key if key in gone else key
  for practice_db in model.Practice.query():
    if not gone.intersection([practice_db.user_key, *practice_db.with_keys]):
      continue
    whose = now_is(practice_db.user_key)
    people = dict(zip(map(now_is, practice_db.with_keys), practice_db.roles))
    people.pop(whose, None)
    practice_db.populate(user_key=whose, with_keys=list(people), roles=list(people.values()))
    moved.append(practice_db)
  ndb.put_multi(moved)


def suggested(user_db, now, to_local):
  """When the next one may be: a week after their last one, or else tomorrow at six. In the time
  of Greece, as a form has it. to_local: slam_store.to_local."""
  last_db = next((db for db in of_player(user_db) if db.user_key == user_db.key), None)
  here = to_local(now).replace(tzinfo=None)
  if not last_db:
    return (here + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
  at = to_local(last_db.starts_at).replace(tzinfo=None) + WEEK
  while at <= here:
    at += WEEK
  return at


###############################################################################
# The matches
###############################################################################
def matches():
  """The live ones that are over, the newest first."""
  found = model.LiveMatch.query(model.LiveMatch.off_tour == True).fetch()  # noqa: E712
  over = [live_db for live_db in found if live_db.status == 'over']
  return sorted(over, key=lambda live_db: live_db.created, reverse=True)


def matches_of(user_db):
  return [live_db for live_db in matches() if user_db.key in live_db.player_keys]


def numbers(user_db, practice_dbs, live_dbs, now, day_of):
  """What a player has done this year: {'court', 'gym', 'matches'}. day_of: the day in Greece of
  a time (slam_store.local_date)."""
  year = day_of(now).year
  done = [db for db in practice_dbs if is_over(db, now) and day_of(db.starts_at).year == year]
  # In somebody else's they were on court, whatever their own coach thinks.
  gym = [db for db in done if db.user_key == user_db.key and is_gym(db)]
  played = [live_db for live_db in live_dbs if day_of(live_db.created).year == year]
  return {'court': len(done) - len(gym), 'gym': len(gym), 'matches': len(played)}
