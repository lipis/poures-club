"""Poker nights: setting one up (/poker/new/), the night itself, live on
every phone at the table (/poker/<id>/), and what the players and the host
tap there. The rules are in poker.py, the datastore side in poker_store.py.

The table's link (/poker/<id>/?k=<token>, also as a QR code) lets anyone at
the table in, account or not. A demo night (for whoever runs the club: the
captain, the founders and the admins) lives at /poker/demo-<token>/: nobody
else sees a link to it and it tells nobody anything.

The live part of the page is its own small page (/poker/<id>/live/): the
phones ask for it every few seconds and swap it in, and every tap posts to
/poker/<id>/act/ and gets it back, so nothing reloads the whole page."""

from datetime import datetime
from datetime import time
from datetime import timedelta
from datetime import UTC
import io
import random

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import announcer
import auth
import bags
import club_notify
import google_contacts
import house_rules
import i18n
from i18n import gettext as _
import model
import og_cards
import pie
import poker
import poker_address
import poker_gus
import poker_house
import poker_news
import poker_notify
import poker_stats
import poker_store
import poker_table_notify
import poker_tour
import push
import qr_code
import seasons
import slam_store
import util

from main import app
from . import gus_hand
from . import table_screen
from .contact_pick import Picker
from .contact_pick import Row
from .og import drawn
from .og import jpg
from .og import og_page_url

KIND_LABELS = {'cash': 'Cash game', 'freezeout': 'Freezeout', 'rebuy': 'Rebuy'}

DEALER = 'dealer'  # flask.session: the countdown that began with a tap on this device

# Each kind has its own icon wherever it shows, so they are learned (Lipis,
# 2026-12-23): ice and fire for the two tournaments. Don't use these for anything else on the poker pages.
KIND_ICONS = {'cash': 'cash-coin', 'freezeout': 'snow', 'rebuy': 'fire'}

# For so long after a re-buy the guinea pig of the place eats its leaf in front of whoever has
# the page open: every phone has asked for the live part by then.
BITE = timedelta(seconds=20)

ERRORS = {
  poker.NO_PLAYER: 'Δεν είναι στο τραπέζι.',
  poker.NO_AMOUNT: 'Γράψε ένα ποσό.',
  poker.OVER_MAX: 'Πάνω από το max buy-in.',
  poker.NOT_PLAYING: 'Δεν παίζει αυτή τη στιγμή.',
  poker.OVER_POT: 'Τόσα δεν έχει το pot.',
  poker.CLOSED: 'Η βραδιά έκλεισε.',
  poker.NOT_TENS: 'Buy-in και top up γίνονται ανά 10 €.',
  poker.TAPPED: 'Μόλις άλλαξε από άλλο κινητό. Κοίτα το και ξαναπάτα, αν χρειάζεται.',
  poker.NOT_FIVES: 'Όποιος φεύγει παίρνει ποσό ανά 5 €.',
  'not-yours': 'Αυτό δεν το κάνεις εσύ.',
  'not-host': 'Αυτό το κάνει ο οικοδεσπότης.',
  'not-admin': 'Αυτό το κάνουν μόνο ο αρχηγός του club και οι admins.',
  'no-name': 'Γράψε ένα όνομα.',
  'not-closing': 'Κλείνει όταν βγουν όλοι και το pot είναι 0.',
  'no-undo': 'Αυτό δεν παίρνεται πίσω πια.',
  'has-money': 'Έχει ήδη βάλει λεφτά.',
  'gone': 'Η βραδιά δεν υπάρχει πια.',
  'said-no': 'Είπες όχι. Μόνο ο οικοδεσπότης μπορεί να σε καλέσει ξανά.',
  'started-already': 'Ξεκίνησε ήδη: δεν γυρίζει σε demo.',
  'no-start': 'Πρώτα ο οικοδεσπότης πατάει το μεγάλο κουμπί.',
  'too-early': 'Το μεγάλο κουμπί βγαίνει μία ώρα πριν ξεκινήσουμε.',
  'edit-only': 'Αυτό αλλάζει μόνο από τις «Αλλαγές».',
  'too-few': 'Χρειάζονται τουλάχιστον δύο.',
  poker_tour.LATE: 'Το late registration έκλεισε.',
  poker_tour.NO_REBUYS: 'Στο freezeout δεν έχει rebuy.',
  poker_tour.NOT_YET: 'Ως δύο buy-in ο καθένας πριν ξεκινήσει το ρολόι.',
  poker_tour.NO_ADDON: 'Add-on δεν γίνεται τώρα.',
  poker_tour.NOT_IN: 'Δεν έχει κάνει buy-in.',
  poker_tour.IS_OUT: 'Είναι ήδη έξω.',
  poker_tour.LAST_ONE: 'Είναι ο τελευταίος: κέρδισε.',
  poker_tour.BAD_DEAL: 'Η μοιρασιά πρέπει να βγάζει όσα μένουν στο pot.',
  'game-on': 'Το παιχνίδι ξεκίνησε: βγαίνεις μόνο αν χάσεις.',
  'not-done': 'Κλείνει όταν μείνει ένας ή γίνει μοιρασιά.',
  'not-started': 'Το ρολόι δεν ξεκίνησε ακόμα.',
  'field-open': 'Οι πληρωμές αλλάζουν όταν κλείσει το late registration.',
  'bad-payouts': 'Οι πληρωμές πρέπει να βγάζουν όλο το pot.',
  poker_gus.OVER: 'Η κίνηση έγινε, δεν προλαβαίνεις.',
  poker_gus.NOT_NOW: 'Ο Gus σηκώθηκε από το τραπέζι.',
}


###############################################################################
# Helpers
###############################################################################
def me_db():
  user_db = auth.current_user_db() if auth.is_logged_in() else None
  return user_db if user_db and user_db.key else None


def get_night(ref):
  night_db = poker_store.by_ref(ref)
  if not night_db or not poker_store.knows(me_db(), night_db):
    flask.abort(404)
  return night_db


def closed_door(user_db, night_db):
  """What a night answers to whoever may not see it. Who only watched it with the link of
  its table finds the door of the club once it ends. For any other member it isn't there,
  and a visitor may be one of the club, so they sign in first."""
  if poker_store.holds_link(night_db):
    return flask.redirect(flask.url_for('club_poker'))
  if user_db:
    flask.abort(404)
  return flask.redirect(flask.url_for('signin', next=flask.request.path))


def night_url(night_db, **kwargs):
  return flask.url_for('poker_night', ref=night_db.ref, **kwargs)


class GuestPicker(Picker, name='poker'):
  """A guest is only a name, for one night. A member is written as the club calls them,
  so that the box finds them (site/poker.ts) and they don't sit down as a guest."""

  def __init__(self):
    self.members = google_contacts.Members(model.User.members())

  def row(self, contact):
    user_db = self.members.called(contact)
    if user_db:
      return Row({'name': user_db.nickname}, '@' + user_db.nickname)
    return Row({'name': poker.guest_name(contact.nickname or contact.first_name)})


def night_picture(night_db):
  """The share picture of its page."""
  if night_db.special in poker_store.SPECIALS:
    return flask.url_for('og_night', ref=night_db.ref)
  return og_page_url('default')


def wears_lights():
  """Whether its pictures wear the lights of the holidays, like its pages do."""
  return seasons.poker_christmas('poker_night', slam_store.today())


def table_link(night_db):
  """The link for the table (and its QR code)."""
  if night_db.private:
    return flask.url_for('sealed_invitation', token=night_db.token, _external=True)
  if night_db.demo:
    return flask.url_for('poker_night', ref=night_db.ref, _external=True)
  return flask.url_for('poker_night', ref=night_db.ref, k=night_db.token, _external=True)


def shares_invitation(user_db, night_db):
  """Whoever runs an invitation only night hands out its link (poker_store.is_host())."""
  return night_db.secret and poker_store.is_host(user_db, night_db)


def money(cents, sign=False):
  """Euros as the page shows them: '20 €', '+12.50 €'."""
  text = poker.euros(cents, sign=sign)
  if i18n.get_lang() != 'en':
    text = text.replace('.', ',')
  return text + '\u00a0€'


app.jinja_env.filters['poker_money'] = i18n.as_filter(money)


def hours(minutes):
  """Minutes as hours to the half hour: '3', '3½'."""
  halves = max(1, int(round(minutes / 30.0)))
  return '%d%s' % (halves // 2, '½' if halves % 2 else '') if halves > 1 else '½'


def length_text(estimate):
  """poker_tour.length() in words, or ''."""
  if not estimate:
    return ''
  soon, late, past = estimate
  if past:
    return _('πάνω από {h} ώρες', h=hours(late))
  if hours(soon) == hours(late):
    return _('περίπου {h} ώρες', h=hours(late))
  return _('περίπου {a} με {b} ώρες', a=hours(soon), b=hours(late))


def eta(night_db, clock, now):
  """The time a tournament should end, to the nearest quarter: '01:30'."""
  seconds = poker_tour.ends_in(night_db.actions, clock, night_db.setup)
  if seconds is None:
    return ''
  end = poker_store.to_local(now + timedelta(seconds=seconds + 450))
  return '%02d:%02d' % (end.hour, end.minute // 15 * 15)


FORM_FIELD = 8  # the players the set-up form counts on for its estimate


def form_breaks(form, kind, old=None):
  """The levels with a break after them, for the set-up form."""
  if kind == 'cash':
    return []
  try:
    return poker_tour.breaks(setup_from(form, kind, old))
  except TypeError, KeyError, ValueError:
    return []


def rebuys_until(kind, old=None):
  """The level the rebuys end with, for the set-up form; 0 without rebuys."""
  return (old or poker_tour.DEFAULTS[kind])['late'] if kind == 'rebuy' else 0


def form_length(form, kind, old=None):
  """The estimate for the set-up form, from what it holds now."""
  if kind == 'cash':
    return ''
  try:
    setup = setup_from(form, kind, old)
    return length_text(poker_tour.length(setup, FORM_FIELD)) if setup.get('levels') else ''
  except TypeError, KeyError, ValueError:
    return ''


app.jinja_env.filters['poker_euros'] = poker.euros
app.jinja_env.filters['poker_time'] = poker.time_text
app.jinja_env.filters['poker_icon'] = KIND_ICONS.get
app.jinja_env.filters['poker_levels'] = poker_tour.parse_levels


def player_view(player, user_dbs):
  """What the page needs to show a player."""
  user_db = user_dbs.get(player['user']) if player['user'] else None
  if player['user']:
    name = (user_db.nickname or user_db.name) if user_db else _('Πρώην μέλος')
  else:
    name = player['name']
  return {
    'id': player['id'],
    'name': name,
    'guest': not player['user'],
    'user': player['user'],
    'user_db': user_db,
    'seat': player.get('seat'),
    'table': player.get('table'),
  }


class NightActionForm(flask_wtf.FlaskForm):
  """Only the CSRF token. It lasts as long as a night can: the usual hour is
  less than a cash game goes without a tap."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


###############################################################################
# Setting a night up
###############################################################################
class NightForm(flask_wtf.FlaskForm):
  starts_at = wtforms.DateTimeLocalField(
    'Πότε',
    [wtforms.validators.DataRequired()],
    format='%Y-%m-%dT%H:%M',
  )
  # The host's own place from the start, one of the last nights or another
  # member's by its name, or 'other' and then just where (Lipis, 2026-12-24).
  where = wtforms.RadioField('Γιάφκα', validate_choice=False)
  place = wtforms.StringField(
    'Πού',
    [wtforms.validators.Length(max=model.PokerNight.PLACE_MAX)],
    filters=[util.strip_filter],
  )
  # A cash game.
  blinds = wtforms.RadioField(
    'Blinds',
    choices=[(blinds, blinds.replace('/', ' / ') + ' €') for blinds in poker.BLINDS],
    default=poker.BLINDS[0],
  )
  max_buy_in = wtforms.IntegerField(
    'Max buy-in',
    [wtforms.validators.DataRequired(), wtforms.validators.NumberRange(min=1, max=poker.MAX_LIMIT)],
    default=poker.MAX_BUY_IN,
  )
  seats = wtforms.BooleanField('Θέσεις')  # a special night's, dealt with the rest
  # A tournament.
  buy_in = wtforms.IntegerField(
    'Buy-in',
    [wtforms.validators.DataRequired(), wtforms.validators.NumberRange(min=1, max=poker.MAX_LIMIT)],
  )
  stack = wtforms.IntegerField(
    'Μάρκες για ένα buy-in',
    [wtforms.validators.DataRequired(), wtforms.validators.NumberRange(min=100, max=100000)],
  )
  minutes = wtforms.IntegerField(
    'Λεπτά ανά level',
    [wtforms.validators.DataRequired(), wtforms.validators.NumberRange(min=1, max=120)],
  )
  levels = wtforms.TextAreaField('Levels', [wtforms.validators.DataRequired()])
  demo = wtforms.BooleanField('Demo')

  def validate_place(self, field):
    if not field.data and self.where.data == 'other':
      raise wtforms.ValidationError(_('Γράψε πού παίζετε.'))

  def validate_levels(self, field):
    if poker_tour.parse_levels(field.data) is None:
      raise wtforms.ValidationError(_('Γράψε τα levels σαν 25/50, 50/100, 75/150.'))


TOUR_FIELDS = ['buy_in', 'stack', 'minutes', 'levels']
CASH_FIELDS = ['blinds', 'max_buy_in']


def night_form(kind, obj=None, special=False):
  """The set-up form of a kind: a cash game's fields or a tournament's."""
  form = NightForm(obj=obj)
  for name in TOUR_FIELDS if kind == 'cash' else CASH_FIELDS:
    delattr(form, name)
  if not special:
    del form.seats
  return form


def fill_setup(form, setup):
  for name in TOUR_FIELDS:
    field = getattr(form, name, None)
    if field is not None:
      field.data = poker_tour.levels_text(setup['levels']) if name == 'levels' else setup.get(name)


def setup_from(form, kind, old=None):
  setup = dict(old or poker_tour.default_setup(kind))
  for name in TOUR_FIELDS:
    field = getattr(form, name, None)
    if field is not None:
      setup[name] = poker_tour.parse_levels(field.data) if name == 'levels' else field.data
  if kind == 'freezeout':
    setup['addon'] = 0
  elif setup['stack']:
    setup['addon'] = stack_addon(setup['stack'], old)
  setup['kind'] = kind
  return setup


def stack_addon(stack, old=None):
  """The add-on that goes with a stack. A night already set up keeps the one
  it has for as long as its stack stays."""
  return old['addon'] if old and old['stack'] == stack else poker_tour.addon_for(stack)


def stack_picks(old=None):
  """{stack: its add-on} to tap; a night from before with another stack keeps
  it as a choice of its own."""
  stacks = set(poker_tour.STACKS + ([old['stack']] if old else []))
  return dict((stack, stack_addon(stack, old)) for stack in sorted(stacks))


def picked_place(form):
  """The place that was tapped, or what was typed for elsewhere."""
  if form.where.data in (None, 'other'):
    return form.place.data or ''
  return form.where.data[: model.PokerNight.PLACE_MAX]


PLACES_SHOWN = 4  # the host's own and the last three; the rest are one more tap


def more_places(form, last, others):
  """Those behind the "+3" tap: never the one picked, and never just one."""
  more = [place for place in last[PLACES_SHOWN:] + others if place != form.where.data]
  return more if len(more) > 1 else []


def kind_of(value):
  return value if value in poker.KINDS else 'cash'


SATURDAY = 5


def start_picks(now):
  """The days to tap: today, tomorrow and Saturday, when it is neither."""
  today = poker_store.to_local(now).replace(
    hour=poker_store.START_HOUR, minute=0, second=0, microsecond=0, tzinfo=None
  )
  picks = [('Σήμερα', poker_store.suggested_start(now)), ('Αύριο', today + timedelta(days=1))]
  days = (SATURDAY - today.weekday()) % 7
  if days > 1:
    picks.append(('Σάββατο', today + timedelta(days=days)))
  return picks


def start_text(value):
  return poker_store.local_text(value) if value else ''


@app.route('/poker/new/', methods=['GET', 'POST'])
@auth.login_required
def poker_new():
  user_db = auth.current_user_db()
  if not poker_store.can_host(user_db):
    flask.abort(403)
  kind = kind_of(flask.request.values.get('kind'))
  form = night_form(kind)
  can_demo = poker_store.can_demo(user_db)
  if not can_demo:
    del form.demo
  demo_db = poker_store.demo() if can_demo else None
  last, others = poker_store.places(user_db, user_db.key)
  if flask.request.method == 'GET':
    # A new night starts from the settings of the last night of its kind, but
    # the levels are the club's, as they are today, and a cash game's max is
    # always poker.MAX_BUY_IN (Lipis, 2026-12-24).
    last_db = poker_store.last_of_kind(kind)
    form.starts_at.data = poker_store.suggested_start(datetime.utcnow())
    form.where.data = last[0]
    if kind == 'cash' and last_db:
      form.blinds.data = last_db.blinds
    elif kind != 'cash':
      setup = poker_tour.default_setup(kind)
      if last_db and last_db.setup:
        setup = dict(last_db.setup, levels=setup['levels'])
      fill_setup(form, setup)
      if form.stack.data not in poker_tour.STACKS:
        form.stack.data = poker_tour.DEFAULTS[kind]['stack']
    if form.demo is not None:
      form.demo.data = bool(flask.request.args.get('demo'))
  if form.validate_on_submit():
    is_demo = bool(form.demo is not None and form.demo.data)
    night_db = poker_store.create(
      user_db,
      poker_store.to_utc(form.starts_at.data),
      picked_place(form),
      form.blinds.data if kind == 'cash' else poker.BLINDS[0],
      poker.max_buy_in(form.max_buy_in.data) if kind == 'cash' else poker.MAX_BUY_IN,
      demo=is_demo,
      kind=kind,
      setup=setup_from(form, kind) if kind != 'cash' else None,
    )
    return flask.redirect(night_url(night_db))
  return flask.render_template(
    'poker/night_form.html',
    html_class='poker-form-page',
    title=_('Νέα βραδιά πόκερ'),
    form=form,
    places=last + others,
    more_places=more_places(form, last, others),
    kind=kind,
    kinds=poker.KINDS,
    night_db=None,
    demo_db=demo_db,
    length=form_length(form, kind),
    breaks=form_breaks(form, kind),
    break_minutes=poker_tour.BREAK,
    late=rebuys_until(kind),
    start_picks=start_picks(datetime.utcnow()),
    start_text=start_text,
    field=FORM_FIELD,
    stacks=stack_picks() if kind != 'cash' else None,
    deepstack=poker_tour.DEEPSTACK,
    minute_picks=poker_tour.MINUTE_PICKS,
    buy_in_picks=poker_tour.BUY_IN_PICKS,
  )


@app.route('/poker/new-year/', methods=['POST'])
@auth.login_required
def poker_new_year():
  """One press on the Poker page opens the New Year's night."""
  user_db = auth.current_user_db()
  if not poker_store.runs_club(user_db):
    flask.abort(403)
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  start = poker_store.new_year_start(user_db)
  if not start:  # someone was quicker, or it isn't time
    return flask.redirect(flask.url_for('club_poker'))
  return flask.redirect(night_url(poker_store.open_new_year(user_db, start)))


@app.route('/poker/levels/')
@auth.login_required
def poker_levels():
  """The set-up form's levels and length for what is picked now (poker.ts)."""
  kind = kind_of(flask.request.args.get('kind'))
  if kind == 'cash':
    flask.abort(404)
  form = night_form(kind)
  form.process(flask.request.args)
  if not form.levels.data or not form.minutes.data or not form.stack.data:
    flask.abort(400)
  response = flask.make_response(
    flask.render_template(
      'poker/form_levels.html',
      form=form,
      length=form_length(form, kind),
      breaks=form_breaks(form, kind),
      break_minutes=poker_tour.BREAK,
      late=rebuys_until(kind),
      field=FORM_FIELD,
    )
  )
  response.headers['Cache-Control'] = 'no-store'
  return response


@app.route('/poker/<ref>/edit/', methods=['GET', 'POST'])
@auth.login_required
def poker_edit(ref):
  night_db = get_night(ref)
  user_db = auth.current_user_db()
  if not poker_store.is_host(user_db, night_db):
    flask.abort(403)
  kind = night_db.kind
  obj = night_db if flask.request.method == 'GET' else None
  form = night_form(kind, obj=obj, special=night_db.special)
  del form.demo
  last, others = poker_store.places(user_db, night_db.user_key, but=night_db.key)
  if flask.request.method == 'GET':
    form.starts_at.data = poker_store.to_local(night_db.starts_at).replace(tzinfo=None)
    if kind == 'cash':
      form.max_buy_in.data = poker_store.max_now(night_db)
    if form.seats:  # from the offer of new ones on its page, all that is left is to save
      form.seats.data = 'seats' in flask.request.args
    if kind != 'cash':
      fill_setup(form, night_db.setup)
    place = poker_store.place_name(night_db)
    if place in last + others:
      form.where.data, form.place.data = place, ''
    elif place:  # with none yet, nothing is picked
      form.where.data = 'other'
  if form.validate_on_submit():
    values = {
      'starts_at': poker_store.to_utc(form.starts_at.data),
      'place': picked_place(form),
    }
    if kind == 'cash':
      values['blinds'] = form.blinds.data
    else:
      values['setup'] = setup_from(form, kind, night_db.setup)

    def edit(db):
      for name, value in values.items():
        setattr(db, name, value)
      if kind == 'cash' and form.max_buy_in.data != poker_store.max_now(db):
        poker_store.set_max(db, form.max_buy_in.data)
      if form.seats and form.seats.data:
        poker_store.deal_seats(db, datetime.utcnow())

    poker_store.change(night_db, edit)
    return flask.redirect(night_url(night_db))
  return flask.render_template(
    'poker/night_form.html',
    html_class='poker-form-page',
    title=_('Αλλαγές στη βραδιά'),
    form=form,
    places=last + others,
    more_places=more_places(form, last, others),
    kind=kind,
    kinds=poker.KINDS,
    night_db=night_db,
    dealt=any(player.get('seat') for player in night_db.players),
    demo_db=None,
    length=form_length(form, kind, night_db.setup),
    breaks=form_breaks(form, kind, night_db.setup),
    break_minutes=poker_tour.BREAK,
    late=rebuys_until(kind, night_db.setup),
    start_picks=start_picks(datetime.utcnow()),
    start_text=start_text,
    field=FORM_FIELD,
    stacks=stack_picks(night_db.setup) if kind != 'cash' else None,
    deepstack=poker_tour.DEEPSTACK,
    minute_picks=poker_tour.MINUTE_PICKS,
    buy_in_picks=poker_tour.BUY_IN_PICKS,
    # With money in it a night goes from here: on its page a thumb could hit the button
    # in the middle of the game.
    can_delete=has_money(night_db) and may_fix(user_db, night_db),
  )


def has_money(night_db):
  """Whether real money has been tapped in it."""
  return not (night_db.demo or night_db.rehearsal) and bool(poker.live(night_db.actions))


def may_fix(user_db, night_db):
  """Whoever is in charge while the night is on, and the owner and the admins on any night."""
  return poker_store.in_charge(user_db, night_db) or poker_store.as_admin(user_db, night_db)


@app.route('/poker/<ref>/delete/', methods=['POST'])
@auth.login_required
def poker_delete(ref):
  """A night with money in it stays, unless whoever is in charge takes it away with the
  button that says so. The one on its page may be from before the first buy-in."""
  night_db = get_night(ref)
  user_db = auth.current_user_db()
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  if not poker_store.is_host(user_db, night_db):
    flask.abort(403)
  with_money = 'money' in flask.request.form and may_fix(user_db, night_db)
  if has_money(night_db) and not with_money:
    flask.flash(_(ERRORS['has-money']), category='danger')
    return flask.redirect(night_url(night_db))
  deleted_db = poker_store.delete(night_db, user_db)
  if deleted_db:
    undo_url = flask.url_for('poker_restore', deleted_id=deleted_db.key.id())
    util.flash_undo(_('Η βραδιά σβήστηκε.'), _('Αναίρεση'), undo_url)
  return flask.redirect(flask.url_for('club_poker'))


@app.route('/poker/deleted/<int:deleted_id>/restore/', methods=['POST'])
@auth.login_required
def poker_restore(deleted_id):
  """The Undo of whoever deleted a night. Later the owner can still do it, from the back room
  (control/poker_office.py), and the admins, from Admin > Poker too."""
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  user_db = auth.current_user_db()
  deleted_db = model.DeletedNight.get_by_id(deleted_id)
  if not deleted_db:  # a second tap
    return flask.redirect(flask.url_for('club_poker'))
  own = deleted_db.user_key == user_db.key
  if not own and not poker_store.as_admin(user_db, deleted_db.night):
    flask.abort(403)
  if not poker_store.restore(deleted_db):
    flask.flash(_('Δεν γύρισε: υπάρχει ήδη νεότερη.'), category='danger')
    return flask.redirect(flask.url_for('club_poker'))
  return flask.redirect(night_url(deleted_db.night))


###############################################################################
# The night
###############################################################################
SUITS = ['spade', 'heart', 'club', 'diamond']


def seat_cards(views, tournament):
  """Every seat is a playing card: its number, and a suit for each table.
  Returns the tables to show apart, 0 for who has no seat yet; [None]
  when there is only one."""
  if not tournament:
    # A cash night's seats count on: seat 11 is the first of table 2.
    for view in views:
      view['table'] = poker.table_of(view['seat'])
      view['seat'] = (view['seat'] - 1) % poker.SEATS + 1 if view['seat'] else None
  found = sorted(set(view['table'] for view in views if view['seat'] and view['table']))
  for view in views:
    view['suit'] = SUITS[((view['table'] or 1) - 1) % len(SUITS)]
    view['table'] = (view['table'] if view['seat'] else 0) or 0 if len(found) > 1 else None
  if len(found) < 2:
    return [None]
  late = False
  for view in views:
    if not view['table']:
      view['seat'] = None  # came after the seats were dealt, or has gone home before that
      late = late or view['line']['playing'] or not view['line'].get('buys')
  return found + ([0] if late else [])


def step_of(night_db, now):
  """What the phones compare: the taps so far, and for a tournament the
  level or break too, which move on without a tap."""
  step = str(night_db.step or 0)
  if night_db.status == 'closed':
    return step + gus_hand.step(night_db, now)
  if not night_db.tournament:
    # The later max comes on without a tap, and so do the offer of new seats, the checks
    # and the big start button of a special night.
    step += 'm' if poker_store.max_now(night_db, now) != night_db.max_buy_in else ''
    step += 's' if poker_store.offers_seats(night_db, now) else ''
    return step + poker_notify.ready(night_db, now)
  clock = poker_tour.normalize(night_db.clock, night_db.setup, now)
  return '%s-%d%s' % (step, clock['level'], 'b' if clock['break'] else '')


def night_timer(night_db, now):
  """The timer of a night (poker.timer() or poker_tour.timer()), with its
  start in epoch seconds for the phones to count from. A night reopened to
  fix a mistake keeps the time it closed with."""
  if night_db.tournament:
    timer = poker_tour.timer(night_db.actions, night_db.clock, night_db.deal, now)
  else:
    timer = poker.timer(night_db.actions, now)
  if not timer:
    return None
  timer['since'] = int(timer['start'].replace(tzinfo=UTC).timestamp())
  if night_db.seconds is not None:
    timer.update(seconds=night_db.seconds, running=False)
  return timer


def can_leave(night_db, player_id, own):
  """Whether a player can still go off the list, by the rules of its kind."""
  if night_db.tournament:
    return poker_tour.can_leave(night_db.players, night_db.actions, night_db.clock, player_id, own)
  return poker.can_leave(night_db.players, night_db.actions, player_id)


def start_check(night_db, rows, on_keys):
  """What the host looks over before the big button: where and when, who is
  coming, who hasn't said, and who won't hear it. on_keys: whose phone rings."""
  local = poker_store.to_local(night_db.starts_at)
  user_dbs = poker_store.user_dbs(night_db)
  coming = [player_view(player, user_dbs) for player in night_db.players]
  members = [view for view in coming if view['user_db']]
  return {
    'time': local.strftime('%H:%M'),
    'opens': poker_store.to_local(poker_notify.opens_at(night_db)).strftime('%H:%M'),
    'day': '%s %d' % (i18n.format_date(local.date(), 'weekday'), local.year),
    'late': poker_store.small_hours(local)[0],
    'place': poker_store.place_name(night_db),
    'coming': [view['name'] for view in coming],
    'silent': [row['name'] for row in rows if row['state'] == 'asked'],
    'deaf': [row['name'] for row in rows if row['state'] == 'in' and row['deaf']],
    # Everybody's phone at the start, the host's own too.
    'rings': [view['name'] for view in members if view['user_db'].key in on_keys],
    'quiet': [view['name'] for view in members if view['user_db'].key not in on_keys],
  }


def host_context(night_db):
  """What the host of an invitation only night has on top: the list, what its
  people haven't heard yet and when they will, and who has no device to hear
  it on."""
  news = poker_notify.waiting(night_db)
  rows = poker_store.invited_rows(night_db, off=news.get('out', ()))
  on_keys = push.on_keys()
  for row in rows:
    row['name'] = row['user'].nickname or row['user'].name
    row['deaf'] = row['user'].key not in on_keys
  names = dict((str(row['user'].key.id()), row['name']) for row in rows)
  # Whoever said yes is at the table, not on the list (Lipis, 2026-12-27).
  left = [row for row in rows if row['state'] != 'in']
  lines = []
  for what in ('invited', 'changed', 'out'):
    if what in news:
      before = (night_db.told or {}).get('facts')
      title, body = poker_notify.text(what, night_db, news[what], before)
      people = [names[key] for key in news[what] if key in names] if what != 'changed' else None
      lines.append({'what': what, 'title': title, 'body': body, 'people': people})
  return {
    'invited': left,
    'deaf': [row['user'].key.id() for row in rows if row['state'] == 'in' and row['deaf']],
    'news': lines,
    'news_at': poker_store.to_local(night_db.news_at or datetime.utcnow()),
    'can_go_back': poker_notify.can_go_back(night_db),
    'have_heard': bool(poker_notify.knew(night_db)),
    'script': poker_notify.script(night_db, next(iter(names.items()), ('', '…')))
    if night_db.rehearsal
    else None,
    'start_check': start_check(night_db, rows, on_keys),
  }


def night_house(night_db, user_db):
  """The place of a night, for whoever may know where it is (poker_house.py). Its photo is
  for those who are asked there, until they say no or the night is over. Everybody can open
  a demo, and the place in it is real: there only whoever runs the club sees it."""
  house = poker_house.at(night_db) if poker_store.sees_place(user_db, night_db) else None
  shows_photo = (
    night_db.status != 'closed'
    and answers_invitation(user_db, night_db) != 'no'
    and (not night_db.demo or poker_store.runs_club(user_db))
  )
  return house if shows_photo or not house else house._replace(photo='')


def pig_of(night_db, user_db, now):
  """The guinea pig of the place of a night that is on (poker/night_pig.html): how many leaves
  of lettuce it has had, one for each re-buy, and whether it has only now got the last one.
  None where there isn't any, and on a freezeout."""
  if night_db.status != 'live' or night_db.kind == 'freezeout':
    return None
  house = night_house(night_db, user_db)
  if not house or 'pets-guinea' not in [rule.key for rule in house.rules]:
    return None
  leaves = poker_stats.rebuys(night_db)
  eats = bool(leaves) and now - poker.parse_time(leaves[-1]) < BITE
  return {'leaves': len(leaves), 'eats': eats}


def house_context(night_db, user_db, views, host=False):
  """The place of a night that is still to come: of the deck, the chips and the mat, what
  it covers, who of the table (their `views` by id) brings the rest, and what a tap of
  this visitor does. 'has': whoever lives there has one now, for every night. 'bring':
  they bring it to this one, and 'back': they don't after all, or the host takes it back.

  The host says who brings what is missing, or could be better, as they have talked about it
  already (Lipis, 2026-12-30): `picks` are the ones to tap. They can do that too where nobody
  has said what there is. And as long as nobody brings what is missing, the host and whoever
  lives there find where to order it."""
  house = night_house(night_db, user_db)
  if not house:
    return {}
  # In a demo nobody says anything about their real place.
  lives = bool(user_db) and user_db.key == house.user.key and not night_db.demo
  me = poker_store.me_id(user_db, night_db)
  brings = night_db.brings or {}
  supplies = []
  for thing in house.supplies:
    # Whatever is better than the house's own comes first.
    slot = house_rules.BETTER + thing.key
    by = None if thing.good else views.get(brings.get(slot))
    if not by and not thing.has:
      slot = thing.key
      by = views.get(brings.get(slot))
    picks = who_brings(thing, views, house) if host and not by and not thing.good else []
    if thing.has is None and not by and not picks:
      continue
    if by:
      own = by['user'] and poker_house.at_home(thing.key, [by['user']])[by['user']]
      words = own.words if own else ''
    else:
      words = thing.words
    tap = ''
    if by:
      tap = 'back' if host or by['id'] == me else ''
    elif thing.has is False:
      tap = 'has' if lives else 'bring' if me in views and not host else ''
    supplies.append(
      {
        'key': thing.key,
        'name': thing.name,
        'words': words,
        'has': thing.has,
        'by': by,
        'tap': tap,
        'slot': slot,
        'picks': picks,
        'orders': (host or lives) and not by and thing.has is False,
      }
    )
  return {
    'house': house,
    'supplies': supplies,
    'asks_supplies': lives and house.unsaid,
  }


def who_brings(thing, views, house):
  """Whoever of the table can bring one of the three to a place that isn't theirs, with what
  they have at home: the good ones first, and last those who have none."""
  others = [view for view in views.values() if view['user'] != house.user.key.id()]
  theirs = poker_house.at_home(thing.key, [view['user'] for view in others if view['user']])

  def order(pick):
    own = pick['own']
    if not own or own.has is None:
      return 2
    return (0 if own.good else 1) if own.has else 3

  return sorted(({'who': view, 'own': theirs.get(view['user'])} for view in others), key=order)


def bag_context(night_db, user_db, views):
  """What everybody brings to a night with their own drinks (bags.py), for the table (their
  `views` by id) and its host: the three kinds, with the one of theirs open, who brings each
  bottle, and who has a tablet."""
  if not poker_store.packs_bags(night_db):
    return {}
  packed = night_db.bags or {}
  me = poker_store.me_id(user_db, night_db)
  mine = bags.in_order(packed.get(me, ()))
  drinks = [key for key in mine if key != bags.TABLET]
  # Their own come after those of the shop.
  own_open = bool(drinks) and drinks[0] in bags.OWN_BOTTLES
  first = None if own_open else bags.BOTTLES[drinks[0] if drinks else bags.FAVOURITE].kind

  def brought(bottle):
    return {
      'bottle': bottle,
      # The others: their own is the one with the tick.
      'by': [view for view in bags.who_brings(packed, bottle.key, views) if view['id'] != me],
      'mine': bottle.key in mine,
      'favourite': bottle.key == bags.FAVOURITE,
    }

  shelf = []
  for kind, name in bags.KINDS.items():
    bottles = [brought(bottle) for bottle in bags.BOTTLES.values() if bottle.kind == kind]
    shelf.append({'kind': kind, 'name': name, 'open': kind == first, 'bottles': bottles})
  for key, view in views.items():
    view['bag'] = ', '.join(_(name) for name in bags.names(packed.get(key)))
  return {
    'shelf': shelf,
    # And whatever they have, from anywhere: they only say what goes in their glass.
    'own_shelf': [
      dict(brought(bottle), glass=bags.glass((key,))) for key, bottle in bags.OWN_BOTTLES.items()
    ],
    'own_open': own_open,
    'packs': me in views,
    'tablets': bags.who_brings(packed, bags.TABLET, views),
    'my_tablet': bags.TABLET in mine,
    # Whoever lives there has one, and brings it nowhere.
    'at_home': poker_house.lives_there(user_db, night_db),
  }


def glass_context(night_db, me, views, now, host=False):
  """A glass in front of everybody at the table (their `views` by id), and the question for the
  one who looks and has nothing in it. At the change of the year the champagne next to them
  pops, and the empty ones get some of that (poker/night_glasses.html)."""
  if not poker_store.has_glasses(night_db):
    return {}
  packed, said = night_db.bags or {}, night_db.glasses or {}
  for key, view in views.items():
    view['glass'] = bags.glass(packed.get(key), said.get(key))
  midnight, slices = poker_store.midnight(night_db), night_db.slices
  return {
    'pours': [bags.glass((), kind) for kind in bags.pours(packed)],
    'my_seat': views.get(me),
    'pops_at': epoch(midnight),
    'popped': now >= midnight,
    # And there is a pie then.
    'pie_for': views.get(pie.next_slice(slices, night_db.players, me, host)),
    'pie_had': (slices or {}).get(me),
    'coin_of': views.get(pie.lucky(slices)),
    'coin_now': flask.g.get('bite'),
  }


def shop_context(night_db, now):
  """Where to buy them and until when, for as long as there is a shop open for it."""
  if not poker_store.packs_bags(night_db):
    return {}
  day = poker_store.shopping_day(night_db)
  closes, last = bags.closing(day)
  end = poker_store.to_utc(datetime.combine(day, time(max((closes, *(last or ()))))))
  if now >= end:
    return {}
  return {'shop': bags.SHOP, 'shop_day': day, 'shop_closes': closes, 'last_hours': last}


def live_context(night_db, user_db, error=None):
  """Everything the live part of the page shows, as this visitor sees it."""
  now = datetime.utcnow()
  host = poker_store.is_host(user_db, night_db)
  sees_money = poker_store.sees_money(user_db, night_db)
  user_dbs = poker_store.user_dbs(night_db)
  the_pot, lines, _broken = poker.replay(night_db.actions)
  lines = poker.ledger(night_db.players, night_db.actions)
  broken = None
  if night_db.tournament:
    the_pot, tour_lines, _out, _broken = poker_tour.replay(night_db.actions)
    empty = {'in': 0, 'entries': 0, 'rebuys': 0, 'addon': False, 'chips': 0, 'playing': False}
    lines = dict((p['id'], dict(tour_lines.get(p['id']) or empty)) for p in night_db.players)

    def broken(acts):
      return poker_tour.replay(acts)[3]

  me = poker_store.me_id(user_db, night_db)
  my_player = poker.find(night_db.players, me)
  open_night = night_db.status != 'closed'
  dealt = any(player.get('seat') for player in night_db.players)
  order = sorted(
    night_db.players,
    key=lambda p: (p.get('table') or 0, p.get('seat') or 99, p['at']) if dealt else (p['at'],),
  )
  players = []
  for player in order:
    view = player_view(player, user_dbs)
    view['line'] = lines[player['id']]
    view['mine'] = player['id'] == me
    view['mark'] = poker.mark(night_db.actions, player['id'])
    view['acts'] = open_night and poker_store.can_act_for(user_db, night_db, player)
    view['suggested'] = (
      None if night_db.tournament else poker.suggested_out(night_db.actions, player['id'])
    )
    view['can_leave'] = (
      open_night and (host or view['mine']) and can_leave(night_db, player['id'], view['mine'])
    )
    players.append(view)
  seat_tables = seat_cards(players, night_db.tournament)
  views = dict((p['id'], p) for p in players)
  if me in views and not night_db.tournament:
    seat_tables.sort(key=lambda table: table != views[me]['table'])  # mine comes first
  # The list of taps, newest first, with who can take which back.
  actions = []
  for action in reversed(night_db.actions or []):
    by = views.get(action['by'])
    if not by and action['by'].startswith('u'):
      by_db = user_dbs.get(int(action['by'][1:])) or None
      by = {'name': (by_db.nickname or by_db.name) if by_db else _('Οικοδεσπότης')}
    actions.append(
      {
        'n': action['n'],
        'kind': action['kind'],
        'cents': action['cents'],
        'times': action.get('times', 1),
        'player': views.get(action['player']),
        'by': by if action['by'] != action['player'] else None,
        'at': poker_store.to_local(poker.parse_time(action['at'])),
        'auto': action.get('auto'),
        'undone': action.get('undone'),
        'undo': open_night
        and bool(me or host)
        and poker.can_undo(night_db.actions, action['n'], me, now, host=host, broken=broken),
      }
    )
  if user_db and user_db.key:
    me_text = None
  else:
    me_text = my_player['name'] if my_player else None
  max_now = poker_store.max_now(night_db, now)
  context = {
    'night_db': night_db,
    'host': host,
    'sees_money': sees_money,
    'pot': the_pot,
    'players': players,
    'playing': sum(1 for p in players if p['line']['playing']),
    'actions': actions,
    'me': views.get(me),
    'me_text': me_text,
    'can_sit': poker_store.can_sit(user_db, night_db) and not my_player,
    'guest_pick': (not user_db and open_night and [p for p in players if p['guest']]),
    'anonymous': not user_db,
    'members': poker_store.invitable(night_db) if host and open_night else [],
    'add_guest': open_night
    and (host or (not night_db.private and poker_store.at_table(user_db, night_db))),
    'invite_link': table_link(night_db) if shares_invitation(user_db, night_db) else None,
    'invitation': _(poker_store.INVITATION),
    'add_self': open_night and not user_db and not my_player,
    'can_close': host and open_night and poker.can_close(night_db.actions),
    'can_reopen': not open_night and poker_store.can_reopen(user_db, night_db),
    'forgotten_hours': poker.FORGOTTEN,
    'timer': night_timer(night_db, now),
    'pig': pig_of(night_db, user_db, now),
    'seconds': None if open_night else poker_stats.seconds(night_db),
    'can_delete': host and not has_money(night_db),
    'waits_start': poker_store.waits_start(night_db),
    'show_at': show_at(night_db),
    'show_mine': is_mine(night_db),
    'announcer': announcer,
    'drinks': poker_store.own_drinks(night_db),
    'ready': poker_notify.ready(night_db, now),
    'place_open': bool(poker_store.place_by(night_db)),
    'address': poker_address.on_night(user_db, night_db),
    'asks_address': poker_address.is_missing(night_db),
    'max_now': max_now,
    'later_max': night_db.later_max if (night_db.later_max or 0) > max_now else 0,
    'later_hours': poker.LATER,
    'choices': poker.buy_in_choices(max_now),
    'results': poker.results(night_db.players, night_db.actions),
    'dealt': dealt,
    'seat_tables': seat_tables,
    'around': poker.around(players, me),
    'new_seats': poker_store.offers_seats(night_db, now) if host else '',
    'error': _(ERRORS[error]) if error in ERRORS else None,
    'step': step_of(night_db, now),
    'suits': SUITS,
    'action_form': NightActionForm(),
    'stack_chips': poker_tour.chips_for(
      night_db.setup['stack'] if night_db.tournament else max_now * 100,
      cash=not night_db.tournament,
    ),
    'kind_name': KIND_LABELS[night_db.kind],
    'gus': gus_hand.panel(night_db, user_db, now, views),
    # When this changes, so does the page around the live part (poker.ts).
    'stage': stage_for(
      '%s%s %d'
      % (
        night_db.status,
        ' rehearsal' if night_db.rehearsal else '',
        night_db.user_key.id() if night_db.user_key else 0,
      ),
      night_db,
    ),
    'live_url': flask.url_for('poker_live', ref=night_db.ref),
    # A tap says which demo it was meant for: the next one has the same address.
    'act_url': flask.url_for(
      'poker_act', ref=night_db.ref, made=night_db.made if night_db.demo else None
    ),
  }
  if night_db.status == 'open':
    context.update(house_context(night_db, user_db, views, host))
    context.update(bag_context(night_db, user_db, views))
    context.update(shop_context(night_db, now))
  context.update(glass_context(night_db, me, views, now, host))
  context['room'] = table_screen.way_in(user_db, night_db)
  if night_db.tournament:
    context.update(tour_context(night_db, context, now))
  if night_db.private and host:
    context.update(host_context(night_db))
  return context


###############################################################################
# The invitation to an invitation only night
###############################################################################
def answers_invitation(user_db, night_db):
  """'asked', 'in' or 'no' for whoever has an invitation: everyone on the list but its
  host, until they say yes, and from then until the host starts the night. After a no
  there is only that. '' for the rest, and for everybody once the night is over."""
  state = poker_store.invitation_state(user_db, night_db)
  return '' if state == 'in' and not poker_store.waits_start(night_db) else state


def reads_invitation(user_db, night_db):
  """The same, for whoever gets it instead of the night's own page: all of them but an
  admin, and the owner once they are in. They have the night there, like its host, and their
  invitation next to it
  (poker_invitation), whose live part and taps say that they are of it (?view=)."""
  if poker_store.is_host(user_db, night_db) and flask.request.args.get('view') != 'invitation':
    return ''
  return answers_invitation(user_db, night_db)


def invitation_url(user_db, night_db):
  """Where they read theirs: the night's own page, for as long as it is that."""
  if reads_invitation(user_db, night_db):
    return night_url(night_db)
  return flask.url_for('poker_invitation', ref=night_db.ref)


def keeps_invitation(user_db, night_db):
  """Whether they can read again the invitation they said yes to, once the night's
  own page took its place: while it is on, and ever after (Lipis, 2026-12-27). Its
  host too, who until the end has it to look at anyway (poker_invitation)."""
  return (
    night_db.private
    and poker_store.at_table(user_db, night_db)
    and not reads_invitation(user_db, night_db)
  )


def invitation_context(night_db, user_db, state, error=None):
  """What the invitation says. Nothing about who else is asked, until they say
  yes, and nothing about the night either after a no. Read 'again' it is as it was
  before the start."""
  now = datetime.utcnow()
  local = poker_store.to_local(night_db.starts_at)
  max_now = night_db.max_buy_in if state == 'again' else poker_store.max_now(night_db, now)
  coming, inside = [], {}
  if state == 'in':
    user_dbs = poker_store.user_dbs(night_db)
    coming = [player_view(player, user_dbs) for player in night_db.players]
    views = dict((view['id'], view) for view in coming)
    inside = house_context(night_db, user_db, views) | bag_context(night_db, user_db, views)
    inside |= glass_context(night_db, poker_store.me_id(user_db, night_db), views, now)
  if state in ('asked', 'in'):
    inside |= shop_context(night_db, now)
    inside['room'] = table_screen.way_in(user_db, night_db)
  return {
    **inside,
    'night_db': night_db,
    'state': state,
    'host_db': night_db.user_key.get(),
    'reader': user_db.nickname or user_db.name,
    'name': poker_store.name_text(night_db) or _('Βραδιά πόκερ'),
    'day': '%s %d' % (i18n.format_date(local.date(), 'weekday'), local.year),
    'time': local.strftime('%H:%M'),
    'late': poker_store.small_hours(local),
    'place': poker_store.place_name(night_db),
    'place_text': poker_store.place_text(night_db),
    'address': poker_address.on_night(user_db, night_db, asked=state == 'asked')
    if state != 'no'
    else None,
    'home': night_house(night_db, user_db),  # as it is drawn, its photo and its fireplace
    'max_now': max_now,
    'later_max': night_db.later_max if (night_db.later_max or 0) > max_now else 0,
    'later_hours': poker.LATER,
    'drinks': poker_store.own_drinks(night_db),
    'players': coming,
    'number': poker_notify.number(night_db, user_db.key.id()),
    'deaf': state == 'in' and not push.has_devices(user_db),
    'error': _(ERRORS[error]) if error in ERRORS else None,
    'action_form': NightActionForm(),
    'step': step_of(night_db, now),
    'show_at': show_at(night_db),
    # An answer changes the whole page, the start only for those in.
    'stage': stage_for(state, night_db),
    'runs_it': poker_store.is_host(user_db, night_db),
    'live_url': flask.url_for('poker_live', ref=night_db.ref, view='invitation'),
    'act_url': flask.url_for('poker_act', ref=night_db.ref, view='invitation'),
  }


def live_part(night_db, user_db, error=None):
  """The part of the page that every phone asks for again, as this visitor sees
  it."""
  state = reads_invitation(user_db, night_db)
  if state:
    context = invitation_context(night_db, user_db, state, error)
    return flask.render_template('poker/invitation_live.html', **context)
  return flask.render_template('poker/night_live.html', **live_context(night_db, user_db, error))


def invitation_page(night_db, user_db, state, preview=False):
  return flask.render_template(
    'poker/invitation.html',
    html_class='poker-invite-page',
    title=_('Πρόσκληση'),
    preview=preview,
    **invitation_context(night_db, user_db, state),
  )


@app.route('/poker/<ref>/invitation/')
def poker_invitation(ref):
  """The invitation by itself: for an admin who is asked too, for whoever reads it again
  (keeps_invitation), and for the host, who sees what the people on the list see, and
  what comes after a yes or a no (?said=). That is only to look: nothing is saved."""
  night_db = get_night(ref)
  user_db = me_db()
  if reads_invitation(user_db, night_db):
    return flask.redirect(night_url(night_db))  # it is still the night's own page
  said = flask.request.args.get('said')
  if poker_store.invitation_state(user_db, night_db) and not said:
    state = answers_invitation(user_db, night_db) or 'again'
    return invitation_page(night_db, user_db, state)
  if shares_invitation(user_db, night_db):
    state = said if said in ('in', 'no') else 'asked'
    return invitation_page(night_db, user_db, state, preview=True)
  if not keeps_invitation(user_db, night_db):
    flask.abort(404)
  return invitation_page(night_db, user_db, 'again')


def game_story(night_db, players):
  """poker_stats.story() with the players as the page shows them."""
  found = poker_stats.story(night_db)
  views = dict((view['id'], view) for view in players)
  found['first_out'] = views.get(found['first_out'])
  if found['rebuyer']:
    pid, rebuys = found['rebuyer']
    found['rebuyer'] = dict(views[pid], rebuys=rebuys)
  return found


def tour_context(night_db, context, now):
  """What a tournament's page adds: the clock, what is open, the places,
  the payouts and the Elo."""
  setup = night_db.setup
  clock = poker_tour.normalize(night_db.clock, setup, now)
  levels = setup['levels']
  level = clock['level']
  open_night = night_db.status != 'closed'
  late = poker_tour.late_open(clock, setup)
  addon = poker_tour.addon_open(clock, setup)
  players = context['players']
  the_pot = context['pot']
  deal = night_db.deal or None
  table = poker_tour.payouts(the_pot, night_db.actions, night_db.payouts)
  places = {}
  for place, pids in poker_tour.standings(night_db.actions, deal):
    for pid in pids:
      places[pid] = place
  done = poker_tour.finished(night_db.actions, deal)
  prizes = poker_tour.prizes(the_pot, night_db.actions, night_db.payouts, deal) if done else {}
  elo = poker_store.elo_of(night_db)
  out = poker_tour.replay(night_db.actions)[2]
  left = [p for p in players if p['line']['playing']]
  for view in players:
    line = view['line']
    view['place'] = places.get(view['id'])
    view['prize'] = prizes.get(view['id'])
    view['elo'] = elo.get(view['id'])
    room = poker_tour.room(line, clock, setup)
    buys = open_night and late and view['acts'] and not done
    # Two buy-ins in and the clock hasn't started: a note instead of buttons.
    view['waits'] = buys and setup['kind'] == 'rebuy' and not room
    view['can_buy'] = buys and not view['waits']
    view['can_double'] = view['can_buy'] and setup['kind'] == 'rebuy' and room > 1
    view['can_addon'] = (
      open_night and addon and view['acts'] and line['playing'] and not line['addon']
    )
    # The most in one go, only in the add-on break; also for who went out.
    view['can_max'] = (
      view['can_buy'] and addon and clock['break'] and line['entries'] and not line['addon']
    )
    view['can_bust'] = open_night and view['acts'] and line['playing'] and len(left) > 1
    view['can_swap'] = (
      open_night and context['host'] and view['id'] in out and view['id'] != out[-1]
    )
  if not open_night or done:
    # The table: places first.
    players.sort(key=lambda v: (v['place'] or 999, v['name'].lower()))
  chips = sum(p['line']['chips'] for p in players)
  # The bubble: the next one out is the last to leave with nothing. Only once
  # the field is closed, and not when the winner takes it all.
  paid = len([cents for cents in table if cents])
  playing_on = open_night and clock['started'] and not late and not done and paid > 1
  return {
    'setup': setup,
    'clock': clock,
    'level_no': level + 1,
    'blinds_now': levels[level],
    'blinds_next': levels[level + 1] if level + 1 < len(levels) else None,
    'clock_left': int(max(0, clock['left'])),
    'break_in': None if done or not open_night else poker_tour.break_in(clock, setup),
    'breaks': poker_tour.breaks(setup),
    'minute_choices': poker_tour.minute_choices(clock, setup),
    'break_minutes': poker_tour.BREAK,
    'closes_field': clock['break'] and level + 1 == setup['late'],
    'clock_running': poker_tour.running(clock),
    'shows_timer': done or not open_night or poker_tour.shows_timer(clock, setup),
    'eta': eta(night_db, clock, now) if open_night and not done else '',
    'late': late,
    'addon': addon,
    'max_cost': poker_tour.max_cost(setup) if addon else None,
    # The add-on break: who is still in and hasn't taken theirs.
    'addon_left': [p for p in left if not p['line']['addon']]
    if addon and clock['break'] and open_night and not done
    else None,
    'left': len(left),
    'entrants': poker_tour.entrants(night_db.actions),
    'average': chips // len(left) if left else 0,
    'payout_table': table,
    'payout_fixed': not late,
    # What whoever goes out now takes, once nobody can come in any more.
    'out_takes': None if late else table[len(left) - 1] if 0 < len(left) <= len(table) else 0,
    'levels': levels,
    'bubble': playing_on and len(left) == paid + 1,
    'in_money': playing_on and len(left) <= paid,
    'done': done,
    'bubble_out': poker_stats.bubble_out(night_db) if context['sees_money'] else None,
    'story': game_story(night_db, players) if done else None,
    'deal': deal,
    'undecided': poker_stats.undecided(night_db),
    'is_playing': bool(context['me']) or context['host'],
    'can_close': context['host'] and open_night and done,
    'can_deal': context['host'] and open_night and not done and len(left) >= 2,
    'deal_total': poker_tour.deal_total(the_pot, night_db.actions, night_db.payouts),
    'warning': poker_tour.WARNING,
    'tables': setup.get('tables') or 1,
    'suggested_tables': poker_tour.tables_for(len(players)),
    'length': length_text(poker_tour.length(setup, len(players)))
    if not clock['started'] and open_night
    else '',
  }


@app.route('/invitation/<token>/')
def sealed_invitation(token):
  """The link of an invitation only night. It opens for whoever is on the list,
  once we know who they are; for everyone else there is nothing here. Neither
  the address, nor the sign-in page that it shows first, nor what a chat makes
  of it says what it is about. The name of this function doesn't start with
  poker_, or that page would wear the lights of the poker ones (seasons.py)."""
  night_db = poker_store.by_invitation(token)
  if not night_db:
    flask.abort(404)
  user_db = me_db()
  if night_db.secret and not user_db:
    response = flask.make_response(
      auth.signin_page(
        util.get_next_url(flask.request.path),
        share_title=_('Έχεις πρόσκληση'),
        description=_('Είναι μόνο για σένα. Πάτα για να την ανοίξεις.'),
        og_image=flask.url_for('sealed_invitation_card', token=token),
      )
    )
    response.headers['Cache-Control'] = 'private, no-store'
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response
  if poker_store.listed(user_db, night_db):
    poker_store.remember(night_db)  # they may be here before their phone tells them
  if not poker_store.knows(user_db, night_db):
    flask.abort(404)
  if answers_invitation(user_db, night_db) and 'night' not in flask.request.args:
    return flask.redirect(invitation_url(user_db, night_db))
  return flask.redirect(night_url(night_db))


@app.route('/invitation/<token>/card.jpg')
def sealed_invitation_card(token):
  """What a chat shows of that link, for as long as it tells nothing: its envelope."""
  night_db = poker_store.by_invitation(token)
  if not night_db or not night_db.secret:
    flask.abort(404)
  words = 'Έχεις πρόσκληση', 'Για τα μάτια σου μόνο'
  return jpg(drawn(og_cards.sealed_card, *words, wears_lights()), 3600, private=True)


def show_at(night_db):
  """When the countdown after the big button gets to zero, in milliseconds (site/poker.ts).
  None before the button, and once the night has begun."""
  if not night_db.showtime or not poker_store.waits_start(night_db):
    return None
  return epoch(night_db.showtime)


def epoch(when):
  return int(when.replace(tzinfo=UTC).timestamp() * 1000)


def is_mine(night_db):
  """The big button was pressed on this device, so the announcer is heard from it."""
  at = show_at(night_db)
  return bool(at) and flask.session.get(DEALER) == at


def stage_for(stage, night_db):
  """What the page around the live part goes by (site/poker.ts). A script that is too old for
  what comes gets something else: it asks for the whole page then, and that one loads the new
  script and the new styles (bit/new_script.html). The first one is from before the countdown,
  and the second from before a cash night was one table (poker-one-table.css)."""
  script = flask.request.headers.get('X-Poker')
  if script == '1' and show_at(night_db):
    return '%s ten' % stage
  one_table = not night_db.tournament and not poker_store.waits_start(night_db)
  return '%s one' % stage if script in ('1', '2') and one_table else stage


def just_began(night_db, me):
  """For the confetti on every page of a special night that is open when it begins, or
  opens right after (site/deal-show.ts): when that was and what time it is, in milliseconds,
  and good luck to whoever plays."""
  if night_db.status != 'live' or not night_db.began:
    return None
  began, now = epoch(night_db.began), epoch(datetime.utcnow())
  luck = _('Καλή τύχη, {name}!', name=me['name']) if me else _('Καλή τύχη σε όλους!')
  return {'began': began, 'now': now, 'luck': luck}


@app.route('/poker/<ref>/')
def poker_night(ref):
  night_db = get_night(ref)
  key = flask.request.args.get('k')
  if key:
    if key == night_db.token:
      poker_store.remember(night_db)
    return flask.redirect(night_url(night_db))
  user_db = me_db()
  if not poker_store.can_view(user_db, night_db):
    return closed_door(user_db, night_db)
  if night_db.special and poker_store.invitation_state(user_db, night_db) == 'asked':
    note_that_opened(user_db, night_db)
  state = reads_invitation(user_db, night_db)
  if state:
    return invitation_page(night_db, user_db, state)
  host_db = night_db.user_key.get() if night_db.user_key else None
  context = live_context(night_db, user_db)
  if night_db.status == 'live':
    context['house'] = night_house(night_db, user_db)  # only its rules, around the live part
  shows_place = poker_store.sees_place(user_db, night_db)
  shows_link = (
    night_db.status != 'closed'
    and not night_db.private
    and (
      context['host'] or poker_store.at_table(user_db, night_db) or poker_store.is_member(user_db)
    )
  )
  shows_link = shows_link or shares_invitation(user_db, night_db)
  # A guest who made an account later (plan point 10).
  link_guests = link_members = None
  if may_link(user_db, night_db):
    link_guests = [p for p in night_db.players if not p['user']]
    if link_guests:
      taken = set(p['user'] for p in night_db.players if p['user'])
      link_members = sorted(
        (db for db in model.User.members() if db.key.id() not in taken),
        key=lambda db: (db.nickname or db.name or '').lower(),
      )
  return flask.render_template(
    'poker/night.html',
    link_guests=link_guests,
    link_members=link_members,
    hosts=poker_store.hosts(night_db, user_db)
    if poker_store.can_hand_over(user_db, night_db)
    else None,
    stays_theirs=stays_theirs(user_db, night_db),
    html_class='poker-night-page',
    title=poker_store.name_text(night_db) or _('Βραδιά πόκερ'),
    og_image=night_picture(night_db),
    host_db=host_db,
    fresh=just_began(night_db, context['me']),
    when=poker_store.when_text(night_db),
    name=poker_store.name_text(night_db),
    place=poker_store.place_text(night_db) if shows_place else '',
    starts_local=poker_store.to_local(night_db.starts_at),
    table_link=table_link(night_db) if shows_link else None,
    shows_rules=poker_store.is_member(user_db) or poker_store.reads_rules(user_db, night_db),
    is_own=poker_store.is_own(user_db, night_db),
    my_invitation=poker_store.invitation_state(user_db, night_db),
    keeps_invitation=keeps_invitation(user_db, night_db),
    front_page=night_db.status == 'closed'
    and not (night_db.demo or night_db.rehearsal)
    and poker_store.is_member(user_db)
    and poker_news.is_big(night_db),
    **context,
  )


def note_that_opened(user_db, night_db):
  """It is only for a number on TV, so nobody is left without their invitation for it."""
  try:
    poker_store.opened(user_db, night_db)
  except Exception:
    app.logger.exception('poker.note_that_opened failed')


@app.route('/poker/<ref>/link.jpg')
def og_night(ref):
  """The picture of a night with a name of its own, only for whoever sees its page. Those
  who get the invitation instead don't: its link tells nothing."""
  night_db, user_db = get_night(ref), me_db()
  sees = poker_store.can_view(user_db, night_db) and not reads_invitation(user_db, night_db)
  if night_db.special not in poker_store.SPECIALS or not sees:
    flask.abort(404)
  card = drawn(
    og_cards.night_card,
    poker_store.name_text(night_db),
    'Μόνο με πρόσκληση',
    'Μην το πεις σε κανέναν.',
    wears_lights(),
  )
  return jpg(card, 3600, private=True)


@app.route('/poker/<ref>/live/')
def poker_live(ref):
  """The live part of the page; 204 when nothing changed since ?step=."""
  night_db = get_night(ref)
  user_db = me_db()
  if not poker_store.can_view(user_db, night_db):
    flask.abort(404)
  step = flask.request.args.get('step')
  big = flask.request.args.get('view') == 'clock' and night_db.tournament
  if step == step_of(night_db, datetime.utcnow()):
    response = flask.make_response('', 204)
  elif big:
    response = flask.make_response(
      flask.render_template('poker/clock_live.html', **live_context(night_db, user_db))
    )
  else:
    response = flask.make_response(live_part(night_db, user_db))
  response.headers['Cache-Control'] = 'no-store'
  return response


def letter():
  """The invitation to the special night, as the Poker page shows it: a letter on its
  table (poker/letter.html), sealed until they say yes or no. After a yes it stays
  there, open, to read again until the night ends (Lipis, 2026-12-27). While the night
  is a rehearsal its host has it, to see what the others will find, and what they will
  have after a yes (?said=in)."""
  user_db = me_db()
  night_db = poker_store.special_night() if user_db else None
  if not night_db:
    return None
  tries = night_db.rehearsal and poker_store.is_own(user_db, night_db)
  if tries:
    said = 'in' if flask.request.args.get('said') == 'in' else None
    state = said or 'asked'
    url = flask.url_for('poker_invitation', ref=night_db.ref, said=said)
  else:
    state = poker_store.invitation_state(user_db, night_db)
    url = invitation_url(user_db, night_db)
  if state not in ('asked', 'in'):
    return None
  name = user_db.nickname or user_db.name
  return {
    'url': url,
    'number': poker_notify.number(night_db, user_db.key.id()) if state == 'in' else None,
    'name': name,
    'letters': by_hand(name),
    'demo': tries,
  }


def by_hand(name):
  """How wide a name is on that letter, in small letters: a capital takes one and a
  half. A long name goes in two lines, and both have to fit under the stamp."""

  def width(words):
    text = ' '.join(words)
    return len(text) + sum(letter.isupper() for letter in text) / 2

  words = name.split()
  if width(words) <= 12:
    return width(words)
  halves = [(words[:i], words[i:]) for i in range(1, len(words) + 1)]
  return max(11, min(max(map(width, half)) for half in halves))


app.jinja_env.globals['poker_letter'] = letter


@app.route('/poker/<ref>/clock/')
def poker_clock(ref):
  """The big clock: a tournament's level, blinds and time on a screen at
  the table, for anyone who can see the night."""
  night_db = get_night(ref)
  user_db = me_db()
  if not poker_store.can_view(user_db, night_db):
    return closed_door(user_db, night_db)
  if not night_db.tournament:
    # A cash game has none. The screen may still show the demo before this one.
    return flask.redirect(night_url(night_db))
  context = live_context(night_db, user_db)
  context['live_url'] = flask.url_for('poker_live', ref=night_db.ref, view='clock')
  return flask.render_template(
    'poker/clock.html',
    html_class='poker-big-page',
    title=_('Το ρολόι'),
    **context,
  )


@app.route('/poker/<ref>/host/', methods=['POST'])
@auth.login_required
def poker_host(ref):
  """A tap on a name and the night has another host, with an Undo (Lipis, 2026-12-27).
  The new one hears it ten minutes later, a minute while it is on (club_notify.py), and
  the phones at the table ask for the page again by themselves (stage). An invitation only
  night is out of the last one's hands from that moment, so there it asks first and has no
  Undo."""
  night_db = get_night(ref)
  user_db = auth.current_user_db()
  over = night_db.status == 'closed' and poker_store.is_host(user_db, night_db)
  if not over and not poker_store.can_hand_over(user_db, night_db):
    flask.abort(403)
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  if over:  # while they were looking at the names
    flask.flash(_(ERRORS[poker.CLOSED]), category='danger')
    return flask.redirect(night_url(night_db))
  host_db = member_of(flask.request.values.get('user', type=int))
  if not poker_store.can_host(host_db):
    flask.flash(_('Διάλεξε ένα μέλος.'), category='danger')
    return flask.redirect(night_url(night_db))
  if host_db.key == night_db.user_key:
    return flask.redirect(night_url(night_db))  # a second tap
  was_db = night_db.user_key.get() if night_db.user_key else None
  was_at = poker_store.place_name(night_db)
  undo = flask.request.args.get('undo')  # what it takes back: the 'host', or the 'place' too
  given_db, error = poker_store.hand_over(night_db, host_db, moves=undo != 'host')
  if error:
    flask.flash(_(ERRORS[error]), category='danger')
  elif not undo:
    text = _('Νέος οικοδεσπότης: {name}.', name=host_db.nickname or host_db.name)
    if poker_store.place_name(given_db) != was_at:
      text += ' %s.' % poker_store.place_text(given_db)
    if heard := club_notify.queue_new_host(given_db, user_db):
      text += ' ' + club_notify.hears(host_db, heard, user_db)
    if poker_store.can_host(was_db) and not given_db.secret:
      undo = 'place' if given_db.place != night_db.place else 'host'
      undo_url = flask.url_for('poker_host', ref=ref, user=was_db.key.id(), undo=undo)
      util.flash_undo(text, _('Αναίρεση'), undo_url)
    else:
      flask.flash(text, category='success')
    if not poker_store.knows(user_db, given_db):
      return flask.redirect(flask.url_for('club_poker'))  # until they are invited too
  return flask.redirect(night_url(night_db))


def stays_theirs(user_db, night_db):
  """Whether an invitation only night that they give to another host is still theirs to run:
  for an admin always, and for the owner if they are at its table, once it is no demo."""
  if not poker_store.is_owner(user_db):
    return False
  return user_db.admin or (not night_db.rehearsal and poker_store.at_table(user_db, night_db))


def may_link(user_db, night_db):
  """A guest of a real night becomes the member that they are."""
  return not night_db.demo and may_fix(user_db, night_db)


@app.route('/poker/<ref>/link/', methods=['POST'])
@auth.login_required
def poker_link(ref):
  """A guest made an account later, and their place on the night moves to it (plan
  point 10). Their places, money and the Elo follow."""
  night_db = get_night(ref)
  user_db = auth.current_user_db()
  if not may_link(user_db, night_db):
    flask.abort(403)
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  guest_id = flask.request.form.get('player', '')
  member_db = member_of(flask.request.form.get('user', type=int))
  if not member_db:
    flask.flash(_('Διάλεξε ένα μέλος.'), category='danger')
    return flask.redirect(night_url(night_db))

  def link(db):
    new_id = poker.link_guest(
      db.players, db.actions, db.deal, guest_id, member_db.key.id(), db.brings
    )
    if not new_id:
      return 'no-link'
    poker_gus.renamed(db, guest_id, new_id)
    return None

  _db, error = poker_store.change(night_db, link)
  if error:
    flask.flash(_('Δεν γίνεται: το μέλος είναι ήδη στη βραδιά.'), category='danger')
  else:
    flask.flash(
      _(
        'Η θέση του καλεσμένου πέρασε στο μέλος {name}.', name=member_db.nickname or member_db.name
      ),
      category='success',
    )
  return flask.redirect(night_url(night_db))


HOLE = 0.25  # of a side: the middle of an invitation's code, for its glasses


def invitation_qr(link):
  """An invitation's code as a picture of its own, with lights and champagne. A
  quarter of a code can be missing (error='q'), so its middle holds two glasses."""
  size, squares = qr_code.squares_of(link, 'q', HOLE)
  return flask.render_template('poker/invitation_qr.svg', size=size, squares=squares)


@app.route('/poker/<ref>/qr.svg')
def poker_qr(ref):
  """The table's link as a QR code, for whoever may hand it out."""
  import segno

  night_db = get_night(ref)
  user_db = me_db()
  if night_db.status == 'closed' or not poker_store.can_view(user_db, night_db):
    flask.abort(404)
  if night_db.private and not shares_invitation(user_db, night_db):
    flask.abort(404)
  if night_db.private:
    picture = invitation_qr(table_link(night_db))
  else:
    out = io.BytesIO()
    segno.make(table_link(night_db), error='m').save(
      out, kind='svg', scale=8, border=2, dark='#212529', light='#ffffff', xmldecl=False
    )
    picture = out.getvalue()
  response = flask.make_response(picture)
  response.headers['Content-Type'] = 'image/svg+xml'
  response.headers['Cache-Control'] = 'private, max-age=3600'
  return response


###############################################################################
# Taps
###############################################################################
def amount_cents(form):
  """A quick amount (whole euros) or the one typed in."""
  typed = form.get('custom')
  if typed and typed.strip():
    return poker.parse_cents(typed)
  quick = form.get('amount')
  return poker.parse_cents(quick) if quick else None


@app.route('/poker/<ref>/act/', methods=['POST'])
def poker_act(ref):
  night_db = get_night(ref)
  user_db = me_db()
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  if not poker_store.can_view(user_db, night_db):
    flask.abort(404)
  form = flask.request.form
  what = form.get('do', '')
  now = datetime.utcnow()
  host = poker_store.is_host(user_db, night_db)
  error = None

  if what == 'me':
    # A guest on the table's link says which name is theirs.
    player = poker.find(night_db.players, form.get('player'))
    if not user_db and player and not player['user']:
      poker_store.set_guest_me(night_db, player['id'])
  elif what == 'notme':
    poker_store.set_guest_me(night_db, None)
  elif flask.request.args.get('made', night_db.made) == night_db.made:
    error = tap(night_db, user_db, what, form, host, now)
    if form.get('again') and error in (poker.TAPPED, 'no-undo'):
      error = None  # it had gone through the first time, only the answer was lost

  if flask.request.headers.get('X-Poker'):
    night_db = poker_store.by_ref(ref) or night_db
    response = flask.make_response(live_part(night_db, user_db, error))
    response.headers['Cache-Control'] = 'no-store'
    return response
  if error:
    flask.flash(_(ERRORS.get(error, ERRORS['not-yours'])), category='danger')
  return flask.redirect(night_url(night_db))


def member_of(member_id):
  """Whoever this is, if they can play: nobody from the teams (teams.py) can."""
  member_db = model.User.get_by_id(member_id) if member_id else None
  return member_db if member_db and member_db.active and not member_db.outsider else None


def seat_member(night_db, member_id, host, now):
  """The host puts a member at the table. Returns an error code, or None."""
  if not host:
    return 'not-host'
  if night_db.status == 'closed':
    return poker.CLOSED
  if not member_of(member_id):
    return poker.NO_PLAYER

  def sit(db):
    poker.add_member(db.players, member_id, now)

  return poker_store.change(night_db, sit)[1]


def tap(night_db, user_db, what, form, host, now):
  """One tap on the night. Returns an error code, or None."""
  me = poker_store.me_id(user_db, night_db)
  player_id = form.get('player') or me
  if not what:
    return None  # just the page again

  if what in ('yes', 'no', 'forget'):
    # An invitation: its own member answers, or whoever runs the night for them.
    member_id = form.get('user', type=int) or (user_db.key.id() if user_db else 0)
    own = bool(user_db and member_id == user_db.key.id())
    if not night_db.private or not (host or own):
      return 'not-yours'
    if what == 'forget' and not host:
      return 'not-host'
    if night_db.status == 'closed':
      return poker.CLOSED
    said = 'in' if what == 'yes' else what
    return poker_store.answer(night_db, member_id, said, now, by_host=host, own=own)

  if what in ('official', 'rehearsal', 'over', 'count', 'hold', 'curtain', 'begin'):
    # A special night: its host's switch between the rehearsal and the real one,
    # the rehearsal from its beginning, and the big start button: ten minutes on every
    # screen, that they can stop, then the announcer begins, and then the night.
    if not host or not night_db.special:
      return 'not-host'
    if what == 'official':
      return poker_notify.go_official(night_db, now)
    if what == 'rehearsal':
      return poker_notify.go_back(night_db)
    if what == 'over':
      return poker_notify.start_over(night_db)
    if what == 'count':
      error, showtime = poker_notify.count(night_db, now)
      if showtime:
        flask.session[DEALER] = epoch(showtime)
      return error
    if what == 'hold':
      return poker_notify.hold(night_db)
    if what == 'curtain':
      return poker_notify.curtain(night_db, now, form.get('gone', type=float))
    return poker_notify.start(night_db, now)

  if what == 'in':
    if not poker_store.can_sit(user_db, night_db):
      return 'not-yours'
    if str(user_db.key.id()) in (night_db.invited or {}):
      return poker_store.answer(night_db, user_db.key.id(), 'in', now, by_host=host)

    def sit(db):
      poker.add_member(db.players, user_db.key.id(), now)

    return poker_store.change(night_db, sit)[1]

  if what == 'guest':
    # The host or a member playing adds a guest by name; someone on the
    # table's link with no account adds themselves.
    member_id = form.get('user', type=int)
    if member_id and night_db.private:
      if not host:
        return 'not-host'
      if night_db.status == 'closed':
        return poker.CLOSED
      if not member_of(member_id):
        return poker.NO_PLAYER
      return poker_store.invite(night_db, member_id)
    if member_id:
      return seat_member(night_db, member_id, host, now)
    name = poker.guest_name(form.get('name'))
    if not name:
      return 'no-name'
    adds_self = not user_db and not poker_store.guest_me(night_db)
    if night_db.status == 'closed':
      return poker.CLOSED
    if night_db.private and not host:
      return 'not-host'
    if not (host or poker_store.at_table(user_db, night_db) or adds_self):
      return 'not-yours'
    added = {}

    def seat_guest(db):
      added['player'] = poker.add_guest(db.players, name, now)

    night_db, error = poker_store.change(night_db, seat_guest)
    if not error and adds_self and added.get('player'):
      poker_store.set_guest_me(night_db, added['player']['id'])
    return error

  if what == 'reopen':

    def reopen(db):
      if db.status != 'closed':
        return None
      if not poker_store.can_reopen(user_db, db):
        return 'not-admin' if db.forgotten else 'not-host'
      poker_store.reopen(db)

    return poker_store.change(night_db, reopen)[1]

  if what in ('gus-deal', 'gus-shout', 'gus-move'):
    return gus_hand.tap(night_db, user_db, what, form, now)

  if what == 'has':
    # What their own place has for the game, on this night and on every other.
    if night_db.demo or not poker_house.lives_there(user_db, night_db):
      return 'not-yours'
    said, thing = house_rules.covered(form), form.get('thing')
    if thing:  # only this one, that wasn't there
      if thing not in said:
        return 'not-yours'
      said = {thing: said[thing]}
    poker_house.save(user_db, has=said)
    return None

  if night_db.status == 'closed':
    return poker.CLOSED

  if what == 'bring':
    # What the place hasn't got for the game, or whoever has a better one: that only the
    # host says. Nobody hears of it: whoever looks sees it.
    thing, who, yes = form.get('thing') or '', form.get('who') or me, form.get('yes') == '1'
    ours = who == me and not (yes and thing.startswith(house_rules.BETTER))

    def bring(db):
      known = thing.removeprefix(house_rules.BETTER) in dict(house_rules.SUPPLIES)
      if not known or not poker.find(db.players, who) or not (host or ours):
        return 'not-yours'
      db.brings = poker.bring(db.brings, thing, who, yes, picked=not ours)

    return poker_store.change(night_db, bring)[1]

  if what == 'pack':
    # A bottle or a tablet of their own, or not after all. Nobody hears of it either.
    thing, out = form.get('thing') or '', form.get('out') or ''

    def pack(db):
      if not poker_store.packs_bags(db):
        return 'not-yours'
      if not poker.find(db.players, me) or not bags.known(thing or out):
        return 'not-yours'
      db.bags = bags.pack(db.bags, me, thing or out, bool(thing))
      db.glasses = bags.poured(db.glasses, me, thing or out, bool(thing))

    return poker_store.change(night_db, pack)[1]

  if what == 'glass':
    # What they drink, whatever they bring: before it starts, and in the middle of it.
    drink = form.get('thing') or ''

    def pour(db):
      if (
        not poker_store.has_glasses(db)
        or not poker.find(db.players, me)
        or drink not in bags.pours(db.bags)
      ):
        return 'not-yours'
      db.glasses = {**(db.glasses or {}), me: drink}

    return poker_store.change(night_db, pour)[1]

  if what == 'slice':
    flask.g.bite = player_id

    def bite(db):
      if not poker_store.has_glasses(db) or now < poker_store.midnight(db):
        return 'not-yours'
      if pie.next_slice(db.slices, db.players, player_id, False) != player_id:
        return None  # a second tap, or somebody was faster
      if player_id != me and not (host and not poker.find(db.players, player_id)['user']):
        return 'not-yours'
      db.slices = pie.bite(db.slices, player_id, db.players)

    return poker_store.change(night_db, bite)[1]

  if what == 'leave':
    player = poker.find(night_db.players, player_id)
    if not player:
      return poker.NO_PLAYER
    if not (host or player['id'] == me):
      return 'not-yours'

    def stand_up(db):
      if not poker.can_leave(db.players, db.actions, player['id']):
        return 'has-money'
      if not can_leave(db, player['id'], player['id'] == me):
        return 'game-on'
      db.players = poker.remove(db.players, player['id'])
      key = str(player['user'])
      if key in (db.invited or {}):
        db.invited = dict(db.invited, **{key: 'no'})
        if player['id'] == me:
          poker_store.answered(db, key, 'no')

    return poker_store.change(night_db, stand_up)[1]

  if night_db.tournament:
    return tour_tap(night_db, user_db, what, form, host, now, me, player_id)

  if what in ('buy', 'out'):
    player = poker.find(night_db.players, player_id)
    if not poker_store.can_act_for(user_db, night_db, player):
      return 'not-yours'
    cents = amount_cents(form)
    by = me or player['id']
    made = []

    def money_tap(db):
      if poker_store.waits_start(db):
        return 'no-start'
      if poker.tapped(db.actions, player['id'], form.get('seen')):
        return poker.TAPPED
      first = poker.next_number(db.actions)
      if what == 'buy':
        _action, error = poker.add_money(
          db.players, db.actions, player['id'], cents, poker_store.max_now(db, now), by, now
        )
      else:
        _action, error = poker.cash_out(db.players, db.actions, player['id'], cents, by, now)
      if not error and db.status == 'open':
        db.status = 'live'
      made[:] = range(first, poker.next_number(db.actions))
      return error

    night_db, error = poker_store.change(night_db, money_tap)
    if not error:
      poker_table_notify.queue(night_db, made)
    return error

  if what == 'undo':
    number = form.get('n', type=int)
    if not me and not host:
      return 'not-yours'

    def take_back(db):
      if not poker.undo(db.actions, number, me or '', now, host=host):
        return 'no-undo'

    return poker_store.change(night_db, take_back)[1]

  if not host:
    return 'not-host'

  if what in ('seats', 'max') and night_db.special:
    return 'edit-only'

  if what in ('seats', 'stay'):
    # From the host's button, or the answer to the offer of new ones, that says which offer it
    # saw: a tap that arrives twice, or from two phones, moves nobody twice.
    offer = form.get('offer')

    def deal(db):
      if (offer or what == 'stay') and offer != poker_store.offers_seats(db, now):
        return poker.TAPPED
      if what == 'seats':
        poker_store.deal_seats(db, now)
      else:
        db.seated = now

    return poker_store.change(night_db, deal)[1]

  if what == 'max':
    value = form.get('max', type=int)
    if not value or value < 1 or value > poker.MAX_LIMIT:
      return poker.NO_AMOUNT

    def set_max(db):
      poker_store.set_max(db, value, now)

    return poker_store.change(night_db, set_max)[1]

  if what == 'close':

    def close(db):
      if not poker.can_close(db.actions):
        return 'not-closing'
      poker_store.finish(db, now)

    return poker_store.change(night_db, close)[1]

  return 'not-yours'


def tour_tap(night_db, user_db, what, form, host, now, me, player_id):
  """A tap on a tournament. Returns an error code, or None."""

  def broken(acts):
    return poker_tour.replay(acts)[3]

  if what in ('buy', 'addon', 'max', 'bust'):
    player = poker.find(night_db.players, player_id)
    if not poker_store.can_act_for(user_db, night_db, player):
      return 'not-yours'
    by = me or player['id']
    times = form.get('times', type=int) or 1
    made = []

    def money_tap(db):
      if poker.tapped(db.actions, player['id'], form.get('seen')):
        return poker.TAPPED
      first = poker.next_number(db.actions)
      clock = poker_tour.normalize(db.clock, db.setup, now)
      if db.deal:
        return poker.CLOSED
      if what == 'buy':
        _action, error = poker_tour.buy_in(
          db.players, db.actions, db.setup, clock, player['id'], times, by, now
        )
      elif what == 'addon':
        _action, error = poker_tour.add_on(
          db.players, db.actions, db.setup, clock, player['id'], by, now
        )
      elif what == 'max':
        _action, error = poker_tour.max_out(
          db.players, db.actions, db.setup, clock, player['id'], by, now
        )
      else:
        _action, error = poker_tour.bust(db.players, db.actions, player['id'], by, now)
      if not error and db.status == 'open':
        db.status = 'live'
      made[:] = range(first, poker.next_number(db.actions))
      return error

    night_db, error = poker_store.change(night_db, money_tap)
    if not error:
      poker_table_notify.queue(night_db, made)
    return error

  if what == 'undo':
    number = form.get('n', type=int)
    if not me and not host:
      return 'not-yours'

    def take_back(db):
      if not poker.undo(db.actions, number, me or '', now, host=host, broken=broken):
        return 'no-undo'

    return poker_store.change(night_db, take_back)[1]

  # The clock: anyone playing tonight (and the host).
  if what in ('pause', 'resume', 'minutes', 'level', 'next'):
    if not (host or poker.find(night_db.players, me)):
      return 'not-yours'
    minutes = poker.parse_cents(form.get('minutes'))
    level = form.get('level', type=int)

    def tick(db):
      if not (db.clock or {}).get('started'):
        return 'not-started'
      if what == 'pause':
        db.clock = poker_tour.pause(db.clock, db.setup, now)
      elif what == 'resume':
        db.clock = poker_tour.resume(db.clock, db.setup, now)
      elif what == 'minutes' and form.get('minutes') == poker_tour.MORE:
        db.clock = poker_tour.add_minutes(db.clock, db.setup, now, int(poker_tour.MORE))
      elif what == 'minutes':
        if minutes is None:
          return poker.NO_AMOUNT
        db.clock = poker_tour.set_left(db.clock, db.setup, now, minutes / 100.0)
      elif what == 'level':
        if level is None:
          return poker.NO_AMOUNT
        db.clock = poker_tour.set_level(db.clock, db.setup, now, level - 1)
      else:
        db.clock = poker_tour.next_level(db.clock, db.setup, now)

    return poker_store.change(night_db, tick)[1]

  if not host:
    return 'not-host'

  if what == 'start':

    def go(db):
      if (db.clock or {}).get('started'):
        return None
      db.clock = poker_tour.start(db.clock, db.setup, now)
      db.status = 'live'
      if not any(p.get('seat') for p in db.players):
        # As many tables as the players need; the host can deal them again.
        db.setup = dict(db.setup, tables=poker_tour.tables_for(len(db.players)))
        poker_tour.deal_tables(db.players, db.setup['tables'], random.Random())

    return poker_store.change(night_db, go)[1]

  if what == 'seats':
    tables = form.get('tables', type=int)

    def deal_seats(db):
      count = tables if tables and 1 <= tables <= 10 else poker_tour.tables_for(len(db.players))
      db.setup = dict(db.setup, tables=count)
      poker_tour.deal_tables(db.players, count, random.Random())

    return poker_store.change(night_db, deal_seats)[1]

  if what == 'swap':

    def swap(db):
      if poker.tapped(db.actions, player_id, form.get('seen')):
        return poker.TAPPED
      if not poker_tour.swap_out(db.actions, player_id):
        return 'no-undo'

    return poker_store.change(night_db, swap)[1]

  if what == 'payouts':
    # The host's own split, once the field is closed: euros a place.
    amounts = [poker.parse_cents(value) for value in form.getlist('place')]

    def set_payouts(db):
      clock = poker_tour.normalize(db.clock, db.setup, now)
      if poker_tour.late_open(clock, db.setup):
        return 'field-open'
      if any(a is None for a in amounts) or sum(amounts) != poker_tour.replay(db.actions)[0]:
        return 'bad-payouts'
      db.payouts = amounts

    return poker_store.change(night_db, set_payouts)[1]

  if what == 'deal':
    deal = {}
    for key, value in form.items():
      if key.startswith('deal-'):
        deal[key[5:]] = poker.parse_cents(value)

    def make_deal(db):
      if any(v is None for v in deal.values()):
        return poker.NO_AMOUNT
      the_pot = poker_tour.replay(db.actions)[0]
      if poker_tour.check_deal(the_pot, db.actions, deal, db.payouts):
        return poker_tour.BAD_DEAL
      db.deal = deal
      db.clock = dict(db.clock or poker_tour.new_clock(), dealt=poker.stamp(now))

    return poker_store.change(night_db, make_deal)[1]

  if what == 'nodeal':

    def no_deal(db):
      db.deal = None

    return poker_store.change(night_db, no_deal)[1]

  if what == 'close':

    def close(db):
      if not poker_tour.finished(db.actions, db.deal):
        return 'not-done'
      poker_store.finish(db, now)

    return poker_store.change(night_db, close)[1]

  return 'not-yours'


###############################################################################
# Admin > Poker: every night there is, whatever the Poker page shows. Only its date
# and place change here, or it goes altogether: "if it happened, it happened", so
# nothing here touches the game (Lipis, 2026-12-24)
###############################################################################
def admin_state(night_db, now):
  """(what the admin list says of a night, the colour of its pill)."""
  if night_db.status == 'live':
    return 'Live', 'ok'
  if night_db.status == 'closed':
    return ('Closed by itself', 'warn') if night_db.forgotten else ('Finished', '')
  return ('Coming', 'ok') if night_db.starts_at > now else ('Not started', 'warn')


def day_time(value, now):
  """A UTC time as the admin pages show it, 'Sat 26 Dec, 21:00': with a year
  only when it isn't this one, and only the hour may go to the next line."""
  local = poker_store.to_local(value)
  this_year = local.year == poker_store.to_local(now).year
  day = local.strftime('%a %-d %b' if this_year else '%a %-d %b %Y')
  return '%s, %s' % (day.replace(' ', '\u00a0'), local.strftime('%H:%M'))


def admin_name(night_db):
  name = poker_store.name_text(night_db) or KIND_LABELS[night_db.kind]
  return 'Demo: ' + name if night_db.demo or night_db.rehearsal else name


def admin_title(night_db):
  """'Cash game, Sat 26 Dec, 21:00': which night a message is about."""
  return '%s, %s' % (admin_name(night_db), day_time(night_db.starts_at, datetime.utcnow()))


def admin_row(night_db, people, now):
  """What the tables say of a night; `people` is {user key: User}."""
  state, colour = admin_state(night_db, now)
  return {
    'db': night_db,
    'id': night_db.key.id(),
    'name': admin_name(night_db),
    'state': state,
    'colour': colour,
    'when': day_time(night_db.starts_at, now),
    'place': poker_store.place_name(night_db),
    'made': day_time(night_db.created, now),
    'host': admin_who(people.get(night_db.user_key)),
    'players': len(night_db.players or []),
    'cents': poker_store.money_in(night_db),
  }


def admin_who(user_db):
  return (user_db.nickname or user_db.name) if user_db else 'a deleted member'


@app.route('/admin/poker/')
@auth.admin_required
def admin_poker():
  now = datetime.utcnow()
  night_dbs, deleted_dbs = poker_store.every_night(), poker_store.deleted(now)
  keys = [db.user_key for db in night_dbs + deleted_dbs + [db.night for db in deleted_dbs]]
  keys = [key for key in set(keys) if key]
  people = dict(zip(keys, ndb.get_multi(keys)))
  return flask.render_template(
    'admin/admin_poker.html',
    html_class='admin-poker',
    title='Poker',
    back_url_for='admin',
    rows=[admin_row(night_db, people, now) for night_db in night_dbs],
    deleted=[
      dict(
        admin_row(deleted_db.night, people, now),
        id=deleted_db.key.id(),
        colour='',
        left=poker_store.days_left(deleted_db, now),
        by=admin_who(people.get(deleted_db.user_key)) if deleted_db.user_key else None,
      )
      for deleted_db in deleted_dbs
    ],
    keep_days=poker_store.KEEP_DAYS,
    form=NightActionForm(),
  )


class NightBasicsForm(flask_wtf.FlaskForm):
  starts_at = wtforms.DateTimeLocalField(
    'When (Greek time)',
    [wtforms.validators.DataRequired()],
    format='%Y-%m-%dT%H:%M',
  )
  place = wtforms.StringField(
    'Yavka',  # what Lipis calls the place
    [wtforms.validators.Optional(), wtforms.validators.Length(max=model.PokerNight.PLACE_MAX)],
    filters=[util.strip_filter],
  )


@app.route('/admin/poker/<int:night_id>/', methods=['GET', 'POST'])
@auth.admin_required
def admin_poker_edit(night_id):
  night_db = model.PokerNight.get_by_id(night_id)
  if not night_db:
    flask.abort(404)
  now_local = poker_store.to_local(night_db.starts_at).replace(tzinfo=None)
  place = poker_store.place_name(night_db)
  form = NightBasicsForm(data={'starts_at': now_local, 'place': place})
  if form.validate_on_submit():

    def edit(db):
      # The form has no seconds: a time left as it was stays exactly that.
      if form.starts_at.data != now_local.replace(second=0, microsecond=0):
        db.starts_at = poker_store.to_utc(form.starts_at.data)
      db.place = form.place.data or ''

    _db, error = poker_store.change(night_db, edit)
    if error:
      flask.flash('The night is gone.', category='danger')
    else:
      flask.flash('The night is saved.', category='success')
    return flask.redirect(flask.url_for('admin_poker'))
  host_db = night_db.user_key.get() if night_db.user_key else None
  return flask.render_template(
    'admin/admin_poker_night.html',
    html_class='admin-poker-edit',
    title=admin_name(night_db),
    back_url_for='admin_poker',
    row=admin_row(night_db, {night_db.user_key: host_db}, datetime.utcnow()),
    form=form,
  )


@app.route('/admin/poker/<int:night_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_poker_delete(night_id):
  """Any night can go from here, its money too. Nothing asks first: it can
  come back, so an Undo is a tap less (Lipis, 2026-12-24)."""
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  night_db = model.PokerNight.get_by_id(night_id)
  deleted_db = poker_store.delete(night_db, auth.current_user_db()) if night_db else None
  if deleted_db:
    undo_url = flask.url_for('admin_poker_restore', deleted_id=deleted_db.key.id())
    util.flash_undo('%s is deleted.' % admin_title(deleted_db.night), 'Undo', undo_url)
  return flask.redirect(flask.url_for('admin_poker'))


@app.route('/admin/poker/deleted/<int:deleted_id>/restore/', methods=['POST'])
@auth.admin_required
def admin_poker_restore(deleted_id):
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  deleted_db = model.DeletedNight.get_by_id(deleted_id)
  if deleted_db and poker_store.restore(deleted_db):
    flask.flash('%s is back.' % admin_title(deleted_db.night), category='success')
  elif deleted_db:
    flask.flash(
      '%s stays deleted: there is a newer one, and only one can be on. Delete that one first.'
      % admin_title(deleted_db.night),
      category='danger',
    )
  return flask.redirect(flask.url_for('admin_poker'))
