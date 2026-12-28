"""The pages of the teams (teams.py).

1. /teams/ has everybody's, for everybody. Whoever can hire finds their own on top: a new
   contract, the days of each one, parting and coming back. An admin opens somebody
   else's with ?of=<username>.
2. A contract has an address of its own. The member who sends it sees what the other one
   will, with the button that sends it. The other one reads the terms and signs with
   Google (auth.outsider_sign_in), and then hears what the notifications are for.
3. The page of somebody in a team has the same kind of address as a member's
   (control/player.py). What is theirs to change is on /teams/details/, where an admin
   can do it for them."""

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
HOME = 'gr'  # the flag for whoever comes from nowhere we know


class TeamTapForm(flask_wtf.FlaskForm):
  class Meta:
    # People leave these pages open for days, a contract most of all.
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def tapped_or_400():
  if not TeamTapForm().validate_on_submit():
    flask.abort(400)


class WhoForm(TeamTapForm):
  """Whoever a member wants in their team, for as much as they know."""

  name = wtforms.StringField(filters=[util.strip_filter])
  country = wtforms.SelectField(choices=flags.choices(), default=HOME)
  email = wtforms.StringField(
    validators=[
      wtforms.validators.Optional(),
      wtforms.validators.Email(message='Αυτό δεν μοιάζει με email.'),
    ],
    filters=[util.email_filter],
  )

  def validate_name(self, field):
    if self.email.data and not field.data:
      raise wtforms.ValidationError('Πώς λέγεται;')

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


def own_url(user_db):
  """Where the team of this member is put together."""
  of = None if user_db.key == auth.current_user_key() else user_db.username
  return flask.url_for('team_list', of=of, _anchor='team')


@app.template_global('job_edit_url')
def edit_url(job):
  """Where whoever is looking decides about this one, None for who doesn't."""
  if not teams.decides(auth.current_user_db(), job.db):
    return None
  return teams.address(job.ref) if job.is_open else own_url(job.user)


@app.template_global('name_on')
def name_on(job):
  """What the pages call whoever hasn't signed yet: their name is for the members only."""
  me = auth.current_user_db()
  return job.db.name if me and not me.in_lobby else _('Μυστικές διαπραγματεύσεις')


###############################################################################
# Everybody's teams, and one's own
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


def by_member(jobs):
  """The jobs of each team in a list of their own, the biggest teams first."""
  found = {}
  for job in jobs:
    if not job.is_over:
      found.setdefault(job.user.key, []).append(job)
  return sorted(found.values(), key=lambda team: (-sum(job.is_on for job in team), -len(team)))


@app.route('/teams/')
def team_list():
  now = datetime.utcnow()
  jobs = teams.everyone()
  outsider_dbs = {job.outsider.key: job.outsider for job in jobs if job.is_on}
  owner_db = whose_team()
  mine = [job for job in jobs if owner_db and job.user.key == owner_db.key]
  picked = [key for key in teams.SPORTS if owner_db and key in owner_db.club_tags_keys()]
  return flask.render_template(
    'teams/teams.html',
    html_class='teams-page',
    title='Ομάδες',
    description=_('Όλοι όσοι είναι πίσω από τους παίχτες μας, από όλο τον κόσμο.'),
    og_image=flask.url_for('og_teams', v=len(outsider_dbs)),
    outsider_dbs=list(outsider_dbs.values()),
    everybody=by_member(job for job in jobs if job not in mine),  # theirs is on the side
    past=[job for job in jobs if job.is_over],
    owner_db=owner_db,
    is_mine=bool(owner_db) and owner_db.key == auth.current_user_key(),
    can_hire=teams.can_hire(owner_db),
    mine=mine,
    refusals=teams.refusals(owner_db, now) if owner_db else [],
    typed=flask.session.pop(TYPED, None) or {},
    sports=teams.SPORTS,
    sport=(picked or [clubs.TENNIS])[0],
    roles={
      sport: [teams.ROLE[key] for key in keys.split()] for sport, keys in teams.OFFERED.items()
    },
    longest=teams.LONGEST,
    flags=flags.choices(),
    home=HOME,
    today=local_date(now),
    tap=TeamTapForm(),
  )


def typed_who(back_as, **more):
  """The name, the country and the email of whoever the member wants. None when they
  can't be: the page comes back with what they typed and what is wrong with it."""
  tapped_or_400()
  form = WhoForm()
  if form.validate():
    name = form.name.data or ''
    country = form.country.data if name else ''
    return {'name': name[: teams.LONGEST], 'country': country, 'email': form.email.data or ''}
  typed = {'name': form.name.data, 'country': form.country.data, 'email': form.email.data}
  error = str(next(iter(form.errors.values()))[0])
  flask.session[TYPED] = {'ref': back_as, 'error': error, **typed, **more}
  return None


@app.route('/teams/hire/', methods=['POST'])
@auth.login_required
def team_hire():
  """The contract is ready: its page has the button that sends it."""
  tapped_or_400()
  owner_db = whose_team()
  if not teams.can_hire(owner_db):
    flask.abort(403)
  form = flask.request.form
  sport, other = form.get('sport'), ' '.join(form.get('other', '').split())
  if sport not in teams.SPORTS:
    flask.abort(400)
  role = teams.role_key(other[: teams.LONGEST]) if other else form.get('role-%s' % sport)
  if not other and role not in teams.ROLE:
    flask.abort(400)
  who = typed_who('new', sport=sport, role=role, other=other)
  if not who:
    return flask.redirect(own_url(owner_db))
  contract_db = teams.ask(owner_db, sport, role, who, datetime.utcnow())
  return flask.redirect(teams.address(contract_db.key.id()))


###############################################################################
# What the member decides about each one
###############################################################################
def decided_or_404(ref):
  """(the contract, its member), for whoever decides about it. Also of one that was only
  just taken off, for the undo."""
  contract_db = model.Contract.get_by_id(ref)
  owner_db = contract_db.user_key.get() if contract_db else None
  if not owner_db or not teams.decides(auth.current_user_db(), contract_db):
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
  elif not before_db.gone:
    teams.take_off(ref)
    signed = bool(before_db.outsider_key)
    with_undo(_('Βγήκε από την ομάδα.') if signed else _('Το συμβόλαιο σκίστηκε.'), before_db)
  return flask.redirect(own_url(owner_db))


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
  else:
    if periods != before_db.periods and teams.set_days(ref, periods, now):
      with_undo(_('Οι μέρες άλλαξαν.'), before_db)
  return flask.redirect(own_url(owner_db))


@app.route('/teams/<ref>/who/', methods=['POST'])
@auth.login_required
def team_who(ref):
  """Somebody was found for the place, or a letter was wrong."""
  decided_or_404(ref)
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
  owner_db = contract_db.user_key.get()
  sender = owner_db.lang if owner_db else ''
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
  return 'ask'


@app.route('/teams/contract/<ref>/')
def contract(ref):
  contract_db = teams.by_ref(ref)
  if contract_db:
    speak(contract_db)
  owner_db = contract_db.user_key.get() if contract_db else None
  if not owner_db or not owner_db.active:
    return paper('over'), 404
  now = datetime.utcnow()
  signed = contract_db.outsider_key
  scene = scene_of(contract_db, now)
  typed = flask.session.pop(TYPED, None) or {}
  here = flask.request.headers.get('X-Appengine-Country')
  return paper(
    scene,
    job=teams.Job(contract_db, owner_db, signed.get() if signed else None),
    link=util.site_root() + teams.address(ref),
    typed=typed if typed.get('ref') == ref else {},
    # The one they are asked for when the member didn't know.
    flag=contract_db.country or flags.guess(here, HOME),
    is_known=auth.SIGNER in flask.session or bool(auth.current_outsider_db()),
    # The no is theirs to take back until the member hears of it.
    undo_until=meetings.to_local(contract_db.changed + teams.QUIET)
    if scene == 'no' and not teams.no_is_out(contract_db, now)
    else None,
  )


def paper(scene, job=None, **more):
  """scene: 'mine' (whoever sends it), 'ask', 'signed', 'no', or why there is nothing to
  sign: 'hired', 'refused', 'member', 'over'."""
  picture = 'og_contract' if job else 'og_teams'
  return flask.render_template(
    'teams/contract.html',
    html_class='contract-page',
    title=_('Συμβόλαιο'),
    share_title=_('{name} σε θέλει στην ομάδα', name=job.user.nickname) if job else None,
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
def roles_of(jobs):
  """['Agent', 'Mechanic']: what somebody does, each thing once."""
  return list(dict.fromkeys(_(job.role.name) for job in jobs))


def outsider_page(outsider_db):
  """Whose team they are in, and how it goes."""
  if not outsider_db.active:
    flask.abort(404)
  jobs = teams.of_outsider(outsider_db)
  on = [job for job in jobs if job.is_on]
  me = auth.current_outsider_db()
  is_me = bool(me) and me.key == outsider_db.key
  return flask.render_template(
    'teams/outsider.html',
    html_class='outsider-page',
    title=outsider_db.name,
    share_title=(
      '%s %s | %s' % (outsider_db.name, flags.emoji(outsider_db.country), config.BRAND_NAME)
    ),
    description=_(
      'Στην ομάδα: {name}', name=', '.join(dict.fromkeys(job.user.nickname for job in on))
    ),
    og_image=flask.url_for(
      'og_outsider',
      username=outsider_db.username,
      v='%s-%s-%d' % (outsider_db.country, outsider_db.photo or 0, len(on)),
    ),
    og_type='profile',
    user_db=outsider_db,
    is_me=is_me,
    roles=roles_of(on or jobs),
    offers=teams.waiting_for(outsider_db.email) if is_me else [],
    jobs=on,
    past=[job for job in jobs if job.is_over],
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
  country = wtforms.SelectField('Σημαία', choices=flags.choices())


@app.route('/teams/details/', methods=['GET', 'POST'])
@app.route('/teams/details/<int:user_id>/', methods=['GET', 'POST'])
@auth.account_required
def outsider_details(user_id=0):
  """All that somebody in a team can change: their name, their photo and their flag."""
  outsider_db, me = auth.current_outsider_db(), auth.current_user_db()
  if me and me.admin:
    outsider_db = model.User.get_by_id(user_id) if user_id else None
  if not outsider_db or not outsider_db.outsider or (user_id and user_id != outsider_db.key.id()):
    flask.abort(404)
  form = OutsiderForm(obj=outsider_db)
  if form.validate_on_submit():
    form.populate_obj(outsider_db)
    outsider_db.put()
    if me:
      return flask.redirect(flask.url_for('user_list', view='teams'))
    return flask.redirect(flask.url_for('player_profile', username=outsider_db.username))
  return flask.render_template(
    'teams/details.html',
    title='Τα στοιχεία σου' if not me else outsider_db.name,
    html_class='outsider-details',
    form=form,
    user_db=outsider_db,
    is_me=not me,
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
  jobs = [job for job in teams.of_outsider(outsider_db) if job.is_on]
  card = drawn(
    og_cards.contract_card,
    outsider_db.name,
    ', '.join(roles_of(jobs)) or _('Ομάδες'),
    ', '.join(dict.fromkeys(job.user.nickname for job in jobs)),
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
  owner_db = contract_db.user_key.get() if contract_db else None
  if not owner_db or not owner_db.active:
    flask.abort(404)
  lang = flask.request.args.get('l')
  if lang in i18n.LANGUAGES:
    flask.g.lang = lang
  job = teams.Job(contract_db, owner_db)
  card = drawn(
    og_cards.contract_card,
    _('{name} σε θέλει στην ομάδα', name=owner_db.nickname),
    _('Συμβόλαιο'),
    '%s · %s' % (_(job.role.name), _(job.sport_name)),
    pinned(owner_db),
    owner_db.nickname,
    '',
    brand(),
  )
  return jpg(card, 3600, private=True)
