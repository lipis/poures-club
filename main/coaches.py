"""The coaches, for tennis, running and cycling (Lipis, 2026-12-27). They come from
outside: no coach is a member, and no member is a coach.

1. Any member of the crew hires one. They pick the sport and the kind, and send the
   link of the invitation themselves, as the site doesn't know the coach yet. Whoever
   says yes to it first is the one, and there is no other way to be a coach.
2. A coach is a User with `coach` on, with a name, a photo and a page like everybody.
   They pick a flag too, whichever they like, and it goes next to their name wherever
   that is. Nobody else has one there.
3. They only watch. They sign in apart from the members (auth.coach_sign_in), so all
   that is for members is closed to them without asking anywhere, and only what is
   about themselves is theirs to change.
4. Each member decides about their own coaches, and an admin can do it for them: when
   one was hired, when they left, whether they come back. Every time is a period of its
   own. The days go back as far as anybody likes, because most of these stories are
   older than the site.
5. What the member did in those days is the coach's record: tennis matches, or personal
   records on Garmin.
6. After LOSSES in a row under a coach, counted as in the player's form, their page says
   that the coach has the full support of the board, which is what boards say.
7. When a coach leaves, a statement stays up for FAREWELL: "We part as friends."

As with every invitation (invites.py), what is taken back within QUIET nobody hears of.
A yes goes out at once. The pages are in control/coach.py."""

import collections
from datetime import date
from datetime import datetime
from datetime import timedelta
import secrets

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import club_notify
import clubs
import flags
import garmin_club
import i18n
from invites import QUIET
from invites import SLACK
import model
import push
from slam_store import local_date

Kind = collections.namedtuple('Kind', 'key icon name')
KINDS = [
  Kind('main', 'clipboard2-check', 'Πρώτος προπονητής'),
  Kind('fitness', 'heart-pulse', 'Γυμναστής'),
  Kind('physio', 'bandaid', 'Φυσικοθεραπευτής'),
]
KIND = {kind.key: kind for kind in KINDS}
# What they do, not the name of the club: nobody coaches a Marathon.
SPORTS = {
  clubs.TENNIS: 'Τένις',
  clubs.MARATHON: 'Τρέξιμο',
  clubs.CYCLING: 'Ποδήλατο',
}

FIRST_YEAR = 1900  # an earlier one is still being typed
LOSSES = 3
FAREWELL = timedelta(days=7)
KEPT = timedelta(days=7)  # a no, for the member to see

ASKED, NO, ON, LEFT = 'asked', 'no', 'on', 'left'

INVITATIONS = '/coaches/invitation/'  # what the address of each one starts with


def address(ref):
  return '%s%s/' % (INVITATIONS, ref)


###############################################################################
# The days of a coach
###############################################################################
def started(periods, today):
  """The periods of a coach who is in from today. Whoever left only yesterday or today
  never did, so that a slip leaves no trace."""
  last = periods[-1] if periods else None
  if last and (not last.until or last.until >= today - timedelta(days=1)):
    return periods[:-1] + [model.Period(since=last.since)]
  return periods + [model.Period(since=today)]


def ended(periods, today):
  """The periods of a coach who is in, and leaves today."""
  return periods[:-1] + [model.Period(since=periods[-1].since, until=today)]


def checked(rows, today):
  """The periods of [(since, until)], the oldest first, or a ValueError that says what
  is wrong with them. Whoever left can come back on the same day."""
  rows = sorted(rows, key=lambda row: row[0] or date.min) or [(None, None)]
  for number, (since, until) in enumerate(rows):
    if not since:
      raise ValueError('Πότε έγινε η πρόσληψη;')
    if since.year < FIRST_YEAR:
      raise ValueError('Έλεγξε την ημερομηνία.')
    if since > today or (until and until > today):
      raise ValueError('Μόνο μέχρι σήμερα. Το μέλλον το ξέρει μόνο η διοίκηση.')
    if until and until < since:
      raise ValueError('Έφυγε πριν έρθει;')
    before = rows[number - 1][1] if number else since
    if not before or before > since:
      raise ValueError('Δύο περίοδοι πέφτουν η μία πάνω στην άλλη.')
  return [model.Period(since=since, until=until) for since, until in rows]


def covers(periods, day):
  return any(one.since <= day and (not one.until or day <= one.until) for one in periods)


###############################################################################
# What one coach is to one member
###############################################################################
def state(coaching_db):
  if not coaching_db.coach_key:
    return NO if coaching_db.refused else ASKED
  return LEFT if coaching_db.periods[-1].until else ON


class Job:
  """A model.Coaching with its people, for the pages. An invitation has no coach yet."""

  def __init__(self, coaching_db, user_db, coach_db=None):
    self.db = coaching_db
    self.user = user_db
    self.coach = coach_db
    self.ref = coaching_db.key.id()
    self.kind = KIND[coaching_db.kind]
    self.sport = coaching_db.sport
    self.sport_name = SPORTS[coaching_db.sport]
    self.periods = coaching_db.periods
    self.state = state(coaching_db)

  @property
  def is_on(self):
    return self.state == ON


def _order(job):
  """Whoever is in by sport and then by kind, and after them the last one to leave."""
  place = clubs.KEYS.index(job.sport), list(KIND).index(job.kind.key)
  return (0, 0, *place) if job.is_on else (1, -job.periods[-1].until.toordinal(), *place)


def _jobs(query):
  """What somebody said yes to. A member or a coach whose account is closed is nowhere
  on the site, and neither is what they had together."""
  coaching_dbs = [db for db in query if db.coach_key and not db.gone]
  keys = {key for db in coaching_dbs for key in (db.user_key, db.coach_key)}
  people = {db.key: db for db in ndb.get_multi(list(keys)) if db and db.active}
  found = [Job(db, people.get(db.user_key), people.get(db.coach_key)) for db in coaching_dbs]
  return sorted((job for job in found if job.user and job.coach), key=_order)


def everyone():
  return _jobs(model.Coaching.query())


def of_member(user_db):
  return _jobs(model.Coaching.query(model.Coaching.user_key == user_db.key))


def of_coach(coach_db):
  return _jobs(model.Coaching.query(model.Coaching.coach_key == coach_db.key))


def on_bench(user_db):
  """Who sits there when they play tennis: the first of their coaches in it, or None."""
  return next((job for job in of_member(user_db) if job.is_on and job.sport == clubs.TENNIS), None)


def keys_of(player_keys):
  """The keys of the coaches these players have now in tennis."""
  return {
    db.coach_key
    for player_key in player_keys
    for db in model.Coaching.query(model.Coaching.user_key == player_key)
    if db.sport == clubs.TENNIS and not db.gone and state(db) == ON
  }


def invitations(user_db, now):
  """The ones a member has out, and for KEPT the ones that came back with a no."""
  jobs = [
    Job(db, user_db)
    for db in model.Coaching.query(model.Coaching.user_key == user_db.key)
    if not db.coach_key and not db.gone and (not db.refused or now < db.changed + KEPT)
  ]
  return sorted(jobs, key=lambda job: job.db.created)


###############################################################################
# Who may do what
###############################################################################
def can_hire(user_db):
  """The crew. A Prospect is still at the door."""
  return bool(user_db and user_db.active and not user_db.coach and not user_db.prospect)


def decides(user_db, coaching_db):
  return bool(user_db) and (user_db.admin or coaching_db.user_key == user_db.key)


def can_be(user_db):
  """Whether an account can be a coach's: one that is already, or one of somebody who
  only signed in once to look around."""
  if user_db.coach:
    return True
  has_something = user_db.club_tags_keys() or user_db.sets_total
  return user_db.prospect and not (has_something or user_db.admin or user_db.founder)


def newcomer(user_db, name, flag, lang):
  """The account of a new coach, not saved yet: another one, or that of somebody who was
  at the door and isn't any more."""
  nickname = name.split()[0] if name.strip() else name
  user_db = user_db or model.User(
    name=name, nickname=nickname, username=model.User.free_username(name)
  )
  user_db.populate(
    coach=True, country=flag, prospect=False, permissions=[], elo=0, birthday=None, phone=''
  )
  user_db.pick_lang(lang)
  return user_db


###############################################################################
# The invitation
###############################################################################
def by_ref(ref):
  coaching_db = model.Coaching.get_by_id(ref) if ref else None
  return coaching_db if coaching_db and not coaching_db.gone else None


def no_is_out(coaching_db, now):
  """Whether the member knows of the no, so that it can't be taken back."""
  return coaching_db.told == NO or now >= coaching_db.changed + QUIET


def known(coaching_db, now):
  """The state everybody but the coach knows of (as in invites.py)."""
  real = state(coaching_db)
  return ASKED if real == NO and not no_is_out(coaching_db, now) else real


def is_open(ref):
  """Whether somebody can still say yes to it."""
  coaching_db = by_ref(ref)
  return bool(coaching_db) and known(coaching_db, datetime.utcnow()) == ASKED


def ask(user_db, sport, kind, now):
  """A new invitation, or the one for the same job that still waits. Whatever this member
  has taken off is gone for good from now on."""
  mine = model.Coaching.query(model.Coaching.user_key == user_db.key).fetch()
  ndb.delete_multi([db.key for db in mine if db.gone])
  for db in mine:
    if not db.gone and state(db) == ASKED and (db.sport, db.kind) == (sport, kind):
      return db
  ref = secrets.token_hex(8)
  coaching_db = model.Coaching(id=ref, user_key=user_db.key, sport=sport, kind=kind, changed=now)
  coaching_db.put()
  return coaching_db


@ndb.transactional(xg=True)
def _change(ref, states, step, coach_db=None):
  """step() changes the coaching when it is in one of these states, or says False to
  leave it as it is. A coach who says yes is saved together with it or not at all.
  Returns it, or None when nothing changed."""
  coaching_db = ndb.Key(model.Coaching, ref).get(use_cache=False)
  if not coaching_db or coaching_db.gone or state(coaching_db) not in states:
    return None
  if step(coaching_db) is False:
    return None
  if coach_db:
    coaching_db.coach_key = coach_db.put()
  coaching_db.put()
  return coaching_db


def _tell(coaching_db, wait=QUIET + SLACK):
  if coaching_db:
    at = coaching_db.changed.isoformat()
    deferred.defer(news, coaching_db.key.id(), at, _countdown=int(wait.total_seconds()))
  return coaching_db


def say_no(ref, now):
  def step(coaching_db):
    coaching_db.refused, coaching_db.changed = True, now

  return _tell(_change(ref, (ASKED,), step))


def take_back_no(ref, now):
  """The undo: the question is there again."""

  def step(coaching_db):
    if no_is_out(coaching_db, now):
      return False
    coaching_db.refused, coaching_db.changed = False, now

  return _change(ref, (NO,), step)


def say_yes(ref, coach_db, now=None):
  """The yes of a coach, which saves them too. Whoever had the same job before goes on
  from there, with one more period."""
  now = now or datetime.utcnow()
  asked = by_ref(ref)
  if not asked:
    return None
  theirs = model.Coaching.query(model.Coaching.coach_key == coach_db.key) if coach_db.key else []
  before = [
    db
    for db in theirs
    if not db.gone and (db.user_key, db.sport, db.kind) == (asked.user_key, asked.sport, asked.kind)
  ]
  periods = sorted((one for db in before for one in db.periods), key=lambda one: one.since)

  def step(coaching_db):
    if known(coaching_db, now) != ASKED:
      return False
    coaching_db.refused, coaching_db.changed = False, now
    coaching_db.periods = started(periods, local_date(now))

  coaching_db = _change(ref, (ASKED, NO), step, coach_db)
  if coaching_db:
    ndb.delete_multi([db.key for db in before])
  return _tell(coaching_db, timedelta())


###############################################################################
# What the member decides
###############################################################################
def let_go(ref, now):
  def step(coaching_db):
    coaching_db.periods = ended(coaching_db.periods, local_date(now))
    coaching_db.changed = now

  return _tell(_change(ref, (ON,), step))


def bring_back(ref, now):
  def step(coaching_db):
    coaching_db.periods = started(coaching_db.periods, local_date(now))
    coaching_db.changed = now

  return _tell(_change(ref, (LEFT,), step))


def set_days(ref, periods, now):
  def step(coaching_db):
    coaching_db.periods, coaching_db.changed = periods, now

  return _tell(_change(ref, (ON, LEFT), step))


def take_off(ref, off=True):
  """Off the site with all of it, an invitation or a coach, and nobody hears. It is
  still there for the undo (off=False), until the member hires somebody else (ask)."""
  coaching_db = model.Coaching.get_by_id(ref)
  if coaching_db:
    coaching_db.gone = off
    coaching_db.put()
  return coaching_db


def forget(user_keys):
  """These accounts are deleted, and with them whatever they had with each other."""
  for prop in (model.Coaching.user_key, model.Coaching.coach_key):
    for user_key in user_keys:
      ndb.delete_multi(model.Coaching.query(prop == user_key).fetch(keys_only=True))


def move(user_key, old_keys):
  """These accounts were all one person's: whatever they had goes to the one that stays."""
  for name in ('user_key', 'coach_key'):
    for old_key in old_keys:
      coaching_dbs = model.Coaching.query(getattr(model.Coaching, name) == old_key).fetch()
      for coaching_db in coaching_dbs:
        setattr(coaching_db, name, user_key)
      ndb.put_multi(coaching_dbs)


###############################################################################
# The record
###############################################################################
Record = collections.namedtuple('Record', 'won lost drawn elo')


def record(played, periods):
  """The tennis of these days, None when there was none. played is
  control.player.played_matches()."""
  rows = [one for one in played if one.date and covers(periods, one.date)]
  if not rows:
    return None
  results = collections.Counter(one.result for one in rows)
  elo = sum(one.elo_diff or 0 for one in rows)
  return Record(results['win'], results['loss'], results['draw'], elo)


def bests(user_db, sport, periods):
  """The personal records of these days that Garmin shares: [(what, how much)]."""
  if sport not in user_db.club_tags_keys():
    return []
  people = garmin_club.load().get('people') or {}
  records = people.get((user_db.garmin or '').lower()) or {}
  found = []
  for type_id, _key, name, kind in garmin_club.RECORDS[sport]:
    one = records.get(str(type_id))
    day = garmin_club.parse_date(one.get('date')) if one else None
    if day and covers(periods, day):
      shown = '%s %s' % (garmin_club.format_value(one['value'], kind), garmin_club.UNITS[kind])
      found.append((name, shown.strip()))
  return found


def supported(jobs, played):
  """The job of the coach the board stands by, or None: the first one in tennis with
  LOSSES in a row. A draw is neither here nor there, as in the player's form
  (task.calculate_sets). played is the newest first."""
  told = [one for one in played if one.date and one.result != 'draw']
  for job in jobs:
    if job.is_on and job.sport == clubs.TENNIS:
      last = [one for one in told if one.date >= job.periods[-1].since][:LOSSES]
      if len(last) == LOSSES and all(one.result == 'loss' for one in last):
        return job
  return None


def farewells(jobs, today):
  """The jobs that have only just ended."""
  return [job for job in jobs if not job.is_on and today - job.periods[-1].until < FAREWELL]


###############################################################################
# Who hears what
###############################################################################
def news(ref, at):
  """What became of it at that moment, if nothing has happened to it since: a yes and a
  no go to the member, and everything after that to the coach. Returns whether they
  heard."""
  club_notify.ensure_config()
  coaching_db = by_ref(ref)
  is_new = bool(coaching_db) and coaching_db.told in ('', NO)

  def step(coaching_db):
    now_is = state(coaching_db)
    if coaching_db.changed.isoformat() != at or coaching_db.told == now_is:
      return False
    coaching_db.told = now_is

  coaching_db = _change(ref, (NO, ON, LEFT), step)
  if not coaching_db:
    return False
  coach_key = coaching_db.coach_key
  job = Job(coaching_db, coaching_db.user_key.get(), coach_key.get() if coach_key else None)
  if not job.user or (coach_key and not job.coach):
    return False
  to_db = job.user if job.state == NO or (is_new and job.state == ON) else job.coach
  with push.in_lang(to_db):
    title, body, url = text(job, to_db is job.user)
  return push.send(to_db, title, body, url, tag='coach-%s' % ref, again=True)


def with_flag(coach_db):
  """A coach's name, where it can only be text."""
  return ('%s %s' % (flags.emoji(coach_db.country), coach_db.nickname)).strip()


def text(job, to_member):
  """(title, body, url) in the language of the moment."""
  _ = i18n.gettext
  what = '%s · %s' % (_(job.kind.name), _(job.sport_name))
  if to_member:
    if job.state == NO:
      return _('Η πρόσκληση γύρισε χωρίς υπογραφή'), what, flask.url_for('coach_list')
    url = flask.url_for('player_profile', username=job.user.username)
    return _('{name} υπέγραψε', name=with_flag(job.coach)), what, url
  url = flask.url_for('player_profile', username=job.coach.username)
  if job.state == LEFT:
    return _('Χωρίζουμε σαν φίλοι.'), '%s · %s' % (job.user.nickname, what), url
  return _('{name} σε θέλει πίσω', name=job.user.nickname), what, url
