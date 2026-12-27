"""The meetings of a club. The Agents, also known as the Dead Pixel Society,
keep them first (Lipis, 2026-12-22, issue 233).

A club meets in one slot a week: the Agents on Wednesdays at 22:00, Greek
time, online in a Meet. A slot holds no meeting by itself. Any member asks for
the next one: with one tap, a ping, or with something concrete, a topic and a
shaman, the member who leads it. From then on it is on. There is only ever
that one coming meeting: the next slot, on or none.

Only the club's members see the meetings, and only they get the link of the
call: an admin from outside the club sees the rest, never the link. A member
says "I'm in" with one tap, and takes it back the same way. Any member changes
its topic and its link; whoever asked for it, whoever runs the club and the
admins call it off.

The shaman's seat (Lipis, 2026-12-27):

1. Whoever is in it presents for TALK minutes at least, and everybody else is
   on mute. The site has only the link of the call and can mute nobody, so it
   says so: to the shaman, and to the others.
2. A member takes it with one tap, or is nominated. Whoever is nominated says
   yes, or passes it on to somebody else, who is asked the same, until one of
   them says yes. As long as nobody has, it is any member's to take.
3. The page has a nomination at once, their phone after QUIET, like every
   invitation (invites.py), or sooner when the meeting is about to begin. Once it
   has begun nobody is asked: whoever is named is the shaman.
4. After the yes only the shaman passes it on, or leaves it to whoever wants it.
   Whoever runs the club and the admins can still put it right.
5. The shaman changes the topic whenever they want, also when it is over.
"""

from datetime import datetime
from datetime import time
from datetime import timedelta
import re

from google.appengine.ext import ndb

import clubs
from invites import QUIET
import model
import slam_store

# When a club meets: the weekday (Monday is 0) and the hour, Greek time. The
# reminder in cron.yaml goes out half an hour before it.
SLOTS = {clubs.AGENTS: (2, time(22, 0))}
CLUBS = tuple(SLOTS)  # the clubs that keep meetings
STILL_ON = timedelta(hours=4)  # how long after its start a meeting is still the coming one
OLDER = 5  # how many of the older ones the page shows
TALK = 10  # the minutes that the shaman presents for, at least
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


def runs(user_db, club):
  """Whoever runs the club, and the admins."""
  return bool(user_db.admin or clubs.runs(user_db, club))


def can_change(user_db, meeting_db, now):
  """The topic and the link of the coming meeting are any member's to set. One
  that is over is for its shaman, whoever runs the club and the admins."""
  if not can_see(user_db, meeting_db.club):
    return False
  if runs(user_db, meeting_db.club) or is_shaman(user_db, meeting_db):
    return True
  return is_coming(meeting_db, now)


def can_call_off(user_db, meeting_db, now):
  """Whoever asked for it, whoever runs the club and the admins, while it is
  still to come. A meeting that happened stays."""
  if not can_see(user_db, meeting_db.club) or not is_coming(meeting_db, now):
    return False
  return runs(user_db, meeting_db.club) or meeting_db.user_key == user_db.key


def can_answer(user_db, meeting_db, now):
  """A member says "I'm in" to the coming meeting, or takes it back."""
  return is_member(user_db, meeting_db.club) and is_coming(meeting_db, now)


def club_name(club):
  """What its members call it: its second name, when it has one."""
  names = {key: name for key, _icon, name in clubs.CLUBS}
  return clubs.SECOND_NAMES.get(club) or names[club]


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
def _insert(meeting_db):
  if meeting_db.key.get(use_cache=False):
    return False
  meeting_db.put()
  return True


def ask(club, user_db, now, topic='', link='', shaman_key=None):
  """A member asks for the next meeting, and from then on it is on. With no
  more than that it is a ping; a topic and a shaman make it concrete.
  Whoever asks is in, and the call is the one that was used last unless
  another is given. Returns (meeting, True), or (the meeting that is already
  on, False): one at a time."""
  start, meeting_db = next_up(club, now)
  if meeting_db:
    return meeting_db, False
  new_db = model.Meeting(
    id=key_name(club, start),
    club=club,
    user_key=user_db.key,
    starts_at=start,
    topic=topic or '',
    link=link or last_link(of(club)),
    going_keys=[user_db.key],
  )
  _seat(new_db, shaman_key, user_db, now)
  if _insert(new_db):
    return new_db, True
  return model.Meeting.get_by_id(key_name(club, start)), False


###############################################################################
# The shaman's seat
###############################################################################
def is_shaman(user_db, meeting_db):
  """In the seat, and with their own yes: not only nominated for it."""
  return bool(user_db and meeting_db.shaman_key) and (
    meeting_db.shaman_key == user_db.key and not meeting_db.named_by
  )


def has_shaman(meeting_db):
  """Whether the seat is taken. Whoever left the club after their yes left it too."""
  if not meeting_db.shaman_key or meeting_db.named_by:
    return False
  return is_member(meeting_db.shaman_key.get(), meeting_db.club)


def in_seat(meeting_db, now):
  """The key of whoever the seat shows, None for nobody: in the coming meeting also
  of somebody who hasn't said yes yet, in one that is over only of who did."""
  key = meeting_db.shaman_key
  if not is_coming(meeting_db, now):
    return None if meeting_db.named_by else key
  return key if key and is_member(key.get(), meeting_db.club) else None


def can_take(user_db, meeting_db, now):
  """Until somebody says yes, the seat of the coming meeting is any member's to
  take, whoever is nominated for it."""
  return (
    is_member(user_db, meeting_db.club)
    and is_coming(meeting_db, now)
    and not has_shaman(meeting_db)
  )


def can_pass(user_db, meeting_db, now):
  """Whoever is in the seat of the coming meeting, or nominated for it."""
  return (
    is_member(user_db, meeting_db.club)
    and is_coming(meeting_db, now)
    and meeting_db.shaman_key == user_db.key
  )


def can_name(user_db, meeting_db, now):
  """Who picks the shaman in the form: any member as long as the coming meeting
  has none, and whoever runs the club and the admins always."""
  if not can_change(user_db, meeting_db, now):
    return False
  if runs(user_db, meeting_db.club):
    return True
  return is_coming(meeting_db, now) and not has_shaman(meeting_db)


def others(meeting_db, member_dbs):
  """Who the seat can pass to: neither whoever is in it nor those who said no to
  it. The ones who are in come first."""
  out = [meeting_db.shaman_key, *meeting_db.passed_keys]
  found = [db for db in member_dbs if db.key not in out]
  return sorted(found, key=lambda db: db.key not in meeting_db.going_keys)


def heard_at(meeting_db):
  """When whoever is nominated hears of it: after QUIET, and that long before the
  start at the latest."""
  named_at = meeting_db.named_at
  return max(named_at, min(named_at + QUIET, meeting_db.starts_at - QUIET))


def nominator(meeting_db):
  """The name of whoever nominated the shaman; the club's, if they are gone since."""
  by_db = meeting_db.named_by.get()
  return (by_db.nickname or by_db.name) if by_db else club_name(meeting_db.club)


def _seat(meeting_db, shaman_key, by_db, now):
  """by_db puts somebody in the seat, or nobody. They are asked first, unless it
  is by_db or the meeting has begun."""
  asks = bool(shaman_key) and shaman_key != by_db.key and now < meeting_db.starts_at
  if meeting_db.shaman_key == by_db.key:
    meeting_db.passed_keys.append(by_db.key)  # it was theirs, and they don't want it
  meeting_db.passed_keys = [key for key in meeting_db.passed_keys if key != shaman_key]
  meeting_db.shaman_key = shaman_key
  meeting_db.named_by = by_db.key if asks else None
  meeting_db.named_at = now if asks else None
  if shaman_key and not asks and shaman_key not in meeting_db.going_keys:
    meeting_db.going_keys.append(shaman_key)  # whoever leads it is in


###############################################################################
# Changing it: two taps at once never undo each other
###############################################################################
@ndb.transactional(xg=True)
def _save(meeting_db, step):
  """step() changes the meeting as it is at this moment, so that of two taps at
  once the second finds what the first one did, or returns False to leave it.
  Returns the meeting, None if it was left as it was."""
  fresh_db = meeting_db.key.get(use_cache=False)
  if not fresh_db or step(fresh_db) is False:
    return None
  fresh_db.put()
  return fresh_db


def answer(meeting_db, user_db, going):
  """Puts the member among those who are in, or takes them out. Twice is once."""

  def step(fresh_db):
    if going == (user_db.key in fresh_db.going_keys):
      return False
    if going:
      fresh_db.going_keys.append(user_db.key)
    else:
      fresh_db.going_keys.remove(user_db.key)

  return _save(meeting_db, step)


def take(meeting_db, user_db, now, topic=None):
  """A member takes the seat, or says yes to the nomination. The topic comes with
  it, and later its shaman changes it the same way."""

  def step(fresh_db):
    if not is_shaman(user_db, fresh_db):
      if not can_take(user_db, fresh_db, now):
        return False  # somebody else was faster
      _seat(fresh_db, user_db.key, user_db, now)
    if topic is not None:
      fresh_db.topic = topic

  return _save(meeting_db, step)


def pass_on(meeting_db, user_db, to_db, now):
  """Whoever is in the seat, or nominated for it, nominates somebody else, or
  leaves it to whoever wants it (None)."""

  def step(fresh_db):
    if not can_pass(user_db, fresh_db, now):
      return False
    _seat(fresh_db, to_db and to_db.key, user_db, now)

  return _save(meeting_db, step)


def change(meeting_db, user_db, now, values, names=False, shaman_key=None):
  """The form: the topic and the link, and somebody else for the seat, or nobody,
  when that is what it says now (names)."""

  def step(fresh_db):
    for name, value in values.items():
      setattr(fresh_db, name, value)
    if names and shaman_key != fresh_db.shaman_key and can_name(user_db, fresh_db, now):
      _seat(fresh_db, shaman_key, user_db, now)

  return _save(meeting_db, step)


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
