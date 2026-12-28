"""The teams, for tennis, running and cycling (Lipis, 2026-12-27): everybody behind a
player. A team has the six seats of a player's box (SEATS): the coach and the assistant
coach first, then whoever trains with them, the agent and the PR. They all come from
outside: nobody in a team is a member of the crew, and no member is in a team.

1. Everybody who can be hired is in one list, the staff (Lipis, 2026-12-28). Any member
   puts somebody in it: what they do and who they are, a name, a country and an email.
2. Any member hires from it, or puts somebody new straight into a seat. The roles are
   there to tap, and nobody types one.
3. Whoever is wanted is on the pages at once, as somebody who hasn't signed yet. Their
   name is for the members only; everybody else reads of secret talks.
4. Nobody is in a team, or in the list for everybody to see, before they agree to a
   contract. That has an address of its own, for the member to send, as the site sends no
   email. Whoever signs in with the email of a contract finds it without the address too.
   One that was made for the list has no member on it (Contract.user_key), and becomes a
   member's when somebody hires them before they sign.
5. Whoever signs is a User with `outsider` on, with a page like everybody, and with a
   flag next to their name wherever that is. Nobody else has one there. What they say about
   their work is theirs to write (User.career), and whose team they are in is not.
6. They only watch. They sign in apart from the members (auth.outsider_sign_in), so all
   that is for members is closed to them without asking anywhere, and only what is
   about themselves is theirs to change. They hear about their own players alone.
7. Each member decides about their own team, and an admin can do it for them: when
   somebody was hired, when they left, whether they come back. Every time is a period of
   its own. The days go back as far as anybody likes, because most of these stories are
   older than the site.
8. What the member did in those days is the record of whoever was there: tennis
   matches, or personal records from wherever theirs come (watches.py). The coaches have a
   ranking by it: the Elo that their players won with them (ranking).
9. After LOSSES in a row, counted as in the player's form, the member's page says who
   has the full support of the board, which is what boards say.
10. When somebody leaves, a statement stays up for FAREWELL: "We part as friends."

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
  Role('second', 'clipboard2-plus', 'Βοηθός προπονητή', 'Συμφωνείς με τον πρώτο'),
  Role('director', 'megaphone', 'Αθλητικός διευθυντής', 'Φωνάζεις από το αυτοκίνητο'),
  Role('fitness', 'person-arms-up', 'Γυμναστής', 'Μετράς κάμψεις'),
  Role('partner', 'arrow-left-right', 'Παρτενέρ', 'Χάνεις όταν πρέπει'),
  Role('pacemaker', 'stopwatch', 'Λαγός', 'Τρέχεις μπροστά μέχρι το 30ό'),
  Role('mechanic', 'tools', 'Μηχανικός', 'Αλλάζεις λάστιχα'),
  Role('agent', 'briefcase', 'Ατζέντης', 'Κλείνεις τα τουρνουά'),
  Role('press', 'mic', 'Υπεύθυνος τύπου', 'Λες «ουδέν σχόλιο»'),
]
ROLE = {role.key: role for role in ROLES}
# The box of each sport: the front row and the one behind it.
SEATS = {
  clubs.TENNIS: ('main', 'second', 'fitness', 'partner', 'agent', 'press'),
  clubs.MARATHON: ('main', 'second', 'fitness', 'pacemaker', 'agent', 'press'),
  clubs.CYCLING: ('main', 'director', 'fitness', 'mechanic', 'agent', 'press'),
}
# The list in its order, the coaches first: what each part is called and who is in it.
COACHES = 'main', 'second', 'director'
GROUPS = [
  ('Προπονητές', COACHES),
  ('Στην προπόνηση', ('fitness', 'partner', 'pacemaker', 'mechanic')),
  ('Στο γραφείο', ('agent', 'press')),
]

# What the pages say about whoever hasn't signed yet, another one every day.
TALKS = [
  'Ψάχνει ακόμα στυλό.',
  'Το συμβόλαιο είναι στους δικηγόρους.',
  'Διαβάζει τα ψιλά γράμματα.',
  'Ζήτησε και πατάτες.',
  'Λέει ότι έχει κι άλλη πρόταση.',
  'Το είδε και δεν απάντησε.',
  'Το σκέφτεται.',
  'Οι συνομιλίες κόλλησαν στο φαγητό.',
  'Ο ατζέντης δεν σηκώνει το τηλέφωνο.',
]
# And about an empty seat.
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
LONGEST = 40  # of a name that somebody types

ASKED, NO, ON, LEFT = 'asked', 'no', 'on', 'left'
SIGNED = 'u'  # what the Person.id of whoever has an account starts with, and no ref can

CONTRACTS = '/teams/contract/'  # what the address of each one starts with


def address(ref):
  return '%s%s/' % (CONTRACTS, ref)


def role_of(key):
  """One of ROLES, or one that isn't offered any more."""
  return ROLE.get(key) or Role(key, 'person-badge', key, 'Ό,τι λέει ο τίτλος')


def seat_for(jobs, sport, role):
  """Where somebody who does this sits in a team with these jobs: next to the first coach,
  when there is one already."""
  first, second = SEATS[sport][:2]
  taken = {job.role.key for job in jobs if job.sport == sport and not job.is_over}
  return second if role == first and first in taken else role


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
  """Whoever signs it is there from that day on, so before that there are no days."""
  if not contract_db.periods:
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
  """A model.Contract with its people, for the pages: its member, None for one that was
  made for the list, and whoever has signed it or has an account and is asked to. Of
  anybody else there is only what somebody typed."""

  def __init__(self, contract_db, user_db=None, outsider_db=None):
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

  @property
  def is_coach(self):
    return self.role.key in COACHES

  @property
  def talks(self):
    """How far the talks have come today."""
    return of_today(TALKS, self.ref)


def of_today(lines, about):
  """One of these lines, another one every day."""
  today = local_date(datetime.utcnow())
  return lines[(sum(about.encode()) + today.toordinal()) % len(lines)]


def _order(job):
  """Whoever is in by sport and then by role, those who haven't signed yet, and after
  them the last one to leave."""
  roles = list(ROLE)
  role = roles.index(job.role.key) if job.role.key in ROLE else len(roles)
  place = clubs.KEYS.index(job.sport), role, job.db.created
  if job.is_over:
    return (2, -job.periods[-1].until.toordinal(), *place)
  return (0 if job.is_on else 1, 0, *place)


def _jobs(query, refused=False):
  """What came of each contract, or those that came to nothing. Somebody whose account is
  closed is nowhere on the site, and neither is what they had together."""
  contract_dbs = [db for db in query if not db.gone]
  keys = {key for db in contract_dbs for key in (db.user_key, db.outsider_key) if key}
  people = {db.key: db for db in ndb.get_multi(list(keys)) if db and db.active}
  found = [
    Job(db, people.get(db.user_key), people.get(db.outsider_key))
    for db in contract_dbs
    if all(key in people for key in (db.user_key, db.outsider_key) if key)
  ]
  return sorted((job for job in found if (job.state == NO) == refused), key=_order)


def everything():
  """Also the contracts that were made for the list."""
  return _jobs(model.Contract.query())


def everyone():
  return [job for job in everything() if job.user]


def of_member(user_db):
  return _jobs(model.Contract.query(model.Contract.user_key == user_db.key))


def of_outsider(outsider_db):
  jobs = _jobs(model.Contract.query(model.Contract.outsider_key == outsider_db.key))
  return [job for job in jobs if job.user]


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
  query = model.Contract.query(model.Contract.user_key == user_db.key)
  return [job for job in _jobs(query, refused=True) if now < job.db.changed + KEPT]


###############################################################################
# The staff: the list that everybody hires from
###############################################################################
class Person:
  """Somebody in it, with all their jobs: whoever has an account, or a contract that
  somebody made for the list and nobody has signed yet (offer)."""

  def __init__(self, sport, role, jobs, outsider_db=None, offer=None):
    self.outsider = outsider_db
    self.offer = offer
    self.id = offer.ref if offer else '%s%d' % (SIGNED, outsider_db.key.id())
    self.name = offer.db.name if offer else outsider_db.name
    self.country = offer.db.country if offer else outsider_db.country
    self.sport = sport
    self.sport_name = SPORTS[sport]
    self.role = role_of(role)
    self.on = [job for job in jobs if job.is_on]
    self.over = [job for job in jobs if job.is_over]

  @property
  def players(self):
    """Whoever they work for now."""
    return list({job.user.key: job.user for job in self.on}.values())


def person_of(outsider_db, jobs):
  """jobs: all of theirs. Somebody who never said what they do does what they were first
  hired for."""
  career = outsider_db.career or model.Career()
  first = jobs[0].db if jobs else model.Career(sport=clubs.TENNIS, role=ROLES[0].key)
  sport, role = career.sport or first.sport, career.role or first.role
  return Person(sport, role, jobs, outsider_db)


def staff(jobs):
  """Everybody in the list. jobs: everything()."""
  theirs = collections.defaultdict(list)
  for job in jobs:
    if job.user and job.outsider and not job.is_open:
      theirs[job.outsider.key].append(job)
  signed = model.User.query(model.User.outsider == True)
  found = [person_of(db, theirs[db.key]) for db in signed if db.active]
  offers = [job for job in jobs if job.db.by_key and job.is_open]
  return found + [Person(job.db.career.sport, job.db.career.role, [], offer=job) for job in offers]


def ranking(jobs, record_of):
  """{the key of a coach: (their place, their Record)}, by the Elo that their players won
  with them in tennis. Before a match in their days nobody has a place. record_of(job): the
  Record of it, None for no match."""
  found = collections.defaultdict(list)
  for job in jobs:
    if job.user and job.is_coach and job.sport == clubs.TENNIS and not job.is_open:
      one = record_of(job)
      if one:
        found[job.outsider.key].append(one)
  totals = {key: total(records) for key, records in found.items()}
  order = sorted(totals, key=lambda key: -totals[key].elo)
  return {key: (place, totals[key]) for place, key in enumerate(order, 1)}


###############################################################################
# Who may do what
###############################################################################
def can_hire(user_db):
  """The crew: whoever is in the lobby isn't in it yet."""
  return bool(user_db and user_db.active and not user_db.outsider and not user_db.in_lobby)


def decides(user_db, contract_db):
  """The member of a contract, or whoever made it for the list, while it has none."""
  whose = contract_db.user_key or contract_db.by_key
  return bool(user_db) and (user_db.admin or whose == user_db.key)


def knows(user_db, contract_db):
  """Whether they are the one who said who it is for. The email in it is for nobody else,
  not even for the member who hires them from the list."""
  whose = contract_db.by_key or contract_db.user_key
  return bool(user_db) and (user_db.admin or whose == user_db.key)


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


def waiting_for(email, outsider_key=None):
  """What waits to be signed by whoever has this address, or this account, the newest
  first."""

  def is_theirs(job):
    if job.db.outsider_key:
      return job.db.outsider_key == outsider_key
    return bool(email and job.db.email) and plain(job.db.email) == plain(email)

  found = [job for job in everything() if job.is_open and is_theirs(job)]
  return sorted(found, key=lambda job: job.db.created, reverse=True)


def _made(mine, now, **what):
  """A new contract, or the same one if it is out already. mine: those of the same member.
  Whatever they have taken off is gone for good from now on."""
  ndb.delete_multi([db.key for db in mine if db.gone])
  for db in mine:
    if not db.gone and state(db) == ASKED and all(getattr(db, k) == v for k, v in what.items()):
      return db
  contract_db = model.Contract(id=secrets.token_hex(8), changed=now, **what)
  contract_db.put()
  return _offer(contract_db)


def ask(user_db, sport, role, who, now):
  """A member wants somebody in a seat of their box. who: the name, the country and the
  email of somebody new, as in model.Contract, or the outsider_key of whoever is in the
  list with an account."""
  mine = model.Contract.query(model.Contract.user_key == user_db.key).fetch()
  return _made(mine, now, user_key=user_db.key, sport=sport, role=role, **who)


def add(by_db, sport, role, who, now):
  """Somebody new in the list: a contract with no member on it, until one hires them."""
  mine = model.Contract.query(model.Contract.by_key == by_db.key).fetch()
  mine = [db for db in mine if not db.user_key]
  career = model.Career(sport=sport, role=role)
  return _made(mine, now, by_key=by_db.key, career=career, sport=sport, role=role, **who)


def claim(ref, user_db, sport, role, now):
  """A member hires somebody from the list who hasn't signed yet: the contract is theirs
  from now on, at the same address. None when somebody else was faster."""

  def step(contract_db):
    if contract_db.user_key:
      return False
    contract_db.populate(user_key=user_db.key, sport=sport, role=role, changed=now, told='')

  return _offer(_change(ref, (ASKED,), step))


def release(ref, now):
  """The member takes it back, and whoever it is for is in the list as before. None when it
  never was made for the list."""

  def step(contract_db):
    if not contract_db.by_key or not contract_db.user_key:
      return False
    career = contract_db.career
    contract_db.populate(user_key=None, sport=career.sport, role=career.role, changed=now, told='')

  return _change(ref, (ASKED,), step)


def with_email(email):
  """Whoever of the staff has an account with this address, or None."""
  found = model.User.with_email(email) if email else []
  return next((db for db in found if db.active and db.outsider), None)


def wanted_db(contract_db):
  """Whoever it waits for, when they are in the list with an account. Nobody else has one
  that could hear of it."""
  if not contract_db.outsider_key:
    return with_email(contract_db.email)
  outsider_db = contract_db.outsider_key.get()
  return outsider_db if outsider_db and outsider_db.active and outsider_db.outsider else None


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
  """Whoever typed it had a letter wrong."""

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
  there, with one more period. What somebody had typed about them isn't needed any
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
    if db.periods
    and not db.gone
    and (db.user_key, db.sport, db.role) == (asked.user_key, asked.sport, asked.role)
  ]
  periods = sorted((one for db in before for one in db.periods), key=lambda one: one.since)
  # What they do, until they say otherwise.
  career = asked.career or model.Career(sport=asked.sport, role=asked.role)
  outsider_db.career = outsider_db.career or career

  def step(contract_db):
    if known(contract_db, now) != ASKED:
      return False
    if contract_db.outsider_key and contract_db.outsider_key != outsider_db.key:
      return False  # it waits for somebody else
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
  """These accounts are deleted, and with them whatever they had with each other. Whoever
  they had put in the list stays with the member who hired them, without the email that
  only they knew."""
  for user_key in user_keys:
    for prop in (model.Contract.user_key, model.Contract.outsider_key):
      ndb.delete_multi(model.Contract.query(prop == user_key).fetch(keys_only=True))
    added = model.Contract.query(model.Contract.by_key == user_key).fetch()
    ndb.delete_multi([db.key for db in added if not db.user_key])
    hired = [db for db in added if db.user_key]
    for contract_db in hired:
      contract_db.populate(by_key=None, email='')
    ndb.put_multi(hired)


def move(user_key, old_keys):
  """These accounts were all one person's: whatever they had goes to the one that stays."""
  for name in ('user_key', 'by_key', 'outsider_key'):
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


def total(records):
  """All of these together, None when there are none."""
  rows = list(records)
  return Record(*map(sum, zip(*rows))) if rows else None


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
  to whoever it waits for, a yes and a no to the member, or to whoever made it for the
  list, and everything after that to whoever signed. Returns whether they heard."""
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
  whose_db = (contract_db.user_key or contract_db.by_key).get()
  outsider_key = contract_db.outsider_key
  job = Job(
    contract_db,
    whose_db if contract_db.user_key else None,
    outsider_key.get() if outsider_key else None,
  )
  if job.state == NO or (is_new and job.is_on):
    to_db = whose_db
  elif not job.user:
    return False  # that they are in the list is no news to them
  else:
    to_db = wanted_db(contract_db) if job.is_open else job.outsider
  if not whose_db or not to_db:
    return False
  with push.in_lang(to_db):
    title, body, url = text(job, to_db is whose_db)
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
    # For the list they are on a page of their own alone.
    url = flask.url_for('player_profile', username=(job.user or job.outsider).username)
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
  what came back with a no, and what was signed for the list alone, as whoever signed has
  an account from then on. Returns how many of each."""
  club_notify.ensure_config()
  now = datetime.utcnow()
  contract_dbs = model.Contract.query().fetch()

  def is_over(db):
    if db.gone:
      return now >= db.modified + QUIET
    is_done = db.periods and not db.user_key
    return (state(db) == NO and now >= db.changed + KEPT) or (is_done and now >= db.changed + QUIET)

  over = {db.key for db in contract_dbs if is_over(db)}
  ndb.delete_multi(list(over))
  jobs = _jobs(db for db in contract_dbs if db.key not in over)
  return sum(tell_records(job) for job in jobs if job.is_on and job.user), len(over)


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
