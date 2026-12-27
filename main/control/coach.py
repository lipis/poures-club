"""The pages of the coaches (coaches.py).

1. /coaches/ has everybody's, for everybody. Whoever can hire finds their own team on
   top: a new invitation, the days of each coach, parting and coming back. An admin
   opens somebody else's with ?of=<username>.
2. The invitation is a contract with an address of its own. The member who sends it sees
   what the coach will, with the button that sends it. The coach picks a flag there and
   signs with Google (auth.coach_sign_in).
3. A coach's page has the same kind of address as a member's (control/player.py). What is
   theirs to change is on /coaches/details/, where an admin can do it for them."""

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
import coaches
import config
import flags
import i18n
from i18n import gettext as _
import meetings
import model
import og_cards
import push
from slam_store import local_date
import util

from main import app
from .og import brand
from .og import drawn
from .og import jpg
from .player import played_matches

# In flask.session:
UNDO = 'coach-undo'  # [the coaching, its days before the last change]
TYPED = 'coach-days'  # the days that were typed, and what is wrong with them
SAID_NO = 'coach-no'  # the invitation this browser said no to

MOST_PERIODS = 12
HOME = 'gr'  # the flag for whoever comes from nowhere we know


class CoachTapForm(flask_wtf.FlaskForm):
  class Meta:
    # People leave these pages open for days, an invitation most of all.
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def tapped_or_400():
  if not CoachTapForm().validate_on_submit():
    flask.abort(400)


@app.template_global('coach_results')
def results(job):
  """What the member did in the days of this coach, for the pages (macro/coach.html)."""
  if job.sport == clubs.TENNIS:
    return {'record': coaches.record(played_matches(job.user), job.periods)}
  return {'bests': coaches.bests(job.user, job.sport, job.periods)}


###############################################################################
# On the page of a member and on those of a club
###############################################################################
def team(user_db):
  """The coaches of a member, for their page."""
  jobs = coaches.of_member(user_db)
  return {
    'jobs': [job for job in jobs if job.is_on],
    'supported': coaches.supported(jobs, played_matches(user_db)) if jobs else None,
    'farewells': coaches.farewells(jobs, local_date(datetime.utcnow())),
  }


@app.template_global('coaches_in')
def in_sport(sport):
  """The coaches of a club that is one of these sports."""
  return [job for job in coaches.everyone() if job.is_on and job.sport == sport]


@app.template_global('coach_edit_url')
def edit_url(job):
  """Where whoever is looking decides about this one, None for who doesn't."""
  me = auth.current_user_db()
  if not coaches.decides(me, job.db):
    return None
  of = None if job.user.key == me.key else job.user.username
  return flask.url_for('coach_list', of=of, _anchor='team')


@app.template_global('can_hire_coaches')
def can_hire():
  """Whether whoever is looking can have a coach of their own."""
  return coaches.can_hire(auth.current_user_db())


###############################################################################
# Everybody's coaches, and one's own team
###############################################################################
def whose_team():
  """The member whose team the page is about: for an admin it can be somebody else's."""
  me = auth.current_user_db()
  username = flask.request.args.get('of')
  if username and me and me.admin:
    user_db = model.User.get_by('username', username)
    if not user_db or user_db.coach:
      flask.abort(404)
    return user_db
  return me if coaches.can_hire(me) else None


def to_team(user_db):
  mine = user_db.key == auth.current_user_key()
  of = None if mine else user_db.username
  return flask.redirect(flask.url_for('coach_list', of=of, _anchor='team'))


@app.route('/coaches/')
def coach_list():
  now = datetime.utcnow()
  jobs = coaches.everyone()
  by_coach = {}
  for job in jobs:
    if job.is_on:
      by_coach.setdefault(job.coach.key, []).append(job)
  owner_db = whose_team()
  picked = [key for key in coaches.SPORTS if owner_db and key in owner_db.club_tags_keys()]
  return flask.render_template(
    'coaches/coaches.html',
    html_class='coaches-page',
    title='Προπονητές',
    description=_('Οι προπονητές μας στο τένις, το τρέξιμο και το ποδήλατο, από όλο τον κόσμο.'),
    og_image=flask.url_for('og_coaches', v=len(by_coach)),
    everybody=list(by_coach.values()),
    past=[job for job in jobs if not job.is_on],
    owner_db=owner_db,
    is_mine=bool(owner_db) and owner_db.key == auth.current_user_key(),
    can_hire=coaches.can_hire(owner_db),
    mine=[job for job in jobs if owner_db and job.user.key == owner_db.key],
    invitations=coaches.invitations(owner_db, now) if owner_db else [],
    has_refused=lambda job: coaches.known(job.db, now) == coaches.NO,
    typed=flask.session.pop(TYPED, None) or {},
    sports=coaches.SPORTS,
    sport=(picked or [clubs.TENNIS])[0],
    kinds=coaches.KINDS,
    address=coaches.address,
    today=local_date(now),
    tap=CoachTapForm(),
  )


@app.route('/coaches/hire/', methods=['POST'])
@auth.login_required
def coach_hire():
  """The invitation is ready: its page has the button that sends it."""
  tapped_or_400()
  owner_db = whose_team()
  if not coaches.can_hire(owner_db):
    flask.abort(403)
  sport, kind = flask.request.form.get('sport'), flask.request.form.get('kind')
  if sport not in coaches.SPORTS or kind not in coaches.KIND:
    flask.abort(400)
  coaching_db = coaches.ask(owner_db, sport, kind, datetime.utcnow())
  return flask.redirect(coaches.address(coaching_db.key.id()))


###############################################################################
# What the member decides about each one
###############################################################################
def decided_or_404(ref):
  """(the coaching, its member), for whoever decides about it. Also of one that was only
  just taken off, for the undo."""
  coaching_db = model.Coaching.get_by_id(ref)
  owner_db = coaching_db.user_key.get() if coaching_db else None
  if not owner_db or not coaches.decides(auth.current_user_db(), coaching_db):
    flask.abort(404)
  return coaching_db, owner_db


def to_text(periods):
  return [[one.since.isoformat(), one.until.isoformat() if one.until else ''] for one in periods]


def to_day(text):
  try:
    return date.fromisoformat(text) if text else None
  except ValueError:
    raise ValueError('Έλεγξε την ημερομηνία.') from None


def to_periods(rows, today):
  return coaches.checked([(to_day(since), to_day(until)) for since, until in rows], today)


def with_undo(text, coaching_db):
  """Says what just happened, next to the one tap that puts back what was there."""
  ref = coaching_db.key.id()
  flask.session[UNDO] = [ref, to_text(coaching_db.periods)]
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('coach_step', ref=ref, step='undo'))


@app.route('/coaches/<ref>/<any(end, back, remove, undo):step>/', methods=['POST'])
@auth.login_required
def coach_step(ref, step):
  tapped_or_400()
  before_db, owner_db = decided_or_404(ref)
  now = datetime.utcnow()
  if step == 'undo':
    saved_ref, rows = flask.session.pop(UNDO, None) or ('', [])
    if saved_ref == ref:
      if before_db.gone:
        coaches.take_off(ref, off=False)
      elif rows:
        coaches.set_days(ref, to_periods(rows, local_date(now)), now)
  elif step == 'end':
    if coaches.let_go(ref, now):
      with_undo(_('Χωρίζουμε σαν φίλοι.'), before_db)
  elif step == 'back':
    if coaches.bring_back(ref, now):
      with_undo(_('Πίσω στην ομάδα.'), before_db)
  elif not before_db.gone:
    coaches.take_off(ref)
    signed = bool(before_db.coach_key)
    with_undo(_('Βγήκε από την ομάδα.') if signed else _('Η πρόσκληση δεν ισχύει πια.'), before_db)
  return to_team(owner_db)


@app.route('/coaches/<ref>/days/', methods=['POST'])
@auth.login_required
def coach_days(ref):
  """When the coach was hired and when they left, as far back as it goes. A period with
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
    if periods != before_db.periods and coaches.set_days(ref, periods, now):
      with_undo(_('Οι μέρες άλλαξαν.'), before_db)
  return to_team(owner_db)


###############################################################################
# The invitation
###############################################################################
def speak(coaching_db):
  """In the language of whoever opens it for the first time: that of their phone, or
  English. The preview in a chat, which speaks none, has the one of whoever sends it."""
  if auth.account_db() or i18n.cookie_lang():
    return
  accepted = flask.request.accept_languages
  owner_db = coaching_db.user_key.get()
  sender = owner_db.lang if owner_db else ''
  lang = accepted.best_match(i18n.LANGUAGES, 'en') if accepted else sender
  flask.g.lang = lang if lang in i18n.LANGUAGES else 'en'


def scene_of(coaching_db, now):
  """What the invitation is to whoever opens it."""
  me, coach_db = auth.current_user_db(), auth.current_coach_db()
  real = coaches.state(coaching_db)
  if real == coaches.ON:
    if coach_db and coach_db.key == coaching_db.coach_key:
      return 'signed'
    return 'hired' if coaches.decides(me, coaching_db) else 'over'
  if real == coaches.LEFT:
    return 'over'
  if real == coaches.NO and flask.session.get(SAID_NO) == coaching_db.key.id():
    return 'no'
  if coaches.known(coaching_db, now) == coaches.NO:
    return 'refused' if coaches.decides(me, coaching_db) else 'over'
  if coaches.decides(me, coaching_db):
    return 'mine'
  if me and not coaches.can_be(me):
    return 'member'
  return 'ask'


@app.route('/coaches/invitation/<ref>/')
def coach_invitation(ref):
  coaching_db = coaches.by_ref(ref)
  if coaching_db:
    speak(coaching_db)
  owner_db = coaching_db.user_key.get() if coaching_db else None
  if not owner_db or not owner_db.active:
    return invitation('over'), 404
  now = datetime.utcnow()
  coach_db = coaching_db.coach_key.get() if coaching_db.coach_key else auth.current_coach_db()
  scene = scene_of(coaching_db, now)
  here = flask.request.headers.get('X-Appengine-Country')
  return invitation(
    scene,
    job=coaches.Job(coaching_db, owner_db, coach_db),
    flag=coach_db.country if coach_db else flags.guess(here, HOME),
    link=util.site_root() + coaches.address(ref),
    # The no is theirs to take back until the member hears of it.
    undo_until=meetings.to_local(coaching_db.changed + coaches.QUIET)
    if scene == 'no' and not coaches.no_is_out(coaching_db, now)
    else None,
    deaf=scene == 'signed' and not push.has_devices(coach_db),
  )


def invitation(scene, job=None, **more):
  """scene: 'mine' (whoever sends it), 'ask', 'signed', 'no', or why there is nothing to
  sign: 'hired', 'refused', 'member', 'over'."""
  picture = 'og_coach_invitation' if job else 'og_coaches'
  return flask.render_template(
    'coaches/invitation.html',
    html_class='coach-invite-page',
    title=_('Πρόσκληση'),
    share_title=_('{name} σε θέλει στην ομάδα', name=job.user.nickname) if job else None,
    og_image=flask.url_for(picture, **({'ref': job.ref, 'l': i18n.get_lang()} if job else {})),
    description=_('Διάλεξε σημαία και υπόγραψε.'),
    scene=scene,
    job=job,
    choices=flags.choices(),
    tap=CoachTapForm(),
    **more,
  )


def for_visitor(ref):
  """The invitation a coach answers, or None when it can't be answered from here any
  more: its page says why."""
  tapped_or_400()
  coaching_db = coaches.by_ref(ref)
  me = auth.current_user_db()
  if not coaching_db or (me and not coaches.can_be(me)):
    return None
  speak(coaching_db)
  return coaching_db


@app.route('/coaches/invitation/<ref>/yes/', methods=['POST'])
def coach_yes(ref):
  """A coach already: that was it. Anybody else signs with Google, and comes back here as
  one (auth.coach_sign_in)."""
  here = coaches.address(ref)
  if not for_visitor(ref) or not coaches.is_open(ref):
    return flask.redirect(here)
  coach_db = auth.current_coach_db()
  if coach_db:
    coaches.say_yes(ref, coach_db)
    return flask.redirect(here)
  flag = flags.clean(flask.request.form.get('flag')) or HOME
  flask.session[auth.SIGNS] = [ref, flag, i18n.get_lang()]
  signin = 'signin_google' if config.CONFIG_DB.has_google else 'signin_gae'
  return flask.redirect(flask.url_for(signin, next=here, remember='true'))


@app.route('/coaches/invitation/<ref>/<any(no, again):said>/', methods=['POST'])
def coach_no(ref, said):
  """No, or on second thoughts not yet."""
  if for_visitor(ref):
    now = datetime.utcnow()
    if said == 'no':
      if coaches.say_no(ref, now):
        flask.session[SAID_NO] = ref
    elif flask.session.get(SAID_NO) == ref and coaches.take_back_no(ref, now):
      flask.session.pop(SAID_NO)
  return flask.redirect(coaches.address(ref))


@app.route('/coaches/invitation/<ref>/qr.svg')
@auth.login_required
def coach_qr(ref):
  """For a coach who is standing right there."""
  decided_or_404(ref)
  out = io.BytesIO()
  segno.make(util.site_root() + coaches.address(ref), error='m').save(
    out, kind='svg', scale=8, border=2, dark='#212529', light='#ffffff', xmldecl=False
  )
  response = flask.make_response(out.getvalue())
  response.headers['Content-Type'] = 'image/svg+xml'
  response.headers['Cache-Control'] = 'private, max-age=3600'
  return response


###############################################################################
# A coach's own
###############################################################################
def coach_page(coach_db):
  """Whom they coach, and how it goes."""
  if not coach_db.active:
    flask.abort(404)
  jobs = coaches.of_coach(coach_db)
  me = auth.current_coach_db()
  return flask.render_template(
    'coaches/coach.html',
    html_class='coach-view',
    title=coach_db.name,
    share_title=('%s %s | %s' % (coach_db.name, flags.emoji(coach_db.country), config.BRAND_NAME)),
    description=_('{name}, προπονητής στο {brand}.', name=coach_db.name, brand=config.BRAND_NAME),
    og_image=flask.url_for(
      'og_coach',
      username=coach_db.username,
      v='%s-%s' % (coach_db.country, coach_db.photo or 0),
    ),
    og_type='profile',
    user_db=coach_db,
    is_me=bool(me) and me.key == coach_db.key,
    jobs=[job for job in jobs if job.is_on],
    past=[job for job in jobs if not job.is_on],
    farewells=coaches.farewells(jobs, local_date(datetime.utcnow())),
    supported=[job for job in jobs if coaches.supported([job], played_matches(job.user))],
  )


class CoachForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=80)],
    filters=[util.strip_filter],
  )
  nickname = wtforms.StringField(
    'Παρατσούκλι',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=40)],
    filters=[util.strip_filter],
  )
  country = wtforms.SelectField('Σημαία', choices=flags.choices())


@app.route('/coaches/details/', methods=['GET', 'POST'])
@app.route('/coaches/details/<int:user_id>/', methods=['GET', 'POST'])
@auth.account_required
def coach_details(user_id=0):
  """All that a coach can change: their name, their photo and their flag."""
  coach_db, me = auth.current_coach_db(), auth.current_user_db()
  if me and me.admin:
    coach_db = model.User.get_by_id(user_id) if user_id else None
  if not coach_db or not coach_db.coach or (user_id and user_id != coach_db.key.id()):
    flask.abort(404)
  form = CoachForm(obj=coach_db)
  if form.validate_on_submit():
    form.populate_obj(coach_db)
    coach_db.put()
    if me:
      return flask.redirect(flask.url_for('user_list', view='coaches'))
    return flask.redirect(flask.url_for('player_profile', username=coach_db.username))
  return flask.render_template(
    'coaches/details.html',
    title='Τα στοιχεία σου' if not me else coach_db.name,
    html_class='coach-details',
    form=form,
    user_db=coach_db,
    is_me=not me,
  )


###############################################################################
# What a chat shows of these pages
###############################################################################
def pinned(*user_dbs):
  """These people, as og_cards.contract_card() puts them on the paper. A flag is only a
  coach's."""
  photos = avatars.many(user_dbs)
  return [(photos.get(db.key.id()), db.nickname, db.country if db.coach else '') for db in user_dbs]


@app.route('/og/coaches.jpg')
def og_coaches():
  coach_dbs = {job.coach.key: job.coach for job in coaches.everyone() if job.is_on}
  line = 'Για το τένις, το τρέξιμο και το ποδήλατο.'
  people = pinned(*coach_dbs.values())
  card = drawn(og_cards.contract_card, 'Προπονητές', 'Ο πάγκος', line, people, '', '', brand())
  return jpg(card, 3600)


@app.route('/og/coach/<username>.jpg')
def og_coach(username):
  coach_db = model.User.get_by('username', username)
  if not coach_db or not coach_db.coach or not coach_db.active:
    flask.abort(404)
  players = [job.user.nickname for job in coaches.of_coach(coach_db) if job.is_on]
  card = drawn(
    og_cards.contract_card,
    coach_db.name,
    'Προπονητής',
    ', '.join(dict.fromkeys(players)),
    pinned(coach_db),
    coach_db.nickname,
    coach_db.name,
    brand(),
  )
  return jpg(card, 3600)


@app.route('/og/coaches/<ref>.jpg')
def og_coach_invitation(ref):
  """In the language that the page of it had (?l=)."""
  coaching_db = coaches.by_ref(ref)
  owner_db = coaching_db.user_key.get() if coaching_db else None
  if not owner_db or not owner_db.active:
    flask.abort(404)
  lang = flask.request.args.get('l')
  if lang in i18n.LANGUAGES:
    flask.g.lang = lang
  job = coaches.Job(coaching_db, owner_db)
  card = drawn(
    og_cards.contract_card,
    _('{name} σε θέλει στην ομάδα', name=owner_db.nickname),
    _('Συμβόλαιο προπονητή'),
    '%s · %s' % (_(job.kind.name), _(job.sport_name)),
    pinned(owner_db),
    owner_db.nickname,
    '',
    brand(),
  )
  return jpg(card, 3600, private=True)
