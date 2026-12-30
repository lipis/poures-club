"""The training of whoever runs a part of the club (branches.py), on one page that goes down with
the thumb (Lipis, 2026-12-30: "what they have to do in one scroll down, like how much they
completed ... you have to read the rules and say accept").

1. Its steps are the notifications on their phone, what is in their hands, and one or two things
   that they try right there on somebody made up (Branch.steps), so that nothing can go wrong. The
   last one is a yes to the rules, once the others are done.
2. "I did it" is their word for it, and what the site finds out by itself is ticked for them
   (Step.seen). "I didn't get it" goes to LISTENS, with the step that it is about, and the answer
   is written under that step (branch_talk.py).
3. Whoever is given a branch from now on finds it locked until that yes, and everything of it opens
   together. Until then it is run by whoever runs it while it is nobody's. Whoever had one before
   there was a training keeps it open while they do the steps, however long that takes.
4. Until the yes, a line on top of the pages says how far they are and what comes next. It waits
   as long as the notification does, since what was a slip is never said, and they can put it off
   for the day.
5. LISTENS has none, being the one who wrote the rules. The admins see how far each of them is,
   and the page as it is for them (control/training.py)."""

import collections
from datetime import datetime

from google.appengine.ext import ndb

import branches
import invites
import push

PHONE, CAN, RULES = 'phone', 'can', 'rules'
# The same in all of the clubs: whoever has done it for one knows it.
SAME = ('members', 'invite', 'message')

FIRST = (
  branches.Step(
    PHONE,
    'Άνοιξε τις ειδοποιήσεις',
    'Όταν κάποιος σε χρειάζεται, χτυπάει το κινητό σου.',
    seen=push.has_devices,
  ),
  branches.Step(CAN, 'Δες τι είναι στα χέρια σου'),
)
LAST = branches.Step(
  RULES, 'Πες ναι στους κανόνες', 'Διάβασέ τους ως το τέλος. Ισχύουν από τη στιγμή που λες ναι.'
)

# How far somebody is with a branch. rows: its steps, the yes too. did: how many of them are
# done. next: the first that isn't, None after the last. locked: whether its room is. over: the
# day of the yes.
Progress = collections.namedtuple('Progress', 'branch rows did next locked over')
Row = collections.namedtuple('Row', 'step done')


def steps_of(branch):
  return (*FIRST, *branch.steps, LAST)


def progress(branch, user_db=None, phones=None):
  """Without user_db as it is for whoever gets it next. phones: the keys of everybody with a
  device on, for whoever asks about many of them."""
  told = user_db.training if user_db else {}
  entry = told.get(branch.key) or {}
  over = entry.get('done')
  did = set(entry.get('did', ()))
  did.update(key for one in told.values() for key in one.get('did', ()) if key in SAME)

  def is_done(step):
    if over or step.key in did:
      return True
    if step.key == PHONE and phones is not None:
      return bool(user_db) and user_db.key in phones
    return bool(user_db and step.seen and step.seen(user_db))

  rows = [Row(step, is_done(step)) for step in steps_of(branch)]
  return Progress(
    branch,
    rows,
    sum(row.done for row in rows),
    next((row.step for row in rows if not row.done), None),
    branch.is_locked(user_db) if user_db else True,
    datetime.fromisoformat(over).date() if over else None,
  )


def is_over(branch, user_db):
  return bool((user_db.training.get(branch.key) or {}).get('done'))


def takes(branch, user_db):
  """Whether somebody has a training to do, or done, for a branch."""
  return branch.has(user_db) and not branches.listens(user_db)


def waits(branch, user_db):
  """Whether somebody has one for a branch that isn't over."""
  return takes(branch, user_db) and not is_over(branch, user_db)


def todo(user_db):
  """The branches with a training that isn't over, first what is locked. A quiet one says so
  only in its own room."""
  found = [
    branch
    for branch in branches.BRANCHES.values()
    if not branch.quiet and waits(branch, user_db) and branch.url()
  ]
  return sorted(found, key=lambda branch: not branch.is_locked(user_db))


def line(user_db, now, today):
  """The Progress of the one that is on top of the pages, None when nothing is."""
  if user_db.training_hidden == today:
    return None
  for branch in todo(user_db):
    given = (user_db.training.get(branch.key) or {}).get('given')
    if not given or now >= datetime.fromisoformat(given) + invites.QUIET:
      return progress(branch, user_db)
  return None


###############################################################################
# What changes it
###############################################################################
def give(user_db, key, now):
  """A branch is theirs from now on, and locked if they have never been through its training. The
  caller saves."""
  entry = user_db.training.get(key) or {}
  if not entry.get('done'):
    given = now.isoformat(timespec='seconds')
    user_db.training = {**user_db.training, key: {**entry, 'given': given}}


@ndb.transactional()
def did(user_key, branch, step_key):
  user_db = user_key.get()
  entry = user_db.training.get(branch.key) or {}
  done = list(dict.fromkeys([*entry.get('did', ()), step_key]))
  user_db.training = {**user_db.training, branch.key: {**entry, 'did': done}}
  user_db.put()


@ndb.transactional()
def accept(user_key, branch, day):
  """The yes: they know the rules, and all of it is open."""
  user_db = user_key.get()
  entry = user_db.training.get(branch.key) or {}
  user_db.training = {**user_db.training, branch.key: {**entry, 'done': day.isoformat()}}
  branch.read(user_db, day)
  user_db.put()


def merge(user_db, other_db):
  """The two accounts are one from now on: what they did with either of them counts, and nothing
  of theirs is locked. The caller saves."""
  both = {}
  for told in (other_db.training, user_db.training):
    for key, entry in told.items():
      did_too = both.get(key, {}).get('did', ())
      both[key] = {**both.get(key, {}), **entry}
      both[key]['did'] = list(dict.fromkeys([*did_too, *entry.get('did', ())]))
      both[key].pop('given', None)
  user_db.training = both
