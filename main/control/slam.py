"""Slam pages: one Slam with its sign-ups, live draw, bracket (or groups)
and settling up (/slam/<id>/), the list of Slams (/slams/), and what the
admins and the Tennis captain do to run one. The rules are in slams.py, the
datastore side in slam_store.py, the notifications in slam_notify.py.

A demo Slam lives at /slam/demo-<token>/: only whoever runs the Slams finds it
on the site (on /slams/), and it tells nobody anything.

The Poures Finals are a Slam with finals_year set: the best of that year's
Race hold its places and confirm them, nobody else signs up, and the format
is always the groups. They are set up with the form of /slam/new/?finals=1."""

from datetime import date
from datetime import datetime
from datetime import timedelta
import re
import zlib

from google.appengine.api import memcache
from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import avatars
import camps
import config
import fans
import i18n
from i18n import gettext as _
import model
import reasons
import seasons
import slam_notify
import slam_race
import slam_store
import slams
import teams
import util

from main import app
from . import score_replay
from .camps import finals_picture

SCORES = [(2, 0), (2, 1), (1, 0), (1, 1), (0, 1), (1, 2), (0, 2)]  # a demo's pretend results
SURFACES = ('hard', 'clay', 'grass')
NEXT_IN_LINE = 2  # how many of those waiting behind the Finals' places the page names


###############################################################################
# Helpers
###############################################################################
def get_slam(ref):
  slam_db = slam_store.by_ref(ref)
  if not slam_db:
    flask.abort(404)
  return slam_db


def slam_url(slam_db, anchor='', **kwargs):
  return flask.url_for('slam_view', ref=slam_db.ref, **kwargs) + ('#' + anchor if anchor else '')


def me_db():
  user_db = auth.current_user_db() if auth.is_logged_in() else None
  return user_db if user_db and user_db.key else None


def nick(user_db):
  return (user_db.nickname or user_db.name) if user_db else '?'


def round_text(rounds, round_index, heading=False):
  """The name of a round in the current language."""
  label, blanks = slams.round_label(rounds, round_index, heading)
  return _(label, **blanks)


def group_names(draw):
  """The names of a draw's groups in the current language ([] if none)."""
  sizes = (draw or {}).get('groups') or []
  if len(sizes) == 1:
    return [_('Group')]
  return [_(slams.GROUP_NAMES[index]) for index in range(len(sizes))]


def format_plan(choice, count):
  """What the page says about the format before the draw, for `count`
  players in so far: dict(name, note). The name is None while the site is
  to choose and too few are in to tell."""
  if count < slams.MIN_PLAYERS:
    name = _(slams.FORMAT_NAMES[choice]) if choice in slams.FORMAT_NAMES else None
    return dict(name=name, note=None)
  fmt = slams.resolve_format(choice, count)
  if fmt == slams.GROUPS and len(slams.group_sizes(count)) == 1:
    note = _('Με {n} παίχτες: ένα Group, όλοι με όλους, και οι 2 πρώτοι παίζουν το Final.', n=count)
  elif fmt == slams.GROUPS:
    note = _(
      'Με {n} παίχτες: δύο Groups, όλοι με όλους, και οι 2 πρώτοι του καθενός πάνε στα Semi-finals.',
      n=count,
    )
  elif fmt == slams.DOUBLE:
    note = _('Με {n} παίχτες: Double elimination, όπου βγαίνεις στη δεύτερη ήττα.', n=count)
  else:
    note = _('Με {n} παίχτες: Knockout, όπου όποιος χάνει βγαίνει.', n=count)
  if choice not in slams.FORMAT_NAMES:
    note += ' ' + _('Αν αλλάξει ο αριθμός ως την κλήρωση, μπορεί να αλλάξει κι αυτό.')
  elif choice != fmt:
    note += ' ' + _('Το Double elimination θέλει τουλάχιστον {n}.', n=slams.DOUBLE_MIN)
  return dict(name=_(slams.FORMAT_NAMES[fmt]), note=note)


def finals_field(slam_db, me=None):
  """The Finals before their draw, as their page shows them: dict(year,
  places, closed (the Race is over), order (ids of the Race, best first),
  holders (ids with a place), rows (dict(user_db, place, points, signed)
  of every holder, in the order of the Race), declined_dbs (who said no),
  next_dbs (who is next in line), my_place (in the Race, or None), my_turn
  (the next "no" gives me a place))."""
  year = slam_db.finals_year
  order = slam_store.race_order(year)
  holders = slam_store.holders(slam_db, order)
  points = dict((entry['player'].id(), entry['points']) for entry in slam_store.race(year))
  waiting = [
    user_id for user_id in order if user_id not in holders and user_id not in slam_db.declined
  ]
  found = slam_store.users(holders + list(slam_db.declined) + waiting[:NEXT_IN_LINE])
  return dict(
    year=year,
    places=slam_store.default_count(slam_db),
    # A demo takes the Race as it stands: it looks the way the real ones
    # will on the day they start.
    closed=bool(slam_db.demo) or slam_store.race_closed(year),
    order=order,
    holders=holders,
    rows=[
      dict(
        user_db=found[user_id],
        place=order.index(user_id) + 1,
        points=points.get(user_id, 0),
        signed=user_id in slam_db.signed,
      )
      for user_id in holders
      if user_id in found
    ],
    declined_dbs=[
      found[user_id] for user_id in slam_db.declined if user_id in found and user_id in order
    ],
    next_dbs=[found[user_id] for user_id in waiting[:NEXT_IN_LINE] if user_id in found],
    my_place=order.index(me) + 1 if me in order else None,
    my_turn=bool(waiting) and waiting[0] == me,
  )


def finals_card(slam_db):
  """What a card that links to the Finals says about them (the Slam list
  and the Race page): dict(slam_db, local draw time, confirmed, places,
  champion_db)."""
  if not slam_db:
    return None
  champion_db = None
  if slam_db.status == 'finished' and slam_db.champion_key:
    champion_db = slam_store.people([slam_db.champion_key.id()]).get(slam_db.champion_key.id())
  confirmed = places = 0
  if slam_db.status == 'open':
    confirmed = len(slam_store.entrant_dbs(slam_db))
    places = len(slam_store.holders(slam_db))
  return dict(
    slam_db=slam_db,
    draw_local=slam_store.to_local(slam_db.draw_at),
    confirmed=confirmed,
    places=places,
    champion_db=champion_db,
  )


def finals_setup_year(user_db):
  """The year whose Finals this member could set up right now, or None:
  whoever runs the Slams, in the season, while nobody has."""
  if not slam_store.can_manage(user_db):
    return None
  year = slam_race.season(slam_store.today())
  return year if year and not slam_store.finals(year) else None


def player_json(user_dbs, seeds=()):
  """What the draw show needs of each player."""
  seeds = list(seeds)
  return dict(
    (
      str(user_id),
      dict(
        nick=nick(user_db),
        avatar=user_db.avatar_url_size(96),
        flag=teams.flag_of(user_db),
        seed=seeds.index(user_id) + 1 if user_id in seeds else 0,
      ),
    )
    for user_id, user_db in user_dbs.items()
  )


def current_slam():
  """For the header: the Slam to link to, or None. Never breaks a page."""
  if 'slam_current' not in flask.g:
    try:
      flask.g.slam_current = slam_store.current()
    except Exception:
      app.logger.exception('slam.header failed')
      flask.g.slam_current = None
  return flask.g.slam_current


def next_draw():
  """How far the draw of the coming Slam is (slam_store.until), for the
  header of the tennis players and of their fans."""
  user_db = auth.current_user_db()
  is_player = bool(user_db) and user_db.active and user_db.is_player
  slam_db = current_slam() if is_player or fans.in_section(user_db, fans.TENNIS) else None
  return slam_store.until(slam_db.draw_at) if slam_db and slam_db.status == 'open' else None


def slam_label(match_db):
  """The Slam a match counts for: dict(name, url, round, final, semi_final, won_by) or
  None. For the small label on match lists and the match page, and for the match's story
  picture. final: it was the match for the trophy, semi_final: for a place in that.
  won_by: the id of whoever went on with it, or won the Slam, if somebody did."""
  if 'slam_labels' not in flask.g:
    try:
      flask.g.slam_labels = slam_store.labels()
    except Exception:
      app.logger.exception('slam.labels failed')
      flask.g.slam_labels = {}
  found = flask.g.slam_labels.get(match_db.key.id()) if match_db.key else None
  if not found:
    return None
  slam_db, label, blanks, won_by = found
  return dict(
    name=slam_db.name,
    url=slam_url(slam_db),
    round=_(label, **blanks),
    final=label == 'Final',
    semi_final=label in slams.SEMI_FINALS,
    won_by=won_by,
  )


def slam_titles(user_db):
  """Slams the player won, for the trophies on their page."""
  try:
    return slam_store.titles(user_db.key)
  except Exception:
    app.logger.exception('slam.titles failed')
    return []


app.jinja_env.globals.update(
  current_slam=current_slam,
  next_draw=next_draw,
  slam_label=slam_label,
  slam_titles=slam_titles,
  slam_url=slam_url,
  finals_card=finals_card,
  slam_can_manage=lambda: slam_store.can_manage(me_db()),
  slam_reason=slam_store.reason,
)


class SlamActionForm(flask_wtf.FlaskForm):
  pass  # only the CSRF token


def check_post():
  if not SlamActionForm().validate_on_submit():
    flask.abort(400)


def target_db(slam_db, user_db):
  """Who an action is about: the member themselves, or the player a manager
  named (they can do anything a player could do for themselves)."""
  user_id = flask.request.form.get('user_id', type=int)
  if not user_id or user_id == user_db.key.id():
    return user_db
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  other_db = model.User.get_by_id(user_id)
  if not other_db:
    flask.abort(404)
  return other_db


###############################################################################
# The list, and where the header link goes
###############################################################################
@app.route('/slam/')
def slam_current():
  slam_db = slam_store.current()
  if slam_db:
    return flask.redirect(slam_url(slam_db))
  return flask.redirect(flask.url_for('slam_list'))


@app.route('/slams/')
def slam_list():
  user_db = me_db()
  manager = slam_store.can_manage(user_db)
  slam_dbs = slam_store.real_slams()
  on_db = slam_store.running()
  finished_dbs = [slam_db for slam_db in slam_dbs if slam_db.status == 'finished']
  people = slam_store.people(
    [
      key.id()
      for slam_db in finished_dbs
      for key in (slam_db.champion_key, slam_db.runner_up_key)
      if key
    ]
  )
  return flask.render_template(
    'slam/slam_list.html',
    html_class='slam-list',
    title='Slam',
    description=_(
      'Τα Slam του {brand}: τα τουρνουά τένις της παρέας και οι πρωταθλητές τους.',
      brand=config.BRAND_NAME,
    ),
    on_db=on_db,
    finals=finals_card(slam_store.running_finals()),
    setup_year=finals_setup_year(user_db),
    finals_sizes=slam_race.PLACES,
    finished_dbs=finished_dbs,
    people=people,
    manager=manager,
    demo_db=slam_store.demo() if manager else None,
    local=slam_store.to_local,
    race_year=slam_store.today().year,
  )


###############################################################################
# Create and edit (admins and the Tennis captain)
###############################################################################
def needs_date(form, field):
  if 'later' in form and form.later.data:
    field.errors = []
    raise wtforms.validators.StopValidation()
  wtforms.validators.DataRequired()(form, field)


class SlamForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    'Όνομα',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=50)],
    filters=[util.strip_filter],
  )
  fee = wtforms.RadioField(
    'Κόστος συμμετοχής',
    choices=[(fee, str(fee)) for fee in slams.FEES],
    coerce=int,
    default=0,
  )
  prize = wtforms.RadioField(
    'Ποιος παίρνει τα λεφτά',
    choices=[('winner', 'Ο νικητής τα παίρνει όλα'), ('split', 'Νικητής 70%, φιναλίστ 30%')],
    default='winner',
  )
  format = wtforms.RadioField(
    'Τρόπος διεξαγωγής',
    choices=[('auto', 'Το διαλέγει το site')]
    + [(fmt, slams.FORMAT_NAMES[fmt]) for fmt in slams.FORMATS[1:]],
    default='auto',
  )
  # No date for the draw yet: it is announced later (never the Finals).
  later = wtforms.BooleanField('Θα ανακοινωθεί', false_values=('', 'false'))
  draw_at = wtforms.DateTimeLocalField('Κλήρωση', [needs_date], format='%Y-%m-%dT%H:%M')
  # The Finals only: how many of the Race play them.
  places = wtforms.RadioField(
    'Πόσοι παίζουν',
    choices=[(size, str(size)) for size in slam_race.PLACES],
    coerce=int,
    default=slam_race.PLACES[0],
  )
  demo = wtforms.BooleanField('Demo')


def suggested_name(day):
  """The season's own name for a Slam drawn on that day; the second one of
  the same season gets a number."""
  taken = [slam_db.name for slam_db in slam_store.real_slams()]
  first = name = seasons.slam_name(day)
  number = 2
  while name in taken:
    name = '%s #%d' % (first, number)
    number += 1
  return name


def suggested_names(today):
  """{'2027-01': name} of this month and the two years after it: the form
  changes the name with the draw time (site/slam.ts)."""
  months = [today.year * 12 + today.month - 1 + ahead for ahead in range(25)]
  return dict(
    (
      '%d-%02d' % (month // 12, month % 12 + 1),
      suggested_name(date(month // 12, month % 12 + 1, 1)),
    )
    for month in months
  )


def from_admin():
  """Whether an admin came to a form from Admin > Slams & Finals, which is
  where they land again after it."""
  user_db = me_db()
  return bool(flask.request.values.get('admin')) and bool(user_db and user_db.admin)


def finals_draw_error(year, draw_at):
  """Why the real Finals of a year can't be drawn at draw_at, or None: they
  start the day after their Race closes."""
  if slam_store.local_date(draw_at) < slam_race.finals_day(year):
    return _('Η κλήρωση των Finals γίνεται από την 1η Δεκεμβρίου, όταν έχει κλείσει το Race.')
  return None


@app.route('/slam/new/', methods=['GET', 'POST'])
@auth.login_required
def slam_create():
  user_db = auth.current_user_db()
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  now = datetime.utcnow()
  today = slam_store.today()
  form = SlamForm()
  # The Poures Finals of a Race are set up with the same form: ?finals=1,
  # and a hidden field that carries it through the POST.
  is_finals = bool(flask.request.values.get('finals'))
  finals_year = slam_race.last_race(today) if is_finals else None
  in_season = slam_race.season(today) is not None
  finals_db = slam_store.finals(finals_year) if is_finals else None
  # The real ones: in their season, once. A demo of them can be any time.
  finals_open = is_finals and in_season and not finals_db
  field = len(slam_store.race_order(finals_year)) if is_finals else 0
  if is_finals:
    del form.format, form.later  # always the groups, on a set evening
  else:
    del form.places
  if flask.request.method == 'GET':
    # Next Saturday evening, a week ahead at least; named after its year.
    local = slam_store.suggested_draw(now)
    form.name.data = suggested_name(local.date())
    form.demo.data = bool(flask.request.args.get('demo'))
    if is_finals:
      # The evening the Finals start, when that is still to come.
      first = datetime.combine(slam_race.finals_day(finals_year), local.time())
      if slam_store.to_utc(first) > now:
        local = first
      form.name.data = slam_store.finals_name(finals_year)
      form.places.data = slam_race.suggested_places(field)
      form.demo.data = form.demo.data or not finals_open
    else:
      # The same money as last time.
      past = [slam_db for slam_db in slam_store.real_slams() if not slam_db.finals_year]
      if past:
        last_db = max(past, key=lambda slam_db: slam_db.draw_at or datetime.max)
        form.fee.data, form.prize.data = last_db.fee or 0, last_db.prize or 'winner'
    form.draw_at.data = local
  on_db = slam_store.running()
  demo_db = slam_store.demo()

  if form.validate_on_submit():
    is_demo = form.demo.data
    draw_at = None if form.later and form.later.data else slam_store.to_utc(form.draw_at.data)
    if is_demo and demo_db:
      form.demo.errors.append(_('Υπάρχει ήδη ένα demo. Σβήσε το πρώτα.'))
    if not is_demo and not is_finals and on_db:
      form.name.errors.append(_('Τρέχει ήδη το {name}. Ένα Slam τη φορά.', name=on_db.name))
    if not is_demo and is_finals and not finals_open:
      # A page that was left open, or an address typed by hand.
      form.name.errors.append(
        _('Τα Finals του Race {year} έχουν ήδη στηθεί.', year=finals_year)
        if finals_db
        else _('Τα Finals στήνονται από την 1η Νοεμβρίου ως το τέλος Ιανουαρίου.')
      )
    if draw_at and draw_at <= now:
      form.draw_at.errors.append(_('Η κλήρωση πρέπει να είναι στο μέλλον.'))
    elif is_finals and not is_demo and finals_draw_error(finals_year, draw_at):
      form.draw_at.errors.append(finals_draw_error(finals_year, draw_at))
    if not form.errors:
      slam_db = model.Slam(
        name=form.name.data,
        user_key=user_db.key,
        demo=is_demo,
        token=util.uuid() if is_demo else '',
        fee=form.fee.data,
        prize=form.prize.data if form.fee.data else 'winner',
        draw_at=draw_at,
        format=slams.GROUPS if is_finals else form.format.data,
        finals_year=finals_year,
        places=form.places.data if is_finals else None,
      )
      slam_db.put()
      slam_store.forget()
      slam_store.invite_defaults(slam_db.key)
      if is_demo:
        flask.flash(
          _(
            'Το demo είναι έτοιμο. Δεν το ξέρει κανείς: στείλε το link σε όποιον δοκιμάζει μαζί σου.'
          ),
          category='success',
        )
      else:
        slam_notify.queue(slam_db, 'open')
        slam_store.schedule(slam_db)
        if is_finals:
          flask.flash(
            _('Το {name} στήθηκε. Οι παίχτες μόλις το έμαθαν.', name=slam_db.name),
            category='success',
          )
        else:
          flask.flash(
            _('Το {name} άνοιξε. Οι παίχτες μόλις το έμαθαν.', name=slam_db.name),
            category='success',
          )
      return flask.redirect(slam_url(slam_db))

  return flask.render_template(
    'slam/slam_form.html',
    html_class='slam-form',
    title=_('Νέο Slam') if not is_finals else slam_store.finals_name(finals_year),
    form=form,
    slam_db=None,
    on_db=on_db,
    demo_db=demo_db,
    names=None if is_finals else suggested_names(today),
    finals=dict(
      year=finals_year,
      open=finals_open,
      slam_db=finals_db,
      in_season=in_season,
      field=field,
      suggested=slam_race.suggested_places(field),
    )
    if is_finals
    else None,
  )


@app.route('/slam/<ref>/edit/', methods=['GET', 'POST'])
@auth.login_required
def slam_update(ref):
  slam_db = get_slam(ref)
  if not slam_store.can_manage(auth.current_user_db()):
    flask.abort(403)
  now = datetime.utcnow()
  is_open = slam_db.status == 'open'
  is_finals = bool(slam_db.finals_year)
  form = SlamForm(obj=slam_db)
  if flask.request.method == 'GET':
    form.later.data = not slam_db.draw_at
    form.draw_at.data = (
      slam_store.to_local(slam_db.draw_at).replace(tzinfo=None)
      if slam_db.draw_at
      else slam_store.suggested_draw(now)
    )
  if is_finals:
    del form.format, form.later  # always the groups, on a set evening
  if not is_open:
    # Once drawn only the name can change.
    del form.fee, form.prize, form.draw_at
    if not is_finals:
      del form.format, form.later
  if not is_finals or not is_open:
    del form.places
  del form.demo

  if form.validate_on_submit():
    draw_at = slam_db.draw_at
    if is_open:
      draw_at = None if form.later and form.later.data else slam_store.to_utc(form.draw_at.data)
    # The form speaks in minutes; a draw that was started "now" has seconds.
    before = slam_db.draw_at and slam_db.draw_at.replace(second=0, microsecond=0)
    moved = is_open and draw_at != before
    if moved and draw_at and draw_at <= now:
      form.draw_at.errors.append(_('Η κλήρωση πρέπει να είναι στο μέλλον.'))
    elif (
      moved and is_finals and not slam_db.demo and finals_draw_error(slam_db.finals_year, draw_at)
    ):
      form.draw_at.errors.append(finals_draw_error(slam_db.finals_year, draw_at))
    if not form.errors:

      def txn():
        fresh_db = slam_db.key.get()
        if fresh_db.status != slam_db.status:
          return None  # the draw started meanwhile
        fresh_db.name = form.name.data
        if is_open:
          fresh_db.fee = form.fee.data
          fresh_db.prize = form.prize.data if form.fee.data else 'winner'
          if is_finals:
            fresh_db.places = form.places.data
          else:
            fresh_db.format = form.format.data
          if moved:
            fresh_db.populate(draw_at=draw_at, reminded=None, called=None)
        fresh_db.put()
        return fresh_db

      fresh_db = ndb.transaction(txn)
      slam_store.forget()
      if not fresh_db:
        flask.flash(_('Η κλήρωση ξεκίνησε στο μεταξύ. Δεν άλλαξε τίποτα.'), category='warning')
      else:
        if moved:
          slam_store.schedule(fresh_db)
          if not before:
            # The date everyone was waiting for.
            slam_notify.queue(fresh_db, 'dated', by=auth.current_user_id())
        if is_finals and is_open:
          # More places than before: whoever holds the new ones is called.
          slam_store.invite_defaults(fresh_db.key)
        flask.flash(_('Αποθηκεύτηκε.'), category='success')
      return flask.redirect(flask.url_for('admin_slams') if from_admin() else slam_url(slam_db))

  field = len(slam_store.race_order(slam_db.finals_year)) if is_finals else 0
  return flask.render_template(
    'slam/slam_form.html',
    html_class='slam-form',
    title=slam_db.name,
    form=form,
    slam_db=slam_db,
    on_db=None,
    demo_db=None,
    from_admin=from_admin(),
    finals=dict(
      year=slam_db.finals_year,
      open=True,
      slam_db=None,
      in_season=True,
      field=field,
      suggested=slam_race.suggested_places(field),
    )
    if is_finals
    else None,
  )


@app.route('/slam/<ref>/delete/', methods=['POST'])
@auth.login_required
def slam_delete(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_delete(user_db, slam_db):
    flask.abort(403)
  slam_db.key.delete()
  slam_store.forget()
  memcache.delete(slam_store.presence_key(slam_db))
  flask.flash(_('Το {name} σβήστηκε.', name=slam_db.name), category='success')
  return flask.redirect(flask.url_for('admin_slams' if from_admin() else 'slam_list'))


###############################################################################
# Admin > Slams & Finals: every tournament there is in one table, the demo
# too. The Finals are just another one (Lipis, 2026-12-25), and they have
# their row before anyone sets them up
###############################################################################
ADMIN_STATES = {
  'open': ('Sign-ups', 'ok'),
  'draw': ('Draw now', 'ok'),
  'playing': ('Playing', 'ok'),
  'finished': ('Finished', ''),
}


def admin_slam_row(slam_db, people, now):
  """What the table says of a tournament; `people` is {user id: User}."""
  from control.poker import admin_who, day_time

  state, colour = ADMIN_STATES[slam_db.status]
  if slam_db.status != 'open':
    players = len(slam_db.entrants)
  else:
    players = len(slam_store.entrant_dbs(slam_db))
    if slam_db.finals_year:
      players = '%d of %d' % (players, slam_store.default_count(slam_db))
  champion_db = people.get(slam_db.champion_key.id()) if slam_db.champion_key else None
  return dict(
    db=slam_db,
    name='Demo: ' + slam_db.name if slam_db.demo else slam_db.name,
    state=state,
    colour=colour,
    draw=day_time(slam_db.draw_at, now) if slam_db.draw_at else 'No date yet',
    players=players,
    champion=admin_who(champion_db) if slam_db.champion_key else '',
    made=day_time(slam_db.created, now),
    by=admin_who(people.get(slam_db.user_key.id()) if slam_db.user_key else None),
  )


def admin_next_finals(today):
  """The Finals nobody has set up yet: dict(name, open (they can be, today),
  opens (the first day they can), draw (the first day they can start)). None
  while the year's Finals are there."""
  year = slam_race.season(today) or today.year
  if slam_store.finals(year):
    return None
  return dict(
    name=slam_store.finals_name(year),
    open=slam_race.season(today) == year,
    opens=date(year, *slam_race.RUN_UP).strftime('%-d %b'),
    draw=slam_race.finals_day(year).strftime('%-d %b'),
  )


@app.route('/admin/slams/')
@auth.admin_required
def admin_slams():
  now = datetime.utcnow()
  slam_dbs = slam_store.all_slams()
  keys = [key for db in slam_dbs for key in (db.user_key, db.champion_key) if key]
  people = slam_store.users([key.id() for key in keys])
  return flask.render_template(
    'admin/admin_slams.html',
    html_class='admin-slams',
    title='Slams & Finals',
    back_url_for='admin',
    rows=[admin_slam_row(slam_db, people, now) for slam_db in slam_dbs],
    next_finals=admin_next_finals(slam_store.today()),
    can_open=not slam_store.running(),
    can_demo=not slam_store.demo(),
    form=SlamActionForm(),
  )


###############################################################################
# The Slam page
###############################################################################
@app.route('/slam/<ref>/')
def slam_view(ref):
  slam_db = get_slam(ref)
  user_db = me_db()
  now = datetime.utcnow()
  # The queued clock does this on time; looking at the page does it too, so
  # a lost task (or a demo, which has no clock) never leaves a draw hanging.
  if slam_db.status in ('open', 'draw'):
    if (
      not slam_db.demo
      and slam_db.status == 'open'
      and slam_db.draw_at
      and now >= slam_db.draw_at - timedelta(seconds=slams.REMINDER)
    ):
      slam_db = slam_store.clock(slam_db, now) or slam_db
    elif slam_store.due(slam_db, now):
      slam_db = slam_store.advance(slam_db.key, now) or slam_db
    # The Finals: whoever came into a place while nobody looked (the Race
    # closed, a member left) is called now. The daily cron does it too.
    if slam_db.status == 'open' and slam_db.finals_year and slam_store.uninvited(slam_db):
      slam_store.invite_defaults(slam_db.key)
      slam_db = slam_db.key.get(use_cache=False) or slam_db

  else:
    slam_db = slam_store.catch_up(slam_db)

  manager = slam_store.can_manage(user_db)
  player = slam_store.can_play(user_db)
  me = user_db.key.id() if user_db else None
  context = dict(
    slam_db=slam_db,
    me_db=user_db,
    me=me,
    manager=manager,
    can_delete=slam_store.can_delete(user_db, slam_db),
    player=player,
    member=bool(user_db and user_db.is_club_member()),
    form=SlamActionForm(),
    local=slam_store.to_local,
    draw_local=slam_store.to_local(slam_db.draw_at),
    draw_stamp=slam_store.stamp(slam_db.draw_at),
    # No date for the draw yet: what the page suggests to whoever can set it.
    date_ahead=slam_store.suggested_draw(now)
    if not slam_db.draw_at and slam_store.can_date(user_db, slam_db)
    else None,
    prizes=slams.prizes(
      max(len(slam_db.entrants or slam_db.signed), slams.MIN_PLAYERS),
      slam_db.fee or 0,
      slam_db.prize,
    ),
    reasons=reasons.REASONS,
    left_dbs=slam_store.left_dbs(slam_db) if slam_db.status == 'open' else [],
    min_players=slams.MIN_PLAYERS,
    draw_minutes=slams.DRAW_WINDOW // 60,
    finale_seconds=slams.FINALE,
    race_bonus=slam_race.BONUS,
    finals=None,
    contenders=[],
    # The Finals and a Slam can be on side by side: each page links to the other.
    beside_db=None
    if slam_db.demo or slam_db.status == 'finished'
    else (slam_store.running() if slam_db.finals_year else slam_store.running_finals()),
  )

  if slam_db.status == 'open' and slam_db.finals_year:
    # The Finals: the places go down the Race, and whoever holds one confirms it.
    field = finals_field(slam_db, me)
    signed_dbs = slam_store.entrant_dbs(slam_db)
    waiting_ids = [user_id for user_id in field['holders'] if user_id not in slam_db.signed]
    waiting = dict((row['user_db'].key.id(), row['user_db']) for row in field['rows'])
    state = None
    if player:
      state = (
        'in'
        if me in slam_db.signed and me in field['holders']
        else 'default'
        if me in field['holders']
        else 'declined'
        if me in slam_db.declined
        else 'out'
      )
    context.update(
      finals=field,
      contenders=camps.contenders(slam_db),
      crew=camps.others(slam_db),
      signed_dbs=signed_dbs,
      waiting_dbs=[waiting[user_id] for user_id in waiting_ids if user_id in waiting],
      left_out=', '.join(nick(waiting[user_id]) for user_id in waiting_ids if user_id in waiting),
      my_state=state,
      signups_open=slam_store.is_open(slam_db, now),
      draw_ready=slam_store.draw_ready(slam_db),
      others=[],
      seed_count=0,
      format_plan=format_plan(slams.GROUPS, len(field['rows'])),
      game=slams.GROUPS,
    )
  elif slam_db.status == 'open':
    order = slam_store.ranking()
    signed_dbs = slam_store.entrant_dbs(slam_db)
    waiting_ids = slams.waiting_defaults(order, slam_db.signed, slam_db.declined)
    waiting = slam_store.users(waiting_ids)
    state = None
    if player:
      state = 'in' if me in slam_db.signed else 'default' if me in waiting_ids else 'out'
    others = []
    if manager:
      taken = set(slam_db.signed)
      others = sorted(
        (u for u in model.User.players() if u.active and u.key.id() not in taken),
        key=slam_store.seed_key,
      )
    context.update(
      signed_dbs=signed_dbs,
      waiting_dbs=[waiting[user_id] for user_id in waiting_ids if user_id in waiting],
      # Who an early start of the draw would leave out.
      left_out=', '.join(nick(waiting[user_id]) for user_id in waiting_ids if user_id in waiting),
      my_state=state,
      signups_open=slam_store.is_open(slam_db, now),
      draw_ready=True,
      others=others,
      seed_count=slams.seed_count(len(signed_dbs)) if len(signed_dbs) >= slams.MIN_PLAYERS else 0,
      format_plan=format_plan(slam_db.format, len(signed_dbs)),
      game=slams.resolve_format(slam_db.format, len(signed_dbs))
      if len(signed_dbs) >= slams.MIN_PLAYERS
      else (slam_db.format if slam_db.format in slams.FORMAT_NAMES else None),
    )
  elif slam_db.status in ('playing', 'finished'):
    context.update(bracket_context(slam_db, user_db, manager, now))
    if slam_db.finals_year and slam_db.status == 'playing':
      context.update(contenders=camps.contenders(slam_db))
    if slam_db.draw_done and slam_db.draw:
      context.update(
        poster_url=poster_url(slam_db),
        poster_download=poster_url(slam_db, download=1),
        poster_file=poster_file(slam_db),
        poster_page=flask.url_for('slam_view', ref=slam_db.ref, _external=True),
        poster_dbs=slam_store.people(slam_db.draw['lines']).values(),
      )
  if slam_db.draw:
    context.update(
      game=slam_db.game, format_plan=dict(name=_(slams.FORMAT_NAMES[slam_db.game]), note=None)
    )

  # Drawn after New Year, the Finals of the old one are the first thing of the new season.
  opens = bool(slam_db.finals_year) and (
    slam_store.to_local(slam_db.draw_at or now).year > slam_db.finals_year
  )
  if slam_db.finals_year:
    description = _(
      '{name}: το τουρνουά που ανοίγει τη νέα σεζόν του {brand}, με τους καλύτερους του Race {year}.'
      if opens
      else '{name}: το τουρνουά που κλείνει τη χρονιά του {brand}, με τους καλύτερους του Race {year}.',
      name=slam_db.name,
      brand=config.BRAND_NAME,
      year=slam_db.finals_year,
    )
  else:
    description = _(
      '{name}: το Slam του {brand}. Κλήρωση, ταμπλό και αποτελέσματα.',
      name=slam_db.name,
      brand=config.BRAND_NAME,
    )
  return flask.render_template(
    'slam/slam_view.html',
    html_class='slam-view',
    title=slam_db.name,
    description=description,
    og_image=finals_picture(slam_db, context['contenders']),
    opens_season=opens,
    **context,
  )


def box_view(slot, me=None):
  """A slot as the page shows it: one match box. void: nobody was ever
  going to play there (two byes meeting in a second bracket), so it isn't
  shown at all."""
  return dict(
    slot,
    days=None,
    matches=[],
    candidates=[],
    can_score=False,
    can_log=False,
    can_give=False,
    replay='',
    mine=me is not None and me in (slot['a'], slot['b']),
    # Also a place in a group whose player came after the draw, while the
    # replay is still before that.
    void=slot['state'] == slams.BYE
    and (slot['part'] == 'group' or (slot['a'] is None and slot['b'] is None)),
  )


def sections_of(slam_db, rounds, box, me=None):
  """The rounds laid out for the page, by format: a list of
  dict(kind='groups', title, groups=[dict(index, name, rows, boxes, done)])
  and dict(kind='bracket', key, title, note, columns=[dict(title, boxes)]).
  box(slot) makes the box of a slot."""

  def column(slots):
    return dict(
      title=round_text(rounds, slots[0]['round'], heading=True), boxes=[box(slot) for slot in slots]
    )

  def bracket(key, parts, title=None, note=None):
    columns = [column(slots) for slots in rounds if slots and slots[0]['part'] in parts]
    # A column of places nobody ever comes to isn't a round.
    columns = [found for found in columns if not all(shown['void'] for shown in found['boxes'])]
    return dict(kind='bracket', key=key, title=title, note=note, columns=columns)

  game = slam_db.game
  if game == slams.GROUPS:
    groups = []
    for index, slots, table in slams.group_tables(rounds, slam_db.dropped, slam_db.entrants):
      groups.append(
        dict(
          index=index,
          name=round_text(rounds, slots[0]['round']),
          rows=table,
          boxes=[box(slot) for slot in slots],
          done=all(slot['state'] in slams.FINAL_STATES for slot in slots),
          places=slams.GROUP_PLACES,
        )
      )
    return [
      dict(kind='groups', key='groups', title=None, note=None, groups=groups),
      bracket('main', ('main', 'final'), _('Knockout stage')),
    ]
  if game == slams.DOUBLE:
    return [
      bracket('main', ('main', 'final'), _('Main bracket')),
      bracket(
        'second',
        ('second',),
        _('Second chance'),
        _('Όποιος χάνει στο Main bracket συνεχίζει εδώ. Με δεύτερη ήττα βγαίνει.'),
      ),
    ]
  return [bracket('main', ('main', 'final'))]


def my_place(slam_db, rounds, me, alive, people):
  """Where the signed-in player stands: (their open matches, a line about
  what they wait for when they have none)."""
  if me is None or slam_db.status != 'playing' or me not in alive:
    return [], None
  mine = [slot for slot in slams.all_slots(rounds) if me in (slot['a'], slot['b'])]
  open_slots = [slot for slot in mine if slot['state'] in slams.OPEN_STATES]
  if open_slots:
    return open_slots, None

  def name(user_id):
    return nick(people.get(user_id))

  for slot in mine:
    if slot['state'] != slams.WAITING:
      continue
    found = slams.waiting_for(rounds, slot, me)
    label = round_text(rounds, slot['round'])
    if found and found['kind'] == 'place':
      group = round_text(
        rounds,
        next(
          index
          for index, slots in enumerate(rounds)
          if slots and slots[0]['group'] == found['group']
        ),
      )
      text = (
        _('Περιμένεις να τελειώσει ο {group}: παίζεις με τον δεύτερό του.', group=group)
        if found['place']
        else _('Περιμένεις να τελειώσει ο {group}: παίζεις με τον πρώτο του.', group=group)
      )
    elif found and found['slot']['a'] is not None and found['slot']['b'] is not None:
      feed = found['slot']
      text = (
        _('Περιμένεις όποιον χάσει στο {a} - {b}', a=name(feed['a']), b=name(feed['b']))
        if found['kind'] == 'lose'
        else _('Περιμένεις όποιον περάσει από το {a} - {b}', a=name(feed['a']), b=name(feed['b']))
      )
    else:
      text = _('Περιμένεις αντίπαλο')
    return [], dict(round=label, text=text)
  if slams.group_open(rounds, me):
    group = slams.group_slots(rounds, me)
    return [], dict(
      round=round_text(rounds, group[0]['round']),
      text=_('Τα έπαιξες όλα στο Group. Περιμένεις να τελειώσουν και οι άλλοι.'),
    )
  return [], None


def bracket_context(slam_db, user_db, manager, now):
  """What the page shows once the draw is done."""
  me = user_db.key.id() if user_db else None
  rounds = slam_store.bracket(slam_db)
  playing = slam_db.status == 'playing'
  # Who can still get a place: for the tools of whoever runs it.
  spare_dbs = slam_store.spare(slam_db) if manager and playing else []
  people = slam_store.people(slam_db.everyone + list(slam_db.alternates))
  people.update((spare_db.key.id(), spare_db) for spare_db in spare_dbs)
  seeds = list((slam_db.draw or {}).get('seeds') or [])
  snapshot = slam_db.snapshot or {}
  dropouts = slam_db.dropouts or {}
  alive = slams.alive(rounds, slam_db.dropped)
  by_id = slam_store.matches_by_id() if not slam_db.demo else {}
  # A member who was deleted since is no alternate any more.
  standing_by = slam_store.users(slam_db.alternates)
  alternates = [user_id for user_id in slam_db.alternates if user_id in standing_by]

  def days(slot):
    since = (snapshot.get(slot['key']) or [None] * 5)[4]
    if slot['state'] not in slams.OPEN_STATES or not since:
      return None
    return max((now - datetime.fromisoformat(since)).days, 0)

  # The score of a match again, where somebody counted all of it.
  replays = score_replay.of_slam(slam_db, rounds, by_id)

  def box(slot):
    is_open = slot['state'] in slams.OPEN_STATES
    return dict(
      box_view(slot, me),
      replay=replays.get(slot['key'], ''),
      days=days(slot),
      matches=[by_id[match_id] for match_id in slot['match_ids'] if match_id in by_id],
      candidates=slam_store.candidates(slam_db, slot) if manager and is_open else [],
      can_score=slam_db.demo and is_open and (manager or me in (slot['a'], slot['b'])),
      can_log=not slam_db.demo and is_open and manager,
      # Has a box that asks who won: the players open theirs from their card.
      can_give=is_open and (manager or (me is not None and me in (slot['a'], slot['b']))),
    )

  my_slots, my_wait = my_place(slam_db, rounds, me, alive, people)
  # Mine first: what I pay and what I get.
  payments = sorted(
    slam_store.payments(slam_db), key=lambda row: me not in (row['payer'], row['receiver'])
  )
  open_dues = [row for row in payments if row['state'] != 'settled']
  settling = slam_db.status == 'finished' and payments and user_db and user_db.is_club_member()
  # Whoever runs it, with a drop-out and an alternate: the change to offer.
  can_give = slam_store.can_give(slam_db, rounds) if manager and playing else []
  spare_ids = [spare_db.key.id() for spare_db in spare_dbs]
  coming = [user_id for user_id in alternates if user_id in spare_ids]
  leaving = [user_id for user_id in can_give if str(user_id) in dropouts]
  champion_db = people.get(slam_db.champion_key.id()) if slam_db.champion_key else None
  runner_up_db = people.get(slam_db.runner_up_key.id()) if slam_db.runner_up_key else None
  return dict(
    rounds=rounds,
    sections=sections_of(slam_db, rounds, box, me),
    people=people,
    seeds=seeds,
    dropouts=dropouts,
    alive=alive,
    my_slots=[
      dict(slot, days=days(slot), round=round_text(rounds, slot['round'])) for slot in my_slots
    ],
    my_wait=my_wait,
    can_drop=slam_db.status == 'playing' and me in alive,
    drop_in_group=me is not None and slams.group_open(rounds, me),
    payments=payments,
    settling=bool(settling),
    settle_first=any(
      (row['payer'] == me and row['state'] == 'due') or row['receiver'] == me for row in open_dues
    ),
    my_dues=len([row for row in open_dues if row['receiver'] == me]),
    pot=len(slam_db.entrants) * (slam_db.fee or 0),
    champion_db=champion_db,
    runner_up_db=runner_up_db,
    final=slams.final(rounds),
    surfaces=[(key, i18n.surface_name(key)) for key in SURFACES],
    surface_names=dict((key, i18n.surface_name(key)) for key in SURFACES),
    last_surface=(user_db.last_surface if user_db else None) or 'hard',
    log_from=slam_store.first_day(slam_db).isoformat(),
    log_day=max(slam_store.first_day(slam_db), slam_store.match_day()).isoformat(),
    log_today=slam_store.today().isoformat(),
    # Every place still to be decided, the ones waiting for a name included;
    # a place somebody goes through alone is no match.
    matches_left=len(
      [
        s
        for s in slams.all_slots(rounds)
        if s['state'] not in slams.FINAL_STATES and not s['void_a'] and not s['void_b']
      ]
    ),
    replay=dict(
      size=slam_db.draw['size'],
      steps=slam_db.steps,
      byes=slams.bye_lines(slam_db.draw),
      players=player_json(people, seeds),
      groups=slam_db.draw.get('groups') or [],
      group_names=group_names(slam_db.draw),
      # The matches and drop-outs since the draw, when there are any: the
      # replay asks for them and carries on through the tournament.
      story=flask.url_for('slam_story', ref=slam_db.ref)
      if (slam_db.links or slam_db.results or slam_db.dropouts or slam_db.changes)
      else None,
    ),
    played_count=len([s for s in slams.all_slots(rounds) if s['state'] == slams.DONE]),
    open_count=len(slams.open_slots(rounds)),
    # Wildcards and alternates.
    marks=slam_db.marks,
    alternates=alternates,
    changes=list(slam_db.changes or []),
    can_stand_by=playing
    and me is not None
    and slam_store.can_play(user_db)
    and me not in slam_db.everyone
    and me not in alternates,
    spare_dbs=spare_dbs,
    can_give=can_give,
    step_in=(coming[0], leaving[0]) if coming and leaving else None,
    # Who can be put on the list of alternates: everyone not on it.
    bench_dbs=[spare_db for spare_db in spare_dbs if spare_db.key.id() not in alternates],
    has_room=bool(manager and spare_dbs and slam_store.has_room(slam_db)),
  )


###############################################################################
# The replay after the draw: the Slam match by match
###############################################################################
def squeeze(html):
  return re.sub(r'\s+', ' ', str(html)).strip()


@app.route('/slam/<ref>/story/')
def slam_story(ref):
  """The Slam as it went, for the replay: the boxes (and group tables) as
  they looked after the draw, then after every match and drop-out. JSON:
  frames=[dict(boxes={slot: html}, tables={group: html}, lit=[slots], day,
  kicker, title, note, avatar)]; the first frame has every box, the others
  only what changed."""
  slam_db = get_slam(ref)
  if not slam_db.draw_done:
    flask.abort(404)
  user_db = me_db()
  me = user_db.key.id() if user_db else None
  people = slam_store.people(slam_db.everyone)
  seeds = list(slam_db.draw.get('seeds') or [])
  dropouts = slam_db.dropouts or {}
  marks = slam_db.marks
  render_box = flask.get_template_attribute('macro/slam.html', 'box')
  render_table = flask.get_template_attribute('macro/slam.html', 'table')

  def name(user_id):
    return nick(people.get(user_id))

  frames = []
  for frame in slam_store.story(slam_db):
    rounds = frame['rounds']
    by_key = dict((slot['key'], slot) for slot in slams.all_slots(rounds))
    # Whoever had dropped out by then, as the boxes show them.
    gone = dict(
      (str(user_id), dropouts[str(user_id)])
      for user_id in frame['dropped']
      if str(user_id) in dropouts
    )
    changed = list(by_key) if frame['move'] is None else frame['changed']
    tables = {}
    for index, slots, table in slams.group_tables(rounds, frame['dropped'], slam_db.entrants):
      if frame['move'] is None or any(slot['key'] in changed for slot in slots):
        group = dict(
          index=index,
          rows=table,
          places=slams.GROUP_PLACES,
          done=all(slot['state'] in slams.FINAL_STATES for slot in slots),
        )
        tables[str(index)] = squeeze(render_table(group, people, seeds, gone, me, marks))
    shown = dict(
      boxes=dict(
        (key, squeeze(render_box(box_view(by_key[key], me), people, seeds, gone, marks)))
        for key in changed
      ),
      tables=tables,
      lit=frame['lit'],
      day=i18n.format_date(frame['day'], 'short') if frame.get('day') else '',
    )
    lit = [by_key[key] for key in frame['lit']]
    what = frame.get('what') or ()
    if what and what[0] in ('in', 'swap'):
      # Somebody new in the draw: the caption is about them.
      player = what[-1]
      shown['kicker'] = 'Wildcard' if what[0] == 'in' else _('Αναπληρωματικός')
      shown['title'] = (
        _('{player} μπήκε με wildcard', player=name(player))
        if what[0] == 'in'
        else _('{player} στη θέση του {other}', player=name(player), other=name(what[1]))
      )
      shown['avatar'] = people[player].avatar_url_size(128) if player in people else ''
    elif lit:
      # The caption is about the first thing that happened in the frame.
      slot = lit[0]
      shown['kicker'] = round_text(rounds, slot['round'])
      winner, loser = slot['winner'], slot['loser']
      if slot['state'] == slams.DONE:
        sets = sorted([slot['sets_a'], slot['sets_b']], reverse=True)
        shown['title'] = '%s %d–%d %s' % (name(winner), sets[0], sets[1], name(loser))
        shown['avatar'] = people[winner].avatar_url_size(128) if winner in people else ''
        if slot['part'] == 'final':
          shown['note'] = _('{player} πήρε το Slam!', player=name(winner))
      elif slot['state'] == slams.WALKOVER:
        shown['title'] = _('{player} αποσύρθηκε', player=name(loser))
        shown['avatar'] = people[loser].avatar_url_size(128) if loser in people else ''
        if len(lit) > 1:
          shown['note'] = _('Τα υπόλοιπα ματς μετράνε νίκες για τους αντιπάλους')
        elif slot['part'] == 'group':
          shown['note'] = _('{player} παίρνει τη νίκη χωρίς αγώνα', player=name(winner))
        else:
          shown['note'] = _('{player} περνάει χωρίς αγώνα', player=name(winner))
      else:
        shown['title'] = '%s %d–%d %s' % (
          name(slot['a']),
          slot['sets_a'],
          slot['sets_b'],
          name(slot['b']),
        )
        shown['note'] = _('Έμεινε στη μέση')
    frames.append(shown)
  response = flask.jsonify(frames=frames)
  response.headers['Cache-Control'] = 'no-store'
  return response


###############################################################################
# Signing up
###############################################################################
@app.route('/slam/<ref>/join/', methods=['POST'])
@auth.login_required
def slam_join(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  who_db = target_db(slam_db, user_db)
  if not slam_store.can_play(who_db):
    flask.flash(_('Στα Slam παίζουν μόνο οι παίχτες της κατάταξης.'), category='warning')
  elif (
    slam_db.finals_year
    and slam_store.is_open(slam_db)
    and who_db.key.id() not in slam_store.holders(slam_db)
  ):
    flask.flash(
      _('Στα Finals παίζουν οι {n} πρώτοι του Race.', n=slam_store.default_count(slam_db)),
      category='warning',
    )
  elif not slam_store.join(slam_db.key, who_db.key.id()):
    flask.flash(_('Οι συμμετοχές έκλεισαν.'), category='warning')
  elif who_db.key == user_db.key:
    flask.flash(
      _('Είσαι μέσα στο {name}. Τα λέμε στην κλήρωση!', name=slam_db.name), category='success'
    )
  else:
    flask.flash(
      _('{player} μπήκε στο {name}.', player=nick(who_db), name=slam_db.name), category='success'
    )
  return flask.redirect(slam_url(slam_db))


@app.route('/slam/<ref>/leave/', methods=['POST'])
@auth.login_required
def slam_leave(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  who_db = target_db(slam_db, user_db)
  # In the Finals a "no" gives the place away: it goes to the next in the Race.
  gave = bool(slam_db.finals_year) and who_db.key.id() in slam_store.holders(slam_db)
  # The withdraw box sends why; a plain "not playing" has no reason.
  reason = flask.request.form.get('reason')
  if reason not in reasons.REASON_KEYS:
    reason = None
  if not slam_store.leave(slam_db.key, who_db.key.id(), reason=reason):
    flask.flash(_('Οι συμμετοχές έκλεισαν.'), category='warning')
  elif gave and who_db.key == user_db.key:
    flask.flash(
      _(
        'Εντάξει, δεν παίζεις στο {name}. Η θέση σου πάει στον επόμενο του Race.', name=slam_db.name
      ),
      category='success',
    )
  elif gave:
    flask.flash(
      _(
        '{player} δεν παίζει στο {name}. Η θέση πάει στον επόμενο του Race.',
        player=nick(who_db),
        name=slam_db.name,
      ),
      category='success',
    )
  elif who_db.key == user_db.key:
    flask.flash(
      _('Εντάξει, δεν παίζεις στο {name}. Αλλάζεις γνώμη ως την κλήρωση.', name=slam_db.name),
      category='success',
    )
  else:
    flask.flash(
      _('{player} βγήκε από το {name}.', player=nick(who_db), name=slam_db.name), category='success'
    )
  return flask.redirect(slam_url(slam_db))


@app.route('/slam/<ref>/back/', methods=['POST'])
@auth.login_required
def slam_take_back(ref):
  """Whoever runs the Finals takes a player's "no" back: they hold their
  place again."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  who_db = target_db(slam_db, user_db)
  if slam_store.take_back(slam_db.key, who_db.key.id()):
    flask.flash(
      _('{player} έχει ξανά τη θέση του. Μένει να επιβεβαιώσει.', player=nick(who_db)),
      category='success',
    )
  else:
    flask.flash(_('Οι συμμετοχές έκλεισαν.'), category='warning')
  return flask.redirect(slam_url(slam_db, 'players'))


###############################################################################
# The draw night: the page asks for news every couple of seconds
###############################################################################
def lobby(slam_db):
  """Who is in and who may press, while everyone waits for the show. Kept
  for a few seconds: sign-ups are closed by now."""
  key = 'slam:lobby:%s:%s' % (slam_db.key.id(), slam_db.draw_at.isoformat())
  found = memcache.get(key)
  if found is None:
    entrants = slam_store.entrant_dbs(slam_db)
    order = slam_store.honour_order(slam_db)
    names = slam_store.users(order)
    found = dict(
      count=len(entrants),
      order=order,
      names=dict((user_id, nick(user_db)) for user_id, user_db in names.items()),
      avatars=dict((user_id, user_db.avatar_url_size(96)) for user_id, user_db in names.items()),
    )
    memcache.set(key, found, time=20)
  return found


def show_players(slam_db):
  key = 'slam:show:%s:%s' % (slam_db.key.id(), slam_db.draw_started.isoformat())
  found = memcache.get(key)
  if found is None:
    found = player_json(
      slam_store.people(slam_db.everyone), (slam_db.draw or {}).get('seeds') or []
    )
    memcache.set(key, found, time=60)
  return found


def room_state(slam_db, user_db, here, now):
  """Everything the draw room shows, as JSON. Names that aren't drawn yet
  never leave the server."""
  me = user_db.key.id() if user_db else None
  state = dict(
    status=slam_db.status,
    now=slam_store.fine_stamp(now),
    draw_at=slam_store.stamp(slam_db.draw_at),
    viewers=len(here),
    manager=slam_store.can_manage(user_db),
    # The room counts down this long before the site steps in.
    count_from=slams.COUNTDOWN,
  )
  if slam_db.status == 'open':
    if not slam_store.draw_time(slam_db, now):
      state['phase'] = 'before'
      return state
    room = lobby(slam_db)
    if room['count'] < slams.MIN_PLAYERS:
      state['phase'] = 'short'
      return state
    holder = slams.button_holder(room['order'], here)
    state.update(
      phase='waiting',
      starts_at=slam_store.fine_stamp(slams.start_alone_at(slam_db.draw_at, room['count'])),
      holder=holder,
      holder_name=room['names'].get(holder),
      holder_avatar=room['avatars'].get(holder),
      mine=bool(me is not None and (holder == me or state['manager'])),
      count=room['count'],
    )
    return state
  if slam_db.status == 'draw':
    total = len(slam_db.steps)
    by_db = slam_db.draw_by.get() if slam_db.draw_by else None
    state.update(
      phase='live',
      size=slam_db.draw['size'],
      byes=slams.bye_lines(slam_db.draw),
      groups=slam_db.draw.get('groups') or [],
      group_names=group_names(slam_db.draw),
      players=show_players(slam_db),
      steps=slam_db.steps[: slam_db.draw_revealed],
      revealed=slam_db.draw_revealed,
      total=total,
      by=nick(by_db) if by_db else None,
      auto=bool(slam_db.draw_auto),
      # One name left: nobody draws it, the button is locked and it comes
      # by itself at next_at.
      locked=slams.is_finale(slam_db.draw_revealed, total),
      next_at=slam_store.fine_stamp(
        slams.next_reveal_at(
          slam_db.draw_at, slam_db.draw_step_at, slam_db.draw_revealed, total, slam_db.draw_auto
        )
      ),
      mine=slam_store.may_press(slam_db, user_db, here),
    )
    return state
  state.update(
    phase='done',
    size=slam_db.draw['size'],
    byes=slams.bye_lines(slam_db.draw),
    groups=slam_db.draw.get('groups') or [],
    group_names=group_names(slam_db.draw),
    players=show_players(slam_db),
    steps=slam_db.steps,
    revealed=len(slam_db.steps),
    total=len(slam_db.steps),
  )
  return state


def viewer_id(user_db):
  if user_db:
    return user_db.key.id()
  visitor = (flask.request.values.get('v') or '')[:24]
  return 'v:' + visitor if visitor else None


@app.route('/slam/<ref>/state/')
def slam_state(ref):
  slam_db = get_slam(ref)
  user_db = me_db()
  now = datetime.utcnow()
  here = slam_store.ping(slam_db, viewer_id(user_db))
  if slam_db.status in ('open', 'draw') and slam_store.due(slam_db, now):
    slam_db = slam_store.advance(slam_db.key, now) or slam_db
  response = flask.jsonify(room_state(slam_db, user_db, here, now))
  response.headers['Cache-Control'] = 'no-store'
  return response


@app.route('/slam/<ref>/draw/', methods=['POST'])
@auth.login_required
def slam_draw(ref):
  """The Draw button: starts the show, then draws one name per press."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  now = datetime.utcnow()
  here = slam_store.ping(slam_db, user_db.key.id())
  if (
    slam_db.status in ('open', 'draw')
    and slam_store.draw_time(slam_db, now)
    and slam_store.may_press(slam_db, user_db, here)
  ):
    # A press must show at least what the last answer showed: a second tap
    # on the same name (two devices, a slow line) draws nothing new.
    seen = flask.request.form.get('revealed', type=int)
    if seen is None or seen == (slam_db.draw_revealed or 0):
      slam_db = slam_store.advance(slam_db.key, now, press=user_db.key, seen=seen) or slam_db
  response = flask.jsonify(room_state(slam_db, user_db, here, now))
  response.headers['Cache-Control'] = 'no-store'
  return response


@app.route('/slam/<ref>/date/', methods=['POST'])
@auth.login_required
def slam_date(ref):
  """Sets the date of a draw that has none: any player who is in can."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_date(user_db, slam_db):
    flask.abort(403)
  try:
    draw_at = slam_store.to_utc(
      datetime.strptime(flask.request.form.get('draw_at') or '', '%Y-%m-%dT%H:%M')
    )
  except ValueError, OverflowError:
    draw_at = None
  if not draw_at:
    flask.flash(_('Διάλεξε μέρα και ώρα.'), category='warning')
  elif draw_at <= datetime.utcnow():
    flask.flash(_('Η κλήρωση πρέπει να είναι στο μέλλον.'), category='warning')
  elif not slam_store.set_date(slam_db.key, draw_at, user_db.key.id()):
    # Someone else was quicker, or the draw started.
    flask.flash(_('Η κλήρωση έχει ήδη ημερομηνία.'), category='warning')
  elif slam_db.demo:
    flask.flash(_('Η κλήρωση έχει ημερομηνία.'), category='success')
  else:
    flask.flash(_('Η κλήρωση έχει ημερομηνία. Οι παίχτες μόλις το έμαθαν.'), category='success')
  return flask.redirect(slam_url(slam_db))


@app.route('/slam/<ref>/start/', methods=['POST'])
@auth.login_required
def slam_start(ref):
  """Whoever runs the Slam starts the draw now: the same as setting the
  draw time to this moment."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  if slam_store.is_open(slam_db) and not slam_store.draw_ready(slam_db):
    flask.flash(
      _('Η κλήρωση των Finals γίνεται από την 1η Δεκεμβρίου, όταν έχει κλείσει το Race.'),
      category='warning',
    )
  elif slam_store.is_open(slam_db) and len(slam_store.entrant_dbs(slam_db)) < slams.MIN_PLAYERS:
    flask.flash(
      _('Χρειάζονται τουλάχιστον {n} παίχτες για κλήρωση.', n=slams.MIN_PLAYERS), category='warning'
    )
  elif not slam_store.start_now(slam_db.key):
    # A page that was left open: the draw time came (or the draw began) since.
    flask.flash(_('Η ώρα της κλήρωσης έχει ήδη έρθει.'), category='warning')
  elif slam_db.demo:
    flask.flash(_('Ήρθε η ώρα της κλήρωσης.'), category='success')
  else:
    flask.flash(_('Ήρθε η ώρα της κλήρωσης. Οι παίχτες μόλις το έμαθαν.'), category='success')
  return flask.redirect(slam_url(slam_db))


###############################################################################
# Playing: dropping out, marking the Slam match, a demo's pretend results
###############################################################################
@app.route('/slam/<ref>/dropout/', methods=['POST'])
@auth.login_required
def slam_dropout(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  who_db = target_db(slam_db, user_db)
  reason = flask.request.form.get('reason')
  if reason not in reasons.REASON_KEYS:
    flask.flash(_('Διάλεξε έναν λόγο.'), category='warning')
  elif not slam_store.drop_out(slam_db.key, who_db.key.id(), reason, user_db.key.id()):
    flask.flash(_('Δεν γίνεται: δεν είναι πια μέσα στο Slam.'), category='warning')
  elif who_db.key == user_db.key:
    flask.flash(_('Αποσύρθηκες από το {name}.', name=slam_db.name), category='success')
  else:
    flask.flash(
      _('{player} αποσύρθηκε από το {name}.', player=nick(who_db), name=slam_db.name),
      category='success',
    )
  return flask.redirect(slam_url(slam_db))


@app.route('/slam/<ref>/dropout/undo/', methods=['POST'])
@auth.login_required
def slam_dropout_undo(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  who_db = target_db(slam_db, user_db)
  if slam_store.undo_drop_out(slam_db.key, who_db.key.id()):
    flask.flash(_('{player} είναι ξανά μέσα.', player=nick(who_db)), category='success')
  return flask.redirect(slam_url(slam_db))


###############################################################################
# Wildcards and alternates
###############################################################################
@app.route('/slam/<ref>/wildcard/', methods=['POST'])
@auth.login_required
def slam_wildcard(ref):
  """Whoever runs the Slam gives a player a wildcard: a place before the
  draw, or a free place in it afterwards."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  return give_wildcard(slam_db, user_db)


def give_wildcard(slam_db, user_db):
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  who_db = target_db(slam_db, user_db)
  if not slam_store.can_play(who_db):
    flask.flash(_('Στα Slam παίζουν μόνο οι παίχτες της κατάταξης.'), category='warning')
    return flask.redirect(slam_url(slam_db))
  done = slam_store.wildcard(slam_db.key, who_db.key.id(), user_db.key.id())
  if done == 'in':
    flask.flash(
      _('{player} μπήκε στο {name} με wildcard.', player=nick(who_db), name=slam_db.name),
      category='success',
    )
  elif done == 'taken':
    flask.flash(_('{player} έχει ήδη θέση στο Slam.', player=nick(who_db)), category='warning')
  elif done == 'full':
    flask.flash(
      _(
        'Δεν υπάρχει ελεύθερη θέση στο ταμπλό. Βάλε τον στους αναπληρωματικούς, για να μπει αν αποσυρθεί κάποιος.'
      ),
      category='warning',
    )
  else:
    flask.flash(_('Τώρα δεν δίνονται wildcard σε αυτό το Slam.'), category='warning')
  return flask.redirect(slam_url(slam_db, 'bracket' if done == 'in' and slam_db.draw else ''))


@app.route('/slam/<ref>/alternate/', methods=['POST'])
@auth.login_required
def slam_alternate(ref):
  """On the list of alternates or off it: a player for themselves, whoever
  runs the Slam for anyone."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  who_db = target_db(slam_db, user_db)
  mine = who_db.key == user_db.key
  if flask.request.form.get('off'):
    if slam_store.stand_by(slam_db.key, who_db.key.id(), on=False):
      flask.flash(
        _('Βγήκες από τους αναπληρωματικούς.')
        if mine
        else _('{player} βγήκε από τους αναπληρωματικούς.', player=nick(who_db)),
        category='success',
      )
  elif not slam_store.can_play(who_db):
    flask.flash(_('Στα Slam παίζουν μόνο οι παίχτες της κατάταξης.'), category='warning')
  elif slam_store.stand_by(slam_db.key, who_db.key.id()):
    flask.flash(
      _('Είσαι στους αναπληρωματικούς. Αν ανοίξει θέση, θα το μάθεις.')
      if mine
      else _('{player} μπήκε στους αναπληρωματικούς.', player=nick(who_db)),
      category='success',
    )
  elif who_db.key.id() in (slam_db.key.get().alternates or []):
    flask.flash(_('{player} είναι ήδη στη λίστα.', player=nick(who_db)), category='warning')
  else:
    flask.flash(
      _('Δεν γίνεται: η λίστα είναι για όσους δεν έχουν θέση στο Slam.'), category='warning'
    )
  return flask.redirect(slam_url(slam_db, 'bench'))


@app.route('/slam/<ref>/takeover/', methods=['POST'])
@auth.login_required
def slam_take_over(ref):
  """Whoever runs the Slam lets an alternate take a player's place over."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  who_db = target_db(slam_db, user_db)
  out_db = model.User.get_by_id(flask.request.form.get('out', type=int) or 0)
  reason = flask.request.form.get('reason')
  if reason not in reasons.REASON_KEYS:
    reason = None
  if not out_db or not slam_store.can_play(who_db):
    flask.flash(_('Στα Slam παίζουν μόνο οι παίχτες της κατάταξης.'), category='warning')
    return flask.redirect(slam_url(slam_db, 'bench'))
  done = slam_store.take_over(
    slam_db.key, out_db.key.id(), who_db.key.id(), reason, user_db.key.id()
  )
  if done == 'in':
    text = _('{player} παίζει πια στη θέση του {other}.', player=nick(who_db), other=nick(out_db))
    if slam_db.fee:
      text += ' ' + _('Μαζί πήρε και τη συμμετοχή.')
    flask.flash(text, category='success')
  elif done == 'taken':
    flask.flash(_('{player} έχει ήδη θέση στο Slam.', player=nick(who_db)), category='warning')
  elif done == 'late':
    flask.flash(
      _('Δεν γίνεται πια: όποιος πέρασε χωρίς αγώνα έχει ήδη παίξει τον επόμενο.'),
      category='warning',
    )
  else:
    flask.flash(
      _('Δεν γίνεται: {player} δεν έχει θέση να δώσει.', player=nick(out_db)), category='warning'
    )
  return flask.redirect(slam_url(slam_db, 'bracket' if done == 'in' else 'bench'))


@app.route('/slam/<ref>/change/undo/', methods=['POST'])
@auth.login_required
def slam_change_undo(ref):
  """Whoever runs the Slam takes the last wildcard or alternate back."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  if slam_store.undo_change(slam_db.key):
    flask.flash(_('Η τελευταία αλλαγή στο ταμπλό αναιρέθηκε.'), category='success')
  else:
    flask.flash(_('Δεν αναιρείται πια: έχει παίξει ήδη αγώνα.'), category='warning')
  return flask.redirect(slam_url(slam_db, 'bench'))


@app.route('/slam/<ref>/link/', methods=['POST'])
@auth.login_required
def slam_link(ref):
  """A manager marks a match as the Slam match, or takes one out."""
  slam_db = get_slam(ref)
  check_post()
  if slam_db.demo or not slam_store.can_manage(auth.current_user_db()):
    flask.abort(403)
  match_id = flask.request.form.get('match_id', type=int)
  slot_key = flask.request.form.get('slot') or ''
  if not match_id:
    flask.abort(400)
  if flask.request.form.get('unlink'):
    slam_store.unlink(slam_db.key, match_id)
    flask.flash(_('Ο αγώνας δεν μετράει πια για το Slam.'), category='success')
  else:
    if slot_key not in (slam_db.snapshot or {}) or not model.Match.get_by_id(match_id):
      flask.abort(400)
    slam_store.link(slam_db.key, slot_key, match_id)
    flask.flash(_('Ο αγώνας μετράει για το Slam.'), category='success')
  return flask.redirect(slam_url(slam_db, 'bracket'))


@app.route('/slam/<ref>/result/', methods=['POST'])
@auth.login_required
def slam_result(ref):
  """A demo's pretend result: kept in the demo, never a real match."""
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_db.demo:
    flask.abort(404)
  slot_key = flask.request.form.get('slot') or ''
  spot = (slam_db.snapshot or {}).get(slot_key)
  try:
    sets_a, sets_b = [int(part) for part in (flask.request.form.get('score') or '').split('-')]
  except ValueError:
    flask.abort(400)
  if not spot or (sets_a, sets_b) not in SCORES:
    flask.abort(400)
  if not (slam_store.can_manage(user_db) or user_db.key.id() in (spot[0], spot[1])):
    flask.abort(403)
  if not slam_store.pretend(slam_db.key, slot_key, spot[0], spot[1], sets_a, sets_b):
    flask.flash(_('Αυτός ο αγώνας έχει ήδη κριθεί.'), category='warning')
  return flask.redirect(slam_url(slam_db, 'bracket'))


@app.route('/slam/<ref>/log/', methods=['POST'])
@auth.login_required
def slam_log(ref):
  """A real result with one tap on the Slam's page: logs the match like the
  match form does. The score is in the order of the slot (sides=slot: the
  box that asks who won). Without that it is from the side of whoever is
  tapping when they play in it: what a page opened before that box sends."""
  from control import match_my

  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if slam_db.demo:
    flask.abort(404)
  form = flask.request.form
  slot_key = form.get('slot') or ''
  spot = (slam_db.snapshot or {}).get(slot_key)
  try:
    mine, theirs = [int(part) for part in (form.get('score') or '').split('-')]
    day = date.fromisoformat(form.get('date') or slam_store.today().isoformat())
  except ValueError:
    flask.abort(400)
  surface = form.get('surface') or user_db.last_surface or 'hard'
  if not spot or (mine, theirs) not in SCORES or surface not in SURFACES:
    flask.abort(400)
  me = user_db.key.id()
  if me not in (spot[0], spot[1]) and not slam_store.can_manage(user_db):
    flask.abort(403)
  if slam_db.status != 'playing' or spot[2] not in slams.OPEN_STATES:
    flask.flash(_('Αυτός ο αγώνας έχει ήδη κριθεί.'), category='warning')
    return flask.redirect(slam_url(slam_db))
  if not slam_store.first_day(slam_db) <= day <= slam_store.today():
    flask.flash(_('Διάλεξε μέρα από την κλήρωση ως σήμερα.'), category='warning')
    return flask.redirect(slam_url(slam_db))
  first, second = spot[:2]
  if me == second and form.get('sides') != 'slot':
    first, second = second, first
  match_db = model.Match(
    user_key=user_db.key,
    date=day,
    player1_key=ndb.Key(model.User, first),
    player2_key=ndb.Key(model.User, second),
    player1_sets=mine,
    player2_sets=theirs,
    surface=surface,
  )
  _match_db, found = match_my.write_down(match_db, True, slam_db.key.id())
  flask.flash(
    _('Ο αγώνας καταγράφηκε. Η βαθμολογία ενημερώνεται σε λίγα δευτερόλεπτα.'), category='success'
  )
  if found:
    flask.flash(slam_notify.saved_text(found), category='info')
  # From a box of the bracket, back to the bracket: the next one is there.
  return flask.redirect(slam_url(slam_db, 'bracket' if form.get('sides') == 'slot' else None))


###############################################################################
# The poster of the draw
###############################################################################
def poster_parts(slam_db):
  """The draw as it came out on draw night, as the parts of
  slam_poster.poster(): no results, and nobody who came after it. The
  stored draw is never rewritten, so this is always that night's."""
  draw = slam_db.draw
  lines = list(draw['lines'])
  people = slam_store.people([user_id for user_id in lines if user_id is not None])
  photos = avatars.many(people.values())
  seeds = list(draw.get('seeds') or [])
  wildcards = set(slam_db.wildcards or [])

  def line(user_id):
    if user_id is None:
      return dict(kind='bye', name=_('Κενή θέση'))
    return dict(
      name=nick(people[user_id]),
      photo=photos.get(user_id),
      seed=seeds.index(user_id) + 1 if user_id in seeds else None,
      mark='WC' if user_id in wildcards else '',
    )

  def place(name):
    return dict(kind='blank', name=name)

  final = _('Final')
  fmt = slams.format_of(draw)
  if fmt == slams.GROUPS:
    sizes = draw.get('groups') or [len(lines)]
    names = group_names(draw)
    groups, start = [], 0
    for name, size in zip(names, sizes):
      groups.append(
        dict(name=name, entries=[line(user_id) for user_id in lines[start : start + size]])
      )
      start += size
    if len(sizes) == 1:
      places = [place(_('1ος του Group')), place(_('2ος του Group'))]
      return [('groups', groups), ('tree', dict(entries=places, end=final))]
    # Crossed semi-finals, as slams.group_plan() has them.
    one, two = slams.GROUP_GREATS[:2]
    places = [
      place(_('1ος {name} Group', name=one)),
      place(_('2ος {name} Group', name=two)),
      place(_('1ος {name} Group', name=two)),
      place(_('2ος {name} Group', name=one)),
    ]
    return [('groups', groups), ('tree', dict(entries=places, first=_('Semi-finals'), end=final))]
  entries = [line(user_id) for user_id in lines]
  if fmt == slams.DOUBLE:
    places = [place(_('Νικητής Main bracket')), place(_('Νικητής Second chance'))]
    return [
      (
        'tree',
        dict(
          entries=entries,
          first=_('Main bracket'),
          end=_('Main bracket final'),
          trophy=False,
        ),
      ),
      ('tree', dict(entries=places, end=final)),
    ]
  first = round_text(slams.build_draw(draw), 0, heading=True)
  return [('tree', dict(entries=entries, first=first, end=final))]


def poster_version(slam_db):
  """Changes whenever the poster would look different: a new name or a new
  photo of somebody in the draw. For the address of the picture, so that a
  browser or a chat keeps its copy until then."""
  lines = [user_id for user_id in (slam_db.draw or {}).get('lines') or [] if user_id is not None]
  people = slam_store.people(lines)
  seen = [slam_db.name] + [
    '%s.%d' % (nick(people[user_id]), avatars.version(people[user_id])) for user_id in lines
  ]
  return '%08x' % (zlib.crc32('|'.join(seen).encode('utf-8')) & 0xFFFFFFFF)


def poster_url(slam_db, **kwargs):
  return flask.url_for(
    'slam_poster', ref=slam_db.ref, lang=i18n.get_lang(), v=poster_version(slam_db), **kwargs
  )


def poster_file(slam_db):
  """The name the poster is saved under."""
  return '%s.png' % (util.slugify(slam_db.name) or 'slam')


@app.route('/slam/<ref>/poster.png')
def slam_poster(ref):
  """The poster of the draw (slam_poster.py), for whoever can see the Slam.
  lang: the language it is written in (else the reader's); download: sent
  as a file to keep."""
  import slam_poster as poster

  slam_db = get_slam(ref)
  if not slam_db.draw_done or not slam_db.draw:
    flask.abort(404)
  if flask.request.args.get('lang') in i18n.LANGUAGES:
    flask.g.lang = flask.request.args.get('lang')
  lines = [user_id for user_id in slam_db.draw['lines'] if user_id is not None]
  when = slam_store.to_local(slam_db.draw_done)
  host = re.sub(r'^www\.', '', flask.request.host)
  data = poster.poster(
    title=slam_db.name,
    kicker=_('Κλήρωση'),
    facts=[
      i18n.format_date(when),
      _('{n} παίχτες', n=len(lines)),
      _(slams.FORMAT_NAMES[slams.format_of(slam_db.draw)]),
    ],
    parts=poster_parts(slam_db),
    brand=config.BRAND_NAME,
    # A demo's address is its key: it stays off the poster.
    link=host if slam_db.demo else '%s/slam/%s' % (host, slam_db.ref),
  )
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  # The address changes with the picture (v), so a copy can be kept long.
  keep = 86400 if flask.request.args.get('v') else 300
  response.headers['Cache-Control'] = '%s, max-age=%d' % (
    'private' if slam_db.demo else 'public',
    keep,
  )
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % poster_file(slam_db)
  return response


###############################################################################
# Settling up
###############################################################################
@app.route('/slam/<ref>/pay/', methods=['POST'])
@auth.login_required
def slam_pay(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  payer = flask.request.form.get('payer', type=int)
  receiver = flask.request.form.get('receiver', type=int)
  mark = flask.request.form.get('mark')
  manager = slam_store.can_manage(user_db)
  me = user_db.key.id()
  if mark == 'got_all':
    # Everything that was still to come to whoever taps.
    for row in slam_store.payments(slam_db):
      if row['receiver'] == me and row['state'] != 'settled':
        slam_store.mark_payment(slam_db.key, row['payer'], me, 'got', me)
    flask.flash(_('Τακτοποιήθηκε.'), category='success')
    return flask.redirect(slam_url(slam_db, 'settle'))
  allowed = manager or (mark == 'paid' and me == payer) or (mark == 'got' and me == receiver)
  if mark not in ('paid', 'got', 'undo') or not allowed or (mark == 'undo' and not manager):
    flask.abort(403)
  before = next(
    (
      row
      for row in slam_store.payments(slam_db)
      if row['payer'] == payer and row['receiver'] == receiver
    ),
    None,
  )
  row = slam_store.mark_payment(slam_db.key, payer, receiver, mark, me)
  if not row or not before:
    flask.abort(404)
  if mark == 'paid' and before['state'] == 'due' and row['state'] == 'paid':
    slam_notify.queue(slam_db, 'paid', [receiver], payer=payer)
    flask.flash(_('Σημειώθηκε. Μένει να το επιβεβαιώσει όποιος τα πήρε.'), category='success')
  elif mark == 'got':
    flask.flash(_('Τακτοποιήθηκε.'), category='success')
  return flask.redirect(slam_url(slam_db, 'settle'))
