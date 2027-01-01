"""The training of whoever runs a part of the club (branches.py), on one page that goes down with
the thumb (Lipis, 2026-12-30: "what they have to do in one scroll down, like how much they
completed ... you have to read the rules and say accept").

1. Its steps are the notifications on their phone, and one or two things that they try right there
   on somebody made up (Branch.steps), so that nothing can go wrong. The last one is their
   contract (hiring.py): everything that is in their hands, everything that isn't and what we ask
   of them, on one sheet of paper. They sign it once the others are done.
2. "I did it" is their word for it, and what the site finds out by itself is ticked for them
   (Step.seen). "I didn't get it" goes to LISTENS, with the step that it is about, and the answer
   is written under that step (branch_talk.py).
3. Whoever is given a branch from now on finds it locked until they sign, and everything of it
   opens together. Until then it is run by whoever runs it while it is nobody's, no page says
   whose it is going to be, and they can also say no to it.
4. Whoever runs one already, because it was theirs before there was a contract or because they are
   an admin, is only asked to sign (Lipis, 2026-12-31: "ask them to sign if they didn't"). It
   stays open for them, however long that takes, the contract comes first on their page and the
   steps are there to try, if they like. What LISTENS has is the same without any steps, being
   the one who wrote the rules, and so are the two contracts on top (Branch.top).
5. Until they sign, a line on top of the pages says how far they are and what comes next. It
   waits as long as the notification does, since what was a slip is never said, and they can put
   it off for the day. No phone rings for it.
6. The admins see how far each of them is, and the page as it is for them
   (control/training.py)."""

import collections
from datetime import datetime

from google.appengine.ext import ndb

import branches
import invites
import push

PHONE, RULES = 'phone', 'rules'
# The same in all of the clubs: whoever has done it for one knows it.
SAME = ('members', 'invite', 'message')

FIRST = (
  branches.Step(
    PHONE,
    'Άνοιξε τις ειδοποιήσεις',
    'Όταν κάποιος σε χρειάζεται, χτυπάει το κινητό σου.',
    seen=push.has_devices,
  ),
)
LAST = branches.Step(
  RULES,
  'Υπόγραψε το συμβόλαιο',
  'Διάβασέ το ως το τέλος. Ισχύει από τη στιγμή που υπογράφεις.',
)

# How far somebody is with a branch. rows: its steps, the contract too. did: how many of them
# are done. next: the first that isn't, None after the last. locked: whether its room is. over:
# the day that they signed, the first time. signed: the day that they signed what it says now,
# None once a rule has changed.
Progress = collections.namedtuple('Progress', 'branch rows did next locked over signed')
Row = collections.namedtuple('Row', 'step done')


def steps_of(branch, user_db=None):
  """user_db: whose steps they are, None for whoever gets it next."""
  if branch.top or branches.listens(user_db):
    return (LAST,)
  return (*FIRST, *branch.steps, LAST)


def told(user_db, branch):
  """What is kept of somebody and a branch (User.training)."""
  return user_db.training.get(branch.key) or {}


def progress(branch, user_db=None, phones=None):
  """Without user_db as it is for whoever gets it next. phones: the keys of everybody with a
  device on, for whoever asks about many of them."""
  entry = told(user_db, branch) if user_db else {}
  over = entry.get('done')
  did = set(entry.get('did', ()))
  if user_db:
    did.update(k for one in user_db.training.values() for k in one.get('did', ()) if k in SAME)

  def is_done(step):
    if over or step.key in did:
      return True
    if step.key == PHONE and phones is not None:
      return bool(user_db) and user_db.key in phones
    return bool(user_db and step.seen and step.seen(user_db))

  rows = [Row(step, is_done(step)) for step in steps_of(branch, user_db)]
  return Progress(
    branch,
    rows,
    sum(row.done for row in rows),
    next((row.step for row in rows if not row.done), None),
    branch.is_locked(user_db) if user_db else True,
    datetime.fromisoformat(over).date() if over else None,
    signed_on(branch, user_db) if over else None,
  )


def is_over(branch, user_db):
  return bool(told(user_db, branch).get('done'))


def signed_on(branch, user_db):
  """The day that they signed what the contract says now, None before that and once a rule has
  changed."""
  return branch.read_on(user_db) if is_over(branch, user_db) else None


def is_news(branch, user_db, now):
  """Whether they are still to hear that it is theirs (branch_talk.given()). Not once they have
  seen their contract."""
  entry = told(user_db, branch)
  if not entry.get('given') or entry.get('done') or entry.get('opened'):
    return False
  return now < datetime.fromisoformat(entry['given']) + invites.QUIET


def of(user_db, now):
  """The branches that they have signed for, or have to, as many as the pages may name: first
  what is locked. A quiet one is named only in its own room."""
  found = [
    branch
    for branch in branches.BRANCHES.values()
    if not branch.quiet
    and branch.has(user_db)
    and not is_news(branch, user_db, now)
    and not told(user_db, branch).get('no')
    and (branch.url() or branch.is_locked(user_db))  # some open with the signature
  ]
  return sorted(found, key=lambda branch: not branch.is_locked(user_db))


def waiting(user_db, now):
  """The Progress of the first that waits for their signature, None when nothing does."""
  first = next((one for one in of(user_db, now) if not is_over(one, user_db)), None)
  return progress(first, user_db) if first else None


###############################################################################
# What changes it
###############################################################################
def give(user_db, key, now):
  """A branch is theirs from now on, and locked until they sign for it. Whoever had it once has
  nothing to learn again, only to sign. The caller saves."""
  branch = branches.BRANCHES[key]
  did = list(told(user_db, branch).get('did', ()))
  if is_over(branch, user_db):
    did = [step.key for step in steps_of(branch) if step.key != RULES]
  given = now.isoformat(timespec='seconds')
  user_db.training = {**user_db.training, key: {'given': given, 'did': did}}


@ndb.transactional()
def change(user_key, branch, **more):
  """Writes something down about somebody and a branch, and with None rubs it out."""
  user_db = user_key.get()
  entry = {**told(user_db, branch), **more}
  entry = {name: value for name, value in entry.items() if value is not None}
  user_db.training = {**user_db.training, branch.key: entry}
  user_db.put()


@ndb.transactional()
def did(user_key, branch, step_key):
  user_db = user_key.get()
  change(
    user_key, branch, did=list(dict.fromkeys([*told(user_db, branch).get('did', ()), step_key]))
  )


@ndb.transactional(xg=True)  # a contract may be saved too (annex.py)
def sign(user_key, branch, day, wants=''):
  """Their signature: they know the rules, and all of it is open. Another one later on is for
  whatever has changed in it since. wants: what they wrote on it themselves."""
  user_db = user_key.get()
  entry = {'done': day.isoformat(), **told(user_db, branch)}
  entry.pop('no', None)
  if wants:
    entry['wants'] = wants
  user_db.training = {**user_db.training, branch.key: entry}
  branch.read(user_db, day)
  user_db.put()


@ndb.transactional()
def sign_for_club(user_key, branch, admin_db, day):
  """The other signature, on a contract of LISTENS (hiring.club_line). Returns whether it is: only
  the first one counts."""
  if told(user_key.get(), branch).get('by'):
    return False
  change(user_key, branch, by=[admin_db.key.id(), day.isoformat()])
  return True


def merge(user_db, other_db):
  """The two accounts are one from now on: what they did with either of them counts, and nothing
  of theirs is locked. The caller saves."""
  both = {}
  for entries in (other_db.training, user_db.training):
    for key, entry in entries.items():
      did_too = both.get(key, {}).get('did', ())
      both[key] = {**both.get(key, {}), **entry}
      both[key]['did'] = list(dict.fromkeys([*did_too, *entry.get('did', ())]))
      for name in ('given', 'no'):
        both[key].pop(name, None)
  user_db.training = both
