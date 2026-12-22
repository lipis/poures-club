"""The meetings of a club. The Agents, also known as the Dead Pixel Society,
keep them first (Lipis, 2026-12-22, issue 233).

A club meets in one slot a week: the Agents on Wednesdays at 22:00, Greek
time, online in a Meet. A slot holds no meeting by itself. Any member asks for
the next one: with one tap, a ping, or with something concrete, a topic and a
shaman, the member who leads it. From then on it is on. There is only ever
that one coming meeting: the next slot, on or none.

Only the club's members see the meetings, and only they get the link of the
call: an admin from outside the club sees the rest, never the link.
While the coming meeting has no shaman, any member takes the seat with one
tap, and whoever sits in it can leave it. A member says "I'm in" with one tap
too, and takes it back the same way. Any member changes its topic, its link
and its shaman; whoever asked for it, whoever runs the club and the admins
call it off.
"""

from datetime import datetime
from datetime import time
from datetime import timedelta
import re

from google.appengine.ext import ndb

import clubs
import model
import slam_store

# When a club meets: the weekday (Monday is 0) and the hour, Greek time. The
# reminder in cron.yaml goes out half an hour before it.
SLOTS = {clubs.AGENTS: (2, time(22, 0))}
CLUBS = tuple(SLOTS)  # the clubs that keep meetings
STILL_ON = timedelta(hours=4)  # how long after its start a meeting is still the coming one
OLDER = 5  # how many of the older ones the page shows
LINK = re.compile(r'^https://[^\s/@]+\.[^\s/@]+(/\S*)?$')  # the link of a call, as it is kept

to_local = slam_store.to_local
to_utc = slam_store.to_utc


def is_member(user_db, club):
  return bool(user_db) and bool(user_db.active) and club in user_db.club_tags_keys()


def can_see(user_db, club):
  """The club's members, and the admins, who see everything anyway."""
  if club not in CLUBS or not user_db or not user_db.active:
    return False
  return bool(user_db.admin) or is_member(user_db, club)


def is_coming(meeting_db, now):
  """Ahead of us, or started in the last few hours."""
  return meeting_db.starts_at >= now - STILL_ON


def can_change(user_db, meeting_db, now):
  """The topic, the link and the shaman of the coming meeting are any
  member's to set. One that is over is for whoever runs the club and the
  admins to put right."""
  if not can_see(user_db, meeting_db.club):
    return False
  if user_db.admin or clubs.runs(user_db, meeting_db.club):
    return True
  return is_coming(meeting_db, now)


def can_call_off(user_db, meeting_db, now):
  """Whoever asked for it, whoever runs the club and the admins, while it is
  still to come. A meeting that happened stays."""
  if not can_see(user_db, meeting_db.club) or not is_coming(meeting_db, now):
    return False
  return bool(
    user_db.admin or clubs.runs(user_db, meeting_db.club) or meeting_db.user_key == user_db.key
  )


def can_take(user_db, meeting_db, now):
  """The empty shaman's seat of the coming meeting is any member's to take."""
  return (
    is_member(user_db, meeting_db.club) and not meeting_db.shaman_key and is_coming(meeting_db, now)
  )


def can_leave(user_db, meeting_db, now):
  """Whoever sits in the shaman's seat of the coming meeting can leave it."""
  return (
    bool(user_db and meeting_db.shaman_key)
    and meeting_db.shaman_key == user_db.key
    and is_coming(meeting_db, now)
  )


def can_answer(user_db, meeting_db, now):
  """A member says "I'm in" to the coming meeting, or takes it back."""
  return is_member(user_db, meeting_db.club) and is_coming(meeting_db, now)


def set_going(meeting_db, user_db, going):
  """Puts the member among those who are in, or takes them out. True when
  that changed something."""
  if going == (user_db.key in meeting_db.going_keys):
    return False
  if going:
    meeting_db.going_keys.append(user_db.key)
  else:
    meeting_db.going_keys.remove(user_db.key)
  return True


def members(club):
  """The club's active members by name, for the list of who can be shaman."""
  member_dbs = [db for db in model.User.query(model.User.clubs == club) if db.active]
  return sorted(member_dbs, key=lambda db: (db.nickname or db.name or '').lower())


def of(club):
  """Every meeting of the club. Sorted in Python: they are one a week at
  most, and there is no composite index to wait for after a deploy."""
  return model.Meeting.query(model.Meeting.club == club).fetch()


def older(meeting_dbs, now):
  """The ones that are over, the latest first."""
  return sorted(
    (db for db in meeting_dbs if not is_coming(db, now)), key=lambda db: db.starts_at, reverse=True
  )


###############################################################################
# The one slot a week
###############################################################################
def slot_start(club, now):
  """The start, in UTC, of the club's first slot that is not over yet: this
  week's until a few hours after it began, then next week's."""
  weekday, at = SLOTS[club]
  line = to_local(now - STILL_ON).replace(tzinfo=None)
  day = line.date() + timedelta(days=(weekday - line.weekday()) % 7)
  start = datetime.combine(day, at)
  if start <= line:
    start += timedelta(days=7)
  return to_utc(start)


def day_of(start):
  """A slot's day as its meeting's address has it: 2026-12-23."""
  return to_local(start).strftime('%Y-%m-%d')


def key_name(club, start):
  """One meeting a slot: the slot's day names it."""
  return '%s-%s' % (club, day_of(start))


def get(club, day):
  return model.Meeting.get_by_id('%s-%s' % (club, day))


def next_up(club, now):
  """(start, meeting): the one slot that can hold a meeting now, and its
  meeting once somebody asked for it. A slot nobody asked for is gone the
  moment it begins: the next one is next week's."""
  start = slot_start(club, now)
  meeting_db = model.Meeting.get_by_id(key_name(club, start))
  if not meeting_db and start <= now:
    start = slot_start(club, start + STILL_ON)
    meeting_db = model.Meeting.get_by_id(key_name(club, start))
  return start, meeting_db


@ndb.transactional()
def _insert(name, **values):
  if model.Meeting.get_by_id(name):
    return None
  meeting_db = model.Meeting(id=name, **values)
  meeting_db.put()
  return meeting_db


def ask(club, user_db, now, topic='', link='', shaman_key=None):
  """A member asks for the next meeting, and from then on it is on. With no
  more than that it is a ping; a topic and a shaman make it concrete.
  Whoever asks is in, and the call is the one that was used last unless
  another is given. Returns (meeting, True), or (the meeting that is already
  on, False): one at a time."""
  start, meeting_db = next_up(club, now)
  if meeting_db:
    return meeting_db, False
  new_db = _insert(
    key_name(club, start),
    club=club,
    user_key=user_db.key,
    starts_at=start,
    topic=topic or '',
    link=link or last_link(of(club)),
    shaman_key=shaman_key,
    going_keys=[user_db.key],  # a shaman named by somebody else says "I'm in" themselves
  )
  if new_db:
    return new_db, True
  return model.Meeting.get_by_id(key_name(club, start)), False


###############################################################################
# The link of the call
###############################################################################
def clean_link(text):
  """A pasted link of a call as it is kept: with https:// in front, so that
  meet.google.com/abc-defg-hij as the Meet app copies it works too."""
  text = (text or '').strip()
  if text.startswith('http://'):
    text = text[len('http://') :]
  if text and '://' not in text:
    text = 'https://' + text
  return text


def is_link(text):
  """Only an https address is ever shown as a link to press."""
  return bool(LINK.match(text or ''))


def last_link(meeting_dbs):
  """The link that was saved last. The same call is used again and again, so
  the next meeting starts with it."""
  with_link = [db for db in meeting_dbs if db.link]
  return max(with_link, key=lambda db: db.modified).link if with_link else ''
