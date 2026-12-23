from datetime import date
from datetime import datetime
from datetime import timedelta
import logging

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import activity
import auth
import birthdays
import config
import i18n
import integrity
import legends
import match_cache
import match_split
import model
import poker_store
import push
import slam_store
import util
import task

from main import app
from .tour import RIVAL_PAGES


###############################################################################
# Admin Stuff
###############################################################################
def activity_rows():
  """(rows of activity.events(), {key: member} of everyone in them)."""

  def latest(kind, order):
    return kind.query().order(-order).fetch(activity.SIZE)

  # Tournaments and poker nights by last change: a new, drawn or finished one
  # was just saved. Twice as many, as the demos among them don't show.
  rows = activity.events(
    matches=latest(model.Match, model.Match.created),
    users=model.User.query().fetch(),
    challenges=latest(model.Challenge, model.Challenge.modified),
    slams=model.Slam.query().order(-model.Slam.modified).fetch(activity.SIZE * 2),
    nights=model.PokerNight.query().order(-model.PokerNight.modified).fetch(activity.SIZE * 2),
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

  today = date.today()
  config_db = model.Config.get_master_db()
  player_dbs = model.User.players()
  active_day = today - timedelta(config.ACTIVE_DAYS)
  active_players = [db for db in player_dbs if db.elo and db.seen and db.seen >= active_day]

  last_match_db = model.Match.query().order(-model.Match.date).get()
  activity_dbs, users = activity_rows()

  # New members (Prospects) not in Tennis yet: one click puts them on the ranking.
  wants_dbs = sorted(
    [db for db in model.User.query(model.User.prospect == True) if not db.is_player and db.active],
    key=lambda db: db.created,
    reverse=True,
  )

  # Private birthdays in the next two weeks (admins only, never public).
  birthday_dbs = [
    (day, db)
    for day, _, db in birthdays.upcoming(
      model.User.query(model.User.active == True),  # noqa: E712
      today,
      days=14,
      most=None,
    )
  ]

  # A lone admin is a single point of failure: once the club has more than
  # a couple of active members, nudge to make someone else admin too.
  active_user_dbs = model.User.query(model.User.active == True).fetch()
  admin_count = sum(1 for db in active_user_dbs if db.admin)
  lone_admin = len(active_user_dbs) > 2 and admin_count <= 1

  stats = dict(
    players=len(player_dbs),
    active_players=len(active_players),
    users=model.User.query().count(),
    new_users=model.User.query(
      model.User.created >= datetime.utcnow() - timedelta(days=30)
    ).count(),
    matches=model.Match.query().count(),
    matches_year=model.Match.query(model.Match.date >= date(today.year, 1, 1)).count(),
    matches_30=model.Match.query(model.Match.date >= today - timedelta(days=30)).count(),
    days=model.Day.query().count(),
    last_match=last_match_db.date if last_match_db else None,
    too_long=sum(
      1 for m in match_cache.matches() if match_split.too_long(m.player1_sets, m.player2_sets)
    ),
  )

  return flask.render_template(
    'admin/admin.html',
    title='Admin',
    html_class='admin',
    localhost=localhost,
    config_db=config_db,
    stats=stats,
    today=today,
    activity=activity_dbs,
    users=users,
    wants_dbs=wants_dbs,
    birthday_dbs=birthday_dbs,
    lone_admin=lone_admin,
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
      'the badge of whoever found every easter egg. Only they and the admins get in',
    )
  )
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
  return flask.render_template(
    'admin/admin_hidden.html',
    title='Hidden pages',
    html_class='admin-hidden',
    back_url_for='admin',
    pages=hidden_pages(),
    demos=demos,
  )


###############################################################################
# Config Stuff
###############################################################################
class ConfigUpdateForm(flask_wtf.FlaskForm):
  feedback_email = wtforms.StringField(
    model.Config.feedback_email._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Email()],
    filters=[util.email_filter],
    description='Feedback lands here. Leave it empty and the site sends no emails.',
  )
  notify_on_new_user = wtforms.BooleanField(model.Config.notify_on_new_user._verbose_name)


@app.route('/admin/config/', methods=['GET', 'POST'])
@auth.admin_required
def admin_config():
  config_db = model.Config.get_master_db()
  form = ConfigUpdateForm(obj=config_db)
  if form.validate_on_submit():
    form.populate_obj(config_db)
    config_db.put()
    config.load_config_db(config_db)
    app.config.update(CONFIG_DB=config_db)
    return flask.redirect(flask.url_for('admin'))

  return flask.render_template(
    'admin/admin_config.html',
    title='App Config',
    html_class='admin-config',
    form=form,
    config_db=config_db,
    api_url=flask.url_for('api.admin.config'),
    mail_sender=task.mail_sender(),
  )


@app.route('/admin/emails/')
@auth.admin_required
def admin_emails():
  """Every email the site sends, as it would look in Gmail, with real data."""
  import mail_preview

  lang = flask.request.args.get('lang')
  lang = lang if lang in i18n.LANGUAGES else 'el'
  device = 'phone' if flask.request.args.get('device') == 'phone' else 'desktop'
  previews = mail_preview.previews(auth.current_user_db(), lang)
  keys = [p['key'] for p in previews]
  current = flask.request.args.get('mail')
  return flask.render_template(
    'admin/admin_emails.html',
    title='Emails',
    html_class='admin-emails',
    previews=previews,
    groups=mail_preview.GROUPS,
    current=current if current in keys else (keys[0] if keys else None),
    lang=lang,
    device=device,
    sender=task.mail_sender(),
    form=flask_wtf.FlaskForm(),
    me_db=auth.current_user_db(),
  )


@app.route('/admin/emails/send/', methods=['POST'])
@auth.admin_required
def admin_emails_send():
  """Send one previewed email to the signed-in admin, exactly as rendered."""
  import mail_preview

  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  form = flask.request.form
  lang = form.get('lang') if form.get('lang') in i18n.LANGUAGES else 'el'
  device = 'phone' if form.get('device') == 'phone' else 'desktop'
  key = form.get('key', '')
  back = flask.url_for('admin_emails', lang=lang, device=device, mail=key, _anchor='mail-%s' % key)
  me_db = auth.current_user_db()
  if not config.CONFIG_DB.feedback_email:
    flask.flash(
      'Emails are off: set the feedback email in Admin > Config first.', category='danger'
    )
    return flask.redirect(back)
  if not me_db.email:
    flask.flash('Your account has no email.', category='danger')
    return flask.redirect(back)
  preview = next((p for p in mail_preview.previews(me_db, lang) if p['key'] == key), None)
  if not preview:
    flask.abort(404)
  kwargs = {'html': preview['html']} if preview['html'] else {}
  task.send_mail_notification(
    preview['subject'],
    preview['text'],
    '%s <%s>' % (me_db.name, me_db.email),
    brand_prefix=False,
    **kwargs,
  )
  flask.flash(
    'Sent "%s" to %s. Check spam too.' % (preview['title'], me_db.email), category='success'
  )
  return flask.redirect(back)


@app.route('/admin/mail/test/', methods=['POST'])
@auth.admin_required
def admin_mail_test():
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  if not config.CONFIG_DB.feedback_email:
    flask.flash('Set the feedback email first.', category='danger')
    return flask.redirect(flask.url_for('admin_config'))
  import admin_mail

  admin_mail.send(admin_mail.test(auth.current_user_db()))
  flask.flash(
    'Test email sent to %s. Check spam too.' % config.CONFIG_DB.feedback_email, category='success'
  )
  return flask.redirect(flask.url_for('admin_config'))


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
  who didn't play in them, phone first. ?force=1 sends the ranking on any day (admins)."""
  import club_mail

  birthdays = club_mail.queue_birthdays()
  ranking = club_mail.queue_weekly(force=bool(flask.request.args.get('force')))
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
  host hears if it still has no place."""
  import push
  import slam_store

  line = 'cron.poker asked=%d' % push.poker_places(slam_store.today())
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
