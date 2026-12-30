"""The contracts of whoever runs a part of the club (Lipis, 2026-12-30: "I'm the CEO of Poures.
And I'm giving contracts to the different departments").

1. Poures plays a company here: LISTENS (branches.py) is its CEO, a branch is a department, and
   whoever gets one is hired. It is a game between friends, so there is nothing about money or
   the law in it.
2. A contract is one sheet of paper at the end of the training (training.py): the job, the rules
   of the branch, its own small print, room for what they want to do there in their own words, and
   two signatures. The CEO has signed already. Theirs is the yes to the rules, and nobody asks
   for another one.
3. For as long as the job is theirs the contract is one tap away, in the room and in the menu of
   their account. When a rule changes, whatever is new in it has a mark and they sign again.
   Nothing closes until they do.
4. Or they say "No, thanks". For QUIET nothing happens, so that they can change their mind. Then
   the job is nobody's again, and the CEO hears it.
5. The link of a contract opens for one person. It says neither the job nor the name, and nobody
   makes up another one (secret_pages.seal). In a chat it shows the paper, with the job on it only
   if everybody may know that there is one (Branch.known).
6. An open position is a branch with nobody that the CEO looks for somebody for (Config.jobs).
   Whoever may have it finds it in /jobs/ and says "I want it", in as many words as they like, or
   tells the CEO about a job that nobody has thought of yet. One that not everybody may know of
   is never there."""

import copy
from datetime import datetime
import hmac

from google.appengine.ext import deferred
from google.appengine.ext import ndb

import branch_talk
import branches
import club_notify
import clubs
import config
import model
import push
import secret_pages
import training

QUIET = training.invites.QUIET
JOB, NAME = 5, 8  # letters of a link: which job it is for, and then who

IDEA = 'idea'  # instead of a branch, for a job that we don't have


###############################################################################
# Who gets it
###############################################################################
def fields_of(branch, user_db):
  """What says whether it is theirs, as it is now."""
  return {name: copy.copy(getattr(user_db, name)) for name in branch.fields}


def hand_to(branch, to_db, user_dbs, detail=''):
  """It is theirs from now on, and with None nobody's. user_dbs: everybody, the closed accounts
  too, or one that opens again would bring back what somebody else has by then. Returns what
  whoever changed had before, by their id, which is what save() needs to undo it."""
  had = {db.key.id(): fields_of(branch, db) for db in user_dbs}
  was_db = branch.holder(user_dbs)
  branch.move(user_dbs, to_db, detail)
  has = {db.key.id(): fields_of(branch, db) for db in user_dbs}
  changed = {user_id: fields for user_id, fields in has.items() if fields != had[user_id]}
  if changed:
    is_new = bool(to_db) and to_db is not was_db
    save(changed, (branch.key, to_db.key.id()) if is_new else None)
    branch.moved()
  return {user_id: had[user_id] for user_id in changed}


@ndb.transactional(xg=True)
def save(changed, given=None):
  """{the id of a member: {field: value}}, over whatever else they have by now. given: the key
  of a branch and the id of whoever just got it, who has its training in front of them."""
  user_dbs = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in changed])
  for user_db in filter(None, user_dbs):
    for name, value in changed[user_db.key.id()].items():
      setattr(user_db, name, value)
    if given and given[1] == user_db.key.id():
      training.give(user_db, given[0], datetime.utcnow())
  ndb.put_multi([db for db in user_dbs if db])


###############################################################################
# Yes or no
###############################################################################
def sign(branch, user_db, day, words=''):
  """Theirs for good, and the CEO hears it. words: what they wrote on it themselves. When they
  sign again because a rule has changed, nobody has to hear about it."""
  was_over = training.is_over(branch, user_db)
  asked = asked_for(branch.key, user_db)
  training.sign(user_db.key, branch, day, words)
  branch.moved()
  close(branch)
  settle(asked)
  if was_over:
    return
  if words and words not in [note_db.text for note_db in asked]:
    branch_talk.say(branch.key, user_db, words, step=branch_talk.SIGNED)
  else:
    deferred.defer(branch_talk.signed, branch.key, user_db.key)


def can_refuse(branch, user_db):
  """Only what they have just been given: whoever runs something already hands it over."""
  return training.takes(branch, user_db) and branch.is_locked(user_db)


def refuse(branch, user_db, now):
  """ "No, thanks". It stays between them and this page for QUIET."""
  said = now.isoformat(timespec='seconds')
  training.change(user_db.key, branch, no=said)
  deferred.defer(refused, branch.key, user_db.key, said, _countdown=QUIET.total_seconds())


def take_no_back(branch, user_db):
  training.change(user_db.key, branch, no=None)


def refused(key, user_key, said):
  """They meant it: the job is nobody's again."""
  club_notify.ensure_config()
  branch, user_db = branches.BRANCHES.get(key), user_key.get()
  if not branch or not user_db or training.told(user_db, branch).get('no') != said:
    return  # they took it back, or said it once more later on
  if can_refuse(branch, user_db):
    settle(asked_for(branch.key, user_db))
    with push.in_lang(user_db):  # as if from a page, for whatever has to know (Branch.moved)
      hand_to(branch, None, model.User.query().fetch())
    training.change(user_key, branch, given=None, opened=None, no=None)
    branch_talk.say(branch.key, user_db, '', step=branch_talk.NO)


###############################################################################
# The link
###############################################################################
def seal(text, letters):
  return secret_pages.seal(config.SECRET_KEY, 'contract:%s' % text, letters)


def ref_of(branch, user_db):
  """What the address of their contract ends in."""
  return seal(branch.key, JOB) + seal('%s:%d' % (branch.key, user_db.key.id()), NAME)


def job_of(ref):
  """The branch that a link is about, None when it isn't one of ours."""
  if len(ref) != JOB + NAME:
    return None
  return next((one for key, one in branches.BRANCHES.items() if seal(key, JOB) == ref[:JOB]), None)


def is_for(ref, branch, user_db):
  return bool(user_db) and hmac.compare_digest(ref.encode(), ref_of(branch, user_db).encode())


###############################################################################
# The open positions
###############################################################################
def can_open(branch):
  """Whether the CEO may look for somebody for it, once it is nobody's. A club is shown only to
  its own members, who know of it."""
  return (branch.known or branch.key in clubs.KEYS) and not branch.fixed


def looks_for():
  """The keys of what the CEO looks for somebody for. Read again each time: config.CONFIG_DB is
  only what this instance knew when it started."""
  return model.Config.get_master_db().jobs


def openings():
  """What looks for somebody and has nobody yet."""
  found = [branches.BRANCHES.get(key) for key in looks_for()]
  return [one for one in found if one and can_open(one) and not one.holder()]


def jobs_for(user_db):
  """The ones that somebody may have."""
  return [one for one in openings() if one.may_have(user_db)]


def open_up(branch, on):
  """Looks for somebody from now on, or not any more."""
  config_db = model.Config.get_master_db()
  rest = [key for key in config_db.jobs if key != branch.key]
  config_db.jobs = [*rest, branch.key] if on else rest
  config_db.put()


def close(branch):
  if branch.key in looks_for():
    open_up(branch, False)


def asked_for(key, user_db):
  """What they said when they asked for a job, while it waits for an answer."""
  return [
    note_db
    for note_db in model.BranchNote.of(user_db.key)
    if note_db.step == branch_talk.WANTS and note_db.branch == key and not note_db.answered
  ]


def settle(note_dbs):
  """What they asked for has its answer: the contract itself."""
  for note_db in note_dbs:
    note_db.answered = datetime.utcnow()
  ndb.put_multi(note_dbs)


def who_want(branch):
  """[(member, what they said)] of whoever asked for it, the first one first."""
  note_dbs = model.BranchNote.query(model.BranchNote.branch == branch.key).fetch()
  note_dbs = [db for db in note_dbs if db.step == branch_talk.WANTS and not db.answered]
  note_dbs.sort(key=lambda db: db.created)
  user_dbs = ndb.get_multi([db.user_key for db in note_dbs])
  return [(user_db, db.text) for user_db, db in zip(user_dbs, note_dbs) if user_db]
