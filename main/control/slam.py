# coding: utf-8
"""Slam pages: one Slam with its sign-ups, live draw, bracket and settling
up (/slam/<id>/), the list of Slams (/slams/), and what the admins and the
Tennis captain do to run one. The rules are in slams.py, the datastore side
in slam_store.py, the notifications in slam_notify.py.

A demo Slam (admins only) lives at /slam/demo-<token>/: nothing on the site
links to it and it tells nobody anything."""

from datetime import datetime
from datetime import timedelta

from google.appengine.api import memcache
from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import challenges
import config
import i18n
from i18n import gettext as _
import model
import slam_notify
import slam_store
import slams
import util

from main import app

SCORES = [(2, 0), (2, 1), (1, 0), (1, 1), (0, 1), (1, 2), (0, 2)]  # a demo's pretend results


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
  return (user_db.nickname or user_db.name) if user_db else u'?'


def player_json(user_dbs, seeds=()):
  """What the draw show needs of each player."""
  seeds = list(seeds)
  return dict((str(user_id), dict(
    nick=nick(user_db),
    avatar=user_db.avatar_url_size(96),
    seed=seeds.index(user_id) + 1 if user_id in seeds else 0,
  )) for user_id, user_db in user_dbs.items())


def current_slam():
  """For the header: the Slam to link to, or None. Never breaks a page."""
  if 'slam_current' not in flask.g:
    try:
      flask.g.slam_current = slam_store.current()
    except Exception:
      app.logger.exception('slam.header failed')
      flask.g.slam_current = None
  return flask.g.slam_current


def slam_label(match_db):
  """The Slam a match counts for: dict(name, url, round) or None. For the
  small label on match lists and the match page."""
  if 'slam_labels' not in flask.g:
    try:
      flask.g.slam_labels = slam_store.labels()
    except Exception:
      app.logger.exception('slam.labels failed')
      flask.g.slam_labels = {}
  found = flask.g.slam_labels.get(match_db.key.id()) if match_db.key else None
  if not found:
    return None
  slam_db, round_index, total = found
  return dict(name=slam_db.name, url=slam_url(slam_db), round=slams.round_name(round_index, total))


def slam_titles(user_db):
  """Slams the player won, for the trophies on their page."""
  try:
    return slam_store.titles(user_db.key)
  except Exception:
    app.logger.exception('slam.titles failed')
    return []


app.jinja_env.globals.update(
  current_slam=current_slam,
  slam_label=slam_label,
  slam_titles=slam_titles,
  slam_url=slam_url,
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
  if not slam_store.can_manage(user_db, slam_db):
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
  slam_dbs = slam_store.real_slams()
  on_db = slam_store.running()
  finished_dbs = [slam_db for slam_db in slam_dbs if slam_db.status == 'finished']
  people = slam_store.people(
    [key.id() for slam_db in finished_dbs for key in (slam_db.champion_key, slam_db.runner_up_key) if key])
  return flask.render_template(
    'slam/slam_list.html',
    html_class='slam-list',
    title=u'Slam',
    description=_(u'Τα Slam του {brand}: τα τουρνουά τένις της παρέας και οι πρωταθλητές τους.', brand=config.CONFIG_DB.brand_name),
    on_db=on_db,
    finished_dbs=finished_dbs,
    people=people,
    manager=slam_store.can_manage(user_db),
    demo_db=slam_store.demo() if user_db and user_db.admin else None,
    local=slam_store.to_local,
  )


###############################################################################
# Create and edit (admins and the Tennis captain)
###############################################################################
class SlamForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    u'Όνομα', [wtforms.validators.DataRequired(), wtforms.validators.Length(max=50)],
    filters=[util.strip_filter],
  )
  fee = wtforms.RadioField(
    u'Κόστος συμμετοχής', choices=[(fee, str(fee)) for fee in slams.FEES], coerce=int, default=0,
  )
  prize = wtforms.RadioField(
    u'Ποιος παίρνει τα λεφτά',
    choices=[('winner', u'Ο νικητής τα παίρνει όλα'), ('split', u'Νικητής 70%, φιναλίστ 30%')], default='winner',
  )
  draw_at = wtforms.DateTimeLocalField(
    u'Κλήρωση', [wtforms.validators.DataRequired()], format='%Y-%m-%dT%H:%M',
  )
  demo = wtforms.BooleanField(u'Demo')


def suggested_name(year):
  taken = [slam_db.name for slam_db in slam_store.real_slams()]
  name = u'%s Open %d' % (config.CONFIG_DB.brand_name.split()[0], year)
  number = 2
  while name in taken:
    name = u'%s Open %d #%d' % (config.CONFIG_DB.brand_name.split()[0], year, number)
    number += 1
  return name


@app.route('/slam/new/', methods=['GET', 'POST'])
@auth.login_required
def slam_create():
  user_db = auth.current_user_db()
  if not slam_store.can_manage(user_db):
    flask.abort(403)
  now = datetime.utcnow()
  form = SlamForm()
  if flask.request.method == 'GET':
    # Next Saturday evening, a week ahead at least; named after its year.
    local = slam_store.to_local(now) + timedelta(days=7)
    local += timedelta(days=(5 - local.weekday()) % 7)
    form.draw_at.data = local.replace(hour=21, minute=0, second=0, microsecond=0, tzinfo=None)
    form.name.data = suggested_name(local.year)
    form.demo.data = bool(flask.request.args.get('demo')) and user_db.admin
  on_db = slam_store.running()
  demo_db = slam_store.demo() if user_db.admin else None

  if form.validate_on_submit():
    is_demo = bool(form.demo.data) and user_db.admin
    draw_at = slam_store.to_utc(form.draw_at.data)
    if is_demo and demo_db:
      form.demo.errors.append(_(u'Υπάρχει ήδη ένα demo. Σβήσε το πρώτα.'))
    if not is_demo and on_db:
      form.name.errors.append(_(u'Τρέχει ήδη το {name}. Ένα Slam τη φορά.', name=on_db.name))
    if draw_at <= now:
      form.draw_at.errors.append(_(u'Η κλήρωση πρέπει να είναι στο μέλλον.'))
    if not form.errors:
      slam_db = model.Slam(
        name=form.name.data, user_key=user_db.key, demo=is_demo, token=util.uuid() if is_demo else '',
        fee=form.fee.data, prize=form.prize.data if form.fee.data else 'winner', draw_at=draw_at,
      )
      slam_db.put()
      slam_store.forget()
      slam_store.invite_defaults(slam_db.key)
      if not is_demo:
        slam_notify.queue(slam_db, 'open')
        slam_store.schedule(slam_db)
        flask.flash(_(u'Το {name} άνοιξε. Οι παίχτες μόλις το έμαθαν.', name=slam_db.name), category='success')
      else:
        flask.flash(_(u'Το demo είναι έτοιμο. Δεν το ξέρει κανείς: στείλε το link σε όποιον δοκιμάζει μαζί σου.'), category='success')
      return flask.redirect(slam_url(slam_db))

  return flask.render_template(
    'slam/slam_form.html',
    html_class='slam-form',
    title=_(u'Νέο Slam'),
    form=form,
    slam_db=None,
    on_db=on_db,
    demo_db=demo_db,
    can_demo=user_db.admin,
  )


@app.route('/slam/<ref>/edit/', methods=['GET', 'POST'])
@auth.login_required
def slam_update(ref):
  slam_db = get_slam(ref)
  if not slam_store.can_manage(auth.current_user_db(), slam_db):
    flask.abort(403)
  now = datetime.utcnow()
  is_open = slam_db.status == 'open'
  form = SlamForm(obj=slam_db)
  if flask.request.method == 'GET':
    form.draw_at.data = slam_store.to_local(slam_db.draw_at).replace(tzinfo=None)
  if not is_open:
    # Once drawn only the name can change.
    del form.fee, form.prize, form.draw_at
  del form.demo

  if form.validate_on_submit():
    draw_at = slam_store.to_utc(form.draw_at.data) if is_open else slam_db.draw_at
    moved = draw_at != slam_db.draw_at
    if moved and draw_at <= now:
      form.draw_at.errors.append(_(u'Η κλήρωση πρέπει να είναι στο μέλλον.'))
    if not form.errors:
      def txn():
        fresh_db = slam_db.key.get()
        if fresh_db.status != slam_db.status:
          return None  # the draw started meanwhile
        fresh_db.name = form.name.data
        if is_open:
          fresh_db.fee = form.fee.data
          fresh_db.prize = form.prize.data if form.fee.data else 'winner'
          if moved:
            fresh_db.populate(draw_at=draw_at, reminded=None, called=None)
        fresh_db.put()
        return fresh_db
      fresh_db = ndb.transaction(txn)
      slam_store.forget()
      if not fresh_db:
        flask.flash(_(u'Η κλήρωση ξεκίνησε στο μεταξύ. Δεν άλλαξε τίποτα.'), category='warning')
      else:
        if moved:
          slam_store.schedule(fresh_db)
        flask.flash(_(u'Αποθηκεύτηκε.'), category='success')
      return flask.redirect(slam_url(slam_db))

  return flask.render_template(
    'slam/slam_form.html',
    html_class='slam-form',
    title=slam_db.name,
    form=form,
    slam_db=slam_db,
    on_db=None,
    demo_db=None,
    can_demo=False,
  )


@app.route('/slam/<ref>/delete/', methods=['POST'])
@auth.login_required
def slam_delete(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  # Before the draw whoever runs it can call it off; after it only an admin.
  if not slam_store.can_manage(user_db, slam_db) or (slam_db.status != 'open' and not user_db.admin):
    flask.abort(403)
  slam_db.key.delete()
  slam_store.forget()
  memcache.delete(slam_store.presence_key(slam_db))
  flask.flash(_(u'Το {name} σβήστηκε.', name=slam_db.name), category='success')
  return flask.redirect(flask.url_for('slam_list'))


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
    if not slam_db.demo and slam_db.status == 'open' and now >= slam_db.draw_at - timedelta(seconds=slams.REMINDER):
      slam_db = slam_store.clock(slam_db, now) or slam_db
    elif slam_store.due(slam_db, now):
      slam_db = slam_store.advance(slam_db.key, now) or slam_db

  else:
    slam_db = slam_store.catch_up(slam_db)

  manager = slam_store.can_manage(user_db, slam_db)
  player = slam_store.can_play(user_db)
  me = user_db.key.id() if user_db else None
  context = dict(
    slam_db=slam_db,
    me_db=user_db,
    me=me,
    manager=manager,
    player=player,
    member=bool(user_db and user_db.is_club_member()),
    form=SlamActionForm(),
    local=slam_store.to_local,
    draw_local=slam_store.to_local(slam_db.draw_at),
    draw_stamp=slam_store.stamp(slam_db.draw_at),
    prizes=slams.prizes(max(len(slam_db.entrants or slam_db.signed), slams.MIN_PLAYERS), slam_db.fee or 0, slam_db.prize),
    reasons=challenges.REASONS,
    min_players=slams.MIN_PLAYERS,
    start_minutes=slams.START_WINDOW // 60,
    draw_minutes=slams.DRAW_WINDOW // 60,
  )

  if slam_db.status == 'open':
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
      others = sorted((u for u in model.User.players() if u.active and u.key.id() not in taken), key=slam_store.seed_key)
    context.update(
      signed_dbs=signed_dbs,
      waiting_dbs=[waiting[user_id] for user_id in waiting_ids if user_id in waiting],
      my_state=state,
      signups_open=slam_store.is_open(slam_db, now),
      others=others,
      seed_count=slams.seed_count(len(signed_dbs)) if len(signed_dbs) >= slams.MIN_PLAYERS else 0,
    )
  elif slam_db.status in ('playing', 'finished'):
    context.update(bracket_context(slam_db, user_db, manager, now))

  return flask.render_template(
    'slam/slam_view.html',
    html_class='slam-view',
    title=slam_db.name,
    description=_(u'{name}: το Slam του {brand}. Κλήρωση, ταμπλό και αποτελέσματα.', name=slam_db.name, brand=config.CONFIG_DB.brand_name),
    **context
  )


def bracket_context(slam_db, user_db, manager, now):
  """What the page shows once the draw is done."""
  me = user_db.key.id() if user_db else None
  rounds = slam_store.bracket(slam_db)
  total = len(rounds)
  people = slam_store.people(slam_db.entrants)
  seeds = list((slam_db.draw or {}).get('seeds') or [])
  snapshot = slam_db.snapshot or {}
  dropouts = slam_db.dropouts or {}
  alive = slams.alive(rounds, slam_db.dropped)
  by_id = slam_store.matches_by_id() if not slam_db.demo else {}

  columns = []
  for slots in rounds:
    boxes = []
    for slot in slots:
      since = (snapshot.get(slot['key']) or [None] * 5)[4]
      waiting_days = None
      if slot['state'] in slams.OPEN_STATES and since:
        waiting_days = max((now - datetime.fromisoformat(since)).days, 0)
      can_score = slam_db.demo and slot['state'] in slams.OPEN_STATES and (manager or me in (slot['a'], slot['b']))
      boxes.append(dict(
        slot,
        days=waiting_days,
        matches=[by_id[match_id] for match_id in slot['match_ids'] if match_id in by_id],
        candidates=slam_store.candidates(slam_db, slot) if manager and slot['state'] in slams.OPEN_STATES else [],
        can_score=can_score,
        mine=me is not None and me in (slot['a'], slot['b']),
      ))
    # First-round byes aren't matches: they're left out of the column.
    columns.append(dict(
      index=slots[0]['round'],
      title=slams.round_name(slots[0]['round'], total, heading=True),
      name=slams.round_name(slots[0]['round'], total),
      boxes=boxes,
    ))

  my_slot = my_wait = my_feed = None
  if me is not None and slam_db.status == 'playing' and me in alive:
    for slot in slams.all_slots(rounds):
      if me in (slot['a'], slot['b']) and slot['state'] in slams.OPEN_STATES:
        my_slot = slot
        break
      if me in (slot['a'], slot['b']) and slot['state'] == slams.WAITING:
        my_wait = slot
        my_feed = slams.feeder(rounds, slot, me)
        break
  my_days = None
  if my_slot:
    since = (snapshot.get(my_slot['key']) or [None] * 5)[4]
    my_days = max((now - datetime.fromisoformat(since)).days, 0) if since else None

  payments = slam_store.payments(slam_db)
  champion_db = people.get(slam_db.champion_key.id()) if slam_db.champion_key else None
  runner_up_db = people.get(slam_db.runner_up_key.id()) if slam_db.runner_up_key else None
  return dict(
    rounds=rounds,
    columns=columns,
    people=people,
    seeds=seeds,
    dropouts=dropouts,
    alive=alive,
    my_slot=my_slot,
    my_wait=my_wait,
    my_feed=my_feed,
    my_days=my_days,
    round_name=lambda slot: slams.round_name(slot['round'], total),
    can_drop=slam_db.status == 'playing' and me in alive,
    payments=payments,
    pot=len(slam_db.entrants) * (slam_db.fee or 0),
    champion_db=champion_db,
    runner_up_db=runner_up_db,
    final=slams.final(rounds),
    scores=SCORES,
    replay=dict(
      size=slam_db.draw['size'],
      steps=slam_db.steps,
      byes=slams.bye_lines(slam_db.draw),
      players=player_json(people, seeds),
    ),
    played_count=len([s for s in slams.all_slots(rounds) if s['state'] == slams.DONE]),
    open_count=len(slams.open_slots(rounds)),
  )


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
    flask.flash(_(u'Στα Slam παίζουν μόνο οι παίχτες της κατάταξης.'), category='warning')
  elif not slam_store.join(slam_db.key, who_db.key.id()):
    flask.flash(_(u'Οι συμμετοχές έκλεισαν.'), category='warning')
  elif who_db.key == user_db.key:
    flask.flash(_(u'Είσαι μέσα στο {name}. Τα λέμε στην κλήρωση!', name=slam_db.name), category='success')
  else:
    flask.flash(_(u'{player} μπήκε στο {name}.', player=nick(who_db), name=slam_db.name), category='success')
  return flask.redirect(slam_url(slam_db))


@app.route('/slam/<ref>/leave/', methods=['POST'])
@auth.login_required
def slam_leave(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  who_db = target_db(slam_db, user_db)
  if not slam_store.leave(slam_db.key, who_db.key.id()):
    flask.flash(_(u'Οι συμμετοχές έκλεισαν.'), category='warning')
  elif who_db.key == user_db.key:
    flask.flash(_(u'Εντάξει, δεν παίζεις στο {name}. Αλλάζεις γνώμη ως την κλήρωση.', name=slam_db.name), category='success')
  else:
    flask.flash(_(u'{player} βγήκε από το {name}.', player=nick(who_db), name=slam_db.name), category='success')
  return flask.redirect(slam_url(slam_db))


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
    found = player_json(slam_store.people(slam_db.entrants), (slam_db.draw or {}).get('seeds') or [])
    memcache.set(key, found, time=60)
  return found


def room_state(slam_db, user_db, here, now):
  """Everything the draw room shows, as JSON. Names that aren't drawn yet
  never leave the server."""
  me = user_db.key.id() if user_db else None
  state = dict(
    status=slam_db.status,
    now=slam_store.stamp(now),
    draw_at=slam_store.stamp(slam_db.draw_at),
    viewers=len(here),
    manager=slam_store.can_manage(user_db, slam_db),
  )
  if slam_db.status == 'open':
    if now < slam_db.draw_at:
      state['phase'] = 'before'
      return state
    room = lobby(slam_db)
    if room['count'] < slams.MIN_PLAYERS:
      state['phase'] = 'short'
      return state
    holder = slams.button_holder(room['order'], here)
    state.update(
      phase='waiting',
      starts_at=slam_store.stamp(slam_db.draw_at + timedelta(seconds=slams.START_WINDOW)),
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
      players=show_players(slam_db),
      steps=slam_db.steps[:slam_db.draw_revealed],
      revealed=slam_db.draw_revealed,
      total=total,
      by=nick(by_db) if by_db else None,
      auto=bool(slam_db.draw_auto),
      next_at=slam_store.stamp(slams.next_reveal_at(
        slam_db.draw_at, slam_db.draw_step_at, slam_db.draw_revealed, total, slam_db.draw_auto)),
      mine=slam_store.may_press(slam_db, user_db, here),
    )
    return state
  state.update(
    phase='done',
    size=slam_db.draw['size'],
    byes=slams.bye_lines(slam_db.draw),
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
  if slam_db.status in ('open', 'draw') and now >= slam_db.draw_at and slam_store.may_press(slam_db, user_db, here):
    # A press must show at least what the last answer showed: a second tap
    # on the same name (two devices, a slow line) draws nothing new.
    seen = flask.request.form.get('revealed', type=int)
    if seen is None or seen == (slam_db.draw_revealed or 0):
      slam_db = slam_store.advance(slam_db.key, now, press=user_db.key) or slam_db
  response = flask.jsonify(room_state(slam_db, user_db, here, now))
  response.headers['Cache-Control'] = 'no-store'
  return response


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
  if reason not in challenges.REASON_KEYS:
    flask.flash(_(u'Διάλεξε έναν λόγο.'), category='warning')
  elif not slam_store.drop_out(slam_db.key, who_db.key.id(), reason, user_db.key.id()):
    flask.flash(_(u'Δεν γίνεται: δεν είναι πια μέσα στο Slam.'), category='warning')
  elif who_db.key == user_db.key:
    flask.flash(_(u'Αποσύρθηκες από το {name}.', name=slam_db.name), category='success')
  else:
    flask.flash(_(u'{player} αποσύρθηκε από το {name}.', player=nick(who_db), name=slam_db.name), category='success')
  return flask.redirect(slam_url(slam_db))


@app.route('/slam/<ref>/dropout/undo/', methods=['POST'])
@auth.login_required
def slam_dropout_undo(ref):
  slam_db = get_slam(ref)
  user_db = auth.current_user_db()
  check_post()
  if not slam_store.can_manage(user_db, slam_db):
    flask.abort(403)
  who_db = target_db(slam_db, user_db)
  if slam_store.undo_drop_out(slam_db.key, who_db.key.id()):
    flask.flash(_(u'{player} είναι ξανά μέσα.', player=nick(who_db)), category='success')
  return flask.redirect(slam_url(slam_db))


@app.route('/slam/<ref>/link/', methods=['POST'])
@auth.login_required
def slam_link(ref):
  """A manager marks a match as the Slam match, or takes one out."""
  slam_db = get_slam(ref)
  check_post()
  if slam_db.demo or not slam_store.can_manage(auth.current_user_db(), slam_db):
    flask.abort(403)
  match_id = flask.request.form.get('match_id', type=int)
  slot_key = flask.request.form.get('slot') or ''
  if not match_id:
    flask.abort(400)
  if flask.request.form.get('unlink'):
    slam_store.unlink(slam_db.key, match_id)
    flask.flash(_(u'Ο αγώνας δεν μετράει πια για το Slam.'), category='success')
  else:
    if slot_key not in (slam_db.snapshot or {}) or not model.Match.get_by_id(match_id):
      flask.abort(400)
    slam_store.link(slam_db.key, slot_key, match_id)
    flask.flash(_(u'Ο αγώνας μετράει για το Slam.'), category='success')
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
  if not (slam_store.can_manage(user_db, slam_db) or user_db.key.id() in (spot[0], spot[1])):
    flask.abort(403)
  if not slam_store.pretend(slam_db.key, slot_key, spot[0], spot[1], sets_a, sets_b):
    flask.flash(_(u'Αυτός ο αγώνας έχει ήδη κριθεί.'), category='warning')
  return flask.redirect(slam_url(slam_db, 'bracket'))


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
  manager = slam_store.can_manage(user_db, slam_db)
  me = user_db.key.id()
  allowed = manager or (mark == 'paid' and me == payer) or (mark == 'got' and me == receiver)
  if mark not in ('paid', 'got', 'undo') or not allowed or (mark == 'undo' and not manager):
    flask.abort(403)
  before = next((row for row in slam_store.payments(slam_db) if row['payer'] == payer and row['receiver'] == receiver), None)
  row = slam_store.mark_payment(slam_db.key, payer, receiver, mark, me)
  if not row or not before:
    flask.abort(404)
  if mark == 'paid' and before['state'] == 'due' and row['state'] == 'paid':
    slam_notify.queue(slam_db, 'paid', [receiver], payer=payer)
    flask.flash(_(u'Σημειώθηκε. Μένει να το επιβεβαιώσει όποιος τα πήρε.'), category='success')
  elif mark == 'got':
    flask.flash(_(u'Τακτοποιήθηκε.'), category='success')
  return flask.redirect(slam_url(slam_db, 'settle'))
