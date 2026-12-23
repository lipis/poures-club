"""Changing the poker rules (Lipis, 2026-12-23): under the rules a member puts
an idea for one rule, and it is built so that it can't grow into a long
discussion.

- One open idea a member, about one rule. Its author never comments on it,
  only edits it.
- Nobody comments before a founder does. After that every member of the club
  gets one comment on it, which they too can only edit.
- Instead of answering back, members vote yes or no on the idea and on each
  comment: one vote each, never on their own words. New words start from zero
  votes.
- Everyone sees it all, visitors too.
- The admins decide, and that closes it: no more edits, comments or votes. It
  stays there with the outcome until the rules change, and then it is deleted
  with everything under it (EDITION). Ideas nobody has decided on stay.
"""

from datetime import datetime

from google.appengine.ext import ndb

import clubs
import former
import model
import poker_store

# Add one in every pull request that changes the poker rules
# (templates/rules_poker.html): once it is live, the ideas already decided are
# deleted.
EDITION = 1

CLUB = clubs.POKER
MAX_TEXT = 300
MAX_COMMENT = 200
YES, NO = 1, -1


###############################################################################
# Who may do what
###############################################################################
def is_founder(user_db):
  return bool(user_db and user_db.active and user_db.founder)


def is_admin(user_db):
  return bool(user_db and user_db.active and user_db.admin)


def can_join(user_db):
  """Who puts ideas and votes: Poker members who are no longer Prospects, the
  founders and the admins."""
  return bool(poker_store.sees_money_page(user_db) or is_founder(user_db))


def can_comment(user_db, change_db):
  """Not the author, who edits instead. A founder any time, the rest once a
  founder has. One each: writing again changes it."""
  if change_db.status != 'open' or not can_join(user_db) or change_db.user_key == user_db.key:
    return False
  return is_founder(user_db) or bool(change_db.opened)


def find_comment(change_db, user_id):
  return next((c for c in change_db.comments if c['user'] == user_id), None)


###############################################################################
# Reading
###############################################################################
def is_over(change_db):
  """Decided, and the rules have changed since."""
  return change_db.status != 'open' and change_db.edition < EDITION


def current():
  """The open ideas first, then the decided ones, the oldest first. The ones
  that are over are deleted on the way."""
  change_dbs = model.RuleChange.query(model.RuleChange.club == CLUB).fetch()
  ndb.delete_multi([db.key for db in change_dbs if is_over(db)])
  return sorted(
    (db for db in change_dbs if not is_over(db)), key=lambda db: (db.status != 'open', db.created)
  )


def mine(user_db):
  """The member's open idea, if they have one."""
  return next((db for db in current() if db.status == 'open' and db.user_key == user_db.key), None)


def tally(votes, user_db, author_id, is_open):
  user_id = user_db.key.id() if user_db else None
  return {
    'yes': sum(1 for vote in votes.values() if vote == YES),
    'no': sum(1 for vote in votes.values() if vote == NO),
    'mine': votes.get(str(user_id), 0),
    'can': is_open and can_join(user_db) and user_id != author_id,
  }


def for_page(user_db):
  """What the rules page shows to this member, or to a visitor (None)."""
  change_dbs = current()
  ids = {db.user_key.id() for db in change_dbs}
  ids.update(comment['user'] for db in change_dbs for comment in db.comments)
  keys = [ndb.Key(model.User, user_id) for user_id in ids]
  people = {key.id(): db for key, db in zip(keys, former.members(keys))}
  me = user_db.key.id() if user_db else None
  rows = []
  for db in change_dbs:
    author_id = db.user_key.id()
    is_open = db.status == 'open'
    rows.append(
      {
        'db': db,
        'id': db.key.id(),
        'author': people[author_id],
        'is_open': is_open,
        'is_mine': author_id == me,
        'votes': tally(db.votes, user_db, author_id, is_open),
        'comments': [
          dict(
            comment,
            author=people[comment['user']],
            is_mine=comment['user'] == me,
            tally=tally(comment['votes'], user_db, comment['user'], is_open),
          )
          for comment in db.comments
        ],
        'can_comment': can_comment(user_db, db) and not find_comment(db, me),
      }
    )
  can = can_join(user_db)
  return {
    'rows': rows,
    'can_join': can,
    'can_add': can and not any(row['is_mine'] and row['is_open'] for row in rows),
    'can_decide': is_admin(user_db),
    'max_text': MAX_TEXT,
    'max_comment': MAX_COMMENT,
  }


###############################################################################
# Writing. Each reads the idea again in a transaction, so that two members
# tapping at once don't undo each other.
###############################################################################
def clean(text, limit):
  return ' '.join((text or '').split())[:limit]


def add(user_db, text):
  """A new idea, or None when there is nothing in it or they have one."""
  text = clean(text, MAX_TEXT)
  if not text or not can_join(user_db) or mine(user_db):
    return None
  change_db = model.RuleChange(club=CLUB, user_key=user_db.key, text=text)
  change_db.put()
  return change_db


def _open(change_id):
  change_db = model.RuleChange.get_by_id(change_id)
  return change_db if change_db and change_db.status == 'open' else None


@ndb.transactional()
def edit(change_id, user_db, text):
  change_db = _open(change_id)
  text = clean(text, MAX_TEXT)
  if not change_db or not text or change_db.user_key != user_db.key or not can_join(user_db):
    return False
  if text != change_db.text:
    change_db.text = text
    change_db.edited = True
    change_db.votes = {}
    change_db.put()
  return True


@ndb.transactional()
def comment(change_id, user_db, text):
  """Writes the member's one comment, or changes it. Returns (saved, True when
  this is the founder's answer that opened it to the rest)."""
  change_db = _open(change_id)
  text = clean(text, MAX_COMMENT)
  if not change_db or not text or not can_comment(user_db, change_db):
    return False, False
  comments = [dict(c) for c in change_db.comments]
  old = next((c for c in comments if c['user'] == user_db.key.id()), None)
  if old and old['text'] == text:
    return True, False
  if old:
    old.update(text=text, edited=True, votes={})
  else:
    comments.append(
      {
        'user': user_db.key.id(),
        'text': text,
        'at': datetime.utcnow().isoformat(),
        'edited': False,
        'votes': {},
      }
    )
  change_db.comments = comments
  opens = is_founder(user_db) and not change_db.opened
  if opens:
    change_db.opened = datetime.utcnow()
  change_db.put()
  return True, opens


@ndb.transactional()
def vote(change_id, user_db, value, comment_by=None):
  """A yes or a no on the idea, or on the comment of the member comment_by.
  The same vote again takes it back."""
  change_db = _open(change_id)
  if not change_db or value not in (YES, NO) or not can_join(user_db):
    return False
  comments = [dict(c) for c in change_db.comments]
  if comment_by is None:
    votes, author_id = dict(change_db.votes), change_db.user_key.id()
  else:
    target = next((c for c in comments if c['user'] == comment_by), None)
    if not target:
      return False
    votes, author_id = dict(target['votes']), comment_by
  me = user_db.key.id()
  if me == author_id:
    return False
  if votes.get(str(me)) == value:
    del votes[str(me)]
  else:
    votes[str(me)] = value
  if comment_by is None:
    change_db.votes = votes
  else:
    target['votes'] = votes
    change_db.comments = comments
  change_db.put()
  return True


@ndb.transactional()
def decide(change_id, user_db, accepted):
  """The last word, an admin's. Returns the idea, or None."""
  change_db = _open(change_id)
  if not change_db or not is_admin(user_db):
    return None
  change_db.status = 'accepted' if accepted else 'declined'
  change_db.decided_key = user_db.key
  change_db.edition = EDITION
  change_db.put()
  return change_db
