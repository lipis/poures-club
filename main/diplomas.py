"""The diploma of the Academy (Lipis, 2026-12-31: "you have to have the academy diploma in order to
be on the list of hires", "The sign [...] is always needed. Make it as a contract. You won't be
able to get hired otherwise", "In order to be in the box, you have to be part of the academy").

1. Whoever sits in a box (teams.py), whatever the seat and wherever they come from, is first
   somebody of the Academy (academy.py). That is a contract of its own: one sheet of paper with
   two signatures, theirs and that of whoever owns the Academy, in any order. With both on it, it
   is their diploma, and it has a number.
2. Only whoever has one is in the list that everybody hires from, can ask for a seat, and gets into
   a box. What a player and somebody without one agree on waits for it (Contract.agreed,
   teams.let_in), so that nobody has to sign twice.
3. Nobody signs for the Academy but its owner. The admins see all of it, but they have no pen.
   What the owner sends has their signature on it already.
4. Whoever was in a box before there was a diploma stays there, and in the list, and nothing of
   theirs is gone. Their paper is open, and until both have signed it there is a mark on their
   photo, wherever they are in a box (macro/diploma.html).
5. The owner may also say "not this time" to whoever asks, and take a diploma back. As with every
   no, nobody hears of it before QUIET is over, and after KEPT they can ask again. It takes nobody
   out of a box: only their player does that.
6. While the Academy is closed there is nobody to sign, and so there is no such rule (needed).

What happens to the boxes is in teams.py, and the pages are in control/diplomas.py."""

from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import academy_store
import club_notify
import i18n
from invites import QUIET
from invites import SLACK
import model
import push
from slam_store import local_date

BRANCH = 'academy'  # its key in branches.BRANCHES
NUMBERS = 'diplomas:numbers'  # in memcache: numbers()
KEEP = 3600  # seconds
KEPT = timedelta(days=7)  # a no, before they can ask again

# What a paper is: nobody but the owner may have signed it yet, it waits for the owner, the owner
# said no, or it is a diploma.
OPEN, WAITS, NO, DONE = 'open', 'waits', 'no', 'done'

# Around the name on a diploma.
CERTIFIES = 'Η Poures Academy βεβαιώνει ότι'
SAYS = 'έχει δικαίωμα να κάθεται σε κάθε box και να φωνάζει από εκεί.'
# What the contract says.
TERMS = [
  'Χωρίς δίπλωμα δεν μπαίνεις σε box, όποια θέση κι αν είναι.',
  'Ισχύει για κάθε παίχτη. Ποιον θέλει, το λέει εκείνος.',
  'Ό,τι ζητάς από τους άλλους, το κάνεις κι εσύ. Πού και πού.',
  'Η Academy μπορεί να το πάρει πίσω. Το box σου δεν το αγγίζει κανείς.',
]


def address(user_db):
  return flask.url_for('diploma', username=user_db.username)


###############################################################################
# The rule
###############################################################################
def owner():
  """Whoever signs for the Academy, None while it is closed."""
  branch = academy_store.branch()
  return branch.owner if branch else None


def needed():
  return academy_store.branch() is not None


def signs(user_db):
  """Whether the signature of the Academy is theirs to give."""
  owner_db = owner()
  return bool(owner_db and user_db) and owner_db.key == user_db.key


def numbers():
  """{the id of whoever has a diploma: its number}. Every photo of somebody in a box asks, so
  memcache has it until a paper changes."""
  if not flask.has_app_context():
    return _numbers()  # a task
  if 'diploma_numbers' not in flask.g:
    flask.g.diploma_numbers = _numbers()
  return flask.g.diploma_numbers


def _numbers():
  """One that was taken back still counts until that is out (news), which forgets all this."""
  found = memcache.get(NUMBERS)
  if found is None:
    papers, now = everybody(), datetime.utcnow()
    found = {user_id: db.number for user_id, db in papers.items() if known(db, now) == DONE}
    memcache.set(NUMBERS, found, time=KEEP)
  return found


def forget_all():
  """A paper has changed (model.Diploma): what everybody has kept of them isn't so any more."""
  import teams

  memcache.delete(NUMBERS)
  if flask.has_app_context():
    flask.g.pop('diploma_numbers', None)
  teams.forget_waits()


def number_of(user_db):
  return numbers().get(user_db.key.id()) if user_db and user_db.key and needed() else None


def lacks(user_db):
  """Whether they need a diploma to be hired, and have none. Also of whoever has no account
  yet."""
  return needed() and number_of(user_db) is None


###############################################################################
# The papers
###############################################################################
def everybody():
  """{the id of an account: its model.Diploma}"""
  return {db.key.id(): db for db in model.Diploma.query()}


def waiting():
  """[(somebody, their model.Diploma)] of everybody who has signed and waits for the owner,
  whoever has waited the longest first."""
  papers = [db for db in everybody().values() if state(db) == WAITS]
  papers.sort(key=lambda db: (db.signed, db.changed))
  user_dbs = ndb.get_multi([ndb.Key(model.User, db.key.id()) for db in papers])
  return [(db, paper) for db, paper in zip(user_dbs, papers, strict=True) if db and db.active]


def of(user_db):
  return model.Diploma.get_by_id(user_db.key.id()) if user_db and user_db.key else None


def state(diploma_db):
  if not diploma_db:
    return OPEN
  if diploma_db.refused:
    return NO
  if not diploma_db.signed:
    return OPEN
  return DONE if diploma_db.given else WAITS


def no_is_out(diploma_db, now):
  """Whether they know of it, so that it can't be taken back."""
  return diploma_db.told == NO or now >= diploma_db.changed + QUIET


def known(diploma_db, now):
  """The state that everybody but the owner knows of, as in teams.known(). A no that isn't out
  yet is still what it was before."""
  real = state(diploma_db)
  if real != NO or no_is_out(diploma_db, now):
    return real
  return DONE if diploma_db.given and diploma_db.signed else WAITS


def is_theirs(user_db, diploma_db, now):
  """Whether they can sign their own paper: whoever hasn't yet, and also whoever waits for the
  Academy and has it themselves by now."""
  now_is = known(diploma_db, now)
  return now_is == OPEN or (now_is == WAITS and signs(user_db))


def next_number():
  return max((db.number or 0 for db in everybody().values()), default=0) + 1


@ndb.transactional(xg=True)
def _change(user_id, step, **new):
  """step() changes their paper, or says False to leave it as it is. new: what they do, for
  whoever has no paper yet. Returns it, or None when nothing changed."""
  key = ndb.Key(model.Diploma, user_id)
  diploma_db = key.get(use_cache=False) or (model.Diploma(key=key, **new) if new else None)
  if not diploma_db or step(diploma_db) is False:
    return None
  diploma_db.put()
  return diploma_db


def _put_owner(diploma_db, owner_db, today):
  diploma_db.given, diploma_db.by_key = today, owner_db.key


def _count(diploma_db, number):
  """Once both have signed it has a number, and keeps it."""
  if state(diploma_db) == DONE and not diploma_db.number:
    diploma_db.number = number


def sign(user_db, sport, role, now, owner_db=None):
  """Their signature. owner_db: when that of the Academy is on the same paper, because its owner
  is who sent it. Returns the paper, None when there was nothing left to sign."""
  number, today = next_number(), local_date(now)

  def step(diploma_db):
    is_new = not diploma_db.signed or diploma_db.refused
    if not is_new and (diploma_db.given or not owner_db):
      return False
    if is_new:
      if diploma_db.refused:  # what the owner had signed was for the last time
        diploma_db.given = diploma_db.by_key = None
      diploma_db.populate(sport=sport, role=role, signed=today, refused=False, told='')
    if owner_db and not diploma_db.given:
      _put_owner(diploma_db, owner_db, today)
    diploma_db.changed = now
    _count(diploma_db, number)

  diploma_db = _change(user_db.key.id(), step, sport=sport, role=role)
  if diploma_db and state(diploma_db) == WAITS:
    _tell_owner()
  return _tell(diploma_db, timedelta()) if diploma_db and state(diploma_db) == DONE else diploma_db


def give(user_db, sport, role, owner_db, now):
  """The signature of the Academy, also of an owner who had said no. sport, role: what they do,
  for whoever has signed nothing yet. They hear of it at once, whether theirs is still missing
  or not. Returns the paper, None when it had it already."""
  number, today = next_number(), local_date(now)

  def step(diploma_db):
    if diploma_db.given and not diploma_db.refused:
      return False
    _put_owner(diploma_db, owner_db, today)
    diploma_db.populate(refused=False, changed=now, told='')
    _count(diploma_db, number)

  diploma_db = _change(user_db.key.id(), step, sport=sport, role=role)
  if diploma_db:
    _count_owner()
  return _tell(diploma_db, timedelta())


def refuse(user_db, now):
  """Not this time, or the diploma comes back. Nobody hears it before QUIET is over."""

  def step(diploma_db):
    if state(diploma_db) not in (WAITS, DONE):
      return False
    diploma_db.refused, diploma_db.changed = True, now

  diploma_db = _change(user_db.key.id(), step)
  if diploma_db:
    _count_owner()
  return _tell(diploma_db)


def take_no_back(user_db, now):
  """The undo of that."""

  def step(diploma_db):
    if state(diploma_db) != NO or no_is_out(diploma_db, now):
      return False
    diploma_db.refused, diploma_db.changed = False, now

  diploma_db = _change(user_db.key.id(), step)
  if diploma_db and state(diploma_db) == WAITS:
    _tell_owner()
  return diploma_db


def unsign(user_db):
  """They don't want it any more, for as long as they are the only one who has signed. A no stays
  where it is, or they could ask again at once."""
  diploma_db = of(user_db)
  if diploma_db and state(diploma_db) in (OPEN, WAITS):
    diploma_db.key.delete()
    _count_owner()


def set_work(user_db, sport, role):
  """They do something else now."""

  def step(diploma_db):
    if (diploma_db.sport, diploma_db.role) == (sport, role):
      return False
    diploma_db.sport, diploma_db.role = sport, role

  return _change(user_db.key.id(), step)


def forget(user_keys):
  """These accounts are deleted. What one of them had signed for the Academy still counts."""
  ndb.delete_multi([ndb.Key(model.Diploma, key.id()) for key in user_keys])


def move(user_key, old_keys):
  """These accounts were all one person's: the best paper that any of them had goes to the one
  that stays, and so does what they had signed for the Academy."""
  papers = everybody()
  best = [DONE, WAITS, OPEN, NO]
  theirs = [papers[key.id()] for key in (user_key, *old_keys) if key.id() in papers]
  if theirs:
    first = min(theirs, key=lambda db: best.index(state(db)))
    if first.key.id() != user_key.id():
      model.Diploma(id=user_key.id(), **_values(first)).put()
  ndb.delete_multi([ndb.Key(model.Diploma, key.id()) for key in old_keys if key.id() in papers])
  given = [db for db in everybody().values() if db.by_key in old_keys]
  for diploma_db in given:
    diploma_db.by_key = user_key
  ndb.put_multi(given)


def _values(diploma_db):
  names = 'sport', 'role', 'signed', 'given', 'by_key', 'number', 'refused', 'changed', 'told'
  return {name: getattr(diploma_db, name) for name in names}


###############################################################################
# Who hears what
###############################################################################
def _tell_owner():
  """One more waits for them (branch_desk.py)."""
  import branch_desk

  branch_desk.queue_tell(BRANCH)


def _count_owner():
  import branch_desk

  branch_desk.count_again(BRANCH)


def _tell(diploma_db, wait=QUIET + SLACK):
  if diploma_db:
    at = diploma_db.changed.isoformat()
    deferred.defer(news, diploma_db.key.id(), at, _countdown=int(wait.total_seconds()))
  return diploma_db


def news(user_id, at):
  """What became of the paper of somebody, if nothing has happened to it since. Returns whether
  they heard."""
  club_notify.ensure_config()

  def step(diploma_db):
    if diploma_db.changed.isoformat() != at or state(diploma_db) in (WAITS, diploma_db.told):
      return False  # while it waits for the owner there is nothing new for them
    diploma_db.told = state(diploma_db)

  diploma_db = _change(user_id, step)
  user_db = model.User.get_by_id(user_id)
  if not diploma_db or not user_db:
    return False
  by = diploma_db.by_key if state(diploma_db) == DONE else None
  return _push(user_db, diploma_db, by=by)


def _push(user_db, diploma_db, **how):
  with push.in_lang(user_db):
    title, body = text(diploma_db)
    url = address(user_db)
  return push.send(user_db, title, body, url, tag='diploma', again=True, **how)


def text(diploma_db):
  """(title, body) in the language of the moment, for whoever it belongs to."""
  _, now_is = i18n.gettext, state(diploma_db)
  if now_is == DONE:
    body = _('Νο {n}. Ισχύει σε κάθε box.', n=diploma_db.number)
    return _('Έχεις το δίπλωμα της Academy'), body
  if now_is == NO:
    return _('Academy: όχι αυτή τη φορά'), _('Σε μία εβδομάδα μπορείς να ξαναδοκιμάσεις.')
  if diploma_db.given:
    return _('Η Academy υπέγραψε το δίπλωμά σου'), _('Λείπει μόνο η δική σου υπογραφή.')
  body = _('Χωρίς το δίπλωμά της κανείς δεν μπαίνει σε box.')
  return _('Η Academy περιμένει την υπογραφή σου'), body


def remind(people, now):
  """Every morning (teams.daily). people: [(whoever has a paper to sign that they may not know
  of, their sport, what they do)]. Each hears of it once. Returns how many heard."""
  papers, told = everybody(), 0
  for user_db, sport, role in people:
    diploma_db = papers.get(user_db.key.id())
    if state(diploma_db) != OPEN or (diploma_db and diploma_db.told):
      continue

    def step(diploma_db):
      if state(diploma_db) != OPEN or diploma_db.told:
        return False
      diploma_db.told, diploma_db.changed = OPEN, diploma_db.changed or now

    diploma_db = _change(user_db.key.id(), step, sport=sport, role=role)
    told += bool(diploma_db) and _push(user_db, diploma_db)
  return told


def daily(now=None):
  """Every morning (teams.daily): whoever heard a no some days ago can ask again."""
  now = now or datetime.utcnow()

  def step(diploma_db):
    if state(diploma_db) != NO or now < diploma_db.changed + KEPT:
      return False
    diploma_db.populate(signed=None, given=None, by_key=None, refused=False, told=OPEN)

  for user_id, diploma_db in everybody().items():
    if state(diploma_db) == NO:
      _change(user_id, step)
