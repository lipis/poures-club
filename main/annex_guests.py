"""Whoever is asked into the part of the club that annex.py is about.

1. Only a member who was asked gets in, and only whoever runs it, advises them or gave it out
   asks (annex.is_in()). For everybody else, and for the guests about each other, there is
   nothing: not that somebody was asked, nor how many there are.
2. They answer a few questions first, one at a time, with a clear head: a small game stands
   before them, it holds for an hour, and whoever loses it comes back in the morning. What they
   have answered they send off after a night's sleep.
3. Then it is up to whoever runs it. To turn somebody away is for the one who gave it out.
4. The questions and every other word come in the file of annex.py, under 'guest'. Without them
   nobody can be asked.
5. The demo is the same thing for whoever is in on it, with the night in one tap. Nothing of
   it stays but the last one's first answer, until they start again."""

from datetime import datetime
from datetime import time
from datetime import timedelta

from google.appengine.ext import ndb

import annex
import branches
import model
import slam_store
from invites import QUIET

GUESTS, DEMO = 'annex-guests', 'annex-demo'  # the model.RunLog of each: {the id of a user: guest}
CLEAR = timedelta(hours=1)  # how long a clear head holds
MORNING = time(8)
LONGEST = 300  # letters of an answer

# by: who asked them. at: when. yes, no: when they said so. clear: when they last won the game.
# shut: when they lost it. answers: in the order of the questions. draft: the one that they went
# back to. done: when the last one was in. sent: when they sent them. let, out: when they got in,
# or didn't. before: the times that they were asked and it came to nothing.
EMPTY = {
  'by': 0,
  'at': '',
  'yes': '',
  'no': '',
  'clear': '',
  'shut': '',
  'answers': [],
  'draft': '',
  'done': '',
  'sent': '',
  'let': '',
  'out': '',
  'before': [],
}


def words():
  """What the file says of them, {} without it."""
  return (annex.saved() or {}).get('guest') or {}


###############################################################################
# Where they are
###############################################################################
def morning_after(at):
  """The first morning after a moment, both in UTC."""
  local = slam_store.to_local(at).replace(tzinfo=None)
  morning = datetime.combine(local.date(), MORNING)
  if morning <= local:
    morning += timedelta(days=1)
  return slam_store.to_utc(morning)


def sleeps_on(moment, now):
  return bool(moment) and now < morning_after(datetime.fromisoformat(moment))


def stage(guest, now, questions):
  """door, no, check, tomorrow, ask, sleep, send, waits, let or out."""
  for name, what in (('out', 'out'), ('let', 'let'), ('sent', 'waits'), ('no', 'no')):
    if guest[name]:
      return what
  if not guest['yes']:
    return 'door'
  if sleeps_on(guest['shut'], now):
    return 'tomorrow'
  has_all = len(guest['answers']) >= questions
  if has_all and sleeps_on(guest['done'], now):
    return 'sleep'
  if not guest['clear'] or now - datetime.fromisoformat(guest['clear']) > CLEAR:
    return 'check'
  return 'send' if has_all else 'ask'


# What a guest can do in each of them.
TAPS = {
  'door': ('yes', 'no'),
  'check': ('clear', 'shut'),
  'ask': ('answer', 'back'),
  'send': ('send', 'redo'),
}


def tapped(guest, what, text, now, questions):
  """The guest after a tap of theirs, None when there is no such tap where they are."""
  if what not in TAPS.get(stage(guest, now, questions), ()):
    return None
  answers, at = guest['answers'], now.isoformat()
  if what == 'answer':
    text = text.strip()[:LONGEST]
    if not text:
      return None
    answers = [*answers, text]
    done = at if len(answers) >= questions else ''
    return guest | {'answers': answers, 'draft': '', 'done': done}
  if what == 'back':
    return guest | {'answers': answers[:-1], 'draft': answers[-1]} if answers else None
  if what == 'redo':
    return guest | {'answers': [], 'draft': answers[0], 'done': ''}
  return guest | {{'send': 'sent'}.get(what, what): at}


def judged(guest, what, now):
  """let or out for whoever waits, and undo for as long as they haven't heard."""
  if what == 'undo':
    said = guest['let'] or guest['out']
    if not said or now > datetime.fromisoformat(said) + QUIET:
      return None
    return guest | {'let': '', 'out': ''}
  if not guest['sent'] or guest['let'] or guest['out']:
    return None
  return guest | {what: now.isoformat()}


###############################################################################
# What is kept
###############################################################################
def kept(log=GUESTS):
  log_db = model.RunLog.get_by_id(log)
  return {int(key): EMPTY | one for key, one in log_db.data.items()} if log_db else {}


def guest_of(user_db, log=GUESTS):
  return kept(log).get(user_db.key.id()) if user_db else None


@ndb.transactional()
def change(log, user_id, how, *args):
  """how(the guest or None, *args) gives what takes its place, {} for nobody, None for as it is."""
  log_db = model.RunLog.get_by_id(log) or model.RunLog(id=log, data={})
  guest = log_db.data.get(str(user_id))
  after = how(guest and EMPTY | guest, *args)
  if after is None:
    return None
  rest = {key: one for key, one in log_db.data.items() if key != str(user_id)}
  log_db.data = {**rest, str(user_id): after} if after else rest
  log_db.put()
  return after


def asked(guest, by, now):
  """Whoever said no, or was turned away, can be asked again. All that they said stays."""
  if guest and not (guest['no'] or guest['out']):
    return None
  before = []
  if guest:
    last = {name: value for name, value in guest.items() if value and name != 'before'}
    before = [*guest['before'], last]
  return EMPTY | {'by': by, 'at': now.isoformat(), 'before': before}


def unasked(guest):
  """Until they have said something to it."""
  return {} if guest and not guest['yes'] and not guest['no'] else None


def may_be_asked(user_db):
  return (
    user_db.in_crew
    and not branches.listens(user_db)
    and not any(one.has(user_db) for one in annex.ROLES)
  )


def has_heard(guest, now):
  """Whether there is anything for them yet."""
  return bool(guest) and now >= datetime.fromisoformat(guest['at']) + QUIET


def seen_by_guest(guest, now):
  """An answer that can still be taken back isn't one yet."""
  said = guest['let'] or guest['out']
  if said and now <= datetime.fromisoformat(said) + QUIET:
    return guest | {'let': '', 'out': ''}
  return guest


def merge(user_id, others):
  """The accounts are one from now on."""
  for other in others:
    guest = kept().get(other)
    if guest:
      change(GUESTS, user_id, lambda mine, theirs=guest: None if mine else theirs)
      change(GUESTS, other, lambda _guest: {})
