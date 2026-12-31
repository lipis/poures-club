"""A part of the club that is only beginning, and has no name yet.

1. One of us runs it, like any other branch (branches.py), and somebody else may advise them. The
   one who gives them out (branches.LISTENS) gives these too.
2. Finding it a name is the first thing that whoever gets it does, on the page of their training
   (training.py). They propose one, and the one who gave it to them says yes, or no and why. They
   can't sign before the yes, and what was turned down once isn't proposed again.
3. The yes can be taken back until they sign. From then on the name stays.
4. What it is about, both contracts and what it may never be called come in one file, which its
   page takes and keeps in the datastore (control/annex.py). clean() has what is in it. Without
   the file there is no such part.
5. It is for whoever is in it: is_in() goes for its page, and for whatever leads there."""

import collections
from datetime import datetime
import re

from google.appengine.ext import ndb

import branches
import greek
import model

KEY, ADVISER = 'annex', 'annex-adviser'
FILE, NAME = 'annex', 'annex-name'  # the model.RunLog of what came in the file, and of its name
NO_NAME = 'Χωρίς όνομα ακόμα'

LONGEST = 28  # letters of a name: as many as fit on the plate of the door
LONGEST_WHY = 200
KEPT = 50  # of what was turned down

# Digits that stand for letters.
LEET = str.maketrans('013457', 'oieast')

# What is kept of the name. name: the one that it has. yes: when it got it. waits: {text, by, at},
# the one that has no answer yet. no: [{text, by, at, why, said}], the last one first.
EMPTY = {'name': '', 'yes': '', 'waits': None, 'no': []}

# What the pages of whoever is asked in say. A title and a text for each annex_guests.stage(),
# with what it is called for whoever asked them, # and what is on the buttons.
STAGES = ('door', 'no', 'check', 'tomorrow', 'ask', 'sleep', 'send', 'waits', 'let', 'out')
GUEST_TEXTS = (
  *('%s_%s' % (stage, part) for stage in STAGES for part in ('title', 'text', 'status')),
  *('yes', 'no', 'stop', 'hit', 'miss', 'clear', 'next', 'back', 'send', 'redo'),
  *(
    'push_title',
    'push_text',
    'let_push',
    'people',
    'nobody',
    'ask',
    'invite',
    'unask',
    'let',
    'turn_away',
  ),
  *('hear_soon', 'demo', 'demo_text', 'demo_morning', 'demo_yours', 'demo_again', 'closed'),
  *('weeks', 'week_mine', 'week_taken', 'week_free', 'week_waits', 'week_more', 'week_why'),
  *('week_ask', 'week_back', 'more_yes', 'more_no', 'more_push'),
  *('bell', 'bell_come', 'bell_talk', 'bell_late', 'bell_on', 'bell_seen', 'bell_off'),
  *('bell_push', 'bell_go', 'bell_note', 'bill', 'bill_who', 'bill_asked', 'bill_got', 'bill_did'),
  *('bill_helped', 'bill_they', 'bill_total', 'bill_double', 'bill_send', 'bill_back'),
  *('bill_happy', 'bill_yes', 'bill_no', 'bill_thanks', 'bill_paid', 'bill_owes', 'bill_push'),
  *('bottle', 'bottle_open', 'files', 'files_text', 'files_clean'),
  *(
    'fee',
    'fee_paid',
    'month',
    'month_back',
    'free',
    'until',
    'unpaid',
    'over',
    'mark',
    'mark_text',
  ),
)

# The colour that a list of a contract has, and its icon.
LOOKS = {what: (icon, title) for what, icon, title, _lines in branches.Branch('').lists}


class Wrong(ValueError):
  """Not a name that it can have. It says why, in Greek like all of our texts."""


###############################################################################
# The file
###############################################################################
def _text(value, most=600):
  if not isinstance(value, str) or not 0 < len(value.strip()) <= most:
    raise ValueError('Not a text: %r' % value)
  return value.strip()


def _texts(values):
  if not isinstance(values, list) or not values:
    raise ValueError('Not a list of texts')
  return [_text(value) for value in values]


def _contract(data):
  """title: what they are called. small: the small print. lists: [{what, lines}], where what is
  one of LOOKS, or anything else with an icon and a title of its own."""
  lists = []
  for one in data['lists']:
    icon, title = LOOKS.get(one['what']) or (_text(one['icon']), _text(one['title']))
    if not re.fullmatch('[a-z0-9-]+', one['what'] + icon):
      raise ValueError('Not an icon')
    lists.append([one['what'], icon, title, _texts(one['lines'])])
  if not lists:
    raise ValueError('A contract with nothing in it')
  return {'title': _text(data['title']), 'small': _text(data['small']), 'lists': lists}


def _guest(data):
  """What whoever is asked in reads (annex_guests.py): questions, [{ask, picks}] with picks for
  the ones that are a tap, characters, [{name, room}] for the bill, with its levels, papers,
  [{title, text}] in the folder, and every other text by its name."""
  questions = [
    {'ask': _text(one['ask']), 'picks': _texts(one['picks']) if one.get('picks') else []}
    for one in data['questions']
  ]
  if not questions:
    raise ValueError('No questions')
  pairs = lambda name, *keys: [{key: _text(one[key]) for key in keys} for one in data[name]]
  return {
    **{name: _text(data[name]) for name in GUEST_TEXTS},
    'questions': questions,
    'characters': pairs('characters', 'name', 'room'),
    'levels': _texts(data['levels']),
    'papers': pairs('papers', 'title', 'text'),
  }


def clean(data):
  """What is kept of a file, or a ValueError. about: what it is for. find: what whoever has to
  name it reads. never: what it may not be called, however it is written. never_text: what they
  hear then. giver: what the one who gives it is called in there. chief, adviser: the contracts,
  and step: what the adviser tries first. guest: _guest(), for as long as nobody is asked in it
  may be missing."""
  try:
    step = data['step']
    return {
      'about': _text(data['about']),
      'find': _text(data['find']),
      'never': _texts(data['never']),
      'never_text': _text(data['never_text']),
      'giver': _text(data['giver']),
      'chief': _contract(data['chief']),
      'adviser': _contract(data['adviser']),
      'step': {name: _text(step[name]) for name in ('title', 'text', 'say')},
      'guest': _guest(data['guest']) if data.get('guest') else None,
    }
  except (KeyError, TypeError, AttributeError) as wrong:
    raise ValueError('Something is missing') from wrong


def saved():
  """What came in the file, None before it."""
  log_db = model.RunLog.get_by_id(FILE)
  return log_db.data if log_db else None


def put(data):
  model.RunLog(id=FILE, data=clean(data)).put()


###############################################################################
# Who runs it, and who advises them
###############################################################################
class Annex(branches.Branch, key=KEY):
  room = 'annex'
  icon = 'door-closed-fill'
  quiet = True
  secret = True
  apart = True
  nobody = 'Nobody yet. The first thing they do is find it a name.'
  can = ('Του βρίσκεις όνομα, και μετά το τρέχεις.',)
  cannot = ('Το OK στο όνομα δεν το δίνεις εσύ.',)
  asks = ('Πρώτα το όνομα, μετά η υπογραφή.',)
  part = 'chief'

  @property
  def file(self):
    """Its contract, {} without a file."""
    return (saved() or {}).get(self.part, {})

  @property
  def name(self):
    return kept()['name'] or NO_NAME

  @property
  def title(self):
    return self.file.get('title', branches.Branch.title)

  @property
  def small(self):
    return self.file.get('small', branches.Branch.small)

  @property
  def lists(self):
    return self.file.get('lists') or super().lists

  @property
  def steps(self):
    text = (saved() or {}).get('find', 'Είναι το πρώτο που κάνεις. Υπογράφεις μόλις πάρει το OK.')
    return (
      branches.Step(
        'name',
        'Βρες του όνομα',
        text,
        seen=lambda user_db: bool(kept()['name']),
        own='bit/annex_find.html',
      ),
    )

  def shows_to(self, admin_db):
    return branches.listens(admin_db) and bool(saved())

  def is_locked(self, user_db):
    """For an admin too: the name comes first."""
    return self.has(user_db) and not (user_db.training.get(self.key) or {}).get('done')

  def is_run_by(self, user_db):
    return self.has_key(user_db) and not self.is_locked(user_db)

  def may_have(self, user_db):
    """Not the one who gives it, nor whoever has the other one."""
    other = ADVISER if self.key == KEY else KEY
    return (
      super().may_have(user_db) and not branches.listens(user_db) and other not in user_db.branches
    )


class Adviser(Annex, key=ADVISER):
  under = KEY
  nobody = 'Nobody yet. They are in from the beginning.'
  can = ('Λες τη γνώμη σου, όποτε θέλεις.',)
  cannot = ('Δεν αποφασίζεις.',)
  asks = ('Λες αυτό που πιστεύεις.',)
  part = 'adviser'

  @property
  def title(self):
    return self.file.get('title', 'Σύμβουλος')

  @property
  def steps(self):
    step = (saved() or {}).get('step') or {
      'title': 'Δώσε μια συμβουλή',
      'text': 'Δεν τη ζήτησε κανείς. Έτσι είναι οι συμβουλές.',
      'say': 'Μην αλλάξετε τίποτα.',
    }
    return (branches.Step('advice', step['title'], step['text'], say=step['say']),)


ROLES = [branches.BRANCHES[key] for key in (KEY, ADVISER)]


def chief():
  """Whoever has it, before they sign too."""
  return branches.holder(KEY)


def is_in(user_db):
  """Whether there is such a part for them."""
  if not user_db or not user_db.active:
    return False
  theirs = branches.listens(user_db) or any(one.has(user_db) for one in ROLES)
  return theirs and bool(saved())


###############################################################################
# The name
###############################################################################
def kept():
  log_db = model.RunLog.get_by_id(NAME)
  return EMPTY | (log_db.data if log_db else {})


@ndb.transactional()
def change(how, *args):
  """how(what there is, *args) gives what takes its place, or None for nothing."""
  log_db = model.RunLog.get_by_id(NAME) or model.RunLog(id=NAME, data=EMPTY)
  after = how(EMPTY | log_db.data, *args)
  if after:
    log_db.data = after
    log_db.put()
  return after


def letters(text):
  """Its letters and nothing else: the same however somebody writes it."""
  return re.sub('[^a-z]', '', greek.latin(text).translate(LEET))


def checked(text, data, never=(), never_text=''):
  """A name that somebody typed, as it goes on the plate."""
  text = ' '.join(text.split())
  if not any(map(str.isalpha, text)) or not letters(text) or len(text) > LONGEST:
    raise Wrong('Θέλει γράμματα, και να χωράει στην πόρτα.')
  if any(letters(word) in letters(text) for word in never):
    raise Wrong(never_text)
  if letters(text) in [letters(one['text']) for one in data['no']]:
    raise Wrong('Αυτό έφαγε ήδη πόρτα. Βρες άλλο.')
  return text


def propose(data, text, by, now, file):
  """by: the id of whoever says it. A new one takes the place of the one before. file: what is
  saved(), read before the transaction."""
  if data['name']:
    return None
  text = checked(text, data, file['never'], file['never_text'])
  return data | {'waits': {'text': text, 'by': by, 'at': now.isoformat()}}


def withdraw(data):
  return data | {'waits': None} if data['waits'] else None


def say_yes(data, at, now):
  """at: of the one that they saw. Another one may have come since."""
  if data['name'] or not data['waits'] or data['waits']['at'] != at:
    return None
  return data | {'name': data['waits']['text'], 'yes': now.isoformat()}


def say_no(data, at, now, why=''):
  if data['name'] or not data['waits'] or data['waits']['at'] != at:
    return None
  turned = data['waits'] | {'why': why[:LONGEST_WHY], 'said': now.isoformat()}
  return data | {'waits': None, 'no': [turned, *data['no']][:KEPT]}


def take_back(data):
  """The last answer: the name waits for one again. waits is still there under a yes."""
  if data['name']:
    return data | {'name': '', 'yes': ''}
  if data['waits'] or not data['no']:
    return None
  last, *rest = data['no']
  return data | {'waits': {name: last[name] for name in ('text', 'by', 'at')}, 'no': rest}


# What the pages show of it. chief, adviser: who they are, or None. signed: whether whoever runs
# it has. mark: another one once any of it changes. is_new: the yes is of just now.
Door = collections.namedtuple('Door', 'name waits no chief adviser signed is_new mark')


def door(now=None):
  data = kept()
  chief_db, adviser_db = (one.holder() for one in ROLES)
  waits = data['waits'] if not data['name'] else None
  if waits and (not chief_db or waits['by'] != chief_db.key.id()):
    waits = None  # it isn't theirs to name any more
  signed = bool(chief_db) and not ROLES[0].is_locked(chief_db)
  people = [db and db.key.id() for db in (chief_db, adviser_db)]
  yes = data['yes'] and datetime.fromisoformat(data['yes'])
  return Door(
    data['name'],
    waits,
    data['no'],
    chief_db,
    adviser_db,
    signed,
    bool(yes) and ((now or datetime.utcnow()) - yes).total_seconds() < 60,
    str(branches.number(repr((data['name'], waits, data['no'], people, signed)))),
  )
