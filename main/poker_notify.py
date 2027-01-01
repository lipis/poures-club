"""A special poker night (the New Year's one): its rehearsal, and what the people
on its list hear on their phones and when. All of it from Lipis, 2026-12-27:

- It starts as a rehearsal. Its host clicks through everything, nobody but the
  admins finds it and nothing leaves, until they switch it to the real night. Until
  it starts they can also take it back to its beginning, whoever has heard: the
  invitations that are out lead nowhere, and all that anybody hears of it is a new
  one, if they get it (Lipis, 2026-12-29: "keep everything quiet, we'll just send a
  new invitation").
- Nothing leaves at once after that either: QUIET seconds after the last change
  each person hears what is different from what they knew. A slip that was put
  right by then is never said, so nobody gets a message for nothing.
- Whoever is on the list hears that they are invited, whatever changes after
  that, and that they are off the list, with no reason given.
- Its host and the admins on its list hear who said yes and who said no, after the
  same quiet minutes and all together.
- What shows on a locked screen never says what the night is.
- Half an hour before the start whoever is coming hears to hurry up, and its host
  to check everything. It doesn't start by itself, and not a minute early: at
  the start time the big button is there for its host to press, and the last thing
  that they hear is good luck, all of them at once.
- When they bring their own drinks, whoever is coming hears it on that day at SHOPPING
  o'clock, while the shops are still open: until when they are, and what they said that they
  bring (bags.py).
- Whoever can watch it from home (poker_store.viewers) hears of Poures TV a quarter
  before midnight, and once more when the table sits down.

The night keeps what its people know in `told`, so the news is always worked out
from there (waiting()) and never twice. Phone notifications only (push.py), in
deferred tasks."""

from datetime import datetime
from datetime import time
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import announcer
import bags
import club_notify
import i18n
import model
import poker
import poker_store
import poker_tv
import push

QUIET = 10 * 60  # seconds after the last change before anybody hears of it
SLACK = 5  # seconds more for the task, as no two clocks agree
HURRY = timedelta(minutes=30)  # before the start: hurry up
EARLY = timedelta(hours=1)  # before the start, and its host has the big button
TEN = timedelta(minutes=10)  # from the button to the announcer
TRY = timedelta(seconds=20)  # the same in a rehearsal
SHOW = timedelta(seconds=announcer.DEAL - announcer.FROM)  # and up to his last words
SPARE = timedelta(seconds=4)  # that the page of the host may be late
CALL = timedelta(minutes=15)  # before midnight: whoever watches from home hears it
SHOPPING = 15  # o'clock in Greece: the shops are open for a few hours more
AHEAD = timedelta(minutes=90)  # the hourly job looks this far for the next one
TAGS = {
  'changed': 'changed',
  'answers': 'answers',
  'shops': 'shops',
  'hurry': 'start',
  'ready': 'start',
  'ten': 'start',
  'start': 'start',
}
# Seconds these are worth to a phone that was off; the rest, until the start.
LATE_TTL = {
  'out': push.TTL,
  'off': push.TTL,
  'answers': push.TTL,
  'shops': 5 * 60 * 60,
  'ten': int(TEN.total_seconds()),
  'start': 2 * 60 * 60,
}


###############################################################################
# From the rehearsal to the real night, and back while nobody has heard
###############################################################################
def clean(night_db):
  """What was clicked in a rehearsal never happened: the money, the start, the
  answers and the hand at the end go, and everyone on the list is asked. The list
  itself, the place and the time stay as they were left."""
  host_id = night_db.user_key.id()
  asked = list(night_db.invited or {}) + [str(p['user']) for p in night_db.players if p['user']]
  night_db.invited = dict((key, 'asked') for key in asked if key != str(host_id))
  night_db.players = [
    dict(player, seat=None) for player in night_db.players if player['user'] in (None, host_id)
  ]
  night_db.actions = []
  night_db.brings, night_db.bags, night_db.glasses, night_db.slices = {}, {}, {}, {}
  night_db.answers = night_db.answers_at = None
  night_db.status, night_db.closed = 'open', None
  night_db.showtime = night_db.curtain = night_db.began = None
  night_db.seconds, night_db.forgotten = None, False
  night_db.gus = None


def start_over(night_db):
  """The rehearsal from its beginning."""

  def again(db):
    if not db.rehearsal:
      return 'not-yours'
    clean(db)

  return poker_store.change(night_db, again)[1]


def go_official(night_db, now):
  """The host's switch."""

  def switch(db):
    if not db.rehearsal:
      return None  # a second tap
    clean(db)
    db.official = now
    db.told = nobody_knows(db)

  return poker_store.change(night_db, switch)[1]


def can_go_back(night_db):
  """The switch turns back too, until the night starts."""
  return bool(
    night_db.special and night_db.official and night_db.secret and night_db.status == 'open'
  )


def go_back(night_db):
  """All of it from the beginning: it is a rehearsal again, and whoever is on its
  list has nothing to open until its host sends the new invitations."""

  def switch(db):
    if db.rehearsal:
      return None  # a second tap
    if not can_go_back(db):
      return 'started-already'
    clean(db)
    db.official = None
    db.told = nobody_knows(db)

  refused = poker_store.change(night_db, switch)[1]
  if not refused:
    poker_store.nobody_opened(night_db)
  return refused


def nobody_knows(night_db):
  """What `told` is when a night begins again: everyone is asked like the first
  time. Whoever had heard of it is kept apart ('before') until the new invitations
  leave, only to hear it if there is no night after all."""
  before = heard_of_it(night_db)
  return {'before': before} if before else None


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


def heard_of_it(night_db):
  """The ids of everyone who knows of it and didn't say no, also from before it
  began again (nobody_knows()) or changed hands (changed_hands())."""
  people, before = knew(night_db), (night_db.told or {}).get('before') or []
  heard = [key for key in people if people[key] != 'no'] + [k for k in before if k not in people]
  return [key for key in heard if key != str(night_db.user_key.id())]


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
  told = dict({'facts': facts(night_db)}, **(night_db.told or {}))
  told['people'] = dict(told.get('people') or {}, **people)
  night_db.told = told


def changed_hands(night_db, was, now):
  """Inside a transaction: another host. The last one (their id: was) knows of the night,
  so it is no news to them that they are on its list. The new one hears nothing any more
  of what its list does."""
  people = dict((key, state) for key, state in knew(night_db).items() if key != now)
  before = [*((night_db.told or {}).get('before') or []), was]
  night_db.told = dict(night_db.told or {}, people=people, before=list(dict.fromkeys(before)))
  if not night_db.rehearsal and states(night_db)[was] == 'in':
    tell(night_db, {was: 'in'})


def answered(night_db, key, state):
  """They said 'in' or 'no' themselves: they know of the night, and its host and
  the admins have to hear it (send_answers())."""
  tell(night_db, {key: state})
  night_db.answers = dict(night_db.answers or {}, **{key: state})


def number(night_db, user_id):
  """The number on their stamp: the first to say yes is No 1 (Lipis, 2026-12-27).
  For its host, who only looks at an invitation, the next one to go, and none once
  the night is over."""
  order = night_db.accepted or []
  if str(user_id) in order:
    return order.index(str(user_id)) + 1
  return len(order) + 1 if night_db.secret else None


def _give_numbers(night_db):
  """A number stays with whoever got it. Only the last one goes to the next, once
  whoever had it isn't coming, so a slip of the host doesn't use it up."""
  here = [key for key, state in states(night_db).items() if state == 'in']
  order = list(night_db.accepted or [])
  while order and order[-1] not in here:
    order.pop()
  night_db.accepted = order + [key for key in here if key not in order]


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
  doesn't leave at all. An answer is no news to them and holds nobody up: it has
  its own QUIET seconds, for the host and the admins."""
  now = now or datetime.utcnow()
  queued = []
  was = night_db.official, night_db.starts_at

  def with_news(db):
    before, answers = (waiting(db), facts(db)), db.answers
    error = fn(db)
    if error:
      return error
    _give_numbers(db)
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
      queued.append(send_news)
    if db.answers and db.answers != answers:
      db.answers_at = now + timedelta(seconds=QUIET)
      queued.append(send_answers)

  night_db, error = poker_store.save_change(night_db.key, with_news)
  if not error:
    for send in queued:
      deferred.defer(send, night_db.key, _countdown=QUIET + SLACK)
  if not error and (night_db.official, night_db.starts_at) != was:
    plan_hurry(night_db, now)
  return night_db, error


###############################################################################
# Sending it
###############################################################################
def link(night_db, **kwargs):
  """Where every one of them leads: who are you first, then the night."""
  return flask.url_for('sealed_invitation', token=night_db.token, **kwargs)


def when_and_where(night_db):
  place = poker_store.place_text(night_db)
  return ' · '.join(part for part in (poker_store.when_text(night_db), place) if part)


def with_place(line, night_db, changed):
  """Where it is, only if its host said so and they know it: a new place has its
  own message."""
  place = '' if 'place' in changed else night_db.place
  return '%s · %s' % (line, i18n.gettext('Γιάφκα: {place}', place=place)) if place else line


def text(what, night_db, changed=(), before=None, name=''):
  """(title, body) of a message, in the language of the moment. changed: what is
  different, who answered what, what they have in their bag, or that their glass has nothing in
  it. name: of who reads it."""
  _ = i18n.gettext
  if what == 'invited':
    return _('Έχεις πρόσκληση'), _(poker_store.INVITATION)
  if what == 'out':
    return _('Είσαι εκτός λίστας'), _('Χωρίς εξηγήσεις. Μίλα με τον οικοδεσπότη.')
  if what == 'off':
    return _('Ακυρώθηκε'), _('Δεν γίνεται τελικά. Ούτε κουβέντα γι’ αυτό.')
  if what == 'answers':
    return answers_text(night_db, changed)
  if what == 'shops':
    return shops_text(night_db, changed)
  if what == 'tv':
    return 'Poures TV', _('Ένα τέταρτο ακόμη για την αλλαγή. Άναψε την τηλεόραση.')
  if what == 'tv-on':
    return 'Poures TV', _('Κάθισαν. Έλα να φυλάς τσίλιες.')
  time = poker_store.to_local(night_db.starts_at).strftime('%H:%M')
  if what == 'hurry':
    title, line = _('Βιάσου, ξεκινάμε στις {time}', time=time), _('Σε λίγο shuffle up and deal')
    drinks = poker_store.own_drinks(night_db)
    if drinks:
      line += ' · ' + _('Μην ξεχάσεις τα ποτά σου ×{n}', n=drinks)
    return title, with_place(line, night_db, changed)
  if what == 'ready':
    title = _('Ξεκινάμε στις {time}', time=time)
    return title, _('Τσέκαρέ τα όλα. Από το μεγάλο κουμπί ως το deal είναι δέκα λεπτά.')
  if what == 'ten':
    line = _('Βρες τη θέση σου.')
    return _('Δέκα λεπτά'), '%s %s' % (line, _('Το ποτήρι σου είναι άδειο.')) if changed else line
  if what == 'start':
    line = _('Καλή τύχη, {name}!', name=name) if name else _('Καλή τύχη!')
    return 'Shuffle up and deal!', with_place(line, night_db, ())
  return _(changed_title(night_db, changed, before or {})), when_and_where(night_db)


def answers_text(night_db, said):
  """Who said what ([(member id, name, 'in' or 'no')]), and how it stands then."""
  _ = i18n.gettext
  parts = []
  if len(said) == 1:
    ((_key, name, state),) = said
    if state == 'in':
      title = _('{name} δέχτηκε την πρόσκληση', name=name)
    else:
      title = _('{name} αρνήθηκε την πρόσκληση', name=name)
  else:
    title = _('{n} απαντήσεις στην πρόσκληση', n=len(said))
    for word, state in ((_('Ναι'), 'in'), (_('Όχι'), 'no')):
      names = [name for _key, name, theirs in said if theirs == state]
      if names:
        parts.append('%s: %s' % (word, ', '.join(names)))
  here = dict(states(night_db), **dict((key, state) for key, _name, state in said))
  rest = [p for p in night_db.players if str(p['user']) not in here]  # the host, guests
  left = list(here.values()).count('asked')
  parts.append(_('Έρχονται: {n}', n=len(rest) + list(here.values()).count('in')))
  parts.append(_('Περιμένουμε: {n}', n=left) if left else _('Απάντησαν όλοι'))
  return title, ' · '.join(parts)


def shops_text(night_db, bag):
  """Until when the shops are open on that day, and what this one said that they bring."""
  _ = i18n.gettext
  _shop, last = bags.closing(poker_store.shopping_day(night_db))
  if last:
    line = _(
      'Τα μαγαζιά κλείνουν στις {shops}:00, τα σούπερ μάρκετ στις {markets}:00.',
      shops=last.shops,
      markets=last.markets,
    )
  else:
    line = _('Πριν κλείσουν τα μαγαζιά.')
  parts = [line]
  if bag:
    parts.append(_('Είπες: {things}.', things=', '.join(_(name) for name in bags.names(bag))))
  if bags.TABLET not in bag:
    parts.append(_('Αν έχεις τάμπλετ, φέρ’ το κι αυτό.'))
  title = _('Τα ποτά σου ×{n}', n=poker_store.own_drinks(night_db))
  return title, ' '.join(parts)


def changed_title(night_db, changed, before):
  if changed == ['place'] and night_db.place:
    return 'Άλλαξε η γιάφκα' if before.get('place') else 'Βγήκε η γιάφκα'
  if changed == ['when']:
    was = poker_store.to_local(datetime.fromisoformat(before['when'])).date()
    same_day = was == poker_store.to_local(night_db.starts_at).date()
    return 'Άλλαξε η ώρα' if same_day else 'Άλλαξε η μέρα'
  return 'Κάτι άλλαξε'


def script(night_db, somebody):
  """[(when, title, body)]: every message they may ever get, in order. In the
  rehearsal its host reads them here, as none of them leaves. somebody: (member
  id, name) of one on the list, who says yes in it."""
  _ = i18n.gettext
  before = dict(facts(night_db), place='-')
  shopping = (_('Στις {time}, πριν κλείσουν τα μαγαζιά', time='%d:00' % SHOPPING), 'shops', ())
  return [
    (when, *text(what, night_db, changed, before))
    for when, what, changed in (
      (_('10 λεπτά μετά την πρόσκληση'), 'invited', ()),
      (
        _('10 λεπτά μετά την απάντηση, εσύ και οι admins της λίστας'),
        'answers',
        [(*somebody, 'in')],
      ),
      (_('10 λεπτά μετά από κάθε αλλαγή, για παράδειγμα'), 'changed', ['when']),
      (_('10 λεπτά αφού βγουν από τη λίστα'), 'out', ()),
      *([shopping] if shops_at(night_db) else ()),
      (_('Μισή ώρα πριν'), 'hurry', ()),
      (_('Μισή ώρα πριν, μόνο εσύ'), 'ready', ()),
      (_('Με το μεγάλο κουμπί'), 'ten', ()),
      (_('10 λεπτά μετά, στο «deal»'), 'start', ()),
      (_('10 λεπτά αφού σβήσεις τη βραδιά'), 'off', ()),
    )
  ]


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


def send_answers(night_key, now=None):
  """Who said yes and who said no, to its host and to the admins on its list, QUIET
  seconds after the last of them. An admin who said no hears nothing more of it, like
  everybody else. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db, answers = _take_answers(night_key, now)
  if not answers:
    return 0
  here = states(night_db)
  user_dbs = ndb.get_multi([ndb.Key(model.User, int(key)) for key in answers])
  names = dict((str(db.key.id()), db.nickname or db.name) for db in user_dbs if db)
  admin_dbs = model.User.query(model.User.admin == True).fetch()  # noqa: E712
  asked = {db.key.id() for db in admin_dbs if poker_store.shows_to(db, night_db)}
  heard = 0
  for key in {night_db.user_key.id()} | asked:
    said = [(who, names[who], answers[who]) for who in names if who != str(key)]
    if said and here.get(str(key)) != 'no':
      heard += _send(night_db, str(key), 'answers', now, said)
  return heard


@ndb.transactional()
def _take_answers(night_key, now):
  """(night, the answers nobody has heard yet), only those that still stand:
  whoever the host moved since is no news. They count as heard from here on."""
  night_db = night_key.get(use_cache=False)
  if not night_db or not night_db.answers_at or night_db.answers_at > now:
    return night_db, None  # another answer since, and a later task has them all
  here = states(night_db)
  answers = dict((k, said) for k, said in night_db.answers.items() if here.get(k) == said)
  night_db.answers = night_db.answers_at = None
  _put(night_db)
  return night_db, answers if night_db.status != 'closed' else None


@ndb.transactional()
def _take_news(night_key, now):
  """(night, its news, the facts as they knew them). They count as told from
  here on, so a task that runs twice says it once."""
  night_db = night_key.get(use_cache=False)
  if not night_db or not night_db.news_at or night_db.news_at > now:
    return night_db, None, None  # changed again since, and a later task has it
  news, before = waiting(night_db), (night_db.told or {}).get('facts')
  here = states(night_db)
  people = dict((k, s) for k, s in here.items() if s != 'no' or k in knew(night_db))
  night_db.told = dict(night_db.told or {}, people=people, facts=facts(night_db))
  night_db.told.pop('before', None)
  night_db.news_at = None
  night_db.step = (night_db.step or 0) + 1
  _put(night_db)
  return night_db, news, before


def _put(night_db):
  night_db.by_site = True  # no touch by a person
  night_db.put()
  night_db.by_site = False


def send_late(now):
  """Every hour: what should have left and didn't, if a task ever gets lost."""
  due = now - timedelta(minutes=5)
  heard = 0
  for night_db in poker_store.unclosed():
    if night_db.news_at and night_db.news_at < due:
      heard += send_news(night_db.key, now)
    if night_db.answers_at and night_db.answers_at < due:
      heard += send_answers(night_db.key, now)
  return heard


def _send(night_db, key, what, now, changed=(), before=None):
  user_db = model.User.get_by_id(int(key))
  if not user_db:
    return False
  with push.in_lang(user_db):
    title, body = text(what, night_db, changed, before, user_db.nickname or user_db.name)
    # Who said what is on the night itself, also for an admin who is asked too.
    url = link(night_db, night=1 if what == 'answers' else None)
    if what in ('off', 'out'):
      # The night doesn't open for them. Its host is the one to talk to.
      host_db = night_db.user_key.get()
      url = flask.url_for('player_profile', username=host_db.username) if host_db else '/'
  # The newest of each kind takes the place of the last one on the phone, and
  # rings. The answers all stay, as each has its own names.
  tag = 'poker-%s-%s' % (TAGS.get(what, 'invited'), night_db.ref)
  if what == 'answers':
    tag += '-%d' % night_db.step
  ttl = LATE_TTL.get(what) or push.ttl_until(night_db.starts_at, now)
  return push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True)


###############################################################################
# While the shops are open, half an hour before, and the big start button
###############################################################################
def plan_shops(night_db, now):
  """Their call, like plan_hurry()."""
  at = shops_at(night_db) if night_db.official else None
  if at and night_db.status == 'open' and timedelta(0) < at - now <= AHEAD:
    deferred.defer(send_shops, night_db.key, _countdown=int((at - now).total_seconds()) + SLACK)


def shops_at(night_db):
  """When it is time to go shopping for the drinks that each of them brings. None: nobody
  brings their own, or the night starts before that."""
  if not poker_store.own_drinks(night_db):
    return None
  day = poker_store.shopping_day(night_db)
  at = poker_store.to_utc(datetime.combine(day, time(SHOPPING)))
  return at if at < night_db.starts_at else None


def send_shops(night_key, now=None):
  """To those who said yes, each with what they have in their bag. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db = _take_shops(night_key, now)
  if not night_db:
    return 0
  packed = night_db.bags or {}
  return sum(
    _send(night_db, key, 'shops', now, packed.get(poker.member_id(int(key)), ()))
    for key in coming(night_db)
  )


@ndb.transactional()
def _take_shops(night_key, now):
  night_db = night_key.get(use_cache=False)
  if not night_db or night_db.rehearsal or night_db.status != 'open':
    return None
  at = shops_at(night_db)
  if not at or not at <= now < at + timedelta(hours=1):
    return None  # it moved, or the tests run their tasks at once
  return _once(night_db, 'shops')


def plan_hurry(night_db, now):
  """Their call, if its time comes before the hourly job looks again. A task for
  a start that moved finds that it isn't time, or that it was said."""
  left = night_db.starts_at - HURRY - now
  real = night_db.special and not night_db.rehearsal
  if real and night_db.status == 'open' and timedelta(0) < left <= AHEAD:
    wait = int(left.total_seconds()) + SLACK
    deferred.defer(send_hurry, night_db.key, _countdown=wait)


def plan_hurries(now):
  """Every hour."""
  for night_db in poker_store.unclosed():
    plan_shops(night_db, now)
    plan_hurry(night_db, now)
    plan_tv(night_db, now)


def on_tv(night_db):
  """The minute that the last quarter of the old year begins on Poures TV, for whoever
  watches from home (poker_tv.py). None when the game is long before or after it, and for a
  night that isn't on TV."""
  if not poker_store.is_on_tv(night_db):
    return None
  midnight = poker_store.midnight(night_db)
  if not timedelta(0) <= night_db.starts_at - midnight <= timedelta(hours=6):
    return None
  return midnight - CALL


def plan_tv(night_db, now):
  """Their call, like plan_hurry()."""
  at = on_tv(night_db) if night_db.special and night_db.official else None
  if at and night_db.status == 'open' and timedelta(0) < at - now <= AHEAD:
    deferred.defer(send_tv, night_db.key, 'tv', _countdown=int((at - now).total_seconds()) + SLACK)


def send_tv(night_key, what, now=None):
  """tv: the show begins. tv-on: they sit at the table. Whoever plays has heard it another
  way. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db = _take_tv(night_key, what, now)
  if not night_db:
    return 0
  heard = 0
  for user_db in poker_store.viewers(night_db):
    with push.in_lang(user_db):
      title, body = text(what, night_db)
      url = flask.url_for('tv_home')
    tag, ttl = 'poker-tv-%s' % night_db.ref, 60 * 60
    heard += bool(push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True))
  return heard


@ndb.transactional()
def _take_tv(night_key, what, now):
  night_db = night_key.get(use_cache=False)
  if not night_db or not night_db.official or not poker_store.is_on_tv(night_db):
    return None
  if what == 'tv':
    at = on_tv(night_db)
    if night_db.status != 'open' or not at or not at <= now < at + CALL:
      return None  # it moved, or the tests run their tasks at once
  elif night_db.status != 'live':
    return None
  return _once(night_db, what)


def coming(night_db):
  """Those who said yes, or whose host said it for them once they knew."""
  here = states(night_db)
  return [key for key in here if here[key] == 'in' and key in knew(night_db)]


def send_hurry(night_key, now=None):
  """Half an hour to go: whoever is coming has to hurry up, and the host to
  check everything. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db = _take_hurry(night_key, now)
  if not night_db:
    return 0
  changed = waiting(night_db).get('changed', ())
  heard = _send(night_db, str(night_db.user_key.id()), 'ready', now)
  return heard + sum(_send(night_db, key, 'hurry', now, changed) for key in coming(night_db))


@ndb.transactional()
def _take_hurry(night_key, now):
  night_db = night_key.get(use_cache=False)
  if not night_db or night_db.rehearsal or night_db.status != 'open' or night_db.showtime:
    return None
  if not night_db.starts_at - HURRY <= now < night_db.starts_at:
    return None  # it moved, or the tests run their tasks at once
  if 'when' in waiting(night_db).get('changed', ()):
    return None  # they hear the new hour in a few minutes, by itself
  return _once(night_db, 'hurry')


def _once(night_db, what):
  """Inside a transaction: this is said for this start, and only once."""
  start = night_db.starts_at.isoformat()
  if (night_db.told or {}).get(what) == start:
    return None
  tell(night_db, {})
  night_db.told = dict(night_db.told, **{what: start})
  _put(night_db)
  return night_db


def ready(night_db, now):
  """What its host has on the felt: 'start' from an hour before the start on, the big
  button, as they begin whenever everybody is there (Lipis, 2026-12-31), and 'check' in the
  half hour before that, everything to look over. Nothing opens earlier, but in a rehearsal
  it all does. '' before."""
  if not night_db.special or night_db.status != 'open':
    return ''
  opens = opens_at(night_db)
  if night_db.rehearsal or now >= opens:
    return 'start'
  return 'check' if now >= opens - HURRY else ''


def opens_at(night_db):
  """When its host gets the big button."""
  return night_db.starts_at - EARLY


def count(night_db, now):
  """The big button: ten minutes on every screen, whatever the hour is (Lipis, 2026-12-31:
  "no matter what, it's gonna be 10 minutes before the show"), and then the announcer. From here
  on it goes by itself, also when the phone of the host is asleep by then. (What went wrong, the
  end of the countdown), and None for that one unless this tap began it."""
  called = []

  def go(db):
    called[:] = []
    if db.status != 'open' or db.showtime:
      return None  # a second tap
    if ready(db, now) != 'start':
      return 'too-early'
    if len(db.players) < 2:
      return 'too-few'
    wait = TRY if db.rehearsal else TEN
    db.showtime = poker_tv.showtime(now, poker_store.midnight(db), wait, SHOW)
    called.append(db.showtime)

  night_db, error = poker_store.change(night_db, go)
  if error or not called:
    return error, None
  left = (called[0] + SHOW + SPARE - now).total_seconds()
  deferred.defer(start_by_itself, night_db.key, called[0], _countdown=int(left))
  deferred.defer(send_ten, night_db.key, called[0], _countdown=SLACK)
  return None, called[0]


def send_ten(night_key, showtime, now=None):
  """Everybody at the table finds their seat, and whoever has an empty glass hears that too
  (bags.glass()). Nothing for a tap that its host took back in the meantime. Returns how many
  heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db = night_key.get(use_cache=False)
  if not night_db or night_db.rehearsal or not poker_store.waits_start(night_db):
    return 0
  if night_db.showtime != showtime:
    return 0
  people = [str(night_db.user_key.id()), *coming(night_db)]
  return sum(_send(night_db, key, 'ten', now, is_dry(night_db, key)) for key in people)


def is_dry(night_db, key):
  """There is a glass in front of this member, and nothing in it."""
  who, packed, said = 'u%s' % key, night_db.bags or {}, night_db.glasses or {}
  return poker_store.has_glasses(night_db) and not bags.glass(packed.get(who), said.get(who))


def hold(night_db):
  """Not yet after all: the countdown never was."""

  def go(db):
    if db.status == 'open':
      db.showtime = db.curtain = None

  return poker_store.change(night_db, go)[1]


def start_by_itself(night_key, showtime, now=None, last=False):
  """The last words of the announcer were a moment ago, and the page of the host should have
  said so. It is closed, or has no signal: the night begins all the same. Whoever stopped that
  countdown hears nothing. last: it has waited for a video that began late, once."""
  now = now or datetime.utcnow()
  night_db = night_key.get(use_cache=False)
  if not night_db or night_db.status != 'open' or night_db.showtime != showtime:
    return
  left = (max(showtime, night_db.curtain or showtime) + SHOW + SPARE - now).total_seconds()
  if left > 2:
    # The tests run their tasks at once.
    if not last:
      deferred.defer(start_by_itself, night_key, showtime, last=True, _countdown=int(left) + 1)
    return
  start(night_db, now)


def curtain(night_db, now, gone):
  """Its host has pressed the big button, and for `gone` seconds now everybody in the room
  hears the announcer: the screens there write what he says (room_screen.py). The night
  begins on his last words, with start(). None: its host stopped him."""

  def go(db):
    if ready(db, now) != 'start':
      return 'too-early'
    db.curtain = None if gone is None else now - timedelta(seconds=min(max(gone, 0), 60))

  return poker_store.change(night_db, go)[1]


def start(night_db, now):
  """The end of the countdown of its host, on the last words of the announcer. From here on
  there is money on the table, and every phone of the table rings at once."""
  started = []

  def go(db):
    started[:] = []
    if db.status != 'open':
      return None  # a second tap
    if ready(db, now) != 'start':
      return 'too-early'
    if len(db.players) < 2:
      return 'too-few'
    db.status, db.began = 'live', now
    started.append(not db.rehearsal)

  night_db, error = poker_store.change(night_db, go)
  if not error and any(started):
    deferred.defer(send_start, night_db.key)
    deferred.defer(send_tv, night_db.key, 'tv-on')
  return error


def send_start(night_key, now=None):
  """Good luck to each of them, also to its host: the button may be on another screen than
  their phone. Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db = _take_start(night_key)
  if not night_db:
    return 0
  host = str(night_db.user_key.id())
  return sum(_send(night_db, key, 'start', now) for key in [host, *coming(night_db)])


@ndb.transactional()
def _take_start(night_key):
  night_db = night_key.get(use_cache=False)
  if not night_db or night_db.rehearsal or night_db.status != 'live':
    return None
  return _once(night_db, 'start')


###############################################################################
# Called off, and on again
###############################################################################
def queue_off(deleted_db):
  """The host deleted it: whoever knows of it hears, unless it is back by then."""
  if heard_of_it(deleted_db.night):
    deferred.defer(send_off, deleted_db.key, _countdown=QUIET)


def send_off(deleted_key, now=None):
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  deleted_db = _take_off(deleted_key, now)
  if not deleted_db:
    return 0
  night_db = deleted_db.night
  return sum(_send(night_db, key, 'off', now) for key in heard_of_it(night_db))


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
