"""What is said about a branch (branches.py), all of it on the phone and nothing by email:

1. To whoever just got one, after QUIET, with its training a tap away (training.py). Not to
   whoever lost one.
2. What they say from their room to the one who listens, after SLIP, or which step of the
   training they didn't get.
3. The line that comes back.

The last two are kept (model.BranchNote) for the two of them, and nobody else hears of them."""

import collections
from datetime import datetime
from datetime import timedelta
import textwrap

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import branches
import club_notify
import clubs
import i18n
import invites
import model
import push
import training

QUIET = invites.QUIET
SLIP = 60  # seconds to take back what they said, before the phone of the other one rings
LONGEST = 1000  # letters of what somebody says
ON_A_PHONE = 300  # and of what a notification has room for
LAST = 3  # of what they have said, in their room

# step: of the training, for whoever didn't get it.
Said = collections.namedtuple('Said', 'db user_db branch step')


###############################################################################
# Somebody got a branch
###############################################################################
def queue_given(branch, user_db, by_db):
  if user_db.key != by_db.key:
    seconds = QUIET.total_seconds()
    deferred.defer(given, branch.key, user_db.key, by_db.key, _countdown=seconds)


def given(key, user_key, by_key):
  club_notify.ensure_config()
  user_db, by_db = ndb.get_multi([user_key, by_key])
  if not user_db or not by_db:
    return
  with push.in_lang(user_db):
    branch = branches.BRANCHES.get(key)
    if not branch or not branch.has(user_db):
      return  # it was a slip, or it is somebody else's by now
    if key in clubs.KEYS:
      title, body = push.new_captain_text(key, by_db)
    else:
      title = i18n.gettext(branch.title)
      if not branch.secret:
        title += ': ' + i18n.gettext(branch.name)
      body = i18n.gettext('Σου το έδωσε: {name}.', name=push.signed(by_db))
    url = branch.url()
    if branch.is_locked(user_db):
      body += ' ' + i18n.gettext('Πρώτα λίγα βήματα: με το τελευταίο ανοίγει η πίσω πόρτα.')
      url = flask.url_for('branch_training', key=key)
  push.send(user_db, title, body, url or '/', tag='branch-%s' % key)


def name_of(user_db):
  return user_db.nickname or user_db.name


###############################################################################
# What they say, and what they hear back
###############################################################################
def say(branch, user_db, text, step=''):
  last = next(iter(last_of(branch, user_db)), None)
  if last and (last.text, last.step) == (text, step) and not last.answered and is_fresh(last):
    return last  # a second tap
  note_db = model.BranchNote(branch=branch.key, user_key=user_db.key, step=step, text=text)
  note_db.put()
  deferred.defer(said, note_db.key, _countdown=SLIP)
  return note_db


def is_fresh(note_db):
  return datetime.utcnow() - note_db.created < timedelta(seconds=SLIP)


def answer(note_db, text):
  note_db.answer, note_db.answered = text, datetime.utcnow()
  note_db.put()
  deferred.defer(answered, note_db.key, _countdown=SLIP)


def take_back(note_db, user_db):
  """What somebody just said, or their answer to it. Nothing happens to what the other one
  has a word on already."""
  if note_db.answered:
    if branches.listens(user_db):
      note_db.answer, note_db.answered = '', None
      note_db.put()
  elif note_db.user_key == user_db.key:
    note_db.key.delete()


def said(note_key):
  club_notify.ensure_config()
  note_db, listener_db = note_key.get(), branches.listener()
  user_db = note_db.user_key.get() if note_db else None  # it may be taken back
  if not user_db or not listener_db:
    return
  with push.in_lang(listener_db):
    title = title_of(user_db, note_db.branch)
    text = ' '.join(filter(None, (about(note_db), note_db.text)))
    url = flask.url_for('admin_branches', _anchor='note-%d' % note_key.id())
  push.send(listener_db, title, short(text), url, tag='branch-note-%d' % note_key.id())


def answered(note_key):
  club_notify.ensure_config()
  note_db, listener_db = note_key.get(), branches.listener()
  user_db = note_db.user_key.get() if note_db else None
  if not user_db or not listener_db or not note_db.answered:
    return
  with push.in_lang(user_db):
    title = title_of(listener_db, note_db.branch)
    branch = branches.BRANCHES.get(note_db.branch)
    url = branch.url() if branch else ''
    if url and (note_db.step or branch.is_locked(user_db)):
      anchor = 'step-%s' % note_db.step if note_db.step else None
      url = flask.url_for('branch_training', key=branch.key, _anchor=anchor)
  push.send(
    user_db, title, short(note_db.answer), url or '/', tag='branch-answer-%d' % note_key.id()
  )


def title_of(user_db, key):
  """'Nikos · Tennis'."""
  branch = branches.BRANCHES.get(key)
  if not branch:
    return name_of(user_db)
  return '%s · %s' % (
    name_of(user_db),
    i18n.gettext(branch.title if branch.secret else branch.name),
  )


def step_of(note_db):
  """The step of the training that they didn't get, None when it is about something else."""
  branch = branches.BRANCHES.get(note_db.branch)
  steps = training.steps_of(branch) if branch and note_db.step else ()
  return next((step for step in steps if step.key == note_db.step), None)


def about(note_db):
  """The same in a sentence, '' for the rest."""
  step = step_of(note_db)
  return i18n.gettext('Δεν το κατάλαβα: «{step}».', step=i18n.gettext(step.title)) if step else ''


def short(text):
  return textwrap.shorten(text, ON_A_PHONE, placeholder='…')


def last_of(branch, user_db):
  """What they have said from the room of a branch, the last one first."""
  note_dbs = [db for db in model.BranchNote.of(user_db.key) if db.branch == branch.key]
  return sorted(note_dbs, key=lambda db: db.created, reverse=True)[:LAST]


def asked(branch, user_db):
  """{a step of its training: the last thing they said about it}"""
  note_dbs = sorted(model.BranchNote.of(user_db.key), key=lambda db: db.created)
  return {db.step: db for db in note_dbs if db.step and db.branch == branch.key}


def everything():
  """For whoever listens: what waits for an answer first, and inside of each the last one
  first."""
  note_dbs = model.BranchNote.query().fetch()
  user_dbs = dict(
    zip([db.user_key for db in note_dbs], ndb.get_multi([db.user_key for db in note_dbs]))
  )
  note_dbs.sort(key=lambda db: (not db.answered, db.answered or db.created), reverse=True)
  return [
    Said(db, user_dbs[db.user_key], branches.BRANCHES.get(db.branch), step_of(db))
    for db in note_dbs
    if user_dbs[db.user_key]
  ]


def waiting():
  """How many wait for an answer."""
  return model.BranchNote.query(model.BranchNote.answered == None).count()  # noqa: E711


def forget(user_keys, kept=None):
  """Somebody is deleted, or two members are one from now on: kept is that one's key."""
  note_dbs = [db for user_key in user_keys for db in model.BranchNote.of(user_key)]
  if kept:
    for note_db in note_dbs:
      note_db.user_key = kept
    ndb.put_multi(note_dbs)
  else:
    ndb.delete_multi([db.key for db in note_dbs])
