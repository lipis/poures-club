"""A special poker night (the New Year's one): its rehearsal, and what the people
on its list hear on their phones and when. All of it from Lipis, 2026-12-27:

- It starts as a rehearsal. Its host clicks through everything, nobody else
  finds it and nothing leaves, until they switch it to the real night.
- Nothing leaves at once after that either: QUIET seconds after the last change
  each person hears what is different from what they knew. A slip that was put
  right by then is never said, so nobody gets a message for nothing.
- Whoever is on the list hears that they are invited, whatever changes after
  that, and that they are off the list, with no reason given.
- What shows on a locked screen never says what the night is.

The night keeps what its people know in `told`, so the news is always worked out
from there (waiting()) and never twice. Phone notifications only (push.py), in
deferred tasks."""

from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import club_notify
import i18n
import model
import poker_store
import push

QUIET = 10 * 60  # seconds after the last change before anybody hears of it
SLACK = 5  # seconds more for the task, as no two clocks agree


###############################################################################
# From the rehearsal to the real night, and back while nobody has heard
###############################################################################
def go_official(night_db, now):
  """The host's switch. What was clicked in the rehearsal never happened: the
  money, the start and the answers go, and everyone on the list is asked. The
  list itself, the place and the time stay as they were left."""
  host_id = night_db.user_key.id()

  def switch(db):
    if not db.rehearsal:
      return None  # a second tap
    asked = list(db.invited or {}) + [str(p['user']) for p in db.players if p['user']]
    db.invited = dict((key, 'asked') for key in asked if key != str(host_id))
    db.players = [
      dict(player, seat=None) for player in db.players if player['user'] in (None, host_id)
    ]
    db.actions = []
    db.status, db.closed, db.seconds, db.forgotten = 'open', None, None, False
    db.official = now
    db.told = None

  return poker_store.change(night_db, switch)[1]


def can_go_back(night_db):
  """Until the first of them hears, the switch turns back too."""
  told = (night_db.told or {}).get('people')
  return bool(night_db.special and night_db.official and night_db.secret and not told)


def go_back(night_db):
  def switch(db):
    if not can_go_back(db):
      return 'told-already'
    db.official = None

  return poker_store.change(night_db, switch)[1]


###############################################################################
# What they know, and what they have to hear
###############################################################################
def states(night_db):
  """{member id: 'asked', 'in' or 'no'} of everyone on the list but the host."""
  found = dict(night_db.invited or {})
  for player in night_db.players or []:
    if player['user']:
      found[str(player['user'])] = 'in'
  found.pop(str(night_db.user_key.id()), None)
  return found


def knew(night_db):
  """{member id: what they were when they last heard of it}."""
  return (night_db.told or {}).get('people') or {}


def facts(night_db):
  """What everybody hears about when it changes."""
  return {
    'when': night_db.starts_at.isoformat(),
    'place': night_db.place or '',
    'blinds': night_db.blinds,
    'max': night_db.max_buy_in,
    'later': night_db.later_max or 0,
  }


def tell(night_db, people):
  """These know of the night from now on, as it is ({member id: state})."""
  told = dict(night_db.told or {'facts': facts(night_db)})
  told['people'] = dict(told.get('people') or {}, **people)
  night_db.told = told


def waiting(night_db):
  """What nobody has heard yet: {'invited': [ids], 'out': [ids], 'changed':
  [what]}, with only what there is. Nothing in a rehearsal."""
  if not night_db.special or night_db.rehearsal or night_db.status == 'closed':
    return {}
  now, before = states(night_db), knew(night_db)
  # Whoever said no is asked again like the first time.
  heard = [key for key in now if now[key] != 'no' and before.get(key, 'no') != 'no']
  news = {
    'invited': [key for key in now if now[key] != 'no' and key not in heard],
    'out': [key for key in before if before[key] != 'no' and key not in now],
  }
  if heard and night_db.status == 'open':
    was = night_db.told['facts']
    news['changed'] = [name for name, value in facts(night_db).items() if value != was.get(name)]
  return dict((what, found) for what, found in news.items() if found)


def change(night_db, fn, now=None):
  """poker_store.change() for a special night: what its people have to hear of
  the change leaves QUIET seconds after the last one, and what it took back
  doesn't leave at all. An answer is no news: it holds nobody up."""
  now = now or datetime.utcnow()
  queued = []

  def with_news(db):
    before = waiting(db), facts(db)
    error = fn(db)
    if error:
      return error
    # They know what they said, or what the host said for them.
    here = states(db)
    said = dict((key, here[key]) for key in knew(db) if here.get(key) in ('in', 'no'))
    if said:
      tell(db, said)
    after = waiting(db), facts(db)
    queued[:] = []
    if not after[0]:
      db.news_at = None
    elif after != before or not db.news_at:
      db.news_at = now + timedelta(seconds=QUIET)
      queued.append(db.news_at)

  night_db, error = poker_store.save_change(night_db.key, with_news)
  if not error and queued:
    deferred.defer(send_news, night_db.key, _countdown=QUIET + SLACK)
  return night_db, error


###############################################################################
# Sending it
###############################################################################
def link(night_db):
  """Where every one of them leads: who are you first, then the night."""
  return flask.url_for('poker_invitation', token=night_db.token)


def when_and_where(night_db):
  place = poker_store.place_text(night_db)
  return ' · '.join(part for part in (poker_store.when_text(night_db), place) if part)


def text(what, night_db, changed=(), before=None):
  """(title, body) of a message, in the language of the moment."""
  _ = i18n.gettext
  if what == 'invited':
    return _('Έχεις πρόσκληση'), _(poker_store.INVITATION)
  if what == 'out':
    return _('Είσαι εκτός λίστας'), _('Χωρίς εξηγήσεις. Μίλα με τον οικοδεσπότη.')
  if what == 'off':
    return _('Ακυρώθηκε'), _('Δεν γίνεται τελικά. Ούτε κουβέντα γι’ αυτό.')
  return _(changed_title(night_db, changed, before or {})), when_and_where(night_db)


def changed_title(night_db, changed, before):
  if changed == ['place'] and night_db.place:
    return 'Άλλαξε η γιάφκα' if before.get('place') else 'Βγήκε η γιάφκα'
  if changed == ['when']:
    was = poker_store.to_local(datetime.fromisoformat(before['when'])).date()
    same_day = was == poker_store.to_local(night_db.starts_at).date()
    return 'Άλλαξε η ώρα' if same_day else 'Άλλαξε η μέρα'
  return 'Κάτι άλλαξε'


def send_news(night_key, now=None):
  """Says what is still true of the changes, QUIET seconds after the last of
  them. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db, news, before = _take_news(night_key, now)
  if not news:
    return 0
  heard = 0
  for key in news.get('invited', []):
    heard += _send(night_db, key, 'invited', now)
  for key in news.get('out', []):
    heard += _send(night_db, key, 'out', now)
  if news.get('changed'):
    for key, state in states(night_db).items():
      if state != 'no' and key not in news.get('invited', []):
        heard += _send(night_db, key, 'changed', now, news['changed'], before)
  return heard


@ndb.transactional()
def _take_news(night_key, now):
  """(night, its news, the facts as they knew them). They count as told from
  here on, so a task that runs twice says it once."""
  night_db = night_key.get(use_cache=False)
  if not night_db or not night_db.news_at or night_db.news_at > now:
    return night_db, None, None  # changed again since, and a later task has it
  news, before = waiting(night_db), (night_db.told or {}).get('facts')
  here = states(night_db)
  night_db.told = {
    'people': dict((k, s) for k, s in here.items() if s != 'no' or k in knew(night_db)),
    'facts': facts(night_db),
  }
  night_db.news_at = None
  night_db.step = (night_db.step or 0) + 1
  night_db.by_site = True
  night_db.put()
  night_db.by_site = False
  return night_db, news, before


def send_late(now):
  """Every hour: what should have left and didn't, if a task ever gets lost."""
  due = now - timedelta(minutes=5)
  nights = [night_db for night_db in poker_store.unclosed() if night_db.news_at]
  return sum(send_news(night_db.key, now) for night_db in nights if night_db.news_at < due)


def _send(night_db, key, what, now, changed=(), before=None):
  user_db = model.User.get_by_id(int(key))
  if not user_db:
    return False
  with push.in_lang(user_db):
    title, body = text(what, night_db, changed, before)
    url = link(night_db)
    if what in ('out', 'off'):
      host_db = night_db.user_key.get()
      url = flask.url_for('player_profile', username=host_db.username) if host_db else '/'
  # Off the list takes the place of the invitation on the phone, and rings.
  tag = 'poker-%s-%s' % ('changed' if what == 'changed' else 'invited', night_db.ref)
  ttl = push.TTL if what in ('out', 'off') else push.ttl_until(night_db.starts_at, now)
  return push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True)


###############################################################################
# Called off, and on again
###############################################################################
def queue_off(deleted_db):
  """The host deleted it: whoever knows of it hears, unless it is back by then."""
  if any(state != 'no' for state in knew(deleted_db.night).values()):
    deferred.defer(send_off, deleted_db.key, _countdown=QUIET)


def send_off(deleted_key, now=None):
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  deleted_db = _take_off(deleted_key, now)
  if not deleted_db:
    return 0
  people = knew(deleted_db.night).items()
  return sum(_send(deleted_db.night, key, 'off', now) for key, state in people if state != 'no')


@ndb.transactional()
def _take_off(deleted_key, now):
  deleted_db = deleted_key.get(use_cache=False)
  if not deleted_db or deleted_db.told:
    return None  # back already, or a task that runs twice
  if deleted_db.created + timedelta(seconds=QUIET) > now + timedelta(seconds=30):
    return None  # the tests run their tasks at once
  deleted_db.told = True
  deleted_db.put()
  return deleted_db


def back(deleted_db):
  """It is on again. Whoever heard that it wasn't is invited like the first
  time; for the rest it was never off."""

  def again(db):
    if deleted_db.told:
      db.told = None

  change(deleted_db.night, again)
