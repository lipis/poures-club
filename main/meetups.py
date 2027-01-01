"""The last-minute ones of the Bulldogs: somebody is at the pub, or will be, and wants some of us
there and not the whole club.

1. Any member invites whoever they like, for right now or for an hour of the next seven days, as
   in a calendar.
2. Only they see it: whoever invites and whoever is invited. Nobody else hears that there is one,
   not even whoever runs the club or an admin, and it counts for no glass, level or Elo, because
   those would tell.
3. Nobody answers. Whoever comes checks in when they get there, from EARLY before it on, and the
   same tap takes that back.
4. Whoever invites calls it off, and can take that back.
5. It has a start and no end: nobody says how long they stay. From its start on it fades on the
   page, and after bulldogs.STILL_ON it is gone."""

from datetime import timedelta

from google.appengine.ext import ndb

import bulldogs
import model

EARLY = timedelta(hours=1)


def day_of(meetup_db):
  """The night belongs to the day before, as for an evening."""
  return bulldogs.tonight(meetup_db.starts_at)


def is_in(user_db, meetup_db):
  """Whoever invites or is invited, for as long as they are in the club."""
  keys = (meetup_db.user_key, *meetup_db.invited_keys)
  return bulldogs.is_member(user_db) and user_db.key in keys


def is_coming(meetup_db, now):
  """Ahead of us, or still fading."""
  return not meetup_db.off_at and faded(meetup_db, now) < 1


def faded(meetup_db, now):
  """How much of it is gone, from 0 until it starts to 1."""
  return min(1, max(0, (now - meetup_db.starts_at) / bulldogs.STILL_ON))


def can_check_in(user_db, meetup_db, now):
  return (
    is_in(user_db, meetup_db) and is_coming(meetup_db, now) and now >= meetup_db.starts_at - EARLY
  )


def mine(meetup_dbs, user_db, now):
  """The ones that they are in, the next one first."""
  found = [db for db in meetup_dbs if is_in(user_db, db) and is_coming(db, now)]
  return sorted(found, key=lambda db: db.starts_at)


def invite(book, user_db, now, start, invited_keys, why=''):
  """start: UTC, None for right now. Whoever invites for right now is there already."""
  right_now = start is None or start <= now
  meetup_db = model.Meetup(
    user_key=user_db.key,
    starts_at=now if right_now else start,
    why=why,
    invited_keys=[key for key in dict.fromkeys(invited_keys) if key != user_db.key],
    here_keys=[user_db.key] if right_now else [],
    created=now,
  )
  book.put_meetup(meetup_db)
  return meetup_db


def change(book, meetup_id, fn):
  """fn(it), all of it or nothing. Returns what fn does, None when there is no such one."""

  def write():
    meetup_db = book.meetup(meetup_id)
    if not meetup_db:
      return None
    result = fn(meetup_db)
    book.put_meetup(meetup_db)
    return result

  return book.write(write)


def check_in(book, meetup_id, user_db, now, here=True):
  """They are there, or that was a slip."""

  def fn(meetup_db):
    if can_check_in(user_db, meetup_db, now):
      keys = [key for key in meetup_db.here_keys if key != user_db.key]
      meetup_db.here_keys = [*keys, user_db.key] if here else keys

  change(book, meetup_id, fn)


def call_off(book, meetup_id, user_db, now):
  """Returns whether it was theirs and on."""

  def fn(meetup_db):
    if meetup_db.user_key != user_db.key or meetup_db.off_at:
      return False
    meetup_db.off_at = now
    return True

  return change(book, meetup_id, fn)


def back_on(book, meetup_id, user_db, now):
  """Returns whether the others have heard by now that it was off."""

  def fn(meetup_db):
    if meetup_db.user_key != user_db.key or not meetup_db.off_at:
      return False
    heard = now >= meetup_db.off_at + bulldogs.QUIET
    meetup_db.off_at = None
    return heard

  return change(book, meetup_id, fn)


def move(kept_key, gone_keys):
  """The accounts that were merged into another one."""
  gone, moved = set(gone_keys), []
  now_is = lambda keys: list(dict.fromkeys(kept_key if key in gone else key for key in keys))
  for meetup_db in model.Meetup.query():
    if gone.intersection([meetup_db.user_key, *meetup_db.invited_keys]):
      host = now_is([meetup_db.user_key])[0]
      meetup_db.populate(
        user_key=host,
        invited_keys=[key for key in now_is(meetup_db.invited_keys) if key != host],
        here_keys=now_is(meetup_db.here_keys),
      )
      moved.append(meetup_db)
  ndb.put_multi(moved)
