"""Challenges: a ranked player challenges another ranked player to a normal
Elo match, to bring together people who rarely call each other. The other
player accepts, or declines with one of the crew's reasons. Players arrange
the match themselves.

A challenge is only a reminder and leaves no trace: it's deleted when the two
log a match, when it's been open or accepted for EXPIRE_DAYS, or DECLINED_DAYS
after a decline. Nothing is kept."""

from datetime import date
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import match_cache
import model

EXPIRE_DAYS = 14  # open or accepted, never played
DECLINED_DAYS = 7  # a decline stays visible to the club this long
MAX_SENT = 2  # open or accepted challenges a player has sent
IDLE_DAYS = 21  # the homepage nudges you to challenge after this long

# Decline reasons: (key, emoji, Greek text). No free text (Lipis).
REASONS = [
  ('chicken', '🐔', 'Κότα'),
  ('coupons', '🎟️', 'Δεν έχω κουπόνια'),
  ('injured', '🤕', 'Τραυματίας'),
  ('work', '💼', 'Δουλειά'),
  ('away', '✈️', 'Εκτός πόλης'),
]
REASON_KEYS = [r[0] for r in REASONS]


def reason(key):
  """(emoji, Greek text) of a decline reason."""
  for k, emoji, text in REASONS:
    if k == key:
      return emoji, text
  return '', ''


def can_take_part(user_db):
  """Only ranked players: members wait until the admin makes them players."""
  return bool(user_db and user_db.active and user_db.is_player)


def can_see(user_db):
  """Challenges are for tennis people (Lipis, 2026-12-23): a member whose clubs
  are not tennis gets no sign of them. Visitors see tennis as it is, and an
  admin always gets to one to delete it."""
  return bool(not user_db or user_db.tennis_first or user_db.admin)


def is_expired(challenge_db, now=None):
  now = now or datetime.utcnow()
  if challenge_db.status == 'declined':
    return (challenge_db.answered or challenge_db.created) < now - timedelta(DECLINED_DAYS)
  return challenge_db.created < now - timedelta(EXPIRE_DAYS)


def expires(challenge_db):
  """The date the challenge disappears."""
  if challenge_db.status == 'declined':
    return ((challenge_db.answered or challenge_db.created) + timedelta(DECLINED_DAYS)).date()
  return (challenge_db.created + timedelta(EXPIRE_DAYS)).date()


def all_challenges():
  """Every live challenge, newest first. Expired ones, and ones whose players
  are no longer on the ranking, are deleted on the way."""
  challenge_dbs = model.Challenge.query().fetch()
  if not challenge_dbs:
    return []
  keys = list({k for c in challenge_dbs for k in (c.challenger_key, c.challenged_key)})
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  live, dead = [], []
  for challenge_db in challenge_dbs:
    gone = not all(
      can_take_part(user_dbs.get(k))
      for k in (challenge_db.challenger_key, challenge_db.challenged_key)
    )
    (dead if gone or is_expired(challenge_db) else live).append(challenge_db)
  if dead:
    ndb.delete_multi([c.key for c in dead])
  live.sort(key=lambda c: c.created, reverse=True)
  return live


def mine(challenge_dbs, user_key):
  return [c for c in challenge_dbs if c.involves(user_key)]


def between(challenge_dbs, key1, key2):
  for challenge_db in challenge_dbs:
    if challenge_db.involves(key1) and challenge_db.involves(key2):
      return challenge_db
  return None


def sent_count(challenge_dbs, user_key):
  return len([c for c in challenge_dbs if c.challenger_key == user_key and c.status != 'declined'])


def check(challenger_db, challenged_db, challenge_dbs=None):
  """None if challenger_db may challenge challenged_db now, otherwise why not."""
  if not can_take_part(challenger_db):
    return 'not_player'
  if not can_take_part(challenged_db) or challenger_db.key == challenged_db.key:
    return 'not_player'
  challenge_dbs = all_challenges() if challenge_dbs is None else challenge_dbs
  if between(challenge_dbs, challenger_db.key, challenged_db.key):
    return 'exists'
  if sent_count(challenge_dbs, challenger_db.key) >= MAX_SENT:
    return 'max'
  return None


def create(challenger_db, challenged_db):
  challenge_db = model.Challenge(challenger_key=challenger_db.key, challenged_key=challenged_db.key)
  challenge_db.put()
  return challenge_db


def answer(challenge_db, accept, reason_key=''):
  challenge_db.status = 'accepted' if accept else 'declined'
  challenge_db.reason = '' if accept else reason_key
  challenge_db.answered = datetime.utcnow()
  challenge_db.put()


def match_logged(match_db):
  """A new match between the two closes their challenge."""
  keys = [
    c.key
    for c in model.Challenge.query().fetch()
    if c.involves(match_db.player1_key) and c.involves(match_db.player2_key)
  ]
  if keys:
    ndb.delete_multi(keys)


def opponents(user_db, today=None):
  """Every other ranked player, the ones you've played least (or never)
  first: [(user_db, matches together, last played date or None)]."""
  today = today or date.today()
  counts, last = {}, {}
  for m in match_cache.player_matches(user_db.key):
    other = m.player2_key if m.player1_key == user_db.key else m.player1_key
    counts[other] = counts.get(other, 0) + 1
    if other not in last or m.date > last[other]:
      last[other] = m.date
  player_dbs = model.User.players()
  rows = [
    (p, counts.get(p.key, 0), last.get(p.key))
    for p in player_dbs
    if p.key != user_db.key and can_take_part(p)
  ]
  rows.sort(key=lambda r: (r[1], r[2] or date.min, (r[0].nickname or r[0].name).lower()))
  return rows


def idle_days(user_db, today=None):
  """Days since their last match, or None if they never played."""
  if not user_db.seen:
    return None
  return ((today or date.today()) - user_db.seen).days


def should_nudge(user_db, challenge_dbs=None, today=None):
  """The homepage "challenge someone" card: ranked players who haven't played
  for IDLE_DAYS (or ever), and can still send a challenge."""
  if not can_take_part(user_db):
    return False
  days = idle_days(user_db, today)
  if days is not None and days < IDLE_DAYS:
    return False
  challenge_dbs = all_challenges() if challenge_dbs is None else challenge_dbs
  return sent_count(challenge_dbs, user_db.key) < MAX_SENT
