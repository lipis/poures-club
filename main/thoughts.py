"""Ten thoughts in a week (Lipis, 2026-12-30: ten things to say within the week, whenever they
like, all at once or not, more if they have more, and one every two days at the least).

1. The one who listens (branches.LISTENS) asks a member with one tap, and that is the beginning
   of their week: TEN thoughts about anything here, by the end of DAYS days.
2. They have a box for them and nothing else to fill in. It asks something easy (SPARKS), and
   something else each time and on each day, so that nobody has to look at an empty one. What
   they write doesn't have to be about that. It is kept with it, because "beers" says nothing
   alone. A list goes in as well, and is as many thoughts as it has lines (split()).
3. The site reminds them. How many are left is on top of every page, with a line under it on the
   days that they haven't said anything ("later" is for today), and in the evening it is on their
   phone, with the question of the day. Nothing of all that after the tenth one, on a day that
   has one, or when the week is over. The box stays open: more of them are always welcome.
4. What they say rings after SLIP, in which they can take it back, and a few in a row ring once.
   The same goes for what they hear back, if there is anything to say.
5. It stays between the two of them. The other admins don't hear what somebody said, or even that
   they were asked.

The pages are in control/thoughts.py. Somebody can be asked again once their week is over: it
starts from nothing, and what they had said before is kept with it."""

import collections
from datetime import datetime
from datetime import timedelta
import re
import textwrap
import uuid

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import branch_talk
import branches
import club_notify
import i18n
import model
import push
from slam_store import local_date

TEN = 10  # the words say ten too
DAYS = 7  # after the day that they were asked on
GAP = 2  # days without a thought, and the phone says so
LONGEST = 3000  # letters that go in the box at once
SLIP = timedelta(seconds=branch_talk.SLIP)

SIGNS = 'thoughts-signs'  # in memcache
KNOWN = 2 * 60  # seconds that these are good for, as every page asks for them
TAG = 'thoughts'  # of what their phone says, so that there is only one of them on it

# key: saved, so it never changes.
Spark = collections.namedtuple('Spark', 'key text')
SPARKS = (
  Spark('first', 'Τι σου άρεσε από την πρώτη στιγμή;'),
  Spark('missing', 'Τι λείπει;'),
  Spark('delete', 'Τι θα έσβηνες σήμερα κιόλας;'),
  Spark('laugh', 'Τι σε έκανε να γελάσεις;'),
  Spark('lost', 'Πού χάθηκες και δεν το είπες;'),
  Spark('place', 'Αν ήσουν στη θέση μου, τι θα έκανες πρώτο;'),
  Spark('friend', 'Τι θα έδειχνες πρώτο σε έναν φίλο;'),
  Spark('wrong', 'Τι κάνω λάθος; Το αντέχω.'),
  Spark('keep', 'Τι να μην αλλάξει ποτέ;'),
  Spark('together', 'Τι να κάνουμε όλοι μαζί;'),
  Spark('nobody', 'Τι δεν μου λέει κανείς;'),
  Spark('crazy', 'Ποια είναι η πιο τρελή σου ιδέα;'),
)
BY_KEY = {spark.key: spark for spark in SPARKS}

# number: which one of their week it is, None for one of a week before. spark: of SPARKS, or None.
# answered: None until then.
Line = collections.namedtuple('Line', 'id number at text spark answer answered')

ITEM = re.compile(r'\s*(?:[-–—•*]\s*|\d{1,2}[.)]\s*(?=\D))')


###############################################################################
# What is in the box
###############################################################################
def split(text):
  """A list, with a dash, a dot or its number in front of each, is as many thoughts as it has
  of them. Anything else is one."""
  items = []
  for line in text.strip().splitlines():
    if found := ITEM.match(line):
      items.append(line[found.end() :])
    elif items:
      items[-1] += '\n' + line  # it goes on
    else:
      return [text.strip()]
  items = [item.strip() for item in items if item.strip()]
  return items if len(items) > 1 else [text.strip()]


class Week:
  """The last of their weeks, as it stands now."""

  def __init__(self, thoughts_db, now):
    self.db = thoughts_db
    self.user_id = thoughts_db.key.id()
    self.today = local_date(now)
    self.begins = local_date(thoughts_db.asked)
    self.until = self.begins + timedelta(days=DAYS)
    # Left, with today. The day that they were asked on doesn't count.
    self.days = min(DAYS, max(0, (self.until - self.today).days + 1))
    self.is_on = self.days > 0 and not thoughts_db.stopped
    self.is_slip = thoughts_db.stopped and not thoughts_db.lines  # as if they were never asked
    # In the order they came.
    self.lines, self.older = [], []
    for line in thoughts_db.lines:
      at = datetime.fromisoformat(line['at'])
      group = self.lines if at >= thoughts_db.asked else self.older
      number = len(group) + 1 if group is self.lines else None
      answered = line.get('answered')
      group.append(
        Line(
          line['id'],
          number,
          at,
          line['text'],
          BY_KEY.get(line.get('spark')),
          line.get('answer', ''),
          datetime.fromisoformat(answered) if answered else None,
        )
      )
    self.said = len(self.lines)
    self.left = max(0, TEN - self.said)
    self.new = [line for line in self.lines if not thoughts_db.seen or line.at > thoughts_db.seen]
    # Those that were said in the last minute.
    self.fresh = [line for line in self.lines if now - line.at < SLIP]
    self.last = local_date(self.lines[-1].at) if self.lines else None
    self.quiet = (self.today - (self.last or self.begins)).days  # without a thought

  @property
  def spark(self):
    """What the box asks now: nothing that they have written under in this week."""
    said = [line.spark for line in self.lines]
    left = [spark for spark in SPARKS if spark not in said] or SPARKS
    return left[(self.today - self.begins).days % len(left)]

  @property
  def is_waiting(self):
    """There is something left to say, and they haven't said anything today."""
    return self.is_on and self.left > 0 and self.last != self.today


def left_text(week):
  """How much there still is, in the language of the moment."""
  if week.left == 1:
    return i18n.gettext('Μένει μόνο μία!')
  if week.days == 1:
    return i18n.gettext('Μένουν {n}, και σήμερα είναι η τελευταία μέρα.', n=week.left)
  return i18n.gettext('Μένουν {n} σκέψεις και {d} μέρες.', n=week.left, d=week.days)


###############################################################################
# What is kept
###############################################################################
def _key(user_id):
  return ndb.Key(model.Thoughts, user_id)


@ndb.transactional()
def _changed(user_id, step):
  thoughts_db = _key(user_id).get(use_cache=False)
  if not thoughts_db or not step(thoughts_db):
    return None
  thoughts_db.put()
  return thoughts_db


def change(user_id, step):
  """step(thoughts_db) says whether it changed anything."""
  thoughts_db = _changed(user_id, step)
  memcache.delete(SIGNS)
  return thoughts_db


def week_of(user_id, now):
  """None for whoever was never asked, or only by a slip."""
  thoughts_db = _key(user_id).get()
  week = Week(thoughts_db, now) if thoughts_db else None
  return None if not week or week.is_slip else week


def everything(now):
  """[(a week, whose it is)], those that are on first and then whoever spoke last."""
  weeks = [Week(thoughts_db, now) for thoughts_db in model.Thoughts.query()]
  weeks = [week for week in weeks if not week.is_slip]
  user_dbs = ndb.get_multi([ndb.Key(model.User, week.user_id) for week in weeks])
  rows = [(week, user_db) for week, user_db in zip(weeks, user_dbs) if user_db]
  at = lambda week: week.lines[-1].at if week.lines else week.db.asked
  return sorted(rows, key=lambda row: (row[0].is_on, at(row[0])), reverse=True)


def signs(now):
  """What every page asks: {whoever has a box: how many are left, 0 once their week is over}, and
  how many of all that was said the one who listens hasn't read."""
  found = memcache.get(SIGNS)
  if found is None:
    weeks = [week for week, _user_db in everything(now)]
    left = {week.user_id: week.left if week.is_on else 0 for week in weeks}
    found = left, sum(len(week.new) for week in weeks)
    memcache.set(SIGNS, found, time=KNOWN)
  return found


@ndb.transactional()
def _begin(user_id, now):
  thoughts_db = _key(user_id).get(use_cache=False)
  if thoughts_db and Week(thoughts_db, now).is_on:
    return False
  thoughts_db = thoughts_db or model.Thoughts(key=_key(user_id))
  thoughts_db.asked, thoughts_db.stopped = now, False
  thoughts_db.hidden = thoughts_db.reminded = None
  thoughts_db.put()
  return True


def ask(user_db, now):
  """Their week begins. False when it had already, as with a second tap."""
  user_id = user_db.key.id()
  began = _begin(user_id, now)
  memcache.delete(SIGNS)
  if began:
    deferred.defer(tell_asked, user_id, now, _countdown=branch_talk.SLIP)
  return began


def stop(user_id, stopped=True):
  """Before its time. Or it goes on, as if nothing had happened."""

  def step(thoughts_db):
    thoughts_db.stopped = stopped
    return True

  return change(user_id, step)


def say(user_id, text, spark, now):
  """Returns the ids of what they said, in the order they came."""
  new = [
    {'id': uuid.uuid4().hex[:8], 'at': now.isoformat(timespec='microseconds'), 'text': one}
    for one in split(text)
  ]
  if len(new) == 1 and spark in BY_KEY:
    new[0]['spark'] = spark
  said = []

  def step(thoughts_db):
    last = thoughts_db.lines[-len(new) :]
    is_again = [line['text'] for line in last] == [line['text'] for line in new]
    if is_again and now - datetime.fromisoformat(last[0]['at']) < SLIP:
      said[:] = last  # a second tap
      return False
    said[:] = new
    thoughts_db.lines = [*thoughts_db.lines, *new]
    return True

  if change(user_id, step):
    deferred.defer(tell_said, user_id, _countdown=branch_talk.SLIP)
  return [line['id'] for line in said]


def take_back(user_id, ids):
  """What somebody just said. Nothing happens to what the other one has a word on already."""

  def step(thoughts_db):
    kept = [line for line in thoughts_db.lines if line['id'] not in ids or line.get('answer')]
    is_less = len(kept) < len(thoughts_db.lines)
    thoughts_db.lines = kept
    return is_less

  return change(user_id, step)


def answer(user_id, line_id, text, now):
  """What they hear back on one of them, or with '' nothing any more. False when there is no
  such thought."""

  def step(thoughts_db):
    lines = [dict(line) for line in thoughts_db.lines]
    line = next((line for line in lines if line['id'] == line_id), None)
    if not line:
      return False
    line.update(answer=text, answered=now.isoformat(timespec='microseconds') if text else '')
    thoughts_db.lines = lines
    return True

  found = change(user_id, step)
  if found and text:
    deferred.defer(tell_answered, user_id, _countdown=branch_talk.SLIP)
  return bool(found)


def hide(user_id, today):
  """No line on top of the pages for today."""

  def step(thoughts_db):
    thoughts_db.hidden = today
    return True

  change(user_id, step)


def have_read(until):
  """The one who listens has everything up to then in front of them."""

  def step(thoughts_db):
    is_later = not thoughts_db.seen or thoughts_db.seen < until
    thoughts_db.seen = max(thoughts_db.seen or until, until)
    return is_later

  for week, _user_db in everything(datetime.utcnow()):
    if week.new:
      change(week.user_id, step)


def forget(user_keys, kept=None):
  """Somebody is deleted, or two members are one from now on: kept is that one's key."""
  gone_dbs = [db for db in ndb.get_multi([_key(key.id()) for key in user_keys]) if db]
  if kept and gone_dbs:
    dbs = [db for db in (_key(kept.id()).get(), *gone_dbs) if db]
    last = max(dbs, key=lambda db: db.asked)
    fields = {
      name: max((getattr(db, name) for db in dbs if getattr(db, name)), default=None)
      for name in ('rung', 'heard', 'seen')
    }
    model.Thoughts(
      key=_key(kept.id()),
      asked=last.asked,
      stopped=last.stopped,
      lines=sorted((line for db in dbs for line in db.lines), key=lambda line: line['at']),
      **fields,
    ).put()
  ndb.delete_multi([db.key for db in gone_dbs])
  memcache.delete(SIGNS)


###############################################################################
# On the phones
###############################################################################
def _both(user_id, now):
  """(a member with their week, the one who listens), all None unless there are both."""
  club_notify.ensure_config()
  user_db, listener_db = model.User.get_by_id(user_id), branches.listener()
  week = week_of(user_id, now)
  return (user_db, week, listener_db) if user_db and week and listener_db else (None, None, None)


def tell_asked(user_id, asked):
  """Unless it was a slip, or they have begun by then."""
  user_db, week, listener_db = _both(user_id, datetime.utcnow())
  if not user_db or not week.is_on or week.db.asked != asked or week.lines:
    return
  with push.in_lang(user_db):
    title = i18n.gettext('Ο πρόεδρος ακούει')
    body = i18n.gettext(
      'Πες μου δέκα πράγματα μέσα στην εβδομάδα. Όλα μαζί ή λίγα λίγα, τουλάχιστον ένα κάθε δύο μέρες. Τα διαβάζω μόνο εγώ.'
    )
    url = flask.url_for('thoughts_box')
  push.send(user_db, title, body, url, tag=TAG, by=listener_db.key)


def _due(user_id, name, said_at, now):
  """The lines that haven't rung yet, once SLIP has gone by without another one: the last of a
  few in a row takes the rest with it. name: of the field that says up to when they have.
  said_at(line): when it was, or nothing."""
  due = []

  def step(thoughts_db):
    before = getattr(thoughts_db, name)
    times = [
      (datetime.fromisoformat(said_at(line)), line) for line in thoughts_db.lines if said_at(line)
    ]
    times = [(at, line) for at, line in times if not before or at > before]
    last = max((at for at, _line in times), default=now)
    due[:] = [line for _at, line in times] if now - last >= SLIP else []
    if due:
      setattr(thoughts_db, name, last)
    return bool(due)

  change(user_id, step)
  return due


def tell_said(user_id):
  """What they said, on the phone of the one who listens."""
  now = datetime.utcnow()
  user_db, week, listener_db = _both(user_id, now)
  due = _due(user_id, 'rung', lambda line: line['at'], now) if user_db else []
  if not due:
    return
  with push.in_lang(listener_db):
    texts = [
      ' '.join(filter(None, (asks(BY_KEY.get(line.get('spark'))), line['text']))) for line in due
    ]
    url = flask.url_for('admin_thoughts', _anchor='t-%s' % due[-1]['id'])
  tag = '%s-%d' % (TAG, user_id)
  push.send(listener_db, far(user_db, week), short(texts), url, tag=tag, again=True, by=user_db.key)


def tell_answered(user_id):
  """What they hear back."""
  now = datetime.utcnow()
  user_db, _week, listener_db = _both(user_id, now)
  due = _due(user_id, 'heard', lambda line: line.get('answered'), now) if user_db else []
  if not due:
    return
  with push.in_lang(user_db):
    title = i18n.gettext('Ο πρόεδρος απάντησε')
    url = flask.url_for('thoughts_box', _anchor='t-%s' % due[-1]['id'])
  texts = [
    '%s «%s»' % (line['answer'], textwrap.shorten(line['text'], 60, placeholder='…'))
    for line in due
  ]
  tag = '%s-answer' % TAG
  push.send(user_db, title, short(texts), url, tag=tag, again=True, by=listener_db.key)


def far(user_db, week):
  """'Nikos · 3/10', in any language."""
  return '%s · %d/%d' % (branch_talk.name_of(user_db), week.said, TEN)


def asks(spark):
  return i18n.gettext(spark.text) if spark else ''


def short(texts):
  return branch_talk.short(' • '.join(texts))


def reminder(week):
  """(title, body) for their phone, in the language of the moment."""
  if week.days == 1:
    title = i18n.gettext('Τελευταία μέρα')
  elif week.quiet >= GAP:
    title = i18n.gettext('{n} μέρες χωρίς σκέψη', n=week.quiet)
  else:
    title = i18n.gettext('Ο πρόεδρος ακούει')
  return title, '%s %s' % (left_text(week), asks(week.spark))


def remind_all(now):
  """Every evening. Returns how many were reminded, and for how many the week is over since
  yesterday: that is for the one who listens to hear."""
  told, over, listener_db = 0, 0, branches.listener()
  for week, user_db in everything(now):
    is_over = week.until + timedelta(days=1) == week.today and not week.db.stopped
    # On their first day they have just heard of it.
    if not is_over and not (week.is_waiting and week.begins < week.today):
      continue

    def step(thoughts_db, today=week.today):
      is_new = thoughts_db.reminded != today
      thoughts_db.reminded = today
      return is_new

    if not change(week.user_id, step):
      continue  # the job ran twice
    if is_over:
      over += tell_over(week, user_db)
    else:
      with push.in_lang(user_db):
        title, body = reminder(week)
        url = flask.url_for('thoughts_box')
      by = listener_db and listener_db.key
      told += push.send(user_db, title, body, url, tag=TAG, again=True, by=by)
  return told, over


def tell_over(week, user_db):
  listener_db = branches.listener()
  if not listener_db:
    return False
  with push.in_lang(listener_db):
    body = i18n.gettext(
      'Η εβδομάδα τελείωσε. Εδώ είναι όλες μαζί.'
      if week.lines
      else 'Η εβδομάδα τελείωσε χωρίς ούτε μία σκέψη.'
    )
    url = flask.url_for('admin_thoughts')
  tag = '%s-%d' % (TAG, week.user_id)
  return push.send(listener_db, far(user_db, week), body, url, tag=tag, by=user_db.key)
