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
- Only whoever has a say sees any of it, and the rules above it (Lipis,
  2026-12-23). The guests at a table read the rules, not this
  (poker_store.reads_rules).
- Under an idea show the founder's answer, the member's own comment and the
  best liked ones; the rest are folded away.
- The page calls the founders the board, without listing who they are: only
  their own comments say it. Admins carry a small shield (Lipis, 2026-12-23).
- The admins decide (the page says the board), and that closes it: no more
  edits, comments or votes. It stays there with the outcome for two days
  (KEPT), or less when the rules change before that (EDITION), and then it is
  deleted with every vote and comment under it, so that nothing of it is left
  (Lipis, 2026-12-24). Ideas nobody has decided on stay.
"""

from datetime import datetime
from datetime import timedelta
import hashlib

from google.appengine.ext import ndb

import clubs
import former
import model
import poker_store

# Add one in every pull request that changes the poker rules
# (templates/rules_poker.html): once it is live, the ideas already decided are
# deleted.
EDITION = 6

CLUB = clubs.POKER
MAX_TEXT = 300
MAX_COMMENT = 200
KEPT = timedelta(days=2)  # how long a decided idea stays
SHOWN = 3  # comments under an idea; the rest are folded away
YES, NO = 1, -1


###############################################################################
# Who may do what
###############################################################################
def is_founder(user_db):
  return bool(user_db and user_db.active and user_db.founder)


def is_admin(user_db):
  return bool(user_db and user_db.active and user_db.admin)


def can_join(user_db):
  """Who sees the poker rules and puts ideas, comments and votes: every Poker
  member, Prospects too (Lipis, 2026-12-23), the founders and the admins."""
  return bool(poker_store.is_member(user_db) or is_founder(user_db))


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
  """Decided, and either its two days are up or the rules have changed since."""
  if change_db.status == 'open':
    return False
  # Ideas decided before 2026-12-24 don't have the time on them, but nothing
  # has written on them since.
  decided = change_db.decided or change_db.modified
  return change_db.edition < EDITION or datetime.utcnow() - decided >= KEPT


def fetch():
  return model.RuleChange.query(model.RuleChange.club == CLUB).fetch()


def forget(change_dbs):
  """Deletes the ones that are over. Returns how many there were."""
  return len(ndb.delete_multi([db.key for db in change_dbs if is_over(db)]))


def current():
  """The open ideas first, then the decided ones, the oldest first. The ones
  that are over are deleted on the way; the daily cron (/admin/cron/poker/)
  does it when nobody opens the page."""
  change_dbs = fetch()
  forget(change_dbs)
  return sorted(
    (db for db in change_dbs if not is_over(db)), key=lambda db: (db.status != 'open', db.created)
  )


def mine(user_db):
  """The member's open idea, if they have one."""
  return next((db for db in current() if db.status == 'open' and db.user_key == user_db.key), None)


def tally(votes, user_db, author_id, is_open):
  user_id = user_db.key.id()
  return {
    'yes': sum(1 for vote in votes.values() if vote == YES),
    'no': sum(1 for vote in votes.values() if vote == NO),
    'mine': votes.get(str(user_id), 0),
    'can': is_open and user_id != author_id,
  }


def sort_comments(comments, me):
  """The answer that opened it, their own, then the best liked first."""
  return comments[:1] + sorted(
    comments[1:],
    key=lambda c: (c['user'] != me, -sum(c['votes'].values())),
  )


def step(change_dbs):
  """Changes whenever anything in the ideas does."""
  state = repr([(db.key.id(), db.modified) for db in change_dbs])
  return hashlib.md5(state.encode()).hexdigest()


def waiting(user_db):
  """How many open ideas of others this member hasn't voted on, for the
  Poker page. None when nothing is open, or for whoever has no say."""
  if not can_join(user_db):
    return None
  open_dbs = [db for db in current() if db.status == 'open']
  if not open_dbs:
    return None
  me = user_db.key.id()
  return sum(1 for db in open_dbs if db.user_key.id() != me and str(me) not in db.votes)


def for_page(user_db):
  """What the rules page shows to this member, one who can_join()."""
  change_dbs = current()
  ids = {db.user_key.id() for db in change_dbs}
  ids.update(comment['user'] for db in change_dbs for comment in db.comments)
  keys = [ndb.Key(model.User, user_id) for user_id in ids]
  people = {key.id(): db for key, db in zip(keys, former.members(keys))}
  me = user_db.key.id()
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
          for comment in sort_comments(db.comments, me)
        ],
        'can_comment': can_comment(user_db, db) and not find_comment(db, me),
      }
    )
  return {
    'rows': rows,
    'step': step(change_dbs),
    'shown': SHOWN,
    'can_add': not any(row['is_mine'] and row['is_open'] for row in rows),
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
  """Writes the member's one comment, or changes it."""
  change_db = _open(change_id)
  text = clean(text, MAX_COMMENT)
  if not change_db or not text or not can_comment(user_db, change_db):
    return False
  comments = [dict(c) for c in change_db.comments]
  old = next((c for c in comments if c['user'] == user_db.key.id()), None)
  if old and old['text'] == text:
    return True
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
  if is_founder(user_db) and not change_db.opened:
    change_db.opened = datetime.utcnow()
  change_db.put()
  return True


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
  change_db.decided = datetime.utcnow()
  change_db.edition = EDITION
  change_db.put()
  return change_db
