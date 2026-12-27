from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
import importlib
import logging

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import activity
import admins
import auth
import bet
import birthdays
import clubs
import config
import control_room
import i18n
import integrity
import legends
import match_cache
import meetings
import model
import poker_store
import push
import secret_pages
import slam_store
import util
import task

from main import app
from . import club_home
from .letter import sealed_for
from .poker import admin_name
from .poker import day_time
from .tour import RIVAL_PAGES


###############################################################################
# Admin Stuff
###############################################################################
def activity_rows(user_dbs):
  """(rows of activity.events(), {key: member} of everyone in them)."""

  def latest(kind, order):
    return kind.query().order(-order).fetch(activity.SIZE)

  # Tournaments and poker nights by last change: a new, drawn or finished one
  # was just saved. Twice as many, as the demos among them don't show, and
  # neither do the invitation only nights of others.
  me = auth.current_user_db()
  night_dbs = model.PokerNight.query().order(-model.PokerNight.modified).fetch(activity.SIZE * 2)
  deleted_dbs = latest(model.DeletedNight, model.DeletedNight.created)
  rows = activity.events(
    matches=latest(model.Match, model.Match.created),
    users=user_dbs,
    bets=latest(model.Bet, model.Bet.modified),
    slams=model.Slam.query().order(-model.Slam.modified).fetch(activity.SIZE * 2),
    nights=[db for db in night_dbs if poker_store.admins_see(me, db)],
    deleted_nights=[db for db in deleted_dbs if poker_store.admins_see(me, db.night)],
    meetings=latest(model.Meeting, model.Meeting.created),
  )
  keys = set()
  for row in rows:
    for name in (
      'player1_key',
      'player2_key',
      'user_key',
      'challenger_key',
      'challenged_key',
      'champion_key',
    ):
      key = getattr(row['db'], name, None)
      if key:
        keys.add(key)
  return rows, dict((db.key, db) for db in ndb.get_multi(list(keys)) if db)


def coming_up(night_dbs, now):
  """What the clubs have ahead of them, as control_room.event()s."""
  rows = []
  for night_db in night_dbs:
    # One that was never played and never deleted is not coming any more.
    late = night_db.starts_at < now - timedelta(days=1)
    if night_db.status == 'live' or (night_db.status == 'open' and not late):
      url = flask.url_for('poker_night', ref=night_db.ref)
      state = 'live' if night_db.status == 'live' else 'planned'
      rows.append(
        control_room.event(clubs.POKER, admin_name(night_db), night_db.starts_at, url, state)
      )
  for club in meetings.CLUBS:
    start, meeting_db = meetings.next_up(club, now)
    if meeting_db:
      url = flask.url_for(club_home.ENDPOINTS[club])
      rows.append(
        control_room.event(club, 'Meeting', start, url, 'live' if start <= now else 'planned')
      )
  for slam_db in (slam_store.running(), slam_store.running_finals()):
    if slam_db:
      playing = slam_db.status != 'open'
      if playing or slam_db.draw_at:
        what = slam_db.name if playing else '%s draw' % slam_db.name
        url = flask.url_for('slam_view', ref=slam_db.ref)
        when = slam_db.draw_at or slam_db.created
        state = 'running' if playing else 'planned'
        rows.append(control_room.event(clubs.TENNIS, what, when, url, state))
  return rows


def room(user_dbs, matches, now):
  """The numbers on top of the Admin home and the list of the clubs."""
  me = auth.current_user_db()
  night_dbs = [db for db in poker_store.recent() if poker_store.knows(me, db)]
  played = [db.starts_at for db in night_dbs if db.status == 'closed']
  met = [db.starts_at for db in model.Meeting.query() if db.starts_at <= now]
  match_days = [datetime.combine(m.date, time.min) for m in matches]
  last = {}
  for key, whens in ((clubs.TENNIS, match_days), (clubs.POKER, played), (clubs.AGENTS, met)):
    if whens:
      last[key] = max(whens)
  events = coming_up(night_dbs, now)
  counts = [
    (control_room.lately(match_days, now), 'match', 'matches'),
    (control_room.lately(played, now), 'poker night', 'poker nights'),
    (control_room.lately(met, now), 'meeting', 'meetings'),
  ]
  return {
    'people': control_room.people(user_dbs, now),
    'reachable': len(push.reachable()),
    'clubs': control_room.club_rows(user_dbs, control_room.next_of(events), last),
    'next': next(iter(control_room.in_order(events)), None),
    'lately': sum(count for count, _, _ in counts),
    'lately_note': ' · '.join(
      '%d %s' % (n, one if n == 1 else many) for n, one, many in counts if n
    ),
    'day_time': lambda when: day_time(when, now),
  }


@app.route('/admin/')
@auth.admin_required
def admin():
  localhost = None
  if config.DEVELOPMENT and ':' in flask.request.host:
    try:
      parts = flask.request.host.split(':')
      port = int(parts[1]) + 1
      localhost = 'http://%s:%s/' % (parts[0], port)
    except ValueError:
      pass

  now = datetime.utcnow()
  today = date.today()
  user_dbs = model.User.query().fetch()
  active_user_dbs = [db for db in user_dbs if db.active]
  activity_dbs, users = activity_rows(user_dbs)

  # New members (Prospects) not in Tennis yet: one click puts them on the ranking.
  wants_dbs = sorted(
    [db for db in active_user_dbs if db.prospect and not db.is_player],
    key=lambda db: db.created,
    reverse=True,
  )

  # Private birthdays in the next two weeks (admins only, never public).
  birthday_dbs = [
    (day, db) for day, _, db in birthdays.upcoming(active_user_dbs, today, days=14, most=None)
  ]

  matches = match_cache.matches()
  stats = dict(
    users=len(user_dbs),
    players=sum(1 for db in user_dbs if db.is_player),
  )

  return flask.render_template(
    'admin/admin.html',
    title='Admin',
    html_class='admin',
    localhost=localhost,
    config_db=model.Config.get_master_db(),
    stats=stats,
    room=room(user_dbs, matches, now),
    english=i18n.EN,
    today=today,
    activity=activity_dbs,
    users=users,
    wants_dbs=wants_dbs,
    birthday_dbs=birthday_dbs,
    admins_note=admins.note(user_dbs),
    seal=sealed_for(auth.current_user_db()),
    push_key=push.public_key(),
  )


@app.route('/admin/user/<int:user_id>/player/', methods=['POST'])
@auth.admin_required
def admin_make_player(user_id):
  """Prospect -> into Tennis (the ranking), in one click."""
  user_db = model.User.get_by_id(user_id)
  if not user_db:
    flask.abort(404)
  if not user_db.is_player:
    user_db.put_on_ranking()
    user_db.put()
    task.task_calculate_rank()
  flask.flash('%s is a tennis player now.' % user_db.name, category='success')
  if flask.request.form.get('next') == 'players':
    return flask.redirect(flask.url_for('user_list', view='tennis'))
  return flask.redirect(flask.url_for('admin'))


@app.route('/admin/check/')
@auth.admin_required
def admin_check():
  return flask.render_template(
    'admin/admin_check.html',
    title='Elo check',
    html_class='admin-elo-check',
    result=integrity.check(),
    config_db=model.Config.get_master_db(),
  )


###############################################################################
# Hidden pages
###############################################################################
def hidden_pages():
  """The pages that only whoever knows the address finds: a list of (name,
  endpoint, its arguments, the endpoint of its share image or None, how to get
  in). A new hidden page goes here too."""
  in_tour = set(RIVAL_PAGES.values())
  pages = []
  for key, one in legends.ALL.items():
    ways = ['the photo in the tour'] if key in in_tour else []
    if any(key == side.legend for side in bet.SIDES):
      ways.append('the easter egg on a flag of a bet')
    if one in legends.CHESS:
      ways.append('the crossover on the other chess page')
    args = {'key': key}
    pages.append((one.name, 'legend', args, 'og_legend', ', '.join(ways)))
  pages.append(('Magnus × Garry', 'legend_crossover', {}, 'og_crossover', ''))
  pages.append(('Big 3', 'legend_big3', {}, 'og_big3', ''))
  teapot = 'its other address /coffee/, the easter egg words 418 and coffee'
  pages.append(('418, I’m a teapot', 'teapot', {}, None, teapot))
  pages.append(
    (
      'Easter eggs',
      'egg_page',
      {},
      None,
      'the badge of whoever found half of the easter eggs. Only they and the admins get in',
    )
  )
  sub3 = 'the easter egg on the face at the sub-3, on the Marathon page'
  pages.append(('42.195', 'my_runs_page', {}, 'og_my_runs', sub3))
  # The personal ones (secret_pages.py), for whoever may open them: a closed one is a
  # secret for the other admins too.
  secrets = importlib.import_module('control.secret_page')
  taps = 'three taps on the photo of its member, once they share it'
  for name, endpoint, image, way in (
    ('Runs and rides', 'road_page', 'og_road', taps),
    ('Two big days', 'duo_page', 'og_duo', taps),
    ('The marathons', 'rafters_page', None, taps),
    ('The band', 'band_page', None, ''),
    ('Inside the bus', 'band_bus', None, 'the bus on the page of the band'),
    ('The champion', 'champ_page', None, taps + ', and a thumb up on the page of one match'),
  ):
    if secrets.may_open(endpoint, auth.current_user_db()):
      pages.append((name, endpoint, {}, image, way))
  pages.append(('The Bet', 'bet_page', {}, 'og_bet', 'the list of the bets'))
  return pages


@app.route('/admin/hidden/')
@auth.admin_required
def admin_hidden():
  slam_db = slam_store.demo()
  poker_db = poker_store.demo()
  demos = []
  if slam_db:
    demos.append((slam_db.name, 'Demo tournament', flask.url_for('slam_view', ref=slam_db.ref)))
  if poker_db:
    demos.append(('Demo poker night', 'Poker', flask.url_for('poker_night', ref=poker_db.ref)))
  secret_page = importlib.import_module('control.secret_page')
  return flask.render_template(
    'admin/admin_hidden.html',
    title='Hidden pages',
    html_class='admin-hidden',
    back_url_for='admin',
    pages=hidden_pages(),
    demos=demos,
    # Those with an address that can change.
    secret_keys={secret_page.endpoint_of(key): key for key in secret_pages.PAGES},
    longest=secret_page.LONGEST,
    form=secret_page.TapForm(),
    ideas=secret_pages.some_words(60),
  )


###############################################################################
# A notification to chosen members
###############################################################################
class NotifyForm(flask_wtf.FlaskForm):
  user_ids = wtforms.SelectMultipleField(
    'To',
    [wtforms.validators.DataRequired('Pick at least one member.')],
    coerce=int,
    validate_choice=False,
  )
  message = wtforms.TextAreaField(
    'Message',
    [
      wtforms.validators.DataRequired('Write a message.'),
      wtforms.validators.Length(max=300),
    ],
    filters=[util.strip_filter],
  )


@app.route('/admin/notify/', methods=['GET', 'POST'])
@auth.admin_required
def admin_notify():
  """A message from the admin to the phones of the members they tick. It is
  sent right here and saved nowhere (Lipis, 2026-12-24)."""
  form = NotifyForm()
  user_dbs = push.reachable()
  if form.validate_on_submit():
    picked = [db for db in user_dbs if db.key.id() in form.user_ids.data]
    if not picked:
      # Their last device went off while the page was open.
      form.user_ids.errors = ['They have no notifications on any more.']
    else:
      me = auth.current_user_db()
      heard, missed = push.send_all(
        picked, lambda: (me.nickname or me.name, form.message.data, flask.url_for('welcome'))
      )
      if missed:
        flask.flash('It did not go out to %s.' % util.names_of(missed), category='danger')
      if heard:
        flask.flash('Sent to %s.' % util.names_of(heard), category='success')
        return flask.redirect(flask.url_for('admin_notify'))
      user_dbs = push.reachable()  # a device that is gone was just deleted

  on = {db.key for db in user_dbs}
  off_dbs = [
    db
    for db in model.User.query(model.User.active == True)  # noqa: E712
    if db.key not in on
  ]
  return flask.render_template(
    'admin/admin_notify.html',
    title='Send a notification',
    html_class='admin-notify',
    back_url_for='admin',
    form=form,
    user_dbs=user_dbs,
    off_names=util.names_of(sorted(off_dbs, key=lambda db: (db.nickname or db.name).lower())),
  )


###############################################################################
# Auth Stuff
###############################################################################
class AuthUpdateForm(flask_wtf.FlaskForm):
  google_client_id = wtforms.StringField(
    model.Config.google_client_id._verbose_name, filters=[util.strip_filter]
  )
  google_client_secret = wtforms.StringField(
    model.Config.google_client_secret._verbose_name, filters=[util.strip_filter]
  )


@app.route('/admin/auth/', methods=['GET', 'POST'])
@auth.admin_required
def admin_auth():
  config_db = model.Config.get_master_db()
  form = AuthUpdateForm(obj=config_db)
  if form.validate_on_submit():
    form.populate_obj(config_db)
    config_db.put()
    config.load_config_db(config_db)
    app.config.update(CONFIG_DB=config_db)
    return flask.redirect(flask.url_for('admin'))

  return flask.render_template(
    'admin/admin_auth.html',
    title='Sign-in',
    html_class='admin-auth',
    form=form,
    api_url=flask.url_for('api.admin.config'),
  )


###############################################################################
# Cron stuff
###############################################################################


@app.route('/admin/recalculate/', methods=['POST'])
@auth.admin_required
def admin_recalculate():
  """Rebuild every Day, Elo and player rating from the matches."""
  config_db = model.Config.get_master_db()
  if (
    config_db.elo_recalculate_status == 'running'
    and config_db.elo_recalculate_started > datetime.utcnow() - timedelta(minutes=30)
  ):
    flask.flash('Recalculation is already running.', category='warning')
    return flask.redirect(flask.url_for('admin'))
  config_db.elo_recalculate_started = datetime.utcnow()
  config_db.put()
  task.recalculate_all()
  flask.flash('Recalculation started. It takes a few minutes.', category='success')
  return flask.redirect(flask.url_for('admin'))


@app.route('/admin/rank/', methods=['POST'])
@auth.admin_required
def admin_rank():
  """Run the daily ranking cron now."""
  task.task_calculate_rank()
  flask.flash('Ranking update started. It takes a few seconds.', category='success')
  return flask.redirect(flask.url_for('admin'))


@app.route('/admin/cron/weekly/')
@auth.cron_required
def admin_cron_weekly():
  """Every Monday morning: the admins hear about next week's birthdays (tennis
  members); on every other Monday, the two-week ranking to every active player
  who didn't play in them. ?force=1 sends the ranking on any day (admins)."""
  import club_notify

  birthdays = club_notify.queue_birthdays()
  ranking = club_notify.queue_weekly(force=bool(flask.request.args.get('force')))
  line = 'cron.weekly ranking=%d birthdays=%d' % (ranking, birthdays)
  logging.info(line)
  return line


@app.route('/admin/cron/slam/')
@auth.cron_required
def admin_cron_slam():
  """Every morning, for the Poures Finals (slam_store.daily): in November
  whoever still has a Slam match to play hears once a week that the Finals
  are coming; once the Race has closed whoever holds a place in the Finals
  is called to confirm it; and while nobody has set the Finals up, whoever
  runs the Slams is asked to."""
  import slam_store

  done = slam_store.daily()
  line = 'cron.slam nudged=%d called=%d asked=%d' % (done['nudged'], done['called'], done['asked'])
  logging.info(line)
  return line


@app.route('/admin/cron/meetings/')
@auth.cron_required
def admin_cron_meetings():
  """Half an hour before the Agents' slot, Wednesdays at 22:00 Greek time
  (meetings.SLOTS): when a meeting is on, its members get a notification."""
  import push

  line = 'cron.meetings sent=%d' % push.meetings_soon()
  logging.info(line)
  return line


@app.route('/admin/cron/poker/')
@auth.cron_required
def admin_cron_poker():
  """Every morning: two days before a special poker night (New Year's) its
  host hears if it still has no place, the nights deleted more than
  poker_store.KEEP_DAYS ago go for good, and so do the ideas for the rules that
  were decided two days ago (rule_changes.py)."""
  import push
  import rule_changes
  import slam_store

  gone = poker_store.clear_deleted(datetime.utcnow())
  forgotten = rule_changes.forget(rule_changes.fetch())
  asked = push.poker_places(slam_store.today())
  line = 'cron.poker gone=%d forgotten=%d asked=%d' % (gone, forgotten, asked)
  logging.info(line)
  return line


@app.route('/admin/cron/poker-forgotten/')
@auth.cron_required
def admin_cron_poker_forgotten():
  """Every hour: the poker nights nobody closed. First their host and the
  admins hear about it (push.poker_quiet), hours later they close by themselves
  (poker_store.close_forgotten). The news of a special night leaves by itself;
  here it is only for a task that got lost (poker_notify.send_late). Its call
  half an hour before the start is planned here (poker_notify.plan_hurries)."""
  import poker_notify
  import push

  now = datetime.utcnow()
  closed, deleted = poker_store.close_forgotten(now)
  told = push.poker_quiet(now) + poker_notify.send_late(now)
  poker_notify.plan_hurries(now)
  line = 'cron.poker-forgotten closed=%d deleted=%d told=%d' % (closed, deleted, told)
  logging.info(line)
  return line


@app.route('/admin/cron/panta-rhei/')
@auth.cron_required
def admin_cron_panta_rhei():
  """Every morning: a member whose life comes to a number of their clubs today,
  like four aces at 17,111 days, hears about it (worlds.due)."""
  import push

  line = 'cron.panta-rhei sent=%d' % push.numbers()
  logging.info(line)
  return line


@app.route('/admin/cron/year/')
@auth.cron_required
def admin_cron_year():
  """At noon on Christmas Day: everyone who played this year hears once that
  their own year in review is ready (my_year.py). On any other day it does
  nothing."""
  import push

  line = 'cron.year sent=%d' % push.year_ready()
  logging.info(line)
  return line


@app.route('/admin/cron/rank/')
@auth.cron_required
def admin_cron_rank():
  started = datetime.utcnow()
  task.calculate_rank()
  line = 'cron.rank ok took=%.2fs' % (datetime.utcnow() - started).total_seconds()
  logging.info(line)
  return line
