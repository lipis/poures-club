from datetime import date
from datetime import datetime
from datetime import timedelta
import logging

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import announce
import auth
import clubs
import config
import i18n
import integrity
import match_cache
import match_split
import model
import util
import task

from main import app
from . import announcement as announcement_control


###############################################################################
# Admin Stuff
###############################################################################
ACTIVITY_SIZE = 12


def recent_activity(size=ACTIVITY_SIZE, **groups):
  """(kind, db) pairs from every group, newest change first."""
  rows = [
    (kind, db)
    for kind, dbs in groups.items()
    for db in dbs
    if db is not None and getattr(db, 'modified', None)
  ]
  rows.sort(key=lambda row: row[1].modified, reverse=True)
  return rows[:size]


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
  active_day = today - timedelta(config_db.days)
  active_players = [db for db in player_dbs if db.elo and db.seen and db.seen >= active_day]

  # Recent activity: the last changed entities of every kind admins edit,
  # newest first. Days and Elo rows are left out: the Elo calculation
  # rewrites them all the time.
  recent_match_dbs = model.Match.query().order(-model.Match.modified).fetch(ACTIVITY_SIZE)
  recent_user_dbs = model.User.query().order(-model.User.modified).fetch(ACTIVITY_SIZE)
  recent_court_dbs = model.Court.query().order(-model.Court.modified).fetch(ACTIVITY_SIZE)
  recent_challenge_dbs = (
    model.Challenge.query().order(-model.Challenge.modified).fetch(ACTIVITY_SIZE)
  )
  last_match_db = model.Match.query().order(-model.Match.date).get()
  user_keys = set()
  for match_db in recent_match_dbs:
    user_keys.update(
      k for k in (match_db.player1_key, match_db.player2_key, match_db.user_key) if k
    )
  for challenge_db in recent_challenge_dbs:
    user_keys.update(k for k in (challenge_db.challenger_key, challenge_db.challenged_key) if k)
  users = dict((db.key, db) for db in ndb.get_multi(list(user_keys)) if db)
  activity = recent_activity(
    matches=recent_match_dbs,
    users=recent_user_dbs,
    courts=recent_court_dbs,
    challenges=recent_challenge_dbs,
    configs=[config_db],
  )

  # New members (Prospects) not in Tennis yet: one click puts them on the ranking.
  wants_dbs = sorted(
    [db for db in model.User.query(model.User.prospect == True) if not db.is_player and db.active],
    key=lambda db: db.created,
    reverse=True,
  )

  # Players club emails can't reach: no email, or not confirmed yet.
  unverified_dbs = sorted(
    [db for db in player_dbs if db.active and (not db.email or not db.verified)],
    key=lambda db: (bool(db.email), db.rank or config.MAX_PLAYERS**2, db.name),
  )

  # Private birthdays in the next two weeks (admins only, never public).
  birthday_dbs = []
  for db in model.User.query(model.User.active == True):
    day = db.next_birthday(today)
    if day and (day - today).days <= 14:
      birthday_dbs.append((day, db))
  birthday_dbs.sort(key=lambda pair: (pair[0], pair[1].name))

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
    courts=model.Court.query().count(),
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
    activity=activity,
    users=users,
    wants_dbs=wants_dbs,
    unverified_dbs=unverified_dbs,
    birthday_dbs=birthday_dbs,
    lone_admin=lone_admin,
    announcement_dbs=announcement_control.running(),
    plain=announce.plain,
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
# Config Stuff
###############################################################################
class ConfigUpdateForm(flask_wtf.FlaskForm):
  analytics_id = wtforms.StringField(
    model.Config.analytics_id._verbose_name, filters=[util.strip_filter]
  )
  brand_name = wtforms.StringField(
    model.Config.brand_name._verbose_name,
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
  )
  check_unique_email = wtforms.BooleanField(model.Config.check_unique_email._verbose_name)
  founder_emails = wtforms.TextAreaField(
    model.Config.founder_emails._verbose_name,
    description='One per line. Members with these emails get the Founder tag when they sign in. Private.',
  )
  feedback_email = wtforms.StringField(
    model.Config.feedback_email._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Email()],
    filters=[util.email_filter],
    description='Feedback and admin emails land here. Leave it empty and nothing is sent.',
  )
  founded = wtforms.DateField(
    model.Config.founded._verbose_name,
    [wtforms.validators.DataRequired()],
    description='When Poures started. The site shows the year ("since 2002") and counts the founders\' years from this day.',
  )
  flask_secret_key = wtforms.StringField(
    model.Config.flask_secret_key._verbose_name,
    [wtforms.validators.Optional()],
    filters=[util.strip_filter],
  )
  main_club = wtforms.SelectField(
    model.Config.main_club._verbose_name,
    [wtforms.validators.InputRequired()],
    choices=[(key, i18n.EN.get(name, name)) for key, _, name in clubs.CLUBS],
    description='What the club is mainly about. It leads every list of clubs and picks the app store category. The ranking and share images stay tennis.',
  )
  notify_on_new_user = wtforms.BooleanField(model.Config.notify_on_new_user._verbose_name)
  salt = wtforms.StringField(
    model.Config.salt._verbose_name, [wtforms.validators.Optional()], filters=[util.strip_filter]
  )
  trusted_hosts = wtforms.StringField(
    model.Config.trusted_hosts._verbose_name,
    [wtforms.validators.Optional()],
    description='Comma separated: 127.0.0.1, example.com, etc',
  )
  verify_email = wtforms.BooleanField(model.Config.verify_email._verbose_name)
  k = wtforms.IntegerField(model.Config.k._verbose_name, [wtforms.validators.DataRequired()])
  elo = wtforms.IntegerField(model.Config.elo._verbose_name, [wtforms.validators.DataRequired()])
  days = wtforms.IntegerField(model.Config.days._verbose_name, [wtforms.validators.DataRequired()])
  edit_days = wtforms.IntegerField(
    model.Config.edit_days._verbose_name,
    [wtforms.validators.InputRequired(), wtforms.validators.NumberRange(min=0, max=365)],
  )


def tag_founders(emails):
  """Members who already signed up with a founder email get the tag now."""
  if not emails:
    return
  user_dbs = [
    u for u in model.User.query(model.User.founder == False) if u.is_founder_email(emails)
  ]
  for user_db in user_dbs:
    user_db.founder = True
    user_db.prospect = False
  ndb.put_multi(user_dbs)


@app.route('/admin/config/', methods=['GET', 'POST'])
@auth.admin_required
def admin_config():
  config_db = model.Config.get_master_db()
  form = ConfigUpdateForm(obj=config_db)
  if form.validate_on_submit():
    if form.trusted_hosts.data:
      form.trusted_hosts.data = set([e.strip() for e in form.trusted_hosts.data.split(',')])
    else:
      form.trusted_hosts.data = []
    form.founder_emails.data = clubs.founder_emails(form.founder_emails.data)
    form.populate_obj(config_db)
    if not config_db.flask_secret_key:
      config_db.flask_secret_key = util.uuid()
    if not config_db.salt:
      config_db.salt = util.uuid()
    config_db.put()
    tag_founders(config_db.founder_emails)
    config.load_config_db(config_db)
    app.config.update(CONFIG_DB=config_db)
    return flask.redirect(flask.url_for('admin'))
  form.trusted_hosts.data = ', '.join(config_db.trusted_hosts)
  form.founder_emails.data = '\n'.join(config_db.founder_emails)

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
  import i18n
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
  import i18n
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
  facebook_app_id = wtforms.StringField(
    model.Config.facebook_app_id._verbose_name, filters=[util.strip_filter]
  )
  facebook_app_secret = wtforms.StringField(
    model.Config.facebook_app_secret._verbose_name, filters=[util.strip_filter]
  )
  github_client_id = wtforms.StringField(
    model.Config.github_client_id._verbose_name, filters=[util.strip_filter]
  )
  github_client_secret = wtforms.StringField(
    model.Config.github_client_secret._verbose_name, filters=[util.strip_filter]
  )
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
  first_match_db = model.Match.query().order(model.Match.date).get()
  if first_match_db:
    task.task_calculate_day(first_match_db.date)
  else:
    task.update_player_elos({})
    task.mark_recalculation_done()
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
  members); on every other Monday, the two-week ranking email to every active
  player who didn't play in them. ?force=1 sends the ranking on any day (admins)."""
  import club_mail

  birthdays = club_mail.queue_birthdays()
  ranking = club_mail.queue_weekly(force=bool(flask.request.args.get('force')))
  line = 'cron.weekly ranking_emails=%d birthdays=%d' % (ranking, birthdays)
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


@app.route('/admin/cron/rank/')
@auth.cron_required
def admin_cron_rank():
  started = datetime.utcnow()
  task.calculate_rank()
  line = 'cron.rank ok took=%.2fs' % (datetime.utcnow() - started).total_seconds()
  logging.info(line)
  return line
