"""The teams, for tennis, running and cycling (Lipis, 2026-12-27): everybody behind a
player. The coach, the agent who books the tournaments, whoever changes the tyres, the
family, and whatever else a member can think of. They all come from outside: nobody in
a team is a member of the crew, and no member is in a team.

1. Any member hires. They pick the sport and the role, and say who it is: a name, a
   country and an email. With no name yet, the place is wanted.
2. Whoever they want is on the pages at once, as somebody who hasn't signed yet. Their
   name is for the members only; everybody else reads of secret talks.
3. Nobody is in a team before they agree to its contract. That has an address of its
   own, for the member to send, as the site sends no email. Whoever signs in with the
   email of a contract finds it without the address too.
4. Whoever signs is a User with `outsider` on, with a name, a photo and a page like
   everybody, and with a flag next to their name wherever that is. Nobody else has one
   there.
5. They only watch. They sign in apart from the members (auth.outsider_sign_in), so all
   that is for members is closed to them without asking anywhere, and only what is
   about themselves is theirs to change. They hear about their own players alone.
6. Each member decides about their own team, and an admin can do it for them: when
   somebody was hired, when they left, whether they come back. Every time is a period of
   its own. The days go back as far as anybody likes, because most of these stories are
   older than the site.
7. What the member did in those days is the record of whoever was there: tennis
   matches, or personal records from wherever theirs come (watches.py).
8. After LOSSES in a row, counted as in the player's form, the member's page says who
   has the full support of the board, which is what boards say.
9. When somebody leaves, a statement stays up for FAREWELL: "We part as friends."

As with every invitation (invites.py), what is taken back within QUIET nobody hears of.
A yes goes out at once. The pages are in control/team.py."""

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
import watches

# What they do, not the name of the club: nobody coaches a Marathon.
SPORTS = {
  clubs.TENNIS: 'Τένις',
  clubs.MARATHON: 'Τρέξιμο',
  clubs.CYCLING: 'Ποδήλατο',
}

# duty: what the contract asks of them, in a line.
Role = collections.namedtuple('Role', 'key icon name duty')
ROLES = [
  Role('main', 'clipboard2-check', 'Πρώτος προπονητής', 'Φωνάζεις από την κερκίδα'),
  Role('director', 'megaphone', 'Αθλητικός διευθυντής', 'Φωνάζεις από το αυτοκίνητο'),
  Role('fitness', 'heart-pulse', 'Γυμναστής', 'Μετράς κάμψεις'),
  Role('agent', 'briefcase', 'Ατζέντης', 'Κλείνεις τα τουρνουά'),
  Role('pacemaker', 'stopwatch', 'Λαγός', 'Τρέχεις μπροστά μέχρι το 30ό'),
  Role('mechanic', 'tools', 'Μηχανικός', 'Αλλάζεις λάστιχα'),
  # The medical staff.
  Role('physio', 'bandaid', 'Φυσικοθεραπευτής', 'Έχεις πάντα πάγο'),
  Role('doctor', 'prescription2', 'Γιατρός', 'Λες «ξεκούραση» και δεν ακούει κανείς'),
  Role('nutrition', 'egg-fried', 'Διατροφολόγος', 'Λες όχι στα σουβλάκια'),
  Role('masseur', 'cup-straw', 'Μασέρ', 'Δίνεις μπουκάλια και μπανάνες'),
  Role('bones', 'universal-access', 'Ορθοπεδικός', 'Λες «χειρουργείο» και εξαφανίζεται'),
  Role('heart', 'activity', 'Καρδιολόγος', 'Βλέπεις τον παλμό και δεν σχολιάζεις'),
  Role('mind', 'chat-heart', 'Ψυχολόγος', 'Ακούς την ίδια ήττα κάθε βδομάδα'),
  Role('teeth', 'emoji-grimace', 'Οδοντίατρος', 'Φτιάχνεις ό,τι σπάει από τα νεύρα'),
  Role('eyes', 'eyeglasses', 'Οφθαλμίατρος', 'Ξέρεις αν ήταν μέσα η μπάλα'),
  Role('feet', 'search-heart', 'Ποδολόγος', 'Μετράς μαύρα νύχια'),
  Role('skin', 'sun', 'Δερματολόγος', 'Μελετάς το μαύρισμα του ποδηλάτη'),
  Role('pharmacist', 'capsule-pill', 'Φαρμακοποιός', 'Έχεις αλοιφή για τα πάντα'),
  Role('numb', 'emoji-dizzy', 'Αναισθησιολόγος', 'Φροντίζεις να μην πονάνε οι ήττες'),
  Role('sleep', 'moon-stars', 'Προπονητής ύπνου', 'Κλείνεις το φως στις δέκα'),
  Role('ambulance', 'truck', 'Οδηγός ασθενοφόρου', 'Έχεις τη μηχανή αναμμένη'),
  # And whoever else is around.
  Role('family', 'house-heart', 'Οικογένεια', 'Χειροκροτάς και στις ήττες'),
  Role('support', 'balloon-heart', 'Υποστήριξη', 'Κουβαλάς τις τσάντες'),
  Role('excuses', 'wind', 'Υπεύθυνος δικαιολογιών', 'Φταίει πάντα ο αέρας'),
  Role('mascot', 'emoji-sunglasses', 'Μασκότ', 'Αρκεί που υπάρχεις'),
]
ROLE = {role.key: role for role in ROLES}
COACHES = 'main', 'fitness'
# What each sport has to offer, and its medical staff apart: the same for all, and one
# more with something to look at only there. A member can type any other.
OFFERED = {
  clubs.TENNIS: 'main fitness agent family support mascot excuses',
  clubs.MARATHON: 'main fitness pacemaker family support mascot excuses',
  clubs.CYCLING: 'main fitness director mechanic family support mascot excuses',
}
STAFF = 'physio doctor nutrition masseur bones heart mind teeth %s pharmacist numb sleep ambulance'
MEDICAL = {
  clubs.TENNIS: STAFF % 'eyes',
  clubs.MARATHON: STAFF % 'feet',
  clubs.CYCLING: STAFF % 'skin',
}

# What the pages say about whoever hasn't signed yet, another one every day.
TALKS = [
  'Ψάχνει ακόμα στυλό.',
  'Το συμβόλαιο είναι στους δικηγόρους.',
  'Διαβάζει τα ψιλά γράμματα.',
  'Ζήτησε και πατάτες.',
  'Λέει ότι έχει κι άλλη πρόταση.',
  'Το είδε και δεν απάντησε.',
  'Περνάει από ιατρικά.',
  'Το σκέφτεται.',
  'Οι συνομιλίες κόλλησαν στο φαγητό.',
  'Ο ατζέντης δεν σηκώνει το τηλέφωνο.',
]
# And about a place with no name on it.
WANTED = [
  'Αμοιβή: η δόξα.',
  'Εμπειρία δεν ζητάμε.',
  'Δεκτοί και συγγενείς.',
  'Άμεση πρόσληψη, αργή πληρωμή.',
  'Βιογραφικά μόνο σε χαρτοπετσέτα.',
]

FIRST_YEAR = 1900  # an earlier one is still being typed
LOSSES = 3
FAREWELL = timedelta(days=7)
KEPT = timedelta(days=7)  # a no, for the member to see
LONGEST = 40  # of a name or a role that somebody types

ASKED, NO, ON, LEFT = 'asked', 'no', 'on', 'left'

CONTRACTS = '/teams/contract/'  # what the address of each one starts with


def address(ref):
  return '%s%s/' % (CONTRACTS, ref)


def role_of(key):
  """One of ROLES, or the one that a member typed."""
  return ROLE.get(key) or Role(key, 'person-badge', key, 'Ό,τι λέει ο τίτλος')


def role_key(typed):
  """What to keep of a role somebody typed: the key when it is one of ours, in the
  language they read."""
  names = {i18n.gettext(role.name).casefold(): role.key for role in ROLES}
  return names.get(typed.casefold(), typed)


###############################################################################
# The days somebody was there
###############################################################################
def started(periods, today):
  """The periods of somebody who is in from today. Whoever left only yesterday or today
  never did, so that a slip leaves no trace."""
  last = periods[-1] if periods else None
  if last and (not last.until or last.until >= today - timedelta(days=1)):
    return periods[:-1] + [model.Period(since=last.since)]
  return periods + [model.Period(since=today)]


def ended(periods, today):
  """The periods of somebody who is in, and leaves today."""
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
# What somebody is to a member
###############################################################################
def state(contract_db):
  if not contract_db.outsider_key:
    return NO if contract_db.refused else ASKED
  return LEFT if contract_db.periods[-1].until else ON


def no_is_out(contract_db, now):
  """Whether the member knows of the no, so that it can't be taken back."""
  return contract_db.told == NO or now >= contract_db.changed + QUIET


def known(contract_db, now):
  """The state everybody but whoever is asked knows of (as in invites.py)."""
  real = state(contract_db)
  return ASKED if real == NO and not no_is_out(contract_db, now) else real


class Job:
  """A model.Contract with its people, for the pages. Before it is signed there is
  nobody but the member."""

  def __init__(self, contract_db, user_db, outsider_db=None):
    self.db = contract_db
    self.user = user_db
    self.outsider = outsider_db
    self.ref = contract_db.key.id()
    self.role = role_of(contract_db.role)
    self.sport = contract_db.sport
    self.sport_name = SPORTS[contract_db.sport]
    self.periods = contract_db.periods
    self.state = known(contract_db, datetime.utcnow())
    self.is_on = self.state == ON
    self.is_open = self.state == ASKED
    self.is_over = self.state == LEFT
    self.is_wanted = not outsider_db and not contract_db.name

  @property
  def is_coach(self):
    return self.role.key in COACHES

  @property
  def talks(self):
    """How far the talks have come today."""
    lines = WANTED if self.is_wanted else TALKS
    today = local_date(datetime.utcnow())
    return lines[(sum(self.ref.encode()) + today.toordinal()) % len(lines)]


def _order(job):
  """Whoever is in by sport and then by role, those who haven't signed yet, and after
  them the last one to leave."""
  roles = list(ROLE)
  role = roles.index(job.role.key) if job.role.key in ROLE else len(roles)
  place = clubs.KEYS.index(job.sport), role, job.db.created
  if job.is_over:
    return (2, -job.periods[-1].until.toordinal(), *place)
  return (0 if job.is_on else 1, 0, *place)


def _jobs(query):
  """What came of each contract. Somebody whose account is closed is nowhere on the
  site, and neither is what they had together."""
  contract_dbs = [db for db in query if not db.gone]
  keys = {key for db in contract_dbs for key in (db.user_key, db.outsider_key) if key}
  people = {db.key: db for db in ndb.get_multi(list(keys)) if db and db.active}
  found = [
    Job(db, people[db.user_key], people.get(db.outsider_key))
    for db in contract_dbs
    if db.user_key in people and (not db.outsider_key or db.outsider_key in people)
  ]
  return sorted((job for job in found if job.state != NO), key=_order)


def everyone():
  return _jobs(model.Contract.query())


def of_member(user_db):
  return _jobs(model.Contract.query(model.Contract.user_key == user_db.key))


def of_outsider(outsider_db):
  return _jobs(model.Contract.query(model.Contract.outsider_key == outsider_db.key))


def box(user_db):
  """Who sits there when they play tennis."""
  return [job for job in of_member(user_db) if job.is_on and job.sport == clubs.TENNIS]


def keys_of(player_keys):
  """The keys of whoever is in the team of these players now, in tennis."""
  return {
    db.outsider_key
    for player_key in player_keys
    for db in model.Contract.query(model.Contract.user_key == player_key)
    if db.sport == clubs.TENNIS and not db.gone and state(db) == ON
  }


def refusals(user_db, now):
  """The contracts of a member that came back with a no, for as long as they see it."""
  return [
    Job(db, user_db)
    for db in model.Contract.query(model.Contract.user_key == user_db.key)
    if not db.gone and known(db, now) == NO and now < db.changed + KEPT
  ]


###############################################################################
# Who may do what
###############################################################################
def can_hire(user_db):
  """The crew: whoever is in the lobby isn't in it yet."""
  return bool(user_db and user_db.active and not user_db.outsider and not user_db.in_lobby)


def decides(user_db, contract_db):
  return bool(user_db) and (user_db.admin or contract_db.user_key == user_db.key)


def can_be(user_db):
  """Whether whoever has this account can be in a team: they are in one already, or they
  only signed in once to look around."""
  if not user_db.in_lobby:
    return user_db.outsider
  # Somebody from the summits can be in no club, and has something to lose.
  return not model.Summit.query(model.Summit.user_keys == user_db.key).get(keys_only=True)


def newcomer(user_db, name, country, lang):
  """The account of somebody who signs for the first time, not saved yet: a new one, or
  that of somebody who was in the lobby and isn't any more."""
  user_db = user_db or model.User(username=model.User.free_username(name))
  user_db.populate(
    name=name,
    nickname=name[:LONGEST],
    outsider=True,
    country=country,
    permissions=[],
    elo=0,
    birthday=None,
    phone='',
  )
  user_db.pick_lang(lang)
  return user_db


###############################################################################
# The contract
###############################################################################
def by_ref(ref):
  contract_db = model.Contract.get_by_id(ref) if ref else None
  return contract_db if contract_db and not contract_db.gone else None


def is_open(ref):
  """Whether somebody can still sign it."""
  contract_db = by_ref(ref)
  return bool(contract_db) and known(contract_db, datetime.utcnow()) == ASKED


def plain(email):
  """An address as it compares: Gmail minds neither the dots nor what comes after a +."""
  name, _, host = email.strip().lower().partition('@')
  if host in ('gmail.com', 'googlemail.com'):
    name, host = name.partition('+')[0].replace('.', ''), 'gmail.com'
  return '%s@%s' % (name, host)


def waiting_for(email):
  """What waits to be signed by whoever has this address, the newest first."""
  if not email:
    return []
  jobs = _jobs(model.Contract.query(model.Contract.email > ''))
  found = [job for job in jobs if job.is_open and plain(job.db.email) == plain(email)]
  return sorted(found, key=lambda job: job.db.created, reverse=True)


def ask(user_db, sport, role, who, now):
  """A new contract, or the same one if it is out already. who: the name, the country
  and the email of whoever they want, as in model.Contract. Whatever this member has taken
  off is gone for good from now on."""
  mine = model.Contract.query(model.Contract.user_key == user_db.key).fetch()
  ndb.delete_multi([db.key for db in mine if db.gone])
  what = {'sport': sport, 'role': role, **who}
  for db in mine:
    if not db.gone and state(db) == ASKED and all(getattr(db, k) == v for k, v in what.items()):
      return db
  contract_db = model.Contract(id=secrets.token_hex(8), user_key=user_db.key, changed=now, **what)
  contract_db.put()
  return _offer(contract_db)


def wanted_db(contract_db):
  """Whoever it waits for, when they are in some team already. Nobody else has an account
  that could hear of it."""
  found = model.User.with_email(contract_db.email) if contract_db.email else []
  return next((user_db for user_db in found if user_db.active and user_db.outsider), None)


@ndb.transactional(xg=True)
def _change(ref, states, step, outsider_db=None):
  """step() changes the contract when it is in one of these states, or says False to
  leave it as it is. Whoever signs is saved together with it or not at all. Returns it,
  or None when nothing changed."""
  contract_db = ndb.Key(model.Contract, ref).get(use_cache=False)
  if not contract_db or contract_db.gone or state(contract_db) not in states:
    return None
  if step(contract_db) is False:
    return None
  if outsider_db:
    contract_db.outsider_key = outsider_db.put()
  contract_db.put()
  return contract_db


def _tell(contract_db, wait=QUIET + SLACK):
  if contract_db:
    at = contract_db.changed.isoformat()
    deferred.defer(news, contract_db.key.id(), at, _countdown=int(wait.total_seconds()))
  return contract_db


def _offer(contract_db):
  return _tell(contract_db) if contract_db and wanted_db(contract_db) else contract_db


def set_who(ref, who, now):
  """The member found somebody for the place, or had a letter wrong."""

  def step(contract_db):
    if contract_db.email == who['email']:
      contract_db.populate(**who)
    else:
      contract_db.populate(changed=now, told='', **who)

  return _offer(_change(ref, (ASKED,), step))


def say_no(ref, now):
  def step(contract_db):
    contract_db.refused, contract_db.changed = True, now

  return _tell(_change(ref, (ASKED,), step))


def take_back_no(ref, now):
  """The undo: the question is there again."""

  def step(contract_db):
    if no_is_out(contract_db, now):
      return False
    contract_db.refused, contract_db.changed = False, now

  return _change(ref, (NO,), step)


def say_yes(ref, outsider_db, now=None):
  """Somebody signs, which saves them too. Whoever had the same job before goes on from
  there, with one more period. What the member had typed about them isn't needed any
  more."""
  now = now or datetime.utcnow()
  asked = by_ref(ref)
  if not asked:
    return None
  theirs = []
  if outsider_db.key:
    theirs = model.Contract.query(model.Contract.outsider_key == outsider_db.key)
  before = [
    db
    for db in theirs
    if not db.gone and (db.user_key, db.sport, db.role) == (asked.user_key, asked.sport, asked.role)
  ]
  periods = sorted((one for db in before for one in db.periods), key=lambda one: one.since)

  def step(contract_db):
    if known(contract_db, now) != ASKED:
      return False
    contract_db.refused, contract_db.changed = False, now
    contract_db.name = contract_db.country = contract_db.email = ''
    contract_db.periods = started(periods, local_date(now))

  contract_db = _change(ref, (ASKED, NO), step, outsider_db)
  if contract_db:
    ndb.delete_multi([db.key for db in before])
  return _tell(contract_db, timedelta())


###############################################################################
# What the member decides
###############################################################################
def let_go(ref, now):
  def step(contract_db):
    contract_db.periods = ended(contract_db.periods, local_date(now))
    contract_db.changed = now

  return _tell(_change(ref, (ON,), step))


def bring_back(ref, now):
  def step(contract_db):
    contract_db.periods = started(contract_db.periods, local_date(now))
    contract_db.changed = now

  return _tell(_change(ref, (LEFT,), step))


def set_days(ref, periods, now):
  def step(contract_db):
    contract_db.periods, contract_db.changed = periods, now

  return _tell(_change(ref, (ON, LEFT), step))


def take_off(ref, off=True):
  """Off the site with all of it, signed or not, and nobody hears. It is still there for
  the undo (off=False), until the member hires somebody else (ask) or the next morning
  (daily)."""
  contract_db = model.Contract.get_by_id(ref)
  if contract_db:
    contract_db.gone = off
    contract_db.put()
  return contract_db


def forget(user_keys):
  """These accounts are deleted, and with them whatever they had with each other."""
  for prop in (model.Contract.user_key, model.Contract.outsider_key):
    for user_key in user_keys:
      ndb.delete_multi(model.Contract.query(prop == user_key).fetch(keys_only=True))


def move(user_key, old_keys):
  """These accounts were all one person's: whatever they had goes to the one that stays."""
  for name in ('user_key', 'outsider_key'):
    for old_key in old_keys:
      contract_dbs = model.Contract.query(getattr(model.Contract, name) == old_key).fetch()
      for contract_db in contract_dbs:
        setattr(contract_db, name, user_key)
      ndb.put_multi(contract_dbs)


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


# key: Garmin's type of it. shown: the value with its unit.
Best = collections.namedtuple('Best', 'key name kind value shown day')


def bests(user_db, sport):
  """The personal records of a runner or a rider: what Garmin shares, or what is in the
  file they brought, if that is where theirs come from."""
  if sport not in user_db.club_tags_keys():
    return []
  file_db = model.Watch.get_by_id(user_db.key.id()) if user_db.watch in watches.FILES else None
  if file_db:
    records = file_db.records
  else:
    people = garmin_club.load().get('people') or {}
    records = people.get((user_db.garmin or '').lower()) or {}
  found = []
  for type_id, _key, name, kind in garmin_club.RECORDS.get(sport, []):
    one = records.get(str(type_id))
    if one:
      shown = '%s %s' % (garmin_club.format_value(one['value'], kind), garmin_club.UNITS[kind])
      day = garmin_club.parse_date(one.get('date'))
      found.append(Best(str(type_id), name, kind, one['value'], shown.strip(), day))
  return found


def supported(jobs, played):
  """The job of whoever the board stands by, or None: the first one in tennis with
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
  return [job for job in jobs if job.is_over and today - job.periods[-1].until < FAREWELL]


###############################################################################
# Who hears what
###############################################################################
def news(ref, at):
  """What became of it at that moment, if nothing has happened to it since. An offer goes
  to whoever it waits for, a yes and a no to the member, and everything after that to
  whoever signed. Returns whether they heard."""
  club_notify.ensure_config()
  contract_db = by_ref(ref)
  is_new = bool(contract_db) and contract_db.told in ('', ASKED, NO)

  def step(contract_db):
    now_is = state(contract_db)
    if contract_db.changed.isoformat() != at or contract_db.told == now_is:
      return False
    contract_db.told = now_is

  contract_db = _change(ref, (ASKED, NO, ON, LEFT), step)
  if not contract_db:
    return False
  outsider_key = contract_db.outsider_key
  job = Job(contract_db, contract_db.user_key.get(), outsider_key.get() if outsider_key else None)
  if job.state == NO or (is_new and job.is_on):
    to_db = job.user
  else:
    to_db = wanted_db(contract_db) if job.is_open else job.outsider
  if not job.user or not to_db:
    return False
  with push.in_lang(to_db):
    title, body, url = text(job, to_db is job.user)
  return push.send(to_db, title, body, url, tag='contract-%s' % ref, again=True)


def with_flag(outsider_db):
  """The name of somebody in a team, where it can only be text."""
  return ('%s %s' % (flags.emoji(outsider_db.country), outsider_db.nickname)).strip()


def text(job, to_member):
  """(title, body, url) in the language of the moment."""
  _ = i18n.gettext
  what = '%s · %s' % (_(job.role.name), _(job.sport_name))
  if to_member:
    if job.state == NO:
      return _('Το συμβόλαιο γύρισε χωρίς υπογραφή'), what, flask.url_for('team_list')
    url = flask.url_for('player_profile', username=job.user.username)
    return _('{name} υπέγραψε', name=with_flag(job.outsider)), what, url
  if job.is_open:
    return _('{name} σε θέλει στην ομάδα', name=job.user.nickname), what, address(job.ref)
  url = flask.url_for('player_profile', username=job.outsider.username)
  if job.is_over:
    return _('Χωρίζουμε σαν φίλοι.'), '%s · %s' % (job.user.nickname, what), url
  return _('{name} σε θέλει πίσω', name=job.user.nickname), what, url


def daily():
  """Every morning. A new personal record of a runner or a rider goes to their team, and
  whatever is over goes for good, with the name and the email in it: what was taken off,
  and what came back with a no. Returns how many of each."""
  club_notify.ensure_config()
  now = datetime.utcnow()
  contract_dbs = model.Contract.query().fetch()
  over = {
    db.key
    for db in contract_dbs
    if (db.gone and now >= db.modified + QUIET) or (state(db) == NO and now >= db.changed + KEPT)
  }
  ndb.delete_multi(list(over))
  jobs = _jobs(db for db in contract_dbs if db.key not in over)
  return sum(tell_records(job) for job in jobs if job.is_on), len(over)


def tell_records(job):
  """Whoever is in the team hears of the records that are better than the ones they know
  of. The first ones are nobody's news, and neither are those of another watch, which
  can be years old. Returns whether they heard."""
  found, seen = bests(job.user, job.sport), job.db.seen or {}
  shown = {one.key: one.value for one in found} | {'watch': job.user.watch}
  same_watch = seen.get('watch', watches.GARMIN) == job.user.watch
  if not found or shown == seen:
    return False

  def step(contract_db):
    contract_db.seen = shown

  def is_better(one):
    before = seen.get(one.key)
    if before is None:
      return True
    return one.value < before if one.kind == garmin_club.TIME else one.value > before

  better = [one for one in found if is_better(one)]
  if not _change(job.ref, (ON,), step) or not seen or not same_watch or not better:
    return False
  _ = i18n.gettext
  with push.in_lang(job.outsider):
    title = _('Νέο ρεκόρ: {name}', name=job.user.nickname)
    body = ' · '.join('%s %s' % (_(one.name), one.shown) for one in better)
    url = flask.url_for('player_profile', username=job.user.username)
  return push.send(job.outsider, title, body, url, tag='record-%s' % job.ref, again=True)
