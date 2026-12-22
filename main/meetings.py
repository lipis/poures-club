"""The meetings of a club. The Agents, also known as the Dead Pixel Society,
keep them first (Lipis, 2026-12-22, issue 233).

The meetings happen online, in a Meet (Lipis, 2026-12-22). A meeting is a
time, and maybe a topic, the link of the call and a shaman: the member who
leads it. Only the club's members see the meetings, the link with them, and
any of them adds one. Whoever added it, whoever runs the club and the admins
change or delete it. While a coming meeting has no shaman, any member takes
the seat with one tap, and whoever sits in it can leave it.
"""

from datetime import timedelta
import re

import clubs
import model
import slam_store

CLUBS = (clubs.AGENTS,)  # the clubs that keep meetings
STILL_ON = timedelta(hours=4)  # how long after its start a meeting stays with the coming ones
OLDER = 5  # how many of the older ones the page shows
AHEAD = timedelta(days=730)  # the furthest ahead a meeting can be set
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


def can_change(user_db, meeting_db):
  """Whoever added it, whoever runs the club, and the admins."""
  if not can_see(user_db, meeting_db.club):
    return False
  return bool(
    user_db.admin or clubs.runs(user_db, meeting_db.club) or meeting_db.user_key == user_db.key
  )


def is_coming(meeting_db, now):
  """Ahead of us, or started in the last few hours."""
  return meeting_db.starts_at >= now - STILL_ON


def can_take(user_db, meeting_db, now):
  """The empty shaman's seat of a coming meeting is any member's to take."""
  return (
    is_member(user_db, meeting_db.club) and not meeting_db.shaman_key and is_coming(meeting_db, now)
  )


def can_leave(user_db, meeting_db, now):
  """Whoever sits in the shaman's seat of a coming meeting can leave it."""
  return (
    bool(user_db and meeting_db.shaman_key)
    and meeting_db.shaman_key == user_db.key
    and is_coming(meeting_db, now)
  )


def members(club):
  """The club's active members by name, for the list of who can be shaman."""
  member_dbs = [db for db in model.User.query(model.User.clubs == club) if db.active]
  return sorted(member_dbs, key=lambda db: (db.nickname or db.name or '').lower())


def of(club):
  """Every meeting of the club. Sorted in Python: they are few, and there is
  no composite index to wait for after a deploy."""
  return model.Meeting.query(model.Meeting.club == club).fetch()


def split(meeting_dbs, now):
  """(coming, older): the coming ones with the soonest first, one that
  started in the last few hours still among them; then the older ones, the
  latest first."""
  coming = sorted((db for db in meeting_dbs if is_coming(db, now)), key=lambda db: db.starts_at)
  older = sorted(
    (db for db in meeting_dbs if not is_coming(db, now)), key=lambda db: db.starts_at, reverse=True
  )
  return coming, older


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
  """The link that was saved last. The same call is often used again, so a
  new meeting starts with it."""
  with_link = [db for db in meeting_dbs if db.link]
  return max(with_link, key=lambda db: db.modified).link if with_link else ''


def suggested_start(now):
  """Tomorrow evening at eight, Athens time, as a form shows it."""
  local = to_local(now) + timedelta(days=1)
  return local.replace(hour=20, minute=0, second=0, microsecond=0, tzinfo=None)
