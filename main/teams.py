"""The teams, for tennis, running and cycling (Lipis, 2026-12-27): everybody behind a
player. A team has the six seats of a player's box (SEATS): the coach and the assistant
coach first, then whoever trains with them, the agent and the PR. Whoever sits there comes
from outside, or is a member with a second job.

1. Any member hires another one, and the members are the first ones to pick from (Lipis,
   2026-12-28). Everybody else who can be hired is in one list, the staff. Any member
   puts somebody in it: what they do and who they are, a name, a country and an email. And
   whoever wants to be in it puts themselves there (13).
2. Any member hires from it, or puts somebody new straight into a seat. The roles are
   there to tap, and nobody types one.
3. Whoever is wanted is on the pages at once, as somebody who hasn't signed yet. Who it
   is is for the members only; everybody else reads of secret talks.
4. Nobody is in a team, or in the list for everybody to see, before they agree to a
   contract. That has an address of its own, for the member to send, as the site sends no
   email. Whoever signs in with the email of a contract finds it without the address too.
   One that was made for the list has no member on it (Contract.user_key), and becomes a
   member's when somebody hires them before they sign.
5. A member who signs is a member first, and has a second job. Nothing about their account
   changes: they sign in as always, and their page has the job under all that was there.
   They are in the list for as long as they are in somebody's team.
6. Whoever signs from outside is a User with `outsider` on, with a page like everybody.
   What they say about their work is theirs to write (User.career), and whose team they
   are in is not. They only watch. They sign in apart from the members
   (auth.outsider_sign_in), so all that is for members is closed to them without asking
   anywhere, and only what is about themselves is theirs to change. They hear about their
   own players alone. The site opens for them on a page of their own, /box/.
7. In tennis it works the other way round too (Lipis, 2026-12-28: "like they could control
   which players"). Whoever can be hired asks for a seat in the box of a player, and the
   player says yes or no (Contract.applied, "an application"). Only the two of them know
   of it until then. When both have asked, that is a yes: ask() and apply() see to it.
   Nobody has to say that they are hiring: an empty seat is an ad already.
8. Whoever comes from outside has a flag next to their name, wherever that is. A member
   has the one of their tennis nationality (tennis_profile.py), in the teams and in tennis
   alone, and the club's own until they pick one (flag_of).
9. Each member decides about their own team, and an admin can do it for them: when
   somebody was hired, when they left, whether they come back. Every time is a period of
   its own. The days go back as far as anybody likes, because most of these stories are
   older than the site. Whoever is in it can leave by themselves (leave).
10. What the member did in those days is the record of whoever was there: tennis
    matches, or personal records from wherever theirs come (watches.py). The coaches have a
    ranking by it: the Elo that their players won with them (ranking).
11. After LOSSES in a row, counted as in the player's form, the member's page says who
    has the full support of the board, which is what boards say.
12. When somebody leaves, a statement stays up for FAREWELL: "We part as friends."
13. Anybody with a Google account puts themselves in the list (Lipis, 2026-12-31), with what
    they do and their flag. Nobody from the crew has said a word for them yet, so they are
    there for the members alone, until somebody hires them (User.is_walk_on). For as long as
    nobody has, they can take themselves off it as well.
14. Whoever comes from outside and has no player has a sign up, "Looking for a player"
    (Person.looks). A contract takes it down, and it is up again when they part: there is
    nothing to turn on or off.

As with every invitation (invites.py), what is taken back within QUIET nobody hears of.
A yes goes out at once. The pages are in control/team.py, and the one of whoever comes from
outside in control/box.py."""

import collections
from datetime import date
from datetime import datetime
from datetime import timedelta
import secrets

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import club_notify
import clubs
import config
import countries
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
BOX = '/box/'  # where whoever comes from outside lands (control/box.py)
WAITS = 'teams:waits'  # in memcache: waits()


def address(ref):
  return '%s%s/' % (CONTRACTS, ref)


def role_of(key):
  """One of ROLES, or one that isn't offered any more."""
  return ROLE.get(key) or Role(key, 'person-badge', key, 'Ό,τι λέει ο τίτλος')


def seat_for(jobs, sport, role):
  """Where somebody who does this sits in a team with these jobs: next to the first coach,
  when there is one already. Whoever does what this sport has no seat for coaches."""
  first, second = SEATS[sport][:2]
  role = role if role in SEATS[sport] else first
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


def is_application(contract_db):
  """Somebody asked for the seat, and there has been no yes. What it is to everybody else
  is nothing yet, so whatever is about contracts leaves it out (_jobs)."""
  return contract_db.applied and not contract_db.periods


def no_is_out(contract_db, now):
  """Whether whoever asked knows of the no, so that it can't be taken back."""
  return contract_db.told == NO or now >= contract_db.changed + QUIET


def known(contract_db, now):
  """The state everybody but whoever is asked knows of (as in invites.py)."""
  real = state(contract_db)
  return ASKED if real == NO and not no_is_out(contract_db, now) else real


class Job:
  """A model.Contract with its people, for the pages: its member, None for one that was
  made for the list, and whoever has signed it or has an account and is asked to (worker),
  another member or somebody from outside. Of anybody else there is only what somebody
  typed."""

  def __init__(self, contract_db, user_db=None, worker_db=None):
    self.db = contract_db
    self.user = user_db
    self.worker = worker_db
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


def flag_of(who):
  """The flag next to their name: of a member the tennis nationality they picked, or the
  club's own, and of anybody else their country. who: a model.User, or a model.Contract
  with what somebody typed."""
  is_ours = isinstance(who, model.User) and not who.outsider
  return (who.tennis_flag or flags.OURS) if is_ours else who.country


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


def _jobs(query, refused=False, applied=False):
  """What came of each contract, or those that came to nothing. applied: the applications
  alone, that nothing else is about. Somebody whose account is closed is nowhere on the
  site, and neither is what they had together."""
  contract_dbs = [db for db in query if not db.gone and is_application(db) == applied]
  keys = {key for db in contract_dbs for key in (db.user_key, db.worker_key) if key}
  people = {db.key: db for db in ndb.get_multi(list(keys)) if db and db.active}
  found = [
    Job(db, people.get(db.user_key), people.get(db.worker_key))
    for db in contract_dbs
    if all(key in people for key in (db.user_key, db.worker_key) if key)
  ]
  return sorted((job for job in found if (job.state == NO) == refused), key=_order)


def everything():
  """Also the contracts that were made for the list."""
  return _jobs(model.Contract.query())


def everyone():
  return [job for job in everything() if job.user]


def of_member(user_db):
  return _jobs(model.Contract.query(model.Contract.user_key == user_db.key))


def of_worker(worker_db):
  """The jobs of somebody from outside, or the second ones of a member."""
  jobs = _jobs(model.Contract.query(model.Contract.worker_key == worker_db.key))
  return [job for job in jobs if job.user]


def applicants(user_db):
  """Whoever wants a seat in their box, for them to answer."""
  query = model.Contract.query(model.Contract.user_key == user_db.key)
  return [job for job in _jobs(query, applied=True) if state(job.db) == ASKED]


def applications(worker_db, now):
  """The seats that they have asked for: those they wait to hear about, and then those that
  they didn't get, for as long as they see it."""
  query = model.Contract.query(model.Contract.worker_key == worker_db.key)
  refused = [job for job in _jobs(query, True, applied=True) if now < job.db.changed + KEPT]
  return _jobs(query, applied=True) + refused


def box(user_db):
  """Who sits there when they play tennis."""
  return [job for job in of_member(user_db) if job.is_on and job.sport == clubs.TENNIS]


def keys_of(player_keys):
  """The keys of whoever is in the team of these players now, in tennis."""
  return {
    db.worker_key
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
  """Somebody in it, with all their jobs: whoever has an account (worker), or a contract
  that somebody made for the list and nobody has signed yet (offer). who: the one of the
  two that knows their flag."""

  def __init__(self, sport, role, jobs, worker_db=None, offer=None):
    self.worker = worker_db
    self.offer = offer
    self.who = worker_db or offer.db
    self.id = offer.ref if offer else '%s%d' % (SIGNED, worker_db.key.id())
    self.name = self.who.name
    self.sport = sport
    self.sport_name = SPORTS[sport]
    self.role = role_of(role)
    self.on = [job for job in jobs if job.is_on]
    self.over = [job for job in jobs if job.is_over]

  @property
  def players(self):
    """Whoever they work for now."""
    return list({job.user.key: job.user for job in self.on}.values())

  @property
  def looks(self):
    """Whether they look for a player. A member who isn't in a box has something to do."""
    return bool(self.worker and self.worker.outsider) and not self.on


def person_of(worker_db, jobs):
  """jobs: all of theirs. Somebody who never said what they do does what they were first
  hired for, and so does a member."""
  career = worker_db.career or model.Career()
  first = jobs[0].db if jobs else model.Career(sport=clubs.TENNIS, role=ROLES[0].key)
  sport, role = career.sport or first.sport, career.role or first.role
  return Person(sport, role, jobs, worker_db)


def staff(jobs):
  """Everybody in the list: whoever signed from outside, the members who have a second job
  now, and whoever somebody added. jobs: everything()."""
  theirs = collections.defaultdict(list)
  for job in jobs:
    if job.user and job.worker and not job.is_open:
      theirs[job.worker.key].append(job)
  signed = [db for db in model.User.query(model.User.outsider == True) if db.active]
  ours = {job.worker.key: job.worker for job in jobs if job.is_on and not job.worker.outsider}
  found = [person_of(db, theirs[db.key]) for db in [*signed, *ours.values()]]
  offers = [job for job in jobs if job.db.by_key and job.is_open]
  return found + [Person(job.db.career.sport, job.db.career.role, [], offer=job) for job in offers]


def ranking(people, record_of):
  """{the key of a coach: (their place, their Record)}, by the Elo that their players won
  with them in tennis. Before a match in their days nobody has a place. people: staff().
  record_of(job): the Record of it, None for no match."""
  totals = {}
  for person in people:
    jobs = [job for job in person.on + person.over if job.is_coach and job.sport == clubs.TENNIS]
    record = total(filter(None, map(record_of, jobs)))
    if record:
      totals[person.worker.key] = record
  order = sorted(totals, key=lambda key: -totals[key].elo)
  return {key: (place, totals[key]) for place, key in enumerate(order, 1)}


###############################################################################
# Who may do what
###############################################################################
def can_hire(user_db):
  return bool(user_db and user_db.in_crew)


def crew():
  """Everybody who can hire. They can all be hired too, by somebody else."""
  return [user_db for user_db in model.User.members() if can_hire(user_db)]


def can_work(worker_db, user_db):
  """Whether somebody could sit in the box of a player: everybody that can be hired, but
  for the player."""
  if not worker_db or not worker_db.active or worker_db.key == user_db.key:
    return False
  return (worker_db.outsider or can_hire(worker_db)) and user_db.active and user_db.is_player


def decides(user_db, contract_db):
  """The member of a contract, or whoever made it for the list, while it has none."""
  whose = contract_db.user_key or contract_db.by_key
  return bool(user_db) and (user_db.admin or whose == user_db.key)


def knows(user_db, contract_db):
  """Whether they are the one who said who it is for. The email in it is for nobody else,
  not even for the member who hires them from the list."""
  whose = contract_db.by_key or contract_db.user_key
  return bool(user_db) and (user_db.admin or whose == user_db.key)


def looks_around(user_db):
  """Whether they only signed in once to see what this is. With a contract they come from
  outside, like whoever has no account at all."""
  # Somebody from the summits can be in no club, and has something to lose.
  if not user_db.in_lobby or user_db.summits:
    return False
  return not model.Summit.query(model.Summit.user_keys == user_db.key).get(keys_only=True)


def can_sign(user_db, contract_db):
  """Whether it is for whoever has this account to say yes to. Nobody is in their own team,
  and a member needs no contract to be there for everybody to hire."""
  if is_application(contract_db):
    return contract_db.user_key == user_db.key
  if contract_db.worker_key:
    return contract_db.worker_key == user_db.key
  if user_db.outsider or looks_around(user_db):
    return True
  return bool(contract_db.user_key) and contract_db.user_key != user_db.key


def newcomer(user_db, name, country, lang):
  """The account of somebody who comes from outside for the first time, not saved yet: a
  new one, or that of somebody who was in the lobby and isn't any more."""
  user_db = user_db or model.User()
  if name != user_db.name:  # or else they have a username already
    short = name[: LONGEST - 4].strip()  # with room for a number
    user_db.rename(model.User.free_name(short, self_key=user_db.key))
  user_db.populate(
    name=name,
    outsider=True,
    country=country,
    permissions=[],
    elo=0,
    birthday=None,
    phone='',
  )
  user_db.pick_lang(lang)
  return user_db


def walk_on(user_db, name, country, lang, sport, role):
  """The same for whoever puts themselves in the list, without a contract. What they had
  written the last time that they were in it is there again."""
  user_db = newcomer(user_db, name, country, lang)
  user_db.career = user_db.career or model.Career()
  user_db.career.populate(sport=sport, role=role, walk_on=True)
  return user_db


def walk_off(worker_db):
  """They take themselves off it, for as long as nobody has hired them, and nobody hears.
  Their account is one like any other in the lobby from then on, and the seats that they had
  asked for are off too. Returns the refs of those, for the undo."""
  query = model.Contract.query(model.Contract.worker_key == worker_db.key)
  theirs = [db for db in query if not db.gone and is_application(db)]
  asked = [db.key.id() for db in theirs if state(db) == ASKED]
  for ref in asked:
    take_off(ref)
  worker_db.populate(outsider=False, country=countries.DEFAULT, elo=float(config.START_ELO))
  worker_db.put()
  return asked


def home_of(worker_db):
  """The page where whoever is in a box finds all that is about their work."""
  if worker_db.outsider:
    return BOX
  return flask.url_for('player_profile', username=worker_db.username)


###############################################################################
# The contract
###############################################################################
def by_ref(ref):
  contract_db = model.Contract.get_by_id(ref) if ref else None
  return contract_db if contract_db and not contract_db.gone else None


def on_paper(ref):
  """The same, but for the applications: those have no contract to read."""
  contract_db = by_ref(ref)
  return None if contract_db and is_application(contract_db) else contract_db


def is_open(ref):
  """Whether somebody can still sign it."""
  contract_db = on_paper(ref)
  return bool(contract_db) and known(contract_db, datetime.utcnow()) == ASKED


def plain(email):
  """An address as it compares: Gmail minds neither the dots nor what comes after a +."""
  name, _, host = email.strip().lower().partition('@')
  if host in ('gmail.com', 'googlemail.com'):
    name, host = name.partition('+')[0].replace('.', ''), 'gmail.com'
  return '%s@%s' % (name, host)


def waiting_for(email, worker_db=None):
  """What waits to be signed by whoever has this address, with this account if they have
  one, the newest first."""

  def is_theirs(job):
    if worker_db and not can_sign(worker_db, job.db):
      return False
    if job.db.worker_key:
      return bool(worker_db)
    return bool(email and job.db.email) and plain(job.db.email) == plain(email)

  found = [job for job in everything() if job.is_open and is_theirs(job)]
  return sorted(found, key=lambda job: job.db.created, reverse=True)


def waits():
  """{the id of whoever has an account and something to sign, or somebody who asks for a
  seat in their box: (the ref of it, since when)}, the newest for each. Every page of
  theirs looks here (control.team.header_contract), so memcache has it until a contract
  changes (model.Contract)."""
  found = memcache.get(WAITS)
  if found is None:
    found = {}
    asked = [db for db in model.Contract.query() if not db.gone and state(db) == ASKED]
    for contract_db in sorted(asked, key=lambda db: db.changed):
      worker_db = wanted_db(contract_db)
      if worker_db:
        found[worker_db.key.id()] = contract_db.key.id(), contract_db.changed
    memcache.set(WAITS, found, time=3600)
  return found


def forget_waits():
  memcache.delete(WAITS)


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
  email of somebody new, as in model.Contract, or the worker_key of whoever has an
  account, another member or somebody from the list. When that one had asked for a seat
  already, this is the yes."""
  mine = model.Contract.query(model.Contract.user_key == user_db.key).fetch()
  worker_key = who.get('worker_key')
  for db in mine:
    is_theirs = worker_key and db.worker_key == worker_key and db.sport == sport
    if is_theirs and not db.gone and is_application(db) and known(db, now) == ASKED:
      return accept(db.key.id(), now, role) or db
  return _made(mine, now, user_key=user_db.key, sport=sport, role=role, **who)


def apply(worker_db, user_db, role, now):
  """Somebody wants a seat in the box of a player, in tennis: one at a time, and None while
  the player's last no is there. When the player had asked them already, this is the
  yes."""
  sport = clubs.TENNIS
  mine = model.Contract.query(model.Contract.worker_key == worker_db.key).fetch()
  here = [db for db in mine if not db.gone and (db.user_key, db.sport) == (user_db.key, sport)]
  for db in here:
    if known(db, now) == ASKED:
      return db if db.applied else say_yes(db.key.id(), worker_db, now) or db
  if any(map(is_application, here)):
    return None
  mine = [db for db in mine if is_application(db)]
  what = {'user_key': user_db.key, 'worker_key': worker_db.key, 'applied': True}
  return _made(mine, now, sport=sport, role=role, **what)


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
  """Whoever can be hired with the account they have, if there is one with this address: a
  member, or somebody of the staff."""
  found = model.User.with_email(email) if email else []
  return next((db for db in found if db.active and not looks_around(db)), None)


def wanted_db(contract_db):
  """Whoever it waits for, when they are here already and can sign it."""
  key = contract_db.user_key if is_application(contract_db) else contract_db.worker_key
  worker_db = key.get() if key else with_email(contract_db.email)
  is_here = bool(worker_db) and worker_db.active
  return worker_db if is_here and can_sign(worker_db, contract_db) else None


@ndb.transactional(xg=True)
def _change(ref, states, step):
  """step() changes the contract when it is in one of these states, or says False to
  leave it as it is. What it saves besides is saved together with it or not at all.
  Returns it, or None when nothing changed."""
  contract_db = ndb.Key(model.Contract, ref).get(use_cache=False)
  if not contract_db or contract_db.gone or state(contract_db) not in states:
    return None
  if step(contract_db) is False:
    return None
  contract_db.put()
  return contract_db


def _tell(contract_db, wait=QUIET + SLACK, **how):
  if contract_db:
    at = contract_db.changed.isoformat()
    deferred.defer(news, contract_db.key.id(), at, _countdown=int(wait.total_seconds()), **how)
  return contract_db


def _offer(contract_db):
  return _tell(contract_db) if contract_db and wanted_db(contract_db) else contract_db


def set_who(ref, who, now):
  """Whoever typed it had a letter wrong, or it is for somebody with an account. who: as
  in ask()."""

  def step(contract_db):
    if contract_db.email != who.get('email'):
      contract_db.populate(changed=now, told='')
    contract_db.populate(**{'name': '', 'country': '', 'email': '', **who})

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


def say_yes(ref, worker_db, now=None):
  """Somebody signs. Whoever is from outside is saved with it, and nothing changes about a
  member."""
  asked = on_paper(ref)
  if not asked or not can_sign(worker_db, asked):
    return None
  return _sign(asked, worker_db, now or datetime.utcnow())


def accept(ref, now, role=None):
  """A player says yes to somebody who asked for a seat in their box. role: when it is
  another seat that the player has for them."""
  asked = by_ref(ref)
  worker_db = asked.worker_key.get() if asked and is_application(asked) else None
  if not worker_db or not worker_db.active:
    return None
  return _sign(asked, worker_db, now, role)


def _sign(asked, worker_db, now, role=None):
  """The contract is on from now. Whoever had the same job before goes on from there, with
  one more period. What somebody had typed about them isn't needed any more."""
  ref, role = asked.key.id(), role or asked.role
  theirs = []
  if worker_db.key:
    theirs = model.Contract.query(model.Contract.worker_key == worker_db.key)
  before = [
    db
    for db in theirs
    if db.periods
    and not db.gone
    and (db.user_key, db.sport, db.role) == (asked.user_key, asked.sport, role)
  ]
  periods = sorted((one for db in before for one in db.periods), key=lambda one: one.since)
  if worker_db.outsider:
    # What they do, until they say otherwise. From now on everybody sees them.
    career = asked.career or model.Career(sport=asked.sport, role=role)
    worker_db.career = worker_db.career or career
    worker_db.career.walk_on = False

  def step(contract_db):
    if known(contract_db, now) != ASKED:
      return False
    if contract_db.worker_key and contract_db.worker_key != worker_db.key:
      return False  # it waits for somebody else
    contract_db.worker_key = worker_db.put() if worker_db.outsider else worker_db.key
    contract_db.refused, contract_db.changed, contract_db.role = False, now, role
    contract_db.name = contract_db.country = contract_db.email = ''
    contract_db.periods = started(periods, local_date(now))

  contract_db = _change(ref, (ASKED, NO), step)
  if contract_db:
    ndb.delete_multi([db.key for db in before])
  return _tell(contract_db, timedelta())


###############################################################################
# What the member decides
###############################################################################
def let_go(ref, now, **how):
  def step(contract_db):
    contract_db.periods = ended(contract_db.periods, local_date(now))
    contract_db.changed = now

  return _tell(_change(ref, (ON,), step), **how)


def leave(ref, now):
  """Whoever has the job goes by themselves, and the member hears of it."""
  return let_go(ref, now, left=True)


def can_stay(contract_db, now):
  """Whether they can still take it back: until the member has heard."""
  is_new = contract_db.told != LEFT and now < contract_db.changed + QUIET
  return state(contract_db) == LEFT and is_new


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
    for prop in (model.Contract.user_key, model.Contract.worker_key):
      ndb.delete_multi(model.Contract.query(prop == user_key).fetch(keys_only=True))
    added = model.Contract.query(model.Contract.by_key == user_key).fetch()
    ndb.delete_multi([db.key for db in added if not db.user_key])
    hired = [db for db in added if db.user_key]
    for contract_db in hired:
      contract_db.populate(by_key=None, email='')
    ndb.put_multi(hired)


def move(user_key, old_keys):
  """These accounts were all one person's: whatever they had goes to the one that stays,
  but for what they had with each other."""
  for name in ('user_key', 'by_key', 'worker_key'):
    for old_key in old_keys:
      contract_dbs = model.Contract.query(getattr(model.Contract, name) == old_key).fetch()
      for contract_db in contract_dbs:
        setattr(contract_db, name, user_key)
      ndb.put_multi(contract_dbs)
  theirs = model.Contract.query(model.Contract.user_key == user_key).fetch()
  ndb.delete_multi([db.key for db in theirs if db.worker_key == user_key])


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
def news(ref, at, left=False):
  """What became of it at that moment, if nothing has happened to it since. An offer goes
  to whoever it waits for, a yes and a no to whoever asked, the member or the one who
  wanted the seat, or to whoever made it for the list, and everything after that to whoever
  signed. left: they went by themselves, and it goes to the member. Returns whether they
  heard."""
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
  worker_key = contract_db.worker_key
  job = Job(
    contract_db,
    whose_db if contract_db.user_key else None,
    worker_key.get() if worker_key else None,
  )
  if job.state == NO or (is_new and job.is_on):
    to_db = job.worker if contract_db.applied else whose_db
  elif left:
    to_db = whose_db
  elif not job.user:
    return False  # that they are in the list is no news to them
  else:
    to_db = wanted_db(contract_db) if job.is_open else job.worker
  if not whose_db or not to_db:
    return False
  with push.in_lang(to_db):
    title, body, url = text(job, to_db.key == whose_db.key, is_new)
  by = worker_key if to_db.key == whose_db.key else whose_db.key
  return push.send(to_db, title, body, url, tag='contract-%s' % ref, again=True, by=by)


def with_flag(worker_db):
  """The name of somebody in a team, where it can only be text."""
  return ('%s %s' % (flags.emoji(flag_of(worker_db)), worker_db.nickname)).strip()


def text(job, to_member, is_new=False):
  """(title, body, url) in the language of the moment. is_new: they have only just
  signed."""
  _ = i18n.gettext
  what = '%s · %s' % (_(job.role.name), _(job.sport_name))
  if to_member:
    if job.state == NO:
      return _('Το συμβόλαιο γύρισε χωρίς υπογραφή'), what, flask.url_for('team_list')
    if job.is_open:
      url = flask.url_for('player_profile', username=job.user.username)
      return _('{name} θέλει να μπει στο box σου', name=with_flag(job.worker)), what, url
    if job.is_over:
      url = flask.url_for('player_profile', username=job.user.username)
      return _('Χωρίζουμε σαν φίλοι.'), '%s · %s' % (with_flag(job.worker), what), url
    # For the list they are on a page of their own alone.
    url = flask.url_for('player_profile', username=(job.user or job.worker).username)
    return _('{name} υπέγραψε', name=with_flag(job.worker)), what, url
  if job.is_open:
    return _('{name} σε θέλει στην ομάδα', name=job.user.nickname), what, address(job.ref)
  url = home_of(job.worker)
  if job.state == NO:
    return _('{name}: όχι αυτή τη φορά', name=job.user.nickname), what, url
  if job.is_on and job.db.applied and is_new:
    url = flask.url_for('player_profile', username=job.user.username)
    return _('{name}: είσαι στο box', name=job.user.nickname), what, url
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
  with push.in_lang(job.worker):
    title = _('Νέο ρεκόρ: {name}', name=job.user.nickname)
    body = ' · '.join('%s %s' % (_(one.name), one.shown) for one in better)
    url = flask.url_for('player_profile', username=job.user.username)
  tag = 'record-%s' % job.ref
  return push.send(job.worker, title, body, url, tag=tag, again=True, by=job.user.key)
