"""Going out together: a run, a ride, a day on a mountain or one in the snow with whoever is
up for it (Lipis, 2026-12-30: "get off your phones, let's go for a run or a hike").

1. Whoever has the runners and the riders of the Academy says what, when and from where. The
   last one, a week later, is ready to go for one tap, and the form is there for the rest.
2. Where we are and when is for the crew: the others find a door (academy/out.html), which says
   nothing about it. It is on a page of its own, on that of the Academy, on those of its clubs
   and on the homepage of whoever is in one of them.
3. "I'm in" is one tap, and so is a change of mind. Nobody says why, and there is no list of who
   isn't coming. Whoever is in stands at the start line as the animal that they are (animals.py).
4. The phones of its clubs hear of it once, after the ten minutes of all such news
   (invites.QUIET). That it moved, or that it's off, is only for whoever is in, and they hear of
   it once more the evening before (cron.yaml).
5. It is over some hours after the start, and in a month it goes, with who came."""

import collections
from datetime import datetime
from datetime import time
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import academy
import club_notify
import clubs
import i18n
from invites import QUIET
import model
import push
import slam_store

RUN, RIDE, HIKE, SNOW = 'run', 'ride', 'hike', 'snow'
MEASURE = 'measure'  # to Metrisis, one of the friends of the Academy (metrisis.py)
# name: on its button. scene: how it is drawn (macro/academy_crew.html). icon: its picture.
# clubs: whose phones hear of it, and whose pages have it. says: what it is about, in a message.
# asks: the same as a question.
Kind = collections.namedtuple('Kind', 'name scene icon clubs says asks')
KINDS = {
  RUN: Kind(
    'Τρέξιμο',
    'running',
    '/p/img/clubs/marathon.svg',
    (clubs.MARATHON,),
    'πάμε για τρέξιμο',
    'Πάμε για τρέξιμο;',
  ),
  RIDE: Kind(
    'Ποδήλατο',
    'riding',
    '/p/img/clubs/cycling.svg',
    (clubs.CYCLING,),
    'πάμε με τα ποδήλατα',
    'Πάμε με τα ποδήλατα;',
  ),
  HIKE: Kind(
    'Βουνό',
    'mountain',
    '/p/img/clubs/trails.svg',
    (*academy.CLUBS, clubs.TRAILS),
    'πάμε στο βουνό',
    'Πάμε στο βουνό;',
  ),
  SNOW: Kind(
    'Χιόνι',
    'snow',
    '/p/img/clubs/snow.svg',
    (clubs.SNOW,),
    'πάμε στο χιόνι',
    'Πάμε στο χιόνι;',
  ),
  MEASURE: Kind(
    'Metrisis',
    'running',
    '/p/img/academy/metrisis.svg',
    (clubs.TENNIS, *academy.CLUBS, clubs.SNOW),
    'πάμε να μετρηθούμε',
    'Πάμε να μετρηθούμε;',
  ),
}

WHERE, LINE = 60, 140  # letters
FIRST = 6, time(9)  # Sunday at 9:00, for the very first one
WEEK = timedelta(days=7)
FAR = timedelta(days=365)  # nobody plans further ahead: it is a slip
OVER = timedelta(hours=4)  # after the start: they are back by then, or on their way
KEPT = timedelta(days=30)
CLUBS = {club for kind in KINDS.values() for club in kind.clubs}
OFF = 'off'  # what the phones said of one that isn't happening


###############################################################################
# Which ones there are
###############################################################################
def sees(user_db):
  return bool(user_db and user_db.in_crew)


def coming(now, club=None):
  """Those that aren't over, the next one first, with the ones that are off. club: only of that
  one."""
  outing_dbs = model.Outing.query(model.Outing.starts_at > now - OVER).fetch()
  found = [db for db in outing_dbs if not club or club in KINDS[db.kind].clubs]
  return sorted(found, key=lambda db: db.starts_at)


def next_up(now, club):
  if club not in CLUBS:
    return None
  return next((db for db in coming(now, club) if not db.off), None)


def is_on(outing_db, now):
  """They are out there."""
  return outing_db.starts_at <= now and not outing_db.off


def just_over(now):
  """The last one that is over, until the end of the next day: whoever came deserves a good
  word. None when nobody else came."""
  today = slam_store.local_date(now)
  outing_dbs = model.Outing.query(model.Outing.starts_at > now - timedelta(days=2)).fetch()
  over = [
    db
    for db in outing_dbs
    if db.starts_at <= now - OVER
    and today - slam_store.local_date(db.starts_at) <= timedelta(1)
    and not db.off
    and len(db.who_keys) > 1
  ]
  return max(over, key=lambda db: db.starts_at, default=None)


def suggested(now):
  """The last one, a week later. It isn't saved. Nobody gets measured every week."""
  here = slam_store.to_local(now).replace(tzinfo=None)
  latest = model.Outing.query().order(-model.Outing.starts_at)
  last_db = next((db for db in latest if db.kind != MEASURE), None)
  if last_db:
    kind, where = last_db.kind, last_db.where
    at = slam_store.to_local(last_db.starts_at).replace(tzinfo=None) + WEEK
  else:
    weekday, hour = FIRST
    kind, where = RUN, ''
    at = datetime.combine(here.date() + timedelta((weekday - here.weekday()) % 7), hour)
  while at <= here:
    at += WEEK
  return model.Outing(kind=kind, starts_at=slam_store.to_utc(at), where=where)


###############################################################################
# Whoever runs them
###############################################################################
def clean(text, longest):
  """On one line."""
  return ' '.join((text or '').split())[:longest].strip()


def is_good(kind, at, where, now):
  return kind in KINDS and bool(where) and bool(at) and now < at < now + FAR


def call(by_db, kind, at, where, line, now):
  """Somebody says that we go out, and is the first one in. at: UTC. The same thing twice is
  once. None when something is missing."""
  where, line = clean(where, WHERE), clean(line, LINE)
  if not is_good(kind, at, where, now):
    return None
  for outing_db in coming(now):
    if (outing_db.kind, outing_db.starts_at, outing_db.where) == (kind, at, where):
      if not outing_db.off:
        return outing_db
  outing_db = model.Outing(
    by_key=by_db.key,
    kind=kind,
    starts_at=at,
    where=where,
    line=line,
    who_keys=[by_db.key],
    changed_at=now,
  )
  outing_db.put()
  _queue_news(outing_db, by_db, now)
  return outing_db


@ndb.transactional()
def _save(outing_key, step):
  """step() changes it as it is at this moment, so that of two taps at once the second finds
  what the first one did, or returns False to leave it. None when it was left."""
  outing_db = outing_key.get(use_cache=False)
  if not outing_db or step(outing_db) is False:
    return None
  outing_db.put()
  return outing_db


def _change(outing_key, by_db, now, step):
  def with_day(outing_db):
    if outing_db.starts_at <= now or step(outing_db) is False:
      return False
    outing_db.changed_at = now

  outing_db = _save(outing_key, with_day)
  if outing_db:
    _queue_news(outing_db, by_db, now)
  return outing_db


def change(outing_key, by_db, kind, at, where, line, now):
  """Another time, another place or another word, until it starts."""
  where, line = clean(where, WHERE), clean(line, LINE)
  if not is_good(kind, at, where, now):
    return None

  def step(outing_db):
    outing_db.populate(kind=kind, starts_at=at, where=where, line=line)

  return _change(outing_key, by_db, now, step)


def call_off(outing_key, by_db, now, off=True):
  """off=False is the Undo."""

  def step(outing_db):
    if outing_db.off == off:
      return False
    outing_db.off = off

  return _change(outing_key, by_db, now, step)


###############################################################################
# Whoever is in
###############################################################################
def answer(outing_key, user_db, going, now):
  """Puts them at the start line, or lets them go. Twice is once."""

  def step(outing_db):
    if outing_db.starts_at <= now - OVER or going == (user_db.key in outing_db.who_keys):
      return False
    if not going:
      outing_db.who_keys.remove(user_db.key)
    elif outing_db.off:
      return False
    else:
      outing_db.who_keys.append(user_db.key)

  return _save(outing_key, step)


###############################################################################
# In words
###############################################################################
def day_and_time(outing_db):
  local = slam_store.to_local(outing_db.starts_at)
  text = i18n.gettext(
    '{day} στις {time}', day=i18n.format_date(local, 'weekday'), time=local.strftime('%H:%M')
  )
  return text[:1].upper() + text[1:]  # a day is small in Spanish and in Danish


def when_text(outing_db, now):
  """The same for a page, which is read today."""
  local = slam_store.to_local(outing_db.starts_at)
  clock, days = local.strftime('%H:%M'), (local.date() - slam_store.local_date(now)).days
  if is_on(outing_db, now):
    return i18n.gettext('Έξω τώρα')
  if days == 0:
    return i18n.gettext('Σήμερα στις {time}', time=clock)
  if days == 1:
    return i18n.gettext('Αύριο στις {time}', time=clock)
  return day_and_time(outing_db)


def name_of(user_db):
  return user_db.nickname or user_db.name


def those_in(outing_db):
  """In the order that they said it, without whoever has left the crew since."""
  return [db for db in ndb.get_multi(outing_db.who_keys) if sees(db)]


###############################################################################
# On their phones
###############################################################################
def _says(outing_db):
  """What somebody has to know to be there."""
  if outing_db.off:
    return OFF
  said = outing_db.starts_at.isoformat(), outing_db.kind, outing_db.where, outing_db.line
  return ' | '.join(said)


def _queue_news(outing_db, by_db, now):
  """In ten minutes, or that long before the start when it is closer than that."""
  wait = max(timedelta(0), min(QUIET, outing_db.starts_at - QUIET - now))
  stamp = outing_db.changed_at.isoformat()
  deferred.defer(news, outing_db.key, stamp, by_db.key, _countdown=int(wait.total_seconds()))


def _tell(outing_db, user_dbs, write, now):
  """write() gives (title, body) in the language of each. Returns how many heard."""
  sent = 0
  for user_db in user_dbs:
    with push.in_lang(user_db):
      title, body = write()
      url = flask.url_for('academy_out')
    ttl = push.ttl_until(outing_db.starts_at, now)
    tag = 'outing-%s' % outing_db.key.id()
    sent += bool(push.send(user_db, title, body, url, tag=tag, ttl=ttl, again=True))
  return sent


def _crew_of(club_keys):
  """Whoever is in one of these clubs."""
  found = {}
  for club in club_keys:
    for user_db in model.User.query(model.User.clubs == club):
      if sees(user_db):
        found[user_db.key] = user_db
  return list(found.values())


def news(outing_key, stamp, by_key, now=None):
  """What the last change means for the others, unless something changed after it: a question to
  the clubs that haven't heard of it, and what is new to whoever is in. Returns how many heard."""
  club_notify.ensure_config()
  now, outing_db = now or datetime.utcnow(), outing_key.get()
  if not outing_db or outing_db.changed_at.isoformat() != stamp or outing_db.starts_at <= now:
    return 0
  was, says, off = outing_db.told, _says(outing_db), outing_db.off
  if was == says:
    return 0
  _, kind, inside = i18n.gettext, KINDS[outing_db.kind], those_in(outing_db)
  new_clubs = [] if off else [club for club in kind.clubs if club not in outing_db.asked]

  def step(outing_db):
    outing_db.told = says
    outing_db.asked += new_clubs

  _save(outing_key, step)

  def change():
    if off:
      return _('Δεν βγαίνουμε τελικά'), '%s: %s' % (_(kind.name), day_and_time(outing_db))
    title = _('Τελικά βγαίνουμε') if was == OFF else _('Άλλαξε το σχέδιο')
    return title, _all_of_it(outing_db, _(kind.name) + ': ')

  def question():
    return _(kind.asks), _all_of_it(outing_db)

  told = [db for db in inside if db.key != by_key] if was or off else []
  known = {by_key, *outing_db.who_keys}
  asked = [db for db in _crew_of(new_clubs) if db.key not in known]
  return _tell(outing_db, told, change, now) + _tell(outing_db, asked, question, now)


def _all_of_it(outing_db, what=''):
  first = '%s%s, %s' % (what, day_and_time(outing_db), outing_db.where)
  return '\n'.join(filter(None, [first, outing_db.line]))


def evening_before(now):
  """Whoever is in for tomorrow hears of it once more. Returns how many heard."""
  tomorrow = slam_store.local_date(now) + timedelta(1)
  return sum(
    _remind(outing_db, now)
    for outing_db in coming(now)
    if not outing_db.off and slam_store.local_date(outing_db.starts_at) == tomorrow
  )


def _remind(outing_db, now):
  """To whoever called them it says who comes."""
  _, inside = i18n.gettext, those_in(outing_db)
  others = [db for db in inside if db.key != outing_db.by_key]

  def tomorrow(last):
    clock = slam_store.to_local(outing_db.starts_at).strftime('%H:%M')
    what = _(KINDS[outing_db.kind].name).lower()
    title = '%s: %s' % (_('Αύριο στις {time}', time=clock), what)
    return title, '%s\n%s' % (outing_db.where, last)

  def to_them():
    return tomorrow(_('Κοιμήσου νωρίς.'))

  def to_whoever_called():
    names = ', '.join(name_of(db) for db in others)
    return tomorrow(_('Μαζί σου: {names}.', names=names) if names else _('Κανείς ακόμα.'))

  caller = [db for db in inside if db.key == outing_db.by_key]
  return _tell(outing_db, others, to_them, now) + _tell(outing_db, caller, to_whoever_called, now)


###############################################################################
# When it is over
###############################################################################
def forget_old(now):
  """Every evening. Returns how many."""
  over = model.Outing.query(model.Outing.starts_at < now - KEPT).fetch(keys_only=True)
  ndb.delete_multi(over)
  return len(over)


def forget(user_keys, kept=None):
  """These members are gone, or are one with somebody else from now on: kept is that one's
  key."""
  for user_key in user_keys:
    for outing_key in model.Outing.query(model.Outing.who_keys == user_key).fetch(keys_only=True):

      def step(outing_db, user_key=user_key):
        who_keys = [kept if key == user_key else key for key in outing_db.who_keys]
        outing_db.who_keys = list(dict.fromkeys(key for key in who_keys if key))

      _save(outing_key, step)
    for outing_key in model.Outing.query(model.Outing.by_key == user_key).fetch(keys_only=True):
      if not kept:
        outing_key.delete()
        continue

      def step(outing_db):
        outing_db.by_key = kept

      _save(outing_key, step)
