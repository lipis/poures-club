"""The support (Lipis, 2026-12-30: "an integrated customer support ... in a more fun way,
interactive way. How to talk to the admin").

1. Anybody can write, with an account or without one. If they like they say what it is about,
   on the keys of an old switchboard: a club, or 0 for the rest (keypad()). Then it is up to
   them: "If you're an agent, write a prompt. If everybody else, write simple words".
2. All of it is kept (model.SupportTalk). A member finds whatever they have ever asked. For
   somebody without an account the browser remembers the last few, and once they sign in those
   are theirs. Theirs go KEPT after they are solved.
3. A person answers: whoever runs the branch, and while nobody does the admins. What is about
   a closed club (clubs.CLOSED) is only for whoever is in it.
4. A phone rings once for what is new, and then not before they have read it. It waits for
   SLIP, in which they can take back the last thing that they said. No emails.
5. The members go first, and then whoever has waited longer. After LATE the admins hear again
   of whoever still waits.
6. Either side can say that it is solved, and so do QUIET days without a word after an answer.
   One more word opens it again.

The pages are in control/support.py, and what they look like in macro/support.html."""

import collections
from datetime import datetime
from datetime import timedelta
import uuid

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import audience
import branch_talk
import branches
import club_notify
import clubs
import config
import hiring
import i18n
import invites
import live_store
import model
import poker_store
import push

KEY = 'support'  # of the branch, and of whoever is at the desk now (audience.py)

GENERAL, JOB, JOIN = '', 'job', 'join'  # what it is about, when it isn't a club

LONGEST = 2000  # letters of what somebody says
LONGEST_NAME = 40
MOST = 200  # lines of a conversation
SLIP = timedelta(seconds=branch_talk.SLIP)
QUIET = timedelta(days=7)
KEPT = timedelta(days=60)
LATE = timedelta(days=1)
WRITES = 8  # seconds: an open page says every few of them that somebody writes in it

# In an hour, from somebody who isn't one of us and from all of them together: how many new
# conversations. And how many lines from one of them.
NEW, NEW_OF_ALL, LINES = 5, 60, 60

SIGNS = 'support-signs'  # in memcache


class Support(branches.Branch, key=KEY):
  name = 'Support'
  icon = 'headset'
  title = 'Head of Support'
  room = 'support_desk'
  known = True
  can = (
    'Απαντάς σε όποιον γράφει: μέλη, lobby και επισκέπτες.',
    'Βλέπεις ποιος είναι στη γραμμή: από πότε, σε ποια club και τι έχει ξαναρωτήσει.',
    'Λες ότι κάτι λύθηκε. Αν ξαναγράψουν, ανοίγει μόνο του.',
  )
  cannot = (
    'Ό,τι θέλει αλλαγή στο site ή στα στοιχεία κάποιου το κάνει ένας admin.',
    'Στα club βάζουν κόσμο μόνο οι αρχηγοί τους.',
    'Ό,τι ρωτάνε για ένα κλειστό club το βλέπουν μόνο τα μέλη του.',
    'Τα email δεν τα βλέπεις.',
  )
  asks = (
    'Απαντάς σαν άνθρωπος, με απλά λόγια. Και στους agents.',
    'Ό,τι σου γράφουν μένει μεταξύ σας.',
    'Δεν ξέρεις; Πες το, και ρώτα έναν admin.',
  )
  small = 'Η κλήση σου καταγράφεται. Η υπογραφή σου επίσης.'
  why = 'Όποιος κολλήσει παίρνει εδώ.'
  steps = (
    branches.Step(
      'answer',
      'Σήκωσε το πρώτο τηλέφωνο',
      'Ο Πατάτας έγραψε: «Πού πατάω για να βάλω το σκορ;» Χτυπάει στο κινητό σου, και η απάντηση στο δικό του.',
      say='Στην αρχική, στο κουμπί με το +. Βάζεις το σκορ και τελείωσες!',
    ),
    branches.Step(
      'solved',
      'Πες ότι λύθηκε',
      'Όποιος πήρε απάντηση φεύγει από τη σειρά. Αν ξαναγράψει, μπαίνει πάλι.',
      tap=branches.Tap(
        'Λύθηκε',
        'Το έκλεισες',
        ((branches.SPUD, 'Το βρήκε. Λέει ευχαριστώ.'), (branches.CHIP, 'Ήθελε μόνο παρέα.')),
      ),
    ),
  )


###############################################################################
# The phone: what it is about
###############################################################################
# What it says once they have pressed a key.
SAYS = {
  clubs.TENNIS: 'Τένις! Το μπαλάκι είναι σε σένα.',
  clubs.POKER: 'Πόκερ. Σε ακούω, με poker face.',
  clubs.CHESS: 'Σκάκι. Παίζεις εσύ.',
  clubs.AGENTS: 'Agents. Πάμε: ποιο είναι το task;',
  clubs.MARATHON: 'Μαραθώνιος. Με την ησυχία σου, έχουμε 42 χιλιόμετρα.',
  clubs.CYCLING: 'Ποδήλατο. Εσύ τραβάς, εγώ στη ρόδα σου.',
  clubs.TRAILS: 'Trails. Πάρε μια ανάσα στην κορυφή, και πες μου.',
  clubs.SNOW: 'Χιόνι. Μίλα σιγά, από πάνω μας έχει πλαγιά.',
  clubs.BULLDOGS: 'Bulldogs. Κάτσε, η πρώτη είναι από μένα.',
  clubs.STUDIO: 'Studio. Γράφουμε. Μίλα καθαρά στο μικρόφωνο.',
  clubs.WARCRAFT: 'Warcraft III. Work, work!',
  'padel': 'Padel. Κι από το τζάμι παίζεται.',
  'beach-volley': 'Beach volley. Εγώ πάσα, εσύ κάρφωμα.',
  '3on3': '3 on 3. Έχεις την μπάλα και 12 δευτερόλεπτα.',
  GENERAL: 'Κέντρο, λέγετε!',
  JOB: 'Επιτέλους! Πες μου γιατί εσύ.',
}
NAMES = {
  GENERAL: 'Όλα τα άλλα',
  JOIN: 'Θέλω να μπω',
  JOB: 'Η θέση στο support',
}
ICONS = {GENERAL: 'telephone-fill', JOIN: 'door-open-fill', JOB: 'headset'}  # Bootstrap Icons

# digit: of the phone, '' off it. name: in Greek. mine: whether they are in that club.
Key = collections.namedtuple('Key', 'digit about icon name mine')


def keypad(user_db):
  """The keys of the phone in their order: the clubs that somebody knows of, one for how to get
  in, for whoever is in none yet, and 0 for everything else. The numbers are of what they see,
  so that none is missing for a club that they don't hear of."""
  mine = user_db.club_tags_keys() if user_db else []
  keys = [
    (key, '/p/img/clubs/%s.svg' % icon, name, key in mine)
    for key, icon, name in poker_store.known_clubs(user_db)
  ]
  if not (user_db and (user_db.in_crew or user_db.outsider)):
    keys.append((JOIN, ICONS[JOIN], NAMES[JOIN], False))
  return [
    *(Key(str(digit), *key) for digit, key in enumerate(keys, 1)),
    Key('0', GENERAL, ICONS[GENERAL], NAMES[GENERAL], False),
  ]


def topic(about):
  """What a conversation is about, as a Key. For whoever may know."""
  for key, icon, name in clubs.CLUBS:
    if key == about:
      return Key('', key, '/p/img/clubs/%s.svg' % icon, name, False)
  about = about if about in NAMES else GENERAL
  return Key('', about, ICONS[about], NAMES[about], False)


def is_wanted():
  """The support looks for somebody ("We have open positions for customer support")."""
  return any(one.key == KEY for one in hiring.openings())


###############################################################################
# Who is who
###############################################################################
def answers(user_db, about=GENERAL):
  """Whether somebody is on our side of the line."""
  if about in clubs.CLOSED and not poker_store.is_member(user_db):
    return False
  return branches.runs(user_db, KEY)


def ears(talk_db):
  """Whoever hears of it: who runs the support, or the admins for what isn't theirs to answer.
  What they said themselves they hear only when there is nobody else."""
  runner_db = branches.runner(KEY)
  if runner_db and runner_db.key != talk_db.user_key and answers(runner_db, talk_db.about):
    return [runner_db]
  user_dbs = admins()
  return [user_db for user_db in user_dbs if user_db.key != talk_db.user_key] or user_dbs


def admins():
  found = model.User.query(model.User.admin == True)  # noqa: E712
  return [user_db for user_db in found if user_db.active]


def in_agents(user_db):
  """Whoever writes prompts."""
  return bool(user_db and user_db.active and clubs.AGENTS in user_db.club_tags_keys())


def name_of(talk_db, user_db):
  """How the desk calls somebody. user_db: whoever they are, None without an account."""
  if user_db:
    return branch_talk.name_of(user_db)
  return talk_db.name or i18n.gettext('Άγνωστος αριθμός')


# since: the year that a member came, or for somebody in the lobby the day. clubs: Keys. doors:
# the names of the clubs that they wait at the door of. place: on the ranking of the tennis.
Caller = collections.namedtuple('Caller', 'user_db since clubs doors place')


def caller(user_db, me, now=None):
  """What the phone says of whoever has an account and calls, for the eyes of `me`, who may be
  the same one."""
  sees = clubs.KEYS if me.key == user_db.key or poker_store.is_member(me) else None
  keys = sees or clubs.in_public(clubs.KEYS)
  doors = invites.asking(now or datetime.utcnow()).get(user_db.key.id(), ())
  return Caller(
    user_db,
    config.FOUNDED_YEAR if user_db.founder else user_db.created.year,
    [topic(key) for key in user_db.club_tags_keys() if key in keys],
    [i18n.gettext(topic(key).name) for key in doors if key in keys],
    user_db.place if user_db.is_player else None,
  )


###############################################################################
# Reading a conversation
###############################################################################
def get(number):
  return model.SupportTalk.get_by_id(number)


def by_ref(ref):
  """(the conversation, whether the address has its token), or (None, False)."""
  number, _dash, token = (ref or '').partition('-')
  talk_db = get(int(number)) if number.isdecimal() and len(number) < 10 else None
  return talk_db, bool(talk_db and token and token == talk_db.token)


def at(line):
  return datetime.fromisoformat(line['at'])


def words(talk_db):
  """What was said in it, without what happened to it."""
  return [line for line in talk_db.lines if 'text' in line]


def unheard(talk_db, desk):
  """What one of the two sides said and the other hasn't read yet."""
  upto = talk_db.read if desk else talk_db.seen
  return [line for line in words(talk_db) if line['desk'] == desk and line['id'] > upto]


def since(talk_db):
  """When they said the first thing that has no answer yet, None when nothing waits."""
  first = None
  for line in reversed(talk_db.lines):
    if line['desk'] or line.get('event') == 'solved':
      break
    if 'text' in line:
      first = line
  return at(first) if first else None


def was_answered(talk_db):
  return any(line['desk'] for line in words(talk_db))


def may_take_back(talk_db, user_db, desk, now=None):
  """The last line, while it is still warm and the other side hasn't read it."""
  last = talk_db.lines[-1]
  return (
    last['desk'] == desk
    and last['by'] == _id(user_db)
    and (now or datetime.utcnow()) - at(last) < SLIP
    and ('event' in last or last in unheard(talk_db, desk))
  )


def _id(user_db):
  return user_db.key.id() if user_db else 0


def of(user_db, refs=()):
  """Every conversation of somebody, the last one first. refs: what their browser remembers."""
  found = {}
  for ref in refs:
    talk_db, opens = by_ref(ref)
    if opens and not talk_db.user_key:
      found[talk_db.number] = talk_db
  if user_db:
    found.update((talk_db.number, talk_db) for talk_db in model.SupportTalk.of(user_db.key))
  return sorted(found.values(), key=lambda talk_db: talk_db.last, reverse=True)


###############################################################################
# Writing. Each reads it again in a transaction: the two sides may write at once.
###############################################################################
def _line(number, user_db, desk, now, **what):
  stamp = now.isoformat(timespec='seconds')
  return {'id': number, 'at': stamp, 'by': _id(user_db), 'desk': desk, **what}


def settle(talk_db):
  """What comes out of its lines and of who has read them."""
  last, said = talk_db.lines[-1], words(talk_db)
  is_solved = last.get('event') == 'solved'
  talk_db.solved = at(last) if is_solved else None
  talk_db.waits = not is_solved and not said[-1]['desk']
  talk_db.unread = bool(unheard(talk_db, desk=True))
  talk_db.last = at(last)


def begin(user_db, text, mark='', prompt=False, **more):
  """A new one. mark: of the form it came from, which may arrive twice. more: name, lang, about
  and code."""
  slot = 'support-new-%s' % mark
  number = memcache.get(slot) if mark else None
  if number:
    return get(number)
  what = {'text': text, 'prompt': True} if prompt else {'text': text}
  talk_db = put_new(user_db, datetime.utcnow(), what, **more)
  if mark:
    memcache.set(slot, talk_db.number, time=3600)
  _ring_later(talk_db, False)
  return talk_db


def put_new(user_db, said, *whats, **more):
  """One with these lines, all of them from whoever asks. No phone rings for it."""
  talk_db = live_store.put_next(
    model.SupportTalk,
    token=uuid.uuid4().hex[:16],
    user_key=user_db.key if user_db else None,
    lines=[_line(number, user_db, False, said, **what) for number, what in enumerate(whats, 1)],
    made=len(whats),
    waits=True,
    last=said,
    **more,
  )
  _changed()
  return talk_db


def say(talk_db, user_db, text, desk=False, mark='', prompt=False, lang=''):
  """One more line of either side. None when there is no room for it."""
  what = {'text': text, 'prompt': True} if prompt else {'text': text}
  found, rings = _add(talk_db.key, user_db, desk, mark, lang, what)
  memcache.delete(_writes(talk_db.number, desk))
  _changed()
  if rings:
    _ring_later(found, desk)
  return found


def solve(talk_db, user_db, desk):
  found, _rings = _add(talk_db.key, user_db, desk, '', '', {'event': 'solved'})
  _changed()
  return found


@ndb.transactional()
def _add(talk_key, user_db, desk, mark, lang, what):
  """(the conversation or None, whether a phone has to ring for it)."""
  talk_db = talk_key.get(use_cache=False)
  if not talk_db or len(talk_db.lines) >= MOST:
    return None, False
  if (mark and mark in [line.get('mark') for line in talk_db.lines]) or (
    'event' in what and talk_db.solved
  ):
    return talk_db, False  # the same tap again
  rings = 'text' in what and not unheard(talk_db, desk)
  if mark:
    what = {**what, 'mark': mark}
  talk_db.made += 1
  talk_db.lines = [*talk_db.lines, _line(talk_db.made, user_db, desk, datetime.utcnow(), **what)]
  _have_read(talk_db, desk)
  if lang:
    talk_db.lang = lang
  settle(talk_db)
  talk_db.put()
  return talk_db, rings


def take_back(talk_db, user_db, desk):
  """The last thing that somebody said or did, None once nothing is left of it."""
  found = _take_back(talk_db.key, user_db, desk)
  _changed()
  return found


@ndb.transactional()
def _take_back(talk_key, user_db, desk):
  talk_db = talk_key.get(use_cache=False)
  if not talk_db or not may_take_back(talk_db, user_db, desk):
    return talk_db
  talk_db.lines = talk_db.lines[:-1]
  if not words(talk_db):
    talk_db.key.delete()
    return None
  settle(talk_db)
  talk_db.put()
  return talk_db


def read(talk_db, desk):
  """One of the two has it in front of them."""
  if unheard(talk_db, not desk):
    _read(talk_db.key, desk)
    _changed()


@ndb.transactional()
def _read(talk_key, desk):
  talk_db = talk_key.get(use_cache=False)
  if talk_db:
    _have_read(talk_db, desk)
    settle(talk_db)
    talk_db.put()


def _have_read(talk_db, desk):
  if desk:
    talk_db.seen = talk_db.made
  else:
    talk_db.read = talk_db.made


def adopt(user_db, refs):
  """What their browser remembers from before they signed in is theirs from now on."""
  talk_dbs = [talk_db for talk_db in of(None, refs)]
  for talk_db in talk_dbs:
    talk_db.user_key = user_db.key
    talk_db.lines = [
      line if line['desk'] else {**line, 'by': user_db.key.id()} for line in talk_db.lines
    ]
  if talk_dbs:
    ndb.put_multi(talk_dbs)
    _changed()


def too_many(who, is_new):
  """Whether somebody who isn't one of us has written too much for an hour. who: their account,
  or where they write from."""
  slots = [('support-new-from-%s' % who, NEW), ('support-new-from-all', NEW_OF_ALL)]
  for slot, most in slots if is_new else [('support-lines-from-%s' % who, LINES)]:
    memcache.add(slot, 0, time=3600)
    if (memcache.incr(slot) or 0) > most:
      return True
  return False


###############################################################################
# What waits, for the header of every page
###############################################################################
# number, about: of the conversation. hidden: the id of whoever doesn't have it in front of them
# all the time, having written it, 0 for nobody.
Waits = collections.namedtuple('Waits', 'number about hidden')


def _changed():
  memcache.delete(SIGNS)


def signs():
  """(the ones that wait for an answer of ours, in the order that they get one, and {the
  number of a conversation: whose it is} for an answer that they haven't read)."""
  found = memcache.get(SIGNS)
  if found is None:
    talk_dbs = model.SupportTalk.query(model.SupportTalk.waits == True).fetch()  # noqa: E712
    unread_dbs = model.SupportTalk.query(model.SupportTalk.unread == True)  # noqa: E712
    staff = {db.key.id() for db in [*admins(), *filter(None, [branches.runner(KEY)])]}
    found = (
      [
        Waits(db.number, db.about, owner_id(db) if staff - {owner_id(db)} else 0)
        for db in in_line(talk_dbs)
      ],
      {db.number: owner_id(db) for db in unread_dbs},
    )
    memcache.set(SIGNS, found, time=300)
  return found


def owner_id(talk_db):
  return talk_db.user_key.id() if talk_db.user_key else 0


def in_line(talk_dbs):
  """The members first, and then whoever has waited longer."""
  user_dbs = dict(zip((db.key for db in talk_dbs), people(talk_dbs)))
  is_ours = lambda db: bool(user_dbs[db.key] and user_dbs[db.key].in_crew)
  return sorted(talk_dbs, key=lambda db: (not is_ours(db), since(db) or db.last))


def people(talk_dbs):
  """Whoever wrote each of them, None for one without an account."""
  keys = [db.user_key for db in talk_dbs]
  found = dict(zip(filter(None, keys), ndb.get_multi(list(filter(None, keys)))))
  return [found.get(key) for key in keys]


def waiting(user_db):
  """The ones that somebody at the desk has to answer, in their order."""
  if not answers(user_db):
    return []
  mine = user_db.key.id()
  return [one for one in signs()[0] if one.hidden != mine and answers(user_db, one.about)]


def ahead(talk_db):
  """How many we answer before this one."""
  numbers = [one.number for one in signs()[0]]
  return numbers.index(talk_db.number) if talk_db.number in numbers else len(numbers)


def answered(user_db, refs=()):
  """What the address of a conversation ends in where an answer waits for them, or None."""
  unread = signs()[1]
  if not unread:
    return None
  mine = user_db.key.id() if user_db else None
  for number, user_id in unread.items():
    if user_id and user_id == mine:
      return str(number)
  return next((ref for ref in refs if unread.get(_number(ref), 1) == 0), None)


def _number(ref):
  number = ref.partition('-')[0]
  return int(number) if number.isdecimal() else None


###############################################################################
# On the phone
###############################################################################
def _ring_later(talk_db, desk):
  deferred.defer(ring, talk_db.key, talk_db.made, desk, _countdown=SLIP.total_seconds())


def ring(talk_key, line_id, desk):
  """What one side said, on the phones of the other. Nothing when it was taken back, or when
  they have read it by now."""
  club_notify.ensure_config()
  talk_db = talk_key.get()
  lines = unheard(talk_db, desk) if talk_db else []
  if not lines or lines[0]['id'] > line_id:
    return
  text = branch_talk.short('\n'.join(line['text'] for line in lines))
  if desk:
    _ring_them(talk_db, lines[-1]['by'], text)
    return
  user_db = talk_db.user_key.get() if talk_db.user_key else None
  for ear_db in ears(talk_db):
    with push.in_lang(ear_db):
      title = '%s · %s' % (name_of(talk_db, user_db), i18n.gettext(topic(talk_db.about).name))
      url = flask.url_for('support_answer', number=talk_db.number)
    push.send(ear_db, title, text, url, tag=_tag(talk_db), again=True, by=talk_db.user_key)


def _tag(talk_db):
  return 'support-%d' % talk_db.number


def _ring_them(talk_db, by_id, text):
  """On every phone of whoever asked: those of a member, and those that rang for this before
  they were one."""
  user_db = talk_db.user_key.get() if talk_db.user_key else None
  by_db = model.User.get_by_id(by_id) if by_id else None
  if user_db and by_db and push.is_held(user_db, by_db.key):
    return
  device_dbs = model.SupportDevice.of(talk_db.number)
  phones = [(device_db, [device_db]) for device_db in device_dbs]
  if user_db and user_db.active:
    here = {device_db.key.id() for device_db in device_dbs}
    sub_dbs = model.PushSubscription.of(user_db.key)
    phones.append((user_db, [db for db in sub_dbs if db.key.id() not in here]))
  for speaks, some in phones:
    with push.in_lang(speaks):
      title = '%s · Support' % branch_talk.name_of(by_db) if by_db and shows(user_db) else ''
      url = flask.url_for('support_talk', ref=talk_db.ref)
    who = 'support-%d' % talk_db.number
    push.deliver(some, who, title or OURS, text, url, tag=_tag(talk_db), again=True)


OURS = 'Poures Support'  # who answers, for whoever isn't one of us


def shows(user_db):
  """Whether somebody sees who answers them. The rest talk to the support."""
  return bool(user_db and user_db.in_crew)


def turn_on(talk_dbs, data, lang):
  """The phone of somebody without an account. False when there is something wrong with it."""
  device = push.read(data)
  if not device:
    return False
  device_db = model.SupportDevice.get_by_id(device['id'])
  numbers = set(device_db.talks if device_db else ()) | {talk_db.number for talk_db in talk_dbs}
  model.SupportDevice(talks=sorted(numbers), lang=lang, **device).put()
  return True


###############################################################################
# Every day, and when an account goes
###############################################################################
def tidy(now):
  """Closes what has been quiet since our answer, and forgets the ones of visitors. Returns how
  many of each."""
  open_dbs = model.SupportTalk.query(model.SupportTalk.solved == None).fetch()  # noqa: E711
  quiet = [db for db in open_dbs if not db.waits and now - db.last >= QUIET]
  for talk_db in quiet:
    solve(talk_db, None, desk=True)
  old = model.SupportTalk.query(model.SupportTalk.solved < now - KEPT)
  gone = [db for db in old if db.solved and not db.user_key]
  delete(gone)
  return len(quiet), len(gone)


def delete(talk_dbs):
  """With the phones that rang for nothing else."""
  numbers = {talk_db.number for talk_db in talk_dbs}
  for number in numbers:
    for device_db in model.SupportDevice.of(number):
      device_db.talks = [one for one in device_db.talks if one not in numbers]
      if device_db.talks:
        device_db.put()
      else:
        device_db.key.delete()
  ndb.delete_multi([talk_db.key for talk_db in talk_dbs])
  _changed()


def remind(now):
  """To the admins, once a day: how many wait since yesterday. Returns how many they are."""
  waits = [get(one.number) for one in signs()[0]]
  late = [db for db in waits if db and now - (since(db) or now) >= LATE]
  if not late:
    return 0
  user_dbs = {db.key: db for db in [*admins(), *filter(None, [branches.runner(KEY)])]}
  for user_db in user_dbs.values():
    count = len({one.number for one in waiting(user_db)} & {db.number for db in late})
    if not count:
      continue
    with push.in_lang(user_db):
      title = i18n.plural(
        count, 'Κάποιος περιμένει στο support', '{n} περιμένουν στο support'
      ).format(n=count)
      body = i18n.gettext('Από χθες. Δύο λόγια φτάνουν.')
      url = flask.url_for('support_desk')
    push.send(user_db, title, body, url, tag='support-late')
  return len(late)


def forget(user_keys, kept=None):
  """Somebody is deleted, or two members are one from now on: kept is that one's key."""
  talk_dbs = [talk_db for user_key in user_keys for talk_db in model.SupportTalk.of(user_key)]
  if not kept:
    delete(talk_dbs)
    return
  ids = {user_key.id() for user_key in user_keys}
  for talk_db in talk_dbs:
    talk_db.user_key = kept
    talk_db.lines = [
      {**line, 'by': kept.id()} if line['by'] in ids else line for line in talk_db.lines
    ]
  ndb.put_multi(talk_dbs)
  _changed()


###############################################################################
# Who is on the line right now (audience.py)
###############################################################################
def is_in():
  """Whether somebody sits at the desk."""
  return bool(audience.here(KEY))


def sit(user_db):
  """Somebody of ours has a page of the desk open."""
  audience.here(KEY, 'u%d' % user_db.key.id())


def on_line(talk_db, desk=None):
  """Who has the conversation open: 'desk', 'them'. With `desk`, notes that they do."""
  side = None if desk is None else 'desk' if desk else 'them'
  return audience.here('%s:%d' % (KEY, talk_db.number), side)


def _writes(number, desk):
  return 'support-writes-%d-%s' % (number, 'desk' if desk else 'them')


def writes(talk_db, desk):
  """One of the two is writing right now."""
  memcache.set(_writes(talk_db.number, desk), True, time=WRITES)


def is_writing(talk_db, desk):
  return bool(memcache.get(_writes(talk_db.number, desk)))
