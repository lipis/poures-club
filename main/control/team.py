"""The pages of the teams (teams.py).

1. /teams/ has all of them, for everybody: the staff, with the coaches first, and who sits
   in the box of each member. Whoever can hire finds their own box on top, and under it
   what there is to do about the seat they tap: somebody to hire for an empty one, with one
   suggestion on top (scout.py) and then the members first (?seat=<sport>-<role>), or the
   days, parting and coming back (?job=<ref>). An admin opens somebody else's with
   ?of=<username>.
2. The one for tennis is on the player's tennis profile too (control/tennis.py), as the
   same templates (bit/box.html, bit/box_panel.html) with the same context (box_of). What
   is tapped there says so (?at=tennis), to come back to it.
3. A contract has an address of its own. The member who sends it sees what the other one
   will, with the button that sends it. The other one reads the terms and signs, a member
   with one tap and anybody else with Google (auth.outsider_sign_in), and then hears what
   the notifications are for. A member who has one to read sees it in the header too.
4. Whoever works for somebody asks for a player with one tap: on an empty seat of the
   player's page, among the players in bit/take.html, also with one suggestion on top, or
   from the ads of /box/ (control/box.py). There is no contract to read, only a yes or a no
   from the player, on their own page.
5. The page of somebody from outside has the same kind of address as a member's
   (control/player.py), and it is what the others see. They build it on /box/, where they
   land, and all that waits for them is there. A member keeps the page they have, with the
   second job on it (bit/second_job.html). On both there is how their players are doing, and
   who of them plays right now.
6. Whoever put themselves in the list (teams.py, 13) is in it for the members alone, and so
   are their page and its picture. For anybody else there is no such page (is_for_all).
7. Nobody gets into a box without the diploma of the Academy (diplomas.py). Under a seat come
   first those who have it, and then everybody else, whose contract goes to the Academy as
   well. In the list whoever is on the way to it has a part of their own, at the end and for the
   members alone, and nobody can hire them yet."""

import collections
from datetime import date
from datetime import datetime
import importlib
import io

import flask
import flask_wtf
import segno
import wtforms

import academy
import academy_store
import auth
import avatars
import camps
import clubs
import config
import diplomas
import flags
import google_contacts
import greek
import i18n
from i18n import gettext as _
import meetings
import model
import og_cards
import scout
from slam_store import local_date
import teams
import tennis_profile
import util

from main import app
from .contact_pick import Picker
from .contact_pick import Row
from .og import brand
from .og import drawn
from .og import jpg
from .player import played_matches

# In flask.session:
UNDO = 'team-undo'  # [the contract, its days before the last change]
TYPED = 'team-typed'  # what they typed that can't be, and what is wrong with it
SAID_NO = 'contract-no'  # the contract this browser said no to
WENT = 'team-went'  # [the job they left by themselves, when]

ACADEMY = 'academy'  # ?at=, for whoever tapped something at the desk of the Academy
MOST_PERIODS = 12
FACES = 8  # of the members to hire, before a tap shows the rest
LAST = 5  # results of a player, next to whoever is there
HOME = 'gr'  # the flag for whoever comes from nowhere we know


class TeamTapForm(flask_wtf.FlaskForm):
  class Meta:
    # People leave these pages open for days, a contract most of all.
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def tapped_or_400():
  if not TeamTapForm().validate_on_submit():
    flask.abort(400)


class WhoForm(TeamTapForm):
  """Somebody new, for as much as the member knows. account_db: whoever turns out to be
  here already, a member or somebody of the staff. by_email: that is how we know."""

  account_db, by_email = None, False

  name = wtforms.StringField(
    validators=[wtforms.validators.DataRequired(message='Πώς λέγεται;')],
    filters=[util.strip_filter],
  )
  country = wtforms.SelectField(choices=flags.choices(), default=HOME)
  email = wtforms.StringField(
    validators=[
      wtforms.validators.Optional(),
      wtforms.validators.Email(message='Αυτό δεν μοιάζει με email.'),
    ],
    filters=[util.email_filter],
  )

  def validate_name(self, field):
    if field.data.startswith('@'):  # from HirePicker
      self.account_db = model.User.get_by('username', model.User.link_of(field.data))
      if not teams.can_hire(self.account_db):
        raise wtforms.ValidationError('Δεν υπάρχει τέτοιο μέλος.')

  def validate_email(self, field):
    if not self.account_db:
      self.account_db, self.by_email = teams.with_email(field.data), True


class HirePicker(Picker, name='team'):
  """Whoever they want, out of their contacts: what WhoForm asks for."""

  @staticmethod
  def may_pick():
    return teams.can_hire(auth.current_user_db())

  def __init__(self):
    self.members = google_contacts.Members(teams.crew())

  def row(self, contact):
    user_db = self.members.called(contact)
    if user_db:
      username = '@' + user_db.nickname
      return Row({'name': username}, username)
    flag = next((code for code in contact.countries if flags.clean(code)), '')
    return Row(
      {
        'name': contact.name[: teams.LONGEST].strip(),
        'country': flag,
        'email': next(iter(contact.emails), ''),
      }
    )


@app.template_global('job_results')
def results(job):
  """What the member did in the days of whoever has this job, for the pages
  (macro/team.html)."""
  if job.sport == clubs.TENNIS:
    return {'record': teams.record(played_matches(job.user), job.periods)}
  found = teams.bests(job.user, job.sport)
  return {'bests': [one for one in found if one.day and teams.covers(job.periods, one.day)]}


###############################################################################
# On the page of a member and on those of a club
###############################################################################
def team(user_db, jobs=None, but=None):
  """The team of a member and the teams that they are in, for their page. jobs: theirs, if
  the page has them already. but: the sport that has a place of its own on it, also for
  whoever they work for there ('theirs')."""
  jobs = teams.of_member(user_db) if jobs is None else jobs
  me, now = auth.current_user_db(), datetime.utcnow()
  is_mine = bool(me) and me.key == user_db.key
  here = [job for job in jobs if job.sport != but]
  all_of_theirs = teams.of_worker(user_db)
  second = [job for job in all_of_theirs if job.is_on]
  # Whoever has the diploma and works for nobody is in the list as well.
  has_none = not second and diplomas.number_of(user_db)
  idle = teams.person_of(user_db, all_of_theirs, diplomas.of(user_db)) if has_none else None
  sport = {'sport': here[0].sport} if but and here else {}
  return {
    'jobs': [job for job in here if job.is_on],
    'open': [job for job in here if job.is_open],
    'supported': teams.supported(jobs, played_matches(user_db)) if jobs else None,
    'farewells': teams.farewells(jobs, local_date(now)),
    'edit_url': own_url(user_db, **sport) if is_mine or (me and me.admin) else None,
    'can_start': is_mine and not but and teams.can_hire(me),
    'second': [job for job in second if job.sport != but],
    'theirs': [job for job in second if job.sport == but],
    'idle': idle if idle and idle.sport != but else None,
    'theirs_idle': idle if idle and idle.sport == but else None,
    'has_paper': is_mine and has_paper(user_db),
    'offers': waiting_for(user_db) if is_mine else [],
    'applications': teams.applications(user_db, now) if is_mine else [],
  }


def waiting_for(user_db):
  """The jobs that somebody with an account can sign for. Most of the time there is none,
  and that is quick to say."""
  ref, _since = teams.waits().get(user_db.key.id(), (None, None))
  return teams.waiting_for(user_db.email, user_db) if ref not in (None, teams.PAPER) else []


def has_paper(user_db):
  """Whether the paper of the Academy waits for them, and nothing else that has it on it."""
  return teams.waits().get(user_db.key.id(), (None, None))[0] == teams.PAPER


Sign = collections.namedtuple('Sign', 'url text')


@app.template_global('header_contract')
def header_contract():
  """The Sign in the header for whoever has something to say yes or no to, once it has
  left: a contract to sign, somebody who asks for a seat in their box, or the paper of the
  Academy. None for everybody else, and on the page that it opens. Never breaks a page."""
  try:
    me = auth.account_db()
    ref, since = teams.waits().get(me.key.id(), (None, None)) if me else (None, None)
    if ref == teams.PAPER:
      url = diplomas.address(me)
      text = _('Η Academy περιμένει την υπογραφή σου')
      return Sign(url, text) if flask.request.path != url else None
    if not ref or datetime.utcnow() < since + teams.QUIET:
      return None
    contract_db = teams.by_ref(ref)
    if contract_db and contract_db.for_academy:
      url, text = teams.address(ref), _('Η Poures Academy σε θέλει στην ομάδα της')
      return Sign(url, text) if flask.request.path != url else None
    if contract_db and teams.is_application(contract_db):
      who_db, text = contract_db.worker_key.get(), _('{name} θέλει να μπει στο box σου')
      url = flask.url_for('player_profile', username=me.username)
    else:
      who_db = member_of(contract_db) if contract_db else None
      text, url = _('{name} σε θέλει στην ομάδα'), teams.address(ref)
    if not who_db or not who_db.active or flask.request.path == url:
      return None
    return Sign(url, text.format(name=who_db.nickname))
  except Exception:
    app.logger.exception('team.header failed')
    return None


@app.template_global('teams_in')
def in_sport(sport):
  """Whoever is in a team in a club that is one of these sports."""
  return [job for job in teams.everyone() if job.is_on and job.sport == sport]


def box_at():
  """'tennis' for whoever is on the tennis profile, or tapped something there: it has the
  same box as the page of the teams."""
  return flask.g.get('box_at') or flask.request.args.get('at')


def own_url(user_db, **more):
  """Where the box of this member is put together, or for nobody's the list, or what the
  Academy hires from (control/diplomas.py). What a seat opens (seat, job) is under the box."""
  if not user_db:
    if box_at() == ACADEMY:
      return flask.url_for('academy_staff', _anchor='hire')
    return flask.url_for('team_list', _anchor='staff')
  of = None if user_db.key == auth.current_user_key() else user_db.username
  anchor = 'seat' if more.keys() & {'seat', 'job'} else 'box'
  if box_at() == 'tennis' and more.get('sport', clubs.TENNIS) == clubs.TENNIS:
    more.pop('sport', None)
    return flask.url_for('tennis_edit', of=of, _anchor=anchor, **more)
  return flask.url_for('team_list', of=of, _anchor=anchor, **more)


@app.template_global('job_edit_url')
def edit_url(job):
  """Where whoever is looking decides about this one, None for who doesn't."""
  if not teams.decides(auth.current_user_db(), job.db):
    return None
  if job.is_open:
    return contract_url(job.ref)
  more = {} if job.sport == clubs.TENNIS else {'sport': job.sport}
  return own_url(job.user, job=job.ref, **more)


def contract_url(ref):
  """The page of a contract for whoever sends it, with the way back to where they were."""
  return flask.url_for('contract', ref=ref, at=box_at())


def sees_names():
  """Who may read what somebody typed about people who haven't signed yet: the members."""
  me = auth.current_user_db()
  return bool(me) and not me.in_lobby


def is_for_all(worker_db):
  """Whether everybody hears of whoever is in the list: once they have signed something."""
  return bool(worker_db) and not worker_db.is_walk_on


def is_me(user_db):
  """Whether that is whoever is signed in, a member or somebody from outside."""
  me = auth.account_db()
  return bool(me and user_db) and me.key == user_db.key


@app.template_global('lacks_diploma')
def lacks_diploma(worker_db):
  """Whether somebody in a box has the mark of those without one (macro/diploma.html)."""
  return bool(worker_db and worker_db.key) and diplomas.lacks(worker_db)


app.jinja_env.globals.update(diploma_number=diplomas.number_of, diploma_needed=diplomas.needed)


def can_join():
  """Whether whoever is looking could put themselves in the list (control/box.py): everybody
  but the members, who are in it anyway, and whoever is there already."""
  me = auth.current_user_db()
  return not auth.current_outsider_db() and (not me or teams.looks_around(me))


def hears_of(worker_db):
  """Whether whoever is looking may know that somebody from outside is in the list."""
  return is_for_all(worker_db) or is_me(worker_db) or sees_names()


def hears_of_person(person):
  """The same of anybody of the staff (teams.Person). That a member is on the way there is for
  the members, and nobody hears that the Academy has said no."""
  if not person.is_coming:
    return hears_of(person.worker)
  if diplomas.known(person.paper, datetime.utcnow()) == diplomas.NO:
    return False
  return sees_names() or is_me(person.worker)


@app.template_global('worker_on')
def worker_on(job):
  """The account of whoever has the job, for their photo and their page, or None. That a
  member is wanted is for the members only, like the name of anybody who hasn't signed;
  whoever is in the list already is there for whoever hears of them."""
  if not job.worker or not job.is_open:
    return job.worker
  knows = hears_of(job.worker) if job.worker.outsider else sees_names()
  return job.worker if knows else None


@app.template_global('name_on')
def name_on(job, short=False):
  """What the pages call whoever has the job. short: where there is no room."""
  worker_db = worker_on(job)
  if worker_db:
    return worker_db.nickname
  if sees_names():
    return job.db.name or _('Ζητείται')  # once they could hire without one
  return _('Μυστικό') if short else _('Μυστικές διαπραγματεύσεις')


app.jinja_env.globals['flag_of'] = teams.flag_of


###############################################################################
# The staff and the boxes
###############################################################################
def whose_team():
  """The member whose team the page is about: for an admin it can be somebody else's."""
  me = auth.current_user_db()
  username = flask.request.args.get('of')
  if username and me and me.admin:
    user_db = model.User.get_by('username', username)
    if not user_db or user_db.outsider:
      flask.abort(404)
    return user_db
  return me if teams.can_hire(me) else None


def seats_of(jobs, sport):
  """The box of a member in a sport, with these jobs: [(role, whoever has it)]. Whoever has
  one that isn't offered any more gets a seat of their own."""
  here = [job for job in jobs if job.sport == sport and not job.is_over]
  roles = [teams.ROLE[key] for key in teams.SEATS[sport]] + [job.role for job in here]
  return [(role, [job for job in here if job.role == role]) for role in dict.fromkeys(roles)]


def boxes(jobs):
  """[(member, sport, their seats)] of everybody with somebody in their box: whoever plays
  the Finals first (camps.py), and then the fullest."""
  _finals, ids = camps.field()
  found = {}
  for job in jobs:
    if not job.is_over:
      found.setdefault((job.user.key, job.sport), []).append(job)

  def order(box):
    plays = box[0].sport == clubs.TENNIS and box[0].user.key.id() in ids
    return not plays, -sum(job.is_on for job in box), -len(box)

  ordered = sorted(found.values(), key=order)
  return [(box[0].user, box[0].sport, seats_of(box, box[0].sport)) for box in ordered]


def stand_of(person, owner_db, mine):
  """What there is between somebody of the staff and a member who can hire: 'in', 'asked',
  'agreed' for whoever has said yes and waits for the diploma, 'busy' for whoever is in talks
  with somebody else before they have signed anything, 'not_yet' for whoever nobody can hire
  without a diploma, or 'free'. None when it is the same person. mine: the jobs of that
  member."""
  if person.offer:
    if not person.offer.user:
      return 'not_yet' if person.is_coming else 'free'
    return 'asked' if person.offer.user.key == owner_db.key else 'busy'
  if person.worker.key == owner_db.key:
    return None
  theirs = [job for job in mine if job.worker and job.worker.key == person.worker.key]
  if any(job.is_on for job in theirs):
    return 'in'
  if any(job.is_agreed for job in theirs):
    return 'agreed'
  if any(job.is_open for job in theirs):
    return 'asked'
  return 'not_yet' if diplomas.lacks(person.worker) else 'free'


def alike(role):
  """Whoever can take the seat of a coach is any coach. For the rest it is the same role."""
  return teams.COACHES if role in teams.COACHES else (role,)


def keys_in(mine, sport):
  """The keys of whoever is in a box already, or is asked to be."""
  return {job.worker.key for job in mine if job.worker and job.sport == sport and not job.is_over}


def crew_for(owner_db, sport, role, mine, jobs):
  """The members who can take a seat, as teams.Person, the likeliest first: whoever does
  this for somebody else already, then those who do the sport themselves, in tennis by
  their ranking, and then the rest by name. jobs: those of everybody."""
  taken = keys_in(mine, sport) | {owner_db.key}
  does_it = {
    job.worker.key
    for job in jobs
    if job.is_on and job.sport == sport and job.role.key in alike(role)
  }

  def order(user_db):
    plays = sport in user_db.club_tags_keys()
    place = user_db.place if plays and sport == clubs.TENNIS else None
    name = greek.latin(user_db.nickname)
    return user_db.key not in does_it, not plays, place or config.MAX_PLAYERS, name

  found = sorted((one for one in teams.crew() if one.key not in taken), key=order)
  return [teams.Person(sport, role, [], user_db) for user_db in found]


def fit_for(people, sport, role, mine):
  """Whoever of the staff can take a seat, from any sport. Those of this one come first,
  and the members have a place of their own (crew_for)."""
  taken = keys_in(mine, sport)
  found = [
    person
    for person in people
    if person.role.key in alike(role)
    and not (person.worker and (person.worker.key in taken or not person.worker.outsider))
    and not (person.offer and person.offer.user)
    and not (person.is_coming or (person.worker and diplomas.lacks(person.worker)))
  ]
  return sorted(found, key=lambda person: (person.sport != sport, person.role.key != role))


def record_of(job):
  return results(job).get('record')


COMING = 'Χωρίς δίπλωμα ακόμα'


def staff(jobs):
  """The list as the pages have it: [(title, people)]. The coaches go by their ranking, the
  members before the rest where there is none, and whoever hasn't signed anything yet is there
  for the members alone, and for themselves. At the end come those who aren't in it yet."""
  people = [person for person in teams.staff(jobs) if hears_of_person(person)]
  places = teams.ranking(people, record_of)
  for person in people:
    key = person.worker.key if person.worker else None
    person.place, person.record = places.get(key, (None, None))

  def order(person):
    is_ours = bool(person.worker) and not person.worker.outsider
    place = person.place or len(people) + 1
    return bool(person.offer), place, not is_ours, -len(person.players), person.name

  found = [
    (title, sorted((one for one in people if one.role.key in roles), key=order))
    for title, roles in teams.GROUPS
  ]
  # In the same order there: who does what still says the most.
  coming = [person for _title, some in found for person in some if person.is_coming]
  found = [(title, [one for one in some if not one.is_coming]) for title, some in found]
  return [*found, (COMING, coming)] if coming else found


def box_of(owner_db, jobs, people, only=None):
  """The box of a member and what there is to do about the seat they tapped, for
  bit/box.html and bit/box_panel.html. jobs: everybody's. people: the staff. only: the one
  sport that the page is about."""
  now, args = datetime.utcnow(), flask.request.args
  can_hire = teams.can_hire(owner_db)
  mine = [job for job in jobs if owner_db and job.user.key == owner_db.key]
  # An empty seat, or that of somebody who has signed.
  sport, _dash, role = args.get('seat', '').partition('-')
  is_empty = can_hire and role in teams.SEATS.get(sport, ()) and only in (None, sport)
  picked = next((job for job in mine if job.ref == args.get('job') and not job.is_open), None)
  refusals = teams.refusals(owner_db, now) if owner_db else []
  if not is_empty:
    sport, role = picked.sport if picked else args.get('sport'), ''
  if only:
    sport, sports = only, [only]
  else:
    theirs = {job.sport for job in mine + refusals} | {sport}
    theirs |= set(owner_db.club_tags_keys()) if owner_db else set()
    # Whoever teaches the snow in the Academy sits in the box of its owner (control/academy.py).
    theirs |= {clubs.SNOW} if owner_db and academy.manages(owner_db) else set()
    sports = [key for key in teams.SPORTS if key in theirs] or list(teams.SPORTS)
    sport = sport if sport in sports else sports[0]
  crew = crew_for(owner_db, sport, role, mine, jobs) if role else []
  fits = fit_for(people, sport, role, mine) if role else []
  # Whoever has no diploma yet can be wanted too, but comes second.
  others = [person for person in crew if diplomas.lacks(person.worker)]
  crew = [person for person in crew if person not in others]
  is_mine = bool(owner_db) and owner_db.key == auth.current_user_key()
  return {
    'owner_db': owner_db,
    'is_mine': is_mine,
    'of': owner_db.username if owner_db and not is_mine else None,
    'at': box_at(),
    'own_url': lambda **more: own_url(owner_db, **more),
    'can_hire': can_hire,
    'mine': mine,
    'sports': sports,
    'sport': sport,
    'seats': seats_of(mine, sport),
    'role': teams.ROLE.get(role),
    'ideas': ideas_for(owner_db, role, crew, fits) if role and sport == clubs.TENNIS else [],
    'crew': crew,
    'others': others,
    'faces': FACES,
    'fits': fits,
    'picked': picked,
    'former': [job for job in mine if job.is_over and job.sport == sport],
    'refusals': [job for job in refusals if job.sport == sport],
    'applicants': applicants(owner_db) if owner_db and sport == clubs.TENNIS else [],
    'typed': flask.session.pop(TYPED, None) or {},
    'today': local_date(now),
    **choices(),
  }


def ideas_for(owner_db, role, crew, fits):
  """Who to suggest for a seat in tennis, and why (scout.py)."""
  met = {rival.key: rival for rival in tennis_profile.rivals(played_matches(owner_db))}
  return scout.for_seat(role, crew, fits, met)


def applicants(owner_db):
  """Whoever asks for a seat, for the player and whoever decides for them."""
  me = auth.current_user_db()
  if not me or not (me.admin or me.key == owner_db.key):
    return []
  return teams.applicants(owner_db)


@app.route('/teams/')
def team_list():
  everything = teams.everything()
  jobs = [job for job in everything if job.user]
  worker_dbs = {job.worker.key: job.worker for job in jobs if job.is_on}
  groups = staff(everything)
  people = [person for _title, some in groups for person in some]
  owner_db = whose_team()
  box = box_of(owner_db, jobs, people)
  mine = box['mine']
  return flask.render_template(
    'teams/teams.html',
    html_class='teams-page',
    title='Ομάδες',
    description=_('Όλοι όσοι είναι πίσω από τους παίχτες μας, από όλο τον κόσμο.'),
    og_image=flask.url_for('og_teams', v=len(worker_dbs)),
    worker_dbs=list(worker_dbs.values()),
    groups=groups,
    boxes=boxes(job for job in jobs if job not in mine),  # theirs is on top
    past=[job for job in jobs if job.is_over and job not in mine],
    stand_of=(lambda person: stand_of(person, owner_db, mine)) if box['can_hire'] else None,
    can_join=can_join(),
    link=util.site_root() + teams.BOX,
    takes=to_take(jobs),
    first=paper_first(),
    **box,
  )


def choices():
  """What the forms about somebody new have to choose from."""
  return {
    'all_sports': teams.SPORTS,
    'roles': {sport: [teams.ROLE[key] for key in keys] for sport, keys in teams.SEATS.items()},
    'longest': teams.LONGEST,
    'flags': flags.choices(),
    'home': HOME,
    'tap': TeamTapForm(),
  }


@app.template_global('wanted_line')
def wanted_line(role):
  """What the ad for an empty seat says today."""
  return teams.of_today(teams.WANTED, role.key)


###############################################################################
# Into the list, and from there into a box
###############################################################################
def typed_who(back_as, owner_db=None, **more):
  """(the name, the country and the email of somebody new, their account if they are here
  already), for the team of a member or, with none, for the list. (None, None) when they
  can't be: the page comes back with what they typed and what is wrong with it."""
  tapped_or_400()
  form, me = WhoForm(), auth.current_user_db()
  if form.validate():
    name, country, there_db = form.name.data[: teams.LONGEST], form.country.data, form.account_db
    # Whose an email is, only an admin learns. For the rest they are somebody new, who finds
    # the contract by it (teams.waiting_for).
    if there_db and form.by_email and owner_db and not (me.admin or there_db.key == me.key):
      there_db = None
    return {'name': name, 'country': country, 'email': form.email.data or ''}, there_db
  typed = {'name': form.name.data, 'country': form.country.data, 'email': form.email.data}
  error = str(next(iter(form.errors.values()))[0])
  flask.session[TYPED] = {'ref': back_as, 'error': error, **typed, **more}
  return None, None


def typed_work():
  """(the sport, the role) they tapped."""
  form = flask.request.form
  sport = form.get('sport')
  role = form.get('role') or form.get('role-%s' % sport)
  if role not in teams.SEATS.get(sport, ()):
    flask.abort(400)
  return sport, role


def refused(there_db, owner_db):
  """Whether somebody who is here already can't be hired by this member, or added to the
  list for None. The next page says why."""
  if owner_db:
    text = _('Κανείς δεν προσλαμβάνει τον εαυτό του.') if there_db.key == owner_db.key else ''
  elif there_db.outsider or diplomas.number_of(there_db):
    text = _('Είναι ήδη στη λίστα.')
  elif diplomas.needed():  # a member without a diploma signs for one like everybody
    has_signed = diplomas.state(diplomas.of(there_db)) == diplomas.WAITS
    text = _('Έχει ήδη υπογράψει. Λείπει μόνο η υπογραφή της Academy.') if has_signed else ''
  else:
    text = _('Τα μέλη τα βρίσκεις πρώτα πρώτα σε κάθε θέση.')
  if text:
    flask.flash(text, category='info')
  return bool(text)


def tapped_db(tapped):
  """The account of whoever they tapped (teams.Person.id), None when it is no account's."""
  if not tapped.startswith(teams.SIGNED):
    return None
  worker_id = tapped[len(teams.SIGNED) :]
  worker_db = model.User.get_by_id(int(worker_id)) if worker_id.isdigit() else None
  if not worker_db or not worker_db.active or worker_db.in_lobby:
    flask.abort(404)
  return worker_db


@app.route('/teams/add/', methods=['POST'])
@auth.login_required
def team_add():
  """Somebody new in the list, for everybody to hire, or another member who signs for the
  diploma. From the desk of its owner it is for the Academy's own team (house_add)."""
  tapped_or_400()
  me = auth.current_user_db()
  if not teams.can_hire(me):
    flask.abort(403)
  for_house = box_at() == ACADEMY and diplomas.signs(me)
  sport, role = typed_work()
  who, there_db = {}, tapped_db(flask.request.form.get('person', ''))
  if not there_db:
    who, there_db = typed_who('staff', me if for_house else None, sport=sport, role=role)
    if who is None:
      return flask.redirect(own_url(None))
  if for_house:
    return house_add(me, sport, role, who, there_db)
  if there_db and refused(there_db, None):
    if there_db.outsider or diplomas.needed():
      return flask.redirect(own_url(None))
    return flask.redirect(own_url(me, seat='%s-%s' % (sport, role)))
  if there_db:
    if there_db.key == me.key:
      return flask.redirect(diplomas.address(me))
    who = {'worker_key': there_db.key}
  waiting = teams.waiting_for(who.get('email'), there_db)
  offer = next((job for job in waiting if job.db.by_key), None)
  if offer:
    flask.flash(_('Είναι ήδη στη λίστα.'), category='info')
    return flask.redirect(edit_url(offer) or own_url(None))
  contract_db = teams.add(me, sport, role, who, datetime.utcnow())
  return flask.redirect(contract_url(contract_db.key.id()))


def house_add(me, sport, role, who, there_db):
  """The owner of the Academy wants them for its own team, whoever else they work for."""
  if there_db and there_db.key == me.key:
    flask.flash(_('Κανείς δεν προσλαμβάνει τον εαυτό του.'), category='info')
    return flask.redirect(own_url(None))
  jobs = teams.everything()
  if there_db and any(job.worker.key == there_db.key for job in teams.house(jobs)):
    flask.flash(_('Είναι ήδη στην ομάδα της Academy.'), category='info')
    return flask.redirect(own_url(None))
  waiting = teams.waiting_for(who.get('email'), there_db)
  offer = next((job for job in waiting if job.db.for_academy), None)
  if offer:
    flask.flash(_('Έχει ήδη συμβόλαιο της Academy. Λείπει η υπογραφή.'), category='info')
    return flask.redirect(contract_url(offer.ref))
  if there_db:
    who = {'worker_key': there_db.key}
  contract_db = teams.add_to_house(me, sport, role, who, datetime.utcnow())
  return flask.redirect(contract_url(contract_db.key.id()))


def seat_in(mine, sport, role):
  """(the sport, the role) of the seat they had tapped, or else of the one that is there
  for somebody who does this."""
  if flask.request.form.get('sport'):
    return typed_work()
  return sport, teams.seat_for(mine, sport, role)


@app.route('/teams/hire/', methods=['POST'])
@auth.login_required
def team_hire():
  """Whoever they tapped, a member or somebody in the list, or somebody new, into a seat
  of the box. With no seat, as on somebody's own page, it is the one for what they do."""
  tapped_or_400()
  owner_db = whose_team()
  if not teams.can_hire(owner_db):
    flask.abort(403)
  mine, now = teams.of_member(owner_db), datetime.utcnow()
  tapped = flask.request.form.get('person', '')
  if not tapped:
    sport, role = typed_work()
    who, worker_db = typed_who('seat', owner_db, sport=sport, role=role)
    if not who:
      return flask.redirect(own_url(owner_db, seat='%s-%s' % (sport, role)))
    if not worker_db:
      contract_db = teams.ask(owner_db, sport, role, who, now)
      return flask.redirect(contract_url(contract_db.key.id()))
  elif tapped.startswith(teams.SIGNED):
    worker_db = tapped_db(tapped)
  else:
    contract_db = teams.by_ref(tapped)
    if contract_db and contract_db.by_key and not contract_db.for_academy:
      sport, role = seat_in(mine, contract_db.sport, contract_db.role)
      if teams.claim(tapped, owner_db, sport, role, now):
        return flask.redirect(contract_url(tapped))
    flask.flash(_('Πρόλαβε άλλος.'), category='info')
    return flask.redirect(own_url(None))

  sport, role = seat_in(mine, *teams.work_of(worker_db))
  if not refused(worker_db, owner_db) and worker_db.key not in keys_in(mine, sport):
    contract_db = teams.ask(owner_db, sport, role, {'worker_key': worker_db.key}, now)
    if contract_db.periods or contract_db.agreed:  # they had asked first
      say_yes_to(contract_db, worker_db)
    else:
      ref = contract_db.key.id()
      undo_url = flask.url_for('team_step', ref=ref, step='remove', at=box_at())
      text = _('Το συμβόλαιο έφυγε. Τώρα το σκέφτεται: {name}', name=worker_db.nickname)
      if diplomas.lacks(worker_db):
        text = _(
          'Το συμβόλαιο έφυγε: {name}. Μετά υπογράφει και η Academy.', name=worker_db.nickname
        )
      util.flash_undo(text, _('Αναίρεση'), undo_url)
  return flask.redirect(own_url(owner_db, sport=sport))


def say_yes_to(contract_db, worker_db):
  """The player said yes to somebody who had asked for the seat."""
  if teams.is_agreed(contract_db):
    text = _('Είπες ναι. Λείπει το δίπλωμα της Academy: {name}', name=worker_db.nickname)
    return flask.flash(text, category='info')
  return flask.flash(_('Στο box: {name}', name=worker_db.nickname), category='success')


###############################################################################
# What the member decides about each one
###############################################################################
def member_of(contract_db):
  return contract_db.user_key.get() if contract_db.user_key else None


def decided_or_404(ref):
  """(the contract, its member or None), for whoever decides about it. Also of one that
  was only just taken off, for the undo."""
  contract_db = model.Contract.get_by_id(ref)
  if not contract_db or teams.is_application(contract_db):
    flask.abort(404)
  if not teams.decides(auth.current_user_db(), contract_db):
    flask.abort(404)
  owner_db = member_of(contract_db)
  if contract_db.user_key and not owner_db:
    flask.abort(404)
  if contract_db.for_academy:
    flask.g.box_at = ACADEMY  # whichever page they come from
  return contract_db, owner_db


def to_text(periods):
  return [[one.since.isoformat(), one.until.isoformat() if one.until else ''] for one in periods]


def to_day(text):
  try:
    return date.fromisoformat(text) if text else None
  except ValueError:
    raise ValueError('Έλεγξε την ημερομηνία.') from None


def to_periods(rows, today):
  return teams.checked([(to_day(since), to_day(until)) for since, until in rows], today)


def with_undo(text, contract_db):
  """Says what just happened, next to the one tap that puts back what was there."""
  ref = contract_db.key.id()
  flask.session[UNDO] = [ref, to_text(contract_db.periods)]
  undo_url = flask.url_for('team_step', ref=ref, step='undo', at=box_at())
  util.flash_undo(text, _('Αναίρεση'), undo_url)


@app.route('/teams/<ref>/<any(end, back, remove, undo):step>/', methods=['POST'])
@auth.login_required
def team_step(ref, step):
  tapped_or_400()
  before_db, owner_db = decided_or_404(ref)
  now = datetime.utcnow()
  if step == 'undo':
    saved_ref, rows = flask.session.pop(UNDO, None) or ('', [])
    if saved_ref == ref:
      if before_db.gone:
        teams.take_off(ref, off=False)
      elif rows:
        teams.set_days(ref, to_periods(rows, local_date(now)), now)
  elif step == 'end':
    if teams.let_go(ref, now):
      with_undo(_('Χωρίζουμε σαν φίλοι.'), before_db)
  elif step == 'back':
    if teams.bring_back(ref, now):
      with_undo(_('Πίσω στην ομάδα.'), before_db)
  elif teams.release(ref, now):
    flask.flash(_('Πίσω στη λίστα.'), category='success')
  elif not before_db.gone:
    teams.take_off(ref)
    signed = bool(before_db.periods)
    with_undo(_('Βγήκε από την ομάδα.') if signed else _('Το συμβόλαιο σκίστηκε.'), before_db)
  return flask.redirect(own_url(owner_db, sport=before_db.sport))


@app.route('/teams/<ref>/days/', methods=['POST'])
@auth.login_required
def team_days(ref):
  """When somebody was hired and when they left, as far back as it goes. A period with
  no days in it is one to forget."""
  tapped_or_400()
  before_db, owner_db = decided_or_404(ref)
  form, now = flask.request.form, datetime.utcnow()
  rows = zip(form.getlist('since'), form.getlist('until'))
  rows = [[since[:10], until[:10]] for since, until in rows if since or until][:MOST_PERIODS]
  try:
    periods = to_periods(rows, local_date(now))
  except ValueError as error:
    # The page comes back with what they typed and what is wrong with it.
    flask.session[TYPED] = {'ref': ref, 'rows': rows, 'error': str(error)}
    return flask.redirect(own_url(owner_db, job=ref))
  if periods != before_db.periods and teams.set_days(ref, periods, now):
    with_undo(_('Οι μέρες άλλαξαν.'), before_db)
  return flask.redirect(own_url(owner_db, sport=before_db.sport))


@app.route('/teams/<ref>/who/', methods=['POST'])
@auth.login_required
def team_who(ref):
  """A letter was wrong, or they are here already and it is for their account."""
  contract_db, owner_db = decided_or_404(ref)
  if not teams.knows(auth.current_user_db(), contract_db):
    flask.abort(404)
  who, there_db = typed_who(ref, owner_db)
  if there_db:
    is_ok = contract_db.for_academy or not refused(there_db, owner_db)
    who = {'worker_key': there_db.key} if is_ok else None
  if who:
    teams.set_who(ref, who, datetime.utcnow())
  return flask.redirect(contract_url(ref))


###############################################################################
# The other way round: whoever works for a player, or wants to
###############################################################################
def works_for(user_db, jobs):
  """What there is between whoever is signed in and the box of a player: (whether they can
  ask for a seat, the job they have there, are wanted for, or have asked for). jobs: the
  player's own. Nobody asks without the diploma (paper_first)."""
  me = auth.account_db()
  if not me or not teams.can_work(me, user_db):
    return False, None
  theirs = [job for job in jobs if job.worker and job.worker.key == me.key]
  theirs += [
    job for job in teams.applications(me, datetime.utcnow()) if job.user.key == user_db.key
  ]
  job = next((one for one in theirs if one.sport == clubs.TENNIS and not one.is_over), None)
  return not job and not diplomas.lacks(me), job


def paper_first(user_db=None):
  """The address of their paper of the Academy, for whoever could ask for a seat if they had
  the diploma, in the box of this player or in any. None for everybody else."""
  me = auth.account_db()
  if not me or not diplomas.lacks(me):
    return None
  could = teams.can_work(me, user_db) if user_db else me.outsider or teams.can_hire(me)
  return diplomas.address(me) if could else None


def can_ask():
  """Whoever is signed in and could sit in somebody's box, or None."""
  me = auth.account_db()
  is_ours = bool(me) and (me.outsider or teams.can_hire(me))
  return me if is_ours and not diplomas.lacks(me) else None


def of_them(worker_db, jobs):
  """Those that somebody has, had, or has said yes to, out of everybody's."""
  theirs = [job for job in jobs if job.worker and job.worker.key == worker_db.key]
  return [job for job in theirs if job.is_agreed or not job.is_open]


def to_take(jobs):
  """[scout.Idea] of the players that whoever is signed in can ask for, the ones who need
  them the most first. jobs: everybody's."""
  me = can_ask()
  if not me:
    return []
  does = teams.person_of(me, of_them(me, jobs), diplomas.of(me)).role.key
  jobs = [job for job in jobs if job.sport == clubs.TENNIS and not job.is_over]
  theirs = [job for job in jobs if job.worker and job.worker.key == me.key]
  taken = {job.user.key for job in theirs + teams.applications(me, datetime.utcnow())}
  free = [db for db in model.User.players() if db.key not in taken and teams.can_work(me, db)]
  return ideas_of(free, jobs, for_coach=does in teams.COACHES)


def ideas_of(player_dbs, jobs, **how):
  """The same, of these players for anybody. jobs: everybody's in tennis."""
  _finals, ids = camps.field()
  on = [job for job in jobs if job.is_on]
  return scout.for_worker(player_dbs, on, local_date(datetime.utcnow()), ids, **how)


def way_back():
  """What says where a tap comes back to, for the one that undoes it."""
  return {key: flask.request.args.get(key) for key in ('at', 'next')}


def back_to_work(user_db):
  """The page that whoever works for a player was on (?next=, or ?at=): their own ('me'),
  the teams ('teams'), the ads ('box', control/box.py), or else that of the player. user_db: None
  for whoever works for the Academy."""
  if flask.request.args.get('next'):
    return util.get_next_url()
  at = flask.request.args.get('at')
  if not user_db:
    return flask.url_for('academy_team' if academy_store.branch() else 'team_list')
  if at == 'teams':
    return flask.url_for('team_list', _anchor='take')
  if at == 'box':
    return teams.BOX
  if at == 'me':
    return teams.home_of(auth.account_db())
  return flask.url_for('player_profile', username=user_db.username, _anchor='box')


@app.route('/teams/apply/', methods=['POST'])
@auth.account_required
def team_apply():
  """They ask for a seat in the box of a player: the one that they tapped, or with none
  the one for what they do."""
  tapped_or_400()
  me, form, now = auth.account_db(), flask.request.form, datetime.utcnow()
  user_db = model.User.get_by('username', form.get('player', ''))
  if not user_db or not teams.can_work(me, user_db):
    flask.abort(404)
  if diplomas.lacks(me):
    flask.flash(_('Πρώτα το δίπλωμα της Academy.'), category='info')
    return flask.redirect(diplomas.address(me))
  mine, role = teams.of_member(user_db), form.get('role')
  if role not in teams.SEATS[clubs.TENNIS]:
    _sport, does = teams.work_of(me)
    role = teams.seat_for(mine, clubs.TENNIS, does)
  is_free, job = works_for(user_db, mine)
  contract_db = teams.apply(me, user_db, role, now) if is_free or job.is_open else None
  if contract_db and teams.state(contract_db) == teams.ON:  # they were wanted already
    flask.flash(_('Στο box: {name}', name=me.nickname), category='success')
  elif contract_db:
    ref = contract_db.key.id()
    undo_url = flask.url_for('team_work', ref=ref, step='withdraw', **way_back())
    text = _('Το αίτημα έφυγε. Τώρα το σκέφτεται: {name}', name=user_db.nickname)
    util.flash_undo(text, _('Αναίρεση'), undo_url)
  return flask.redirect(back_to_work(user_db))


@app.route('/teams/<ref>/<any(leave, stay, withdraw):step>/', methods=['POST'])
@auth.account_required
def team_work(ref, step):
  """Whoever is in a box leaves it, or stays after all until the player has heard, and
  whoever has asked for a seat takes it back."""
  tapped_or_400()
  contract_db, me = teams.by_ref(ref), auth.account_db()
  user_db = member_of(contract_db) if contract_db else None
  is_job = bool(user_db) or bool(contract_db and contract_db.for_academy)
  if not is_job or contract_db.worker_key != me.key:
    flask.abort(404)
  now = datetime.utcnow()
  if step == 'withdraw':
    if teams.is_application(contract_db):
      teams.take_off(ref)
  elif step == 'leave':
    gone_db = teams.leave(ref, now)
    if gone_db:
      flask.session[WENT] = [ref, gone_db.changed.isoformat()]
      at = flask.request.args.get('at')
      undo_url = flask.url_for('team_work', ref=ref, step='stay', at=at)
      util.flash_undo(_('Χωρίζουμε σαν φίλοι.'), _('Αναίρεση'), undo_url)
  # Only what they did themselves, and nobody has touched since.
  elif flask.session.pop(WENT, None) == [ref, contract_db.changed.isoformat()]:
    if teams.can_stay(contract_db, now):
      teams.bring_back(ref, now)
  return flask.redirect(back_to_work(user_db))


@app.route('/teams/<ref>/<any(yes, no, again):said>/', methods=['POST'])
@auth.login_required
def team_answer(ref, said):
  """What the player says to whoever asks for a seat, or on second thoughts not yet."""
  tapped_or_400()
  contract_db, me = teams.by_ref(ref), auth.current_user_db()
  if not contract_db or not contract_db.applied:
    flask.abort(404)
  owner_db, worker_db = member_of(contract_db), contract_db.worker_key.get()
  if not owner_db or not worker_db or not (me.admin or me.key == owner_db.key):
    flask.abort(404)
  now, back = datetime.utcnow(), way_back()
  if not teams.is_application(contract_db):
    pass  # a second tap, or from another phone
  elif said == 'yes':
    accepted = teams.accept(ref, now)
    if accepted:
      say_yes_to(accepted, worker_db)
  elif said == 'no':
    if teams.say_no(ref, now):
      undo_url = flask.url_for('team_answer', ref=ref, said='again', **back)
      util.flash_undo(_('Είπες όχι: {name}', name=worker_db.nickname), _('Αναίρεση'), undo_url)
  else:
    teams.take_back_no(ref, now)
  if back['next']:
    return flask.redirect(util.get_next_url())
  if back['at'] == 'page':
    page = flask.url_for('player_profile', username=owner_db.username, _anchor='box')
    return flask.redirect(page)
  return flask.redirect(own_url(owner_db, sport=clubs.TENNIS))


###############################################################################
# The contract
###############################################################################
def speak(contract_db):
  """In the language of whoever opens it for the first time: that of their phone, or
  English. The preview in a chat, which speaks none, has the one of whoever sends it."""
  if auth.account_db() or i18n.cookie_lang():
    return
  accepted = flask.request.accept_languages
  sender_key = contract_db.user_key or contract_db.by_key
  sender_db = sender_key.get() if sender_key else None
  sender = sender_db.lang if sender_db else ''
  lang = accepted.best_match(i18n.LANGUAGES, 'en') if accepted else sender
  flask.g.lang = lang if lang in i18n.LANGUAGES else 'en'


def scene_of(contract_db, now):
  """What the contract is to whoever opens it. That it is for them comes first, as an admin
  decides about all of them."""
  me, account_db = auth.current_user_db(), auth.account_db()
  wanted_db = teams.wanted_db(contract_db) if account_db else None
  is_theirs = bool(wanted_db) and wanted_db.key == account_db.key
  real = teams.state(contract_db)
  if real == teams.ON or teams.is_agreed(contract_db):
    if is_theirs:
      # For the list it is their half of the paper.
      is_in = real == teams.ON and (contract_db.user_key or not diplomas.lacks(account_db))
      return 'signed' if is_in else 'agreed'
    if teams.decides(me, contract_db):
      return 'hired'
    return 'over' if account_db else 'taken'
  if real == teams.LEFT:
    return 'over'
  if real == teams.NO and flask.session.get(SAID_NO) == contract_db.key.id():
    return 'no'
  if teams.known(contract_db, now) == teams.NO:
    return 'refused' if teams.decides(me, contract_db) else 'over'
  if not is_theirs and teams.decides(me, contract_db):
    return 'mine'
  if not account_db or teams.can_sign(account_db, contract_db):
    return 'ask'
  return 'over' if contract_db.worker_key else 'member'


def signed_on(contract_db):
  """The day that whoever was hired signed, None before that."""
  if contract_db.periods:
    return contract_db.periods[-1].since
  return local_date(contract_db.agreed) if contract_db.agreed else None


@app.template_global('sees_paper')
def sees_paper(worker_db):
  """Whether whoever is looking may open the paper that somebody has with the Academy
  (control/diplomas.py): everybody once it is a diploma, and until then the two who sign it and
  the admins."""
  me = auth.current_user_db()
  if not diplomas.needed():
    return False
  if not diplomas.lacks(worker_db) or is_me(worker_db):
    return True
  return bool(me) and (me.admin or diplomas.signs(me))


@app.route('/teams/contract/<ref>/')
def contract(ref):
  contract_db = teams.on_paper(ref)
  if contract_db:
    speak(contract_db)
  owner_db = member_of(contract_db) if contract_db else None
  if not contract_db or (contract_db.user_key and not (owner_db and owner_db.active)):
    return paper('over'), 404
  now = datetime.utcnow()
  worker_db = contract_db.worker_key.get() if contract_db.worker_key else None
  scene = scene_of(contract_db, now)
  if scene in ('signed', 'agreed', 'hired') and not owner_db and sees_paper(worker_db):
    if contract_db.for_academy and not diplomas.lacks(worker_db):
      return flask.redirect(flask.url_for('academy_team'))
    return flask.redirect(diplomas.address(worker_db))
  hand_db = signs_as() if scene == 'ask' else None
  typed = flask.session.pop(TYPED, None) or {}
  here = flask.request.headers.get('X-Appengine-Country')
  lacks = diplomas.lacks(hand_db or worker_db)
  boss_db = diplomas.owner() if lacks or contract_db.for_academy else None
  is_by_boss = bool(boss_db) and boss_db.key in (contract_db.user_key, contract_db.by_key)
  return paper(
    scene,
    job=teams.Job(contract_db, owner_db, worker_db),
    # Whoever owns the Academy, when it has to sign as well, and the day that it did: what they
    # send themselves has their signature on it.
    boss=boss_db,
    boss_day=local_date(contract_db.created) if is_by_boss else None,
    is_academy=bool(boss_db) and not owner_db,
    lacks=lacks,
    house_terms=teams.HOUSE_TERMS,
    signed_day=signed_on(contract_db),
    # Whoever reads it and can sign with the account they have.
    hand_db=hand_db,
    is_second=is_second(hand_db or worker_db),
    knows=teams.knows(auth.current_user_db(), contract_db),
    added_by=contract_db.by_key.get() if contract_db.by_key else None,
    link=util.site_root() + teams.address(ref),
    back_url=own_url(owner_db, sport=contract_db.sport),
    at=box_at(),
    typed=typed if typed.get('ref') == ref else {},
    # The one they are asked for when the member didn't know.
    flag=contract_db.country or flags.guess(here, HOME),
    is_known=auth.SIGNER in flask.session,
    # The no is theirs to take back until the member hears of it.
    undo_until=meetings.to_local(contract_db.changed + teams.QUIET)
    if scene == 'no' and not teams.no_is_out(contract_db, now)
    else None,
  )


@app.template_global()
def wants_you(job):
  """Whoever wants them: the member, or everybody, when it is for the list."""
  if job.user:
    return _('{name} σε θέλει στην ομάδα', name=job.user.nickname)
  if job.db.for_academy:
    return _('Η Poures Academy σε θέλει στην ομάδα της')
  return _('Σε θέλουμε στο επιτελείο')


def paper(scene, job=None, **more):
  """scene: 'mine' (whoever sends it), 'ask', 'signed', 'agreed' for as long as it waits for
  the Academy, 'no', or why there is nothing to sign: 'hired', 'refused', 'over', 'taken' for
  somebody with no account, who may well be the one that signed it, or 'member' for one that is
  only for the list."""
  picture = 'og_contract' if job else 'og_teams'
  return flask.render_template(
    'teams/contract.html',
    html_class='contract-page',
    title=_('Συμβόλαιο'),
    share_title=wants_you(job) if job else None,
    og_image=flask.url_for(picture, **({'ref': job.ref, 'l': i18n.get_lang()} if job else {})),
    description=_('Διάβασε τους όρους και υπόγραψε.'),
    scene=scene,
    job=job,
    longest=teams.LONGEST,
    flags=flags.choices(),
    tap=TeamTapForm(),
    **more,
  )


def is_second(worker_db):
  """Whether it is the second job of a member. None: somebody with no account."""
  return bool(worker_db) and not worker_db.outsider


def signs_as():
  """The account that whoever is here signs with: a member, or somebody of the staff. None
  for everybody else, who goes to Google for one."""
  account_db = auth.account_db()
  return None if not account_db or teams.looks_around(account_db) else account_db


def to_google(here):
  """For somebody with no account, who has said yes to something on this page and comes back
  to it."""
  signin = 'signin_google' if config.CONFIG_DB.has_google else 'signin_gae'
  return flask.redirect(flask.url_for(signin, next=here, remember='true'))


def for_visitor(ref):
  """The contract somebody answers, or None when it can't be answered from here any more:
  its page says why."""
  tapped_or_400()
  contract_db = teams.on_paper(ref)
  account_db = auth.account_db()
  if not contract_db or contract_db.agreed:
    return None
  if account_db and not teams.can_sign(account_db, contract_db):
    return None
  speak(contract_db)
  return contract_db


@app.route('/teams/contract/<ref>/yes/', methods=['POST'])
def contract_yes(ref):
  """They agree to it. A member has signed with that, and so has whoever is in a team
  already or came from the sign-in page. Anybody else goes to Google first, and comes back
  as signed (auth.outsider_sign_in)."""
  here = teams.address(ref)
  if not for_visitor(ref) or not teams.is_open(ref):
    return flask.redirect(here)
  account_db, signer = signs_as(), flask.session.get(auth.SIGNER)
  flag = flags.clean(flask.request.form.get('flag')) or HOME
  if account_db:
    teams.say_yes(ref, account_db)
    return flask.redirect(here)
  if signer:
    auth.sign_contract(ref, signer, flag, i18n.get_lang())
    return flask.redirect(here)
  flask.session[auth.SIGNS] = [ref, flag, i18n.get_lang()]
  return to_google(here)


@app.route('/teams/contract/<ref>/<any(no, again):said>/', methods=['POST'])
def contract_no(ref, said):
  """No, or on second thoughts not yet."""
  if for_visitor(ref):
    now = datetime.utcnow()
    if said == 'no':
      if teams.say_no(ref, now):
        flask.session[SAID_NO] = ref
    elif flask.session.get(SAID_NO) == ref and teams.take_back_no(ref, now):
      flask.session.pop(SAID_NO)
  return flask.redirect(teams.address(ref))


@app.route('/teams/contract/<ref>/qr.svg')
@auth.login_required
def contract_qr(ref):
  """For somebody who is standing right there."""
  decided_or_404(ref)
  out = io.BytesIO()
  segno.make(util.site_root() + teams.address(ref), error='m').save(
    out, kind='svg', scale=8, border=2, dark='#212529', light='#ffffff', xmldecl=False
  )
  response = flask.make_response(out.getvalue())
  response.headers['Content-Type'] = 'image/svg+xml'
  response.headers['Cache-Control'] = 'private, max-age=3600'
  return response


@app.route('/admin/cron/teams/')
@auth.cron_required
def admin_cron_teams():
  """Every morning (teams.daily): new personal records go to the teams of the runners and
  the riders, the contracts that came to nothing go for good, and whoever has the paper of the
  Academy to sign hears of it."""
  app.logger.info('cron.teams told=%d over=%d papers=%d', *teams.daily())
  return 'ok'


###############################################################################
# The page of somebody from outside
###############################################################################
@app.template_global('last_results')
def last_results(job):
  """How the last matches in the days of whoever has this job went, the newest first."""
  if job.sport != clubs.TENNIS:
    return []
  days = [
    one for one in played_matches(job.user) if one.date and teams.covers(job.periods, one.date)
  ]
  return [one.result for one in days[:LAST]]


def how_it_goes(jobs):
  """What the board says about these jobs of somebody (macro/team.html)."""
  return {
    'farewells': teams.farewells(jobs, local_date(datetime.utcnow())),
    'supported': [job for job in jobs if teams.supported([job], played_matches(job.user))],
  }


def found_or_404(outsider_db):
  """There is nobody there for whoever may not know of them."""
  if not outsider_db or not outsider_db.outsider or not outsider_db.active:
    flask.abort(404)
  if not hears_of(outsider_db):
    flask.abort(404)
  return outsider_db


def outsider_page(outsider_db):
  """The profile of somebody of the staff: what they do, for whom, and how it goes."""
  found_or_404(outsider_db)
  everything = teams.everything()
  people = teams.staff(everything)
  person = next(one for one in people if one.worker and one.worker.key == outsider_db.key)
  jobs = person.on + person.over
  place, record = teams.ranking(people, record_of).get(outsider_db.key, (None, None))
  member_db = auth.current_user_db()
  names = ', '.join(user_db.nickname for user_db in person.players)
  return flask.render_template(
    'teams/outsider.html',
    html_class='outsider-page',
    title=outsider_db.name,
    share_title=(
      '%s %s | %s' % (outsider_db.name, flags.emoji(outsider_db.country), config.BRAND_NAME)
    ),
    description=_('Στην ομάδα: {name}', name=names) if names else _(person.role.name),
    og_image=flask.url_for(
      'og_outsider',
      username=outsider_db.username,
      v='%s-%s-%d' % (outsider_db.country, outsider_db.photo or 0, len(person.on)),
    ),
    og_type='profile',
    user_db=outsider_db,
    is_me=is_me(outsider_db),
    person=person,
    career=outsider_db.career or model.Career(),
    nation=flags.NAMES.get(outsider_db.country),
    place=place,
    record=record or teams.total(filter(None, map(record_of, jobs))),
    since=min((one.since for job in jobs for one in job.periods), default=None),
    stand=stand_of(person, member_db, teams.of_member(member_db))
    if teams.can_hire(member_db)
    else None,
    tap=TeamTapForm(),
    **how_it_goes(jobs),
  )


@app.template_global('on_court')
def on_court():
  """{the id of whoever plays right now: where to watch it} (control/live.py)."""
  return importlib.import_module('control.live').on_court()


@app.template_global('works_there')
def works_there(job):
  """Whether whoever is signed in is the one who has this job."""
  me = auth.account_db()
  return bool(me and job.worker) and me.key == job.worker.key


###############################################################################
# What a chat shows of these pages
###############################################################################
def pinned(*user_dbs):
  """These people, as og_cards.contract_card() puts them on the paper, each with their
  flag."""
  photos = avatars.many(user_dbs)
  return [(photos.get(db.key.id()), db.nickname, teams.flag_of(db)) for db in user_dbs]


@app.route('/og/teams.jpg')
def og_teams():
  worker_dbs = {job.worker.key: job.worker for job in teams.everyone() if job.is_on}
  line = 'Όλοι όσοι είναι πίσω από τους παίχτες μας.'
  people = pinned(*worker_dbs.values())
  card = drawn(og_cards.contract_card, 'Ομάδες', 'Στο box', line, people, '', '', brand())
  return jpg(card, 3600)


@app.route('/og/outsider/<username>.jpg')
def og_outsider(username):
  outsider_db = found_or_404(model.User.get_by('username', username))
  person = teams.person_of(outsider_db, teams.of_worker(outsider_db), diplomas.of(outsider_db))
  names = ', '.join(user_db.nickname for user_db in person.players)
  card = drawn(
    og_cards.contract_card,
    outsider_db.name,
    '%s · %s' % (_(person.role.name), _(person.sport_name)),
    _('Στην ομάδα: {name}', name=names) if names else _('Στο επιτελείο'),
    pinned(outsider_db),
    outsider_db.nickname,
    outsider_db.name,
    brand(),
  )
  return jpg(card, 3600, private=not is_for_all(outsider_db))


@app.route('/og/teams/<ref>.jpg')
def og_contract(ref):
  """In the language that the page of it had (?l=)."""
  contract_db = teams.on_paper(ref)
  owner_db = member_of(contract_db) if contract_db else None
  if not contract_db or (contract_db.user_key and not (owner_db and owner_db.active)):
    flask.abort(404)
  lang = flask.request.args.get('l')
  if lang in i18n.LANGUAGES:
    flask.g.lang = lang
  job = teams.Job(contract_db, owner_db)
  card = drawn(
    og_cards.contract_card,
    wants_you(job),
    _('Συμβόλαιο'),
    '%s · %s' % (_(job.role.name), _(job.sport_name)),
    pinned(owner_db) if owner_db else [],
    owner_db.nickname if owner_db else '',
    '',
    brand(),
  )
  return jpg(card, 3600, private=True)
