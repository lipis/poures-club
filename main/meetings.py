"""The meetings of a club. The Agents, also known as the Dead Pixel Society,
keep them first (Lipis, 2026-12-22, issue 233).

A meeting is a time, and maybe a topic, a place and a shaman: the member who
leads it. Only the club's members see the meetings, and any of them adds one.
Whoever added it, whoever runs the club and the admins change or delete it.
"""

from datetime import timedelta

import clubs
import model
import slam_store

CLUBS = (clubs.AGENTS,)  # the clubs that keep meetings
STILL_ON = timedelta(hours=4)  # how long after its start a meeting stays with the coming ones
OLDER = 5  # how many of the older ones the page shows
AHEAD = timedelta(days=730)  # the furthest ahead a meeting can be set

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
  line = now - STILL_ON
  coming = sorted((db for db in meeting_dbs if db.starts_at >= line), key=lambda db: db.starts_at)
  older = sorted(
    (db for db in meeting_dbs if db.starts_at < line), key=lambda db: db.starts_at, reverse=True
  )
  return coming, older


def suggested_start(now):
  """Tomorrow evening at eight, Athens time, as a form shows it."""
  local = to_local(now) + timedelta(days=1)
  return local.replace(hour=20, minute=0, second=0, microsecond=0, tzinfo=None)
