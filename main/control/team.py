"""The pages of the teams (teams.py).

1. /teams/ has all of them, for everybody: the staff, with the coaches first, and who sits
   in the box of each member. Whoever can hire finds their own box on top, and under it
   what there is to do about the seat they tap: somebody to hire for an empty one
   (?seat=<sport>-<role>), or the days, parting and coming back (?job=<ref>). An admin
   opens somebody else's with ?of=<username>.
2. A contract has an address of its own. The member who sends it sees what the other one
   will, with the button that sends it. The other one reads the terms and signs with
   Google (auth.outsider_sign_in), and then hears what the notifications are for.
3. The page of somebody in a team has the same kind of address as a member's
   (control/player.py). They build it on /teams/details/, where an admin can do it for
   them."""

from datetime import date
from datetime import datetime
import io

import flask
import flask_wtf
import segno
import wtforms

import auth
import avatars
import clubs
import config
import flags
import google_contacts
import i18n
from i18n import gettext as _
import meetings
import model
import og_cards
from slam_store import local_date
import teams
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

MOST_PERIODS = 12
MOST_WORDS = 500  # in their best moments, in letters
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
  """Somebody new, for as much as the member knows."""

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

  def validate_email(self, field):
    for user_db in model.User.with_email(field.data):
      if user_db.active and not teams.can_be(user_db):
        raise wtforms.ValidationError('Αυτό είναι μέλους. Οι ομάδες έρχονται από έξω.')


class HirePicker(Picker, name='team'):
  """Whoever they want, out of their contacts: what WhoForm asks for."""

  @staticmethod
  def may_pick():
    return teams.can_hire(auth.current_user_db())

  def __init__(self):
    self.members = google_contacts.Members(model.User.members())

  def row(self, contact):
    user_db = self.members.called(contact)
    if user_db:  # the teams come from outside
      return Row({}, '@' + user_db.username)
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
def team(user_db):
  """The team of a member, for their page."""
  jobs, me = teams.of_member(user_db), auth.current_user_db()
  is_mine = bool(me) and me.key == user_db.key
  return {
    'jobs': [job for job in jobs if job.is_on],
    'open': [job for job in jobs if job.is_open],
    'supported': teams.supported(jobs, played_matches(user_db)) if jobs else None,
    'farewells': teams.farewells(jobs, local_date(datetime.utcnow())),
    'edit_url': own_url(user_db) if is_mine or (me and me.admin) else None,
    'can_start': is_mine and teams.can_hire(me),
  }


@app.template_global('teams_in')
def in_sport(sport):
  """Whoever is in a team in a club that is one of these sports."""
  return [job for job in teams.everyone() if job.is_on and job.sport == sport]


def own_url(user_db, **more):
  """Where the box of this member is put together, or the list, for nobody's. What a seat
  opens (seat, job) is under the box."""
  if not user_db:
    return flask.url_for('team_list', _anchor='staff')
  of = None if user_db.key == auth.current_user_key() else user_db.username
  anchor = 'seat' if more.keys() & {'seat', 'job'} else 'box'
  return flask.url_for('team_list', of=of, _anchor=anchor, **more)


@app.template_global('job_edit_url')
def edit_url(job):
  """Where whoever is looking decides about this one, None for who doesn't."""
  if not teams.decides(auth.current_user_db(), job.db):
    return None
  return teams.address(job.ref) if job.is_open else own_url(job.user, job=job.ref)


def sees_names():
  """Who may read what somebody typed about people who haven't signed yet: the members."""
  me = auth.current_user_db()
  return bool(me) and not me.in_lobby


@app.template_global('name_on')
def name_on(job, short=False):
  """What the pages call whoever hasn't signed yet. short: where there is no room."""
  if job.outsider:
    return job.outsider.nickname
  if sees_names():
    return job.db.name or _('Ζητείται')  # once they could hire without one
  return _('Μυστικό') if short else _('Μυστικές διαπραγματεύσεις')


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
  """[(member, sport, their seats)] of everybody with somebody in their box, the fullest
  first."""
  found = {}
  for job in jobs:
    if not job.is_over:
      found.setdefault((job.user.key, job.sport), []).append(job)
  fullest = sorted(found.values(), key=lambda box: (-sum(job.is_on for job in box), -len(box)))
  return [(box[0].user, box[0].sport_name, seats_of(box, box[0].sport)) for box in fullest]


def stand_of(person, owner_db, mine):
  """What there is between somebody of the staff and a member who can hire: 'in', 'asked',
  'busy' for whoever is in talks with somebody else before they have signed anything, or
  'free'. mine: the jobs of that member."""
  if person.offer:
    if not person.offer.user:
      return 'free'
    return 'asked' if person.offer.user.key == owner_db.key else 'busy'
  theirs = [job for job in mine if job.outsider and job.outsider.key == person.outsider.key]
  if any(job.is_on for job in theirs):
    return 'in'
  return 'asked' if any(job.is_open for job in theirs) else 'free'


def fit_for(people, sport, role, mine):
  """Whoever of the staff can take a seat: any coach that of a coach, and for the rest
  whoever does the same, in any sport. Those of this one come first."""
  roles = teams.COACHES if role in teams.COACHES else (role,)
  here = {
    job.outsider.key for job in mine if job.outsider and job.sport == sport and not job.is_over
  }
  found = [
    person
    for person in people
    if person.role.key in roles
    and not (person.outsider and person.outsider.key in here)
    and not (person.offer and person.offer.user)
  ]
  return sorted(found, key=lambda person: (person.sport != sport, person.role.key != role))


def record_of(job):
  return results(job).get('record')


def staff(jobs):
  """The list as the pages have it: [(title, people)]. The coaches go by their ranking, and
  whoever hasn't signed is there for the members alone."""
  places = teams.ranking(jobs, record_of)
  people = [person for person in teams.staff(jobs) if person.outsider or sees_names()]
  for person in people:
    key = person.outsider.key if person.outsider else None
    person.place, person.record = places.get(key, (None, None))

  def order(person):
    return bool(person.offer), person.place or len(people) + 1, -len(person.players), person.name

  return [
    (title, sorted((one for one in people if one.role.key in roles), key=order))
    for title, roles in teams.GROUPS
  ]


@app.route('/teams/')
def team_list():
  now, args = datetime.utcnow(), flask.request.args
  everything = teams.everything()
  jobs = [job for job in everything if job.user]
  outsider_dbs = {job.outsider.key: job.outsider for job in jobs if job.is_on}
  groups = staff(everything)
  people = [person for _title, some in groups for person in some]
  owner_db = whose_team()
  can_hire = teams.can_hire(owner_db)
  mine = [job for job in jobs if owner_db and job.user.key == owner_db.key]

  # The seat they tapped: an empty one, or that of somebody who has signed.
  sport, _dash, role = args.get('seat', '').partition('-')
  is_empty = can_hire and role in teams.SEATS.get(sport, ())
  picked = next((job for job in mine if job.ref == args.get('job') and not job.is_open), None)
  refusals = teams.refusals(owner_db, now) if owner_db else []
  theirs = {*owner_db.club_tags_keys(), *(job.sport for job in mine + refusals)} if owner_db else ()
  if not is_empty:
    sport, role = picked.sport if picked else args.get('sport'), ''
  sports = [key for key in teams.SPORTS if key in theirs or key == sport] or list(teams.SPORTS)
  if sport not in teams.SPORTS:
    sport = sports[0]
  return flask.render_template(
    'teams/teams.html',
    html_class='teams-page',
    title='Ομάδες',
    description=_('Όλοι όσοι είναι πίσω από τους παίχτες μας, από όλο τον κόσμο.'),
    og_image=flask.url_for('og_teams', v=len(outsider_dbs)),
    outsider_dbs=list(outsider_dbs.values()),
    groups=groups,
    boxes=boxes(job for job in jobs if job not in mine),  # theirs is on top
    past=[job for job in jobs if job.is_over and job not in mine],
    owner_db=owner_db,
    is_mine=bool(owner_db) and owner_db.key == auth.current_user_key(),
    own_url=lambda **more: own_url(owner_db, **more),
    can_hire=can_hire,
    stand_of=(lambda person: stand_of(person, owner_db, mine)) if can_hire else None,
    sports=sports,
    sport=sport,
    seats=seats_of(mine, sport),
    role=teams.ROLE.get(role),
    fits=fit_for(people, sport, role, mine) if role else [],
    picked=picked,
    former=[job for job in mine if job.is_over and job.sport == sport],
    refusals=[job for job in refusals if job.sport == sport],
    typed=flask.session.pop(TYPED, None) or {},
    today=local_date(now),
    **choices(),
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
def typed_who(back_as, **more):
  """The name, the country and the email of somebody new. None when they can't be: the
  page comes back with what they typed and what is wrong with it."""
  tapped_or_400()
  form = WhoForm()
  if form.validate():
    name, country = form.name.data[: teams.LONGEST], form.country.data
    return {'name': name, 'country': country, 'email': form.email.data or ''}
  typed = {'name': form.name.data, 'country': form.country.data, 'email': form.email.data}
  error = str(next(iter(form.errors.values()))[0])
  flask.session[TYPED] = {'ref': back_as, 'error': error, **typed, **more}
  return None


def typed_work():
  """(the sport, the role) they tapped."""
  form = flask.request.form
  sport = form.get('sport')
  role = form.get('role') or form.get('role-%s' % sport)
  if role not in teams.SEATS.get(sport, ()):
    flask.abort(400)
  return sport, role


@app.route('/teams/add/', methods=['POST'])
@auth.login_required
def team_add():
  """Somebody new in the list, for everybody to hire."""
  tapped_or_400()
  me = auth.current_user_db()
  if not teams.can_hire(me):
    flask.abort(403)
  sport, role = typed_work()
  who = typed_who('staff', sport=sport, role=role)
  if not who:
    return flask.redirect(own_url(None))
  there_db = teams.with_email(who['email'])
  offer = next((job for job in teams.waiting_for(who['email']) if job.db.by_key), None)
  if there_db or offer:
    flask.flash(_('Είναι ήδη στη λίστα.'), category='info')
    if there_db:
      return flask.redirect(flask.url_for('player_profile', username=there_db.username))
    return flask.redirect(edit_url(offer) or own_url(None))
  contract_db = teams.add(me, sport, role, who, datetime.utcnow())
  return flask.redirect(teams.address(contract_db.key.id()))


def seat_in(mine, sport, role):
  """(the sport, the role) of the seat they had tapped, or else of the one that is there
  for somebody who does this."""
  if flask.request.form.get('sport'):
    return typed_work()
  return sport, teams.seat_for(mine, sport, role)


@app.route('/teams/hire/', methods=['POST'])
@auth.login_required
def team_hire():
  """Whoever they tapped in the list, or somebody new, into a seat of the box. With no
  seat, as on somebody's own page, it is the one for what they do."""
  tapped_or_400()
  owner_db = whose_team()
  if not teams.can_hire(owner_db):
    flask.abort(403)
  mine, now = teams.of_member(owner_db), datetime.utcnow()
  tapped = flask.request.form.get('person', '')
  if not tapped:
    sport, role = typed_work()
    who = typed_who('seat', sport=sport, role=role)
    if not who:
      return flask.redirect(own_url(owner_db, seat='%s-%s' % (sport, role)))
    outsider_db = teams.with_email(who['email'])  # not new after all
    if not outsider_db:
      contract_db = teams.ask(owner_db, sport, role, who, now)
      return flask.redirect(teams.address(contract_db.key.id()))
  elif tapped.startswith(teams.SIGNED):
    outsider_id = tapped[len(teams.SIGNED) :]
    outsider_db = model.User.get_by_id(int(outsider_id)) if outsider_id.isdigit() else None
    if not outsider_db or not outsider_db.active or not outsider_db.outsider:
      flask.abort(404)
  else:
    contract_db = teams.by_ref(tapped)
    if contract_db and contract_db.by_key:
      sport, role = seat_in(mine, contract_db.sport, contract_db.role)
      if teams.claim(tapped, owner_db, sport, role, now):
        return flask.redirect(teams.address(tapped))
    flask.flash(_('Πρόλαβε άλλος.'), category='info')
    return flask.redirect(own_url(None))

  person = teams.person_of(outsider_db, teams.of_outsider(outsider_db))
  sport, role = seat_in(mine, person.sport, person.role.key)
  is_there = any(
    job.outsider and job.outsider.key == outsider_db.key and job.sport == sport and not job.is_over
    for job in mine
  )
  if not is_there:
    contract_db = teams.ask(owner_db, sport, role, {'outsider_key': outsider_db.key}, now)
    undo_url = flask.url_for('team_step', ref=contract_db.key.id(), step='remove')
    text = _('Το συμβόλαιο έφυγε. Τώρα το σκέφτεται: {name}', name=outsider_db.nickname)
    util.flash_undo(text, _('Αναίρεση'), undo_url)
  return flask.redirect(own_url(owner_db, sport=sport))


###############################################################################
# What the member decides about each one
###############################################################################
def member_of(contract_db):
  return contract_db.user_key.get() if contract_db.user_key else None


def decided_or_404(ref):
  """(the contract, its member or None), for whoever decides about it. Also of one that
  was only just taken off, for the undo."""
  contract_db = model.Contract.get_by_id(ref)
  if not contract_db or not teams.decides(auth.current_user_db(), contract_db):
    flask.abort(404)
  owner_db = member_of(contract_db)
  if contract_db.user_key and not owner_db:
    flask.abort(404)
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
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('team_step', ref=ref, step='undo'))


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
  """A letter was wrong."""
  contract_db, _owner_db = decided_or_404(ref)
  if not teams.knows(auth.current_user_db(), contract_db):
    flask.abort(404)
  who = typed_who(ref)
  if who:
    teams.set_who(ref, who, datetime.utcnow())
  return flask.redirect(teams.address(ref))


###############################################################################
# The contract
###############################################################################
def speak(contract_db):
  """In the language of whoever opens it for the first time: that of their phone, or
  English. The preview in a chat, which speaks none, has the one of whoever sends it."""
  if auth.account_db() or i18n.cookie_lang():
    return
  accepted = flask.request.accept_languages
  sender_db = (contract_db.user_key or contract_db.by_key).get()
  sender = sender_db.lang if sender_db else ''
  lang = accepted.best_match(i18n.LANGUAGES, 'en') if accepted else sender
  flask.g.lang = lang if lang in i18n.LANGUAGES else 'en'


def scene_of(contract_db, now):
  """What the contract is to whoever opens it."""
  me, outsider_db = auth.current_user_db(), auth.current_outsider_db()
  real = teams.state(contract_db)
  if real == teams.ON:
    if outsider_db and outsider_db.key == contract_db.outsider_key:
      return 'signed'
    return 'hired' if teams.decides(me, contract_db) else 'over'
  if real == teams.LEFT:
    return 'over'
  if real == teams.NO and flask.session.get(SAID_NO) == contract_db.key.id():
    return 'no'
  if teams.known(contract_db, now) == teams.NO:
    return 'refused' if teams.decides(me, contract_db) else 'over'
  if teams.decides(me, contract_db):
    return 'mine'
  if me and not teams.can_be(me):
    return 'member'
  wanted_key = contract_db.outsider_key
  return 'over' if outsider_db and wanted_key and wanted_key != outsider_db.key else 'ask'


@app.route('/teams/contract/<ref>/')
def contract(ref):
  contract_db = teams.by_ref(ref)
  if contract_db:
    speak(contract_db)
  owner_db = member_of(contract_db) if contract_db else None
  if not contract_db or (contract_db.user_key and not (owner_db and owner_db.active)):
    return paper('over'), 404
  now = datetime.utcnow()
  outsider_key = contract_db.outsider_key
  scene = scene_of(contract_db, now)
  typed = flask.session.pop(TYPED, None) or {}
  here = flask.request.headers.get('X-Appengine-Country')
  return paper(
    scene,
    job=teams.Job(contract_db, owner_db, outsider_key.get() if outsider_key else None),
    knows=teams.knows(auth.current_user_db(), contract_db),
    added_by=contract_db.by_key.get() if contract_db.by_key else None,
    link=util.site_root() + teams.address(ref),
    back_url=own_url(owner_db, sport=contract_db.sport),
    typed=typed if typed.get('ref') == ref else {},
    # The one they are asked for when the member didn't know.
    flag=contract_db.country or flags.guess(here, HOME),
    is_known=auth.SIGNER in flask.session or bool(auth.current_outsider_db()),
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
  return _('Σε θέλουμε στο επιτελείο')


def paper(scene, job=None, **more):
  """scene: 'mine' (whoever sends it), 'ask', 'signed', 'no', or why there is nothing to
  sign: 'hired', 'refused', 'member', 'over'."""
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


def for_visitor(ref):
  """The contract somebody answers, or None when it can't be answered from here any more:
  its page says why."""
  tapped_or_400()
  contract_db = teams.by_ref(ref)
  me = auth.current_user_db()
  if not contract_db or (me and not teams.can_be(me)):
    return None
  speak(contract_db)
  return contract_db


@app.route('/teams/contract/<ref>/yes/', methods=['POST'])
def contract_yes(ref):
  """They agree to it. Whoever is in a team already has signed with that, and so has
  whoever came from the sign-in page. Anybody else goes to Google first, and comes back
  as signed (auth.outsider_sign_in)."""
  here = teams.address(ref)
  if not for_visitor(ref) or not teams.is_open(ref):
    return flask.redirect(here)
  outsider_db, signer = auth.current_outsider_db(), flask.session.get(auth.SIGNER)
  flag = flags.clean(flask.request.form.get('flag')) or HOME
  if outsider_db:
    teams.say_yes(ref, outsider_db)
    return flask.redirect(here)
  if signer:
    auth.sign_contract(ref, signer, flag, i18n.get_lang())
    return flask.redirect(here)
  flask.session[auth.SIGNS] = [ref, flag, i18n.get_lang()]
  signin = 'signin_google' if config.CONFIG_DB.has_google else 'signin_gae'
  return flask.redirect(flask.url_for(signin, next=here, remember='true'))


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
  the riders, and the contracts that came to nothing go for good."""
  app.logger.info('cron.teams told=%d over=%d', *teams.daily())
  return 'ok'


###############################################################################
# The page of somebody in a team
###############################################################################
def last_results(job):
  """How the last matches in the days of whoever has this job went, the newest first."""
  if job.sport != clubs.TENNIS:
    return []
  days = [
    one for one in played_matches(job.user) if one.date and teams.covers(job.periods, one.date)
  ]
  return [one.result for one in days[:LAST]]


def outsider_page(outsider_db):
  """The profile of somebody of the staff: what they do, for whom, and how it goes."""
  if not outsider_db.active:
    flask.abort(404)
  everything = teams.everything()
  jobs = [
    job
    for job in everything
    if job.user and not job.is_open and job.outsider and job.outsider.key == outsider_db.key
  ]
  person = teams.person_of(outsider_db, jobs)
  place, record = teams.ranking(everything, record_of).get(outsider_db.key, (None, None))
  me, member_db = auth.current_outsider_db(), auth.current_user_db()
  is_me = bool(me) and me.key == outsider_db.key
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
    is_me=is_me,
    person=person,
    career=outsider_db.career or model.Career(),
    nation=flags.NAMES.get(outsider_db.country),
    place=place,
    record=record or teams.total(filter(None, map(record_of, jobs))),
    since=min((one.since for job in jobs for one in job.periods), default=None),
    last_results=last_results,
    stand=stand_of(person, member_db, teams.of_member(member_db))
    if teams.can_hire(member_db)
    else None,
    tap=TeamTapForm(),
    offers=teams.waiting_for(outsider_db.email, outsider_db.key) if is_me else [],
    farewells=teams.farewells(jobs, local_date(datetime.utcnow())),
    supported=[job for job in jobs if teams.supported([job], played_matches(job.user))],
  )


class OutsiderForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=80)],
    filters=[util.strip_filter],
  )
  nickname = wtforms.StringField(
    'Παρατσούκλι',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=teams.LONGEST)],
    filters=[util.strip_filter],
  )
  country = wtforms.SelectField('Εθνικότητα', choices=flags.choices())
  since = wtforms.IntegerField('Στη δουλειά από', [wtforms.validators.Optional()])
  moments = wtforms.TextAreaField(
    'Αθλητές και μεγάλες στιγμές',
    [wtforms.validators.Length(max=MOST_WORDS)],
    description='Ένα σε κάθε γραμμή. Κανείς δεν το ελέγχει.',
  )

  def validate_since(self, field):
    if not teams.FIRST_YEAR <= field.data <= local_date(datetime.utcnow()).year:
      raise wtforms.ValidationError('Έλεγξε τη χρονιά.')


@app.route('/teams/details/', methods=['GET', 'POST'])
@app.route('/teams/details/<int:user_id>/', methods=['GET', 'POST'])
@auth.account_required
def outsider_details(user_id=0):
  """Their profile, for them to build: all that somebody in a team can change."""
  outsider_db, me = auth.current_outsider_db(), auth.current_user_db()
  if me and me.admin:
    outsider_db = model.User.get_by_id(user_id) if user_id else None
  if not outsider_db or not outsider_db.outsider or (user_id and user_id != outsider_db.key.id()):
    flask.abort(404)
  person = teams.person_of(outsider_db, teams.of_outsider(outsider_db))
  career = outsider_db.career or model.Career()
  form = OutsiderForm(obj=outsider_db, since=career.since, moments=career.moments)
  sport, role = typed_work() if form.is_submitted() else (person.sport, person.role.key)
  if form.validate_on_submit():
    lines = [line.strip() for line in (form.moments.data or '').splitlines()]
    outsider_db.populate(
      name=form.name.data,
      nickname=form.nickname.data,
      country=form.country.data,
      career=model.Career(
        sport=sport,
        role=role,
        since=form.since.data,
        moments='\n'.join(filter(None, lines)),
      ),
    )
    outsider_db.put()
    if me:
      return flask.redirect(flask.url_for('user_list', view='teams'))
    return flask.redirect(flask.url_for('player_profile', username=outsider_db.username))
  return flask.render_template(
    'teams/details.html',
    title='Φτιάξε το προφίλ σου' if not me else outsider_db.name,
    html_class='outsider-details',
    form=form,
    user_db=outsider_db,
    is_me=not me,
    sport=sport,
    role=role,
    most_words=MOST_WORDS,
    **choices(),
  )


###############################################################################
# What a chat shows of these pages
###############################################################################
def pinned(*user_dbs):
  """These people, as og_cards.contract_card() puts them on the paper. Only whoever is in a
  team has a flag."""
  photos = avatars.many(user_dbs)
  return [
    (photos.get(db.key.id()), db.nickname, db.country if db.outsider else '') for db in user_dbs
  ]


@app.route('/og/teams.jpg')
def og_teams():
  outsider_dbs = {job.outsider.key: job.outsider for job in teams.everyone() if job.is_on}
  line = 'Όλοι όσοι είναι πίσω από τους παίχτες μας.'
  people = pinned(*outsider_dbs.values())
  card = drawn(og_cards.contract_card, 'Ομάδες', 'Στο box', line, people, '', '', brand())
  return jpg(card, 3600)


@app.route('/og/outsider/<username>.jpg')
def og_outsider(username):
  outsider_db = model.User.get_by('username', username)
  if not outsider_db or not outsider_db.outsider or not outsider_db.active:
    flask.abort(404)
  person = teams.person_of(outsider_db, teams.of_outsider(outsider_db))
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
  return jpg(card, 3600)


@app.route('/og/teams/<ref>.jpg')
def og_contract(ref):
  """In the language that the page of it had (?l=)."""
  contract_db = teams.by_ref(ref)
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
