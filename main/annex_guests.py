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
   it stays but the last one's first answer, until they start again.
6. Whoever is in has one week a month, whenever they want, for as long as they have paid. There
   is one guest at a time and four a month, so a week is free or it is taken, and nobody but the
   ones who run it sees by whom. For one more in the same month they say why, once.
7. They ring for one of CALLS. Without a subscription it still rings, and the bill is double.
8. The bill comes after their stay, with everything in it. Nobody gets another month before
   they have paid it, so the door closes by itself.
9. While their week lasts there is a mark next to their name on every page (marks()), for them
   and for whoever runs it."""

from calendar import monthrange
from datetime import date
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
MOST = 4  # guests a month
AHEAD = 10  # weeks that they can see
FREE = 2  # months for the first one
CALLS = ('come', 'talk')
LINES = ('asked', 'got', 'did', 'helped', 'they')  # what a bill is about
BOTTLE = 2  # times that one of them has to pay, and it is open

# by: who asked them. at: when. yes, no: when they said so. clear: when they last won the game.
# shut: when they lost it. answers: in the order of the questions. draft: the one that they went
# back to. done: when the last one was in. sent: when they sent them. let, out: when they got in,
# or didn't. before: the times that they were asked and it came to nothing.
# fee: when they paid to be written in. until: the last day that is paid for. weeks: the Mondays
# of theirs. more: {week, why, at}, one more in the same month, which has no answer yet.
# pays: the days that they paid for something. call: {what, at, late, seen}, the bell that they rang
# last, while it is on, and calls the ones before it. bills: [{at, who, level, lines, total, late,
# happy, paid}], the last one last.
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
  'fee': '',
  'until': '',
  'weeks': [],
  'more': None,
  'pays': [],
  'call': None,
  'calls': [],
  'bills': [],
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
  return kept_in(model.RunLog.get_by_id(log))


def kept_in(log_db):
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


###############################################################################
# Their weeks
###############################################################################
def monday(day):
  return day - timedelta(days=day.weekday())


def mondays(today):
  return [monday(today) + timedelta(weeks=n) for n in range(AHEAD)]


def has_paid(guest, today):
  return bool(guest and guest['let'] and guest['until'] >= today.isoformat())


def is_here(guest, today):
  return has_paid(guest, today) and monday(today).isoformat() in guest['weeks']


def taken(guests, today):
  """{the Monday: the id of the guest}, with what waits for an answer. The weeks of whoever has
  stopped paying are free again."""
  return {
    week: user_id
    for user_id, guest in guests.items()
    if has_paid(guest, today)
    for week in [*guest['weeks'], *([guest['more']['week']] if guest['more'] else [])]
  }


def offer(guests, user_id, week, today):
  """What a week is for one of them: mine, waits, taken, free, more (they have one that month
  already, so they say why) or '' when there is nothing to do about it."""
  guest, month = guests[user_id], week[:7]
  if week in guest['weeks']:
    return 'mine'
  if guest['more'] and guest['more']['week'] == week:
    return 'waits'
  weeks = taken(guests, today)
  if week in weeks or sum(one[:7] == month for one in weeks) >= MOST:
    return 'taken'
  if not has_paid(guest, today):
    return ''
  theirs = sum(one[:7] == month for one in guest['weeks'])
  if not theirs:
    return 'free'
  return 'more' if theirs == 1 and not guest['more'] else ''


@ndb.transactional()
def book(user_id, week, why, today, now):
  """All of them are looked at together, so that no two get the same week."""
  log_db = model.RunLog.get_by_id(GUESTS)
  guests = kept_in(log_db)
  if user_id not in guests or week not in [day.isoformat() for day in mondays(today)]:
    return False
  guest, what = guests[user_id], offer(guests, user_id, week, today)
  if what == 'free':
    guest = guest | {'weeks': sorted([*guest['weeks'], week])}
  elif what == 'more' and why.strip():
    more = {'week': week, 'why': why.strip()[:LONGEST], 'at': now.isoformat()}
    guest = guest | {'more': more}
  else:
    return False
  log_db.data = {**log_db.data, str(user_id): guest}
  log_db.put()
  return True


def unbooked(guest, week, today):
  """Not once it has begun."""
  if not guest or week <= today.isoformat():
    return None
  if guest['more'] and guest['more']['week'] == week:
    return guest | {'more': None}
  if week not in guest['weeks']:
    return None
  return guest | {'weeks': [one for one in guest['weeks'] if one != week]}


def more_said(guest, what):
  if not guest or not guest['more']:
    return None
  weeks = [*guest['weeks'], guest['more']['week']] if what == 'more-yes' else guest['weeks']
  return guest | {'weeks': sorted(weeks), 'more': None}


def marks(viewer_db, today):
  """The users with a mark next to their name, as viewer_db sees the pages."""
  if not viewer_db:
    return []
  here = [user_id for user_id, guest in kept().items() if is_here(guest, today)]
  if here and not annex.is_in(viewer_db):
    return [user_id for user_id in here if user_id == viewer_db.key.id()]
  return here


###############################################################################
# What they have paid
###############################################################################
def month_after(day, months=1):
  month = day.month - 1 + months
  year, month = day.year + month // 12, month % 12 + 1
  return day.replace(year=year, month=month, day=min(day.day, monthrange(year, month)[1]))


def paid(guest, what, before, today):
  """fee: once. month: one more after what they have. free: the two that the first one gets. back:
  the last day as it was before that. before: what whoever tapped it saw, against two taps."""
  if not guest or not guest['let'] or guest['until'] != before:
    return None
  if what == 'fee':
    return guest | {'fee': '' if guest['fee'] else today.isoformat()}
  last = date.fromisoformat(before) if before else None
  if what == 'back':
    if not last:
      return None
    return guest | {'until': month_after(last, -1).isoformat(), 'pays': guest['pays'][:-1]}
  if owes(guest):
    return None
  start = last if last and last >= today else today
  if what == 'free':
    return guest | {'until': month_after(start, FREE).isoformat()}
  pays = [*guest['pays'], today.isoformat()]
  return guest | {'until': month_after(start).isoformat(), 'pays': pays}


def owes(guest):
  return any(not bill['paid'] for bill in guest['bills'])


def is_bottle_open(guests):
  return any(len(guest['pays']) >= BOTTLE for guest in guests.values())


###############################################################################
# The bell and the bill
###############################################################################
def rung(guest, what, today, now):
  """One at a time. off: they took it back, or it is over."""
  if not guest or not guest['let'] or guest['out']:
    return None
  if what == 'off':
    call = guest['call']
    return guest | {'call': None, 'calls': [*guest['calls'], call]} if call else None
  if guest['call'] or what not in CALLS:
    return None
  late = not has_paid(guest, today)
  return guest | {'call': {'what': what, 'at': now.isoformat(), 'late': late, 'seen': ''}}


def answered(guest, now):
  if not guest or not guest['call'] or guest['call']['seen']:
    return None
  return guest | {'call': guest['call'] | {'seen': now.isoformat()}}


def billed(guest, who, lines, total, now):
  """who: which of the characters of the file they were. The level goes up with every stay. It is
  double if any bell since the last one was without a subscription."""
  if not guest or not guest['let'] or owes(guest):
    return None
  calls = [*guest['calls'], *([guest['call']] if guest['call'] else [])]
  last = guest['bills'][-1]['at'] if guest['bills'] else ''
  bill = {
    'at': now.isoformat(),
    'who': who,
    'level': len(guest['bills']),
    'lines': {name: lines.get(name, '').strip()[:LONGEST] for name in LINES},
    'total': total.strip()[:40],
    'late': any(call['late'] and call['at'] > last for call in calls),
    'happy': '',
    'paid': '',
  }
  return guest | {'bills': [*guest['bills'], bill], 'call': None, 'calls': calls}


def bill_said(guest, what, today):
  """yes or no from the guest, paid or unbill from whoever runs it, about the last one."""
  if not guest or not guest['bills'] or guest['bills'][-1]['paid']:
    return None
  *rest, bill = guest['bills']
  if what == 'unbill':
    return guest | {'bills': rest} if not bill['happy'] else None
  if what == 'paid':
    day = today.isoformat()
    return guest | {'bills': [*rest, bill | {'paid': day}], 'pays': [*guest['pays'], day]}
  return guest | {'bills': [*rest, bill | {'happy': what}]}


def merge(user_id, others):
  """The accounts are one from now on."""
  for other in others:
    guest = kept().get(other)
    if guest:
      change(GUESTS, user_id, lambda mine, theirs=guest: None if mine else theirs)
      change(GUESTS, other, lambda _guest: {})
