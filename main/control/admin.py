# coding: utf-8

from datetime import date
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import clubs
import config
import integrity
import match_cache
import match_split
import model
import util
import task

from main import app


###############################################################################
# Admin Stuff
###############################################################################
@app.route('/admin/')
@auth.admin_required
def admin():
  localhost = None
  if config.DEVELOPMENT and ':' in flask.request.host:
    try:
      parts = flask.request.host.split(':')
      port = int(parts[1]) + 1
      localhost = 'http://%s:%s/' % (parts[0], port)
    except:
      pass

  today = date.today()
  config_db = model.Config.get_master_db()
  player_dbs = model.User.query(model.User.permissions == 'player').fetch()
  active_day = today - timedelta(config_db.days)
  active_players = [db for db in player_dbs if db.elo and db.seen and db.seen >= active_day]

  recent_match_dbs = model.Match.query().order(-model.Match.modified).fetch(8)
  last_match_db = model.Match.query().order(-model.Match.date).get()
  user_keys = set()
  for match_db in recent_match_dbs:
    user_keys.update(k for k in (match_db.player1_key, match_db.player2_key, match_db.user_key) if k)
  users = dict((db.key, db) for db in ndb.get_multi(list(user_keys)) if db)

  # Ticked tennis on their profile but not on the ranking yet.
  wants_dbs = sorted(
    [db for db in model.User.query(model.User.clubs == clubs.TENNIS) if 'player' not in db.permissions and db.active],
    key=lambda db: db.created, reverse=True,
  )

  # Players club emails can't reach: no email, or not confirmed yet.
  unverified_dbs = sorted(
    [db for db in player_dbs if db.active and (not db.email or not db.verified)],
    key=lambda db: (bool(db.email), db.rank or config.MAX_PLAYERS ** 2, db.name),
  )

  # Private birthdays in the next two weeks (admins only, never public).
  birthday_dbs = []
  for db in model.User.query(model.User.active == True):
    day = db.next_birthday(today)
    if day and (day - today).days <= 14:
      birthday_dbs.append((day, db))
  birthday_dbs.sort(key=lambda pair: (pair[0], pair[1].name))

  # Club basics an admin should set first; the card hides once all are done.
  setup_tasks = [
    dict(
      done=bool(model.User.query(model.User.founder == True).get(keys_only=True)),
      title='Pick the founders',
      note='Nobody is tagged Founder yet. Add their emails and they get it on sign-in.',
      url=flask.url_for('admin_config') + '#founder_emails',
      icon='tags',
      button='Founder emails',
    ),
    dict(
      done=bool(model.User.query(model.User.named_poures == True).get(keys_only=True)),
      title='Who came up with the name?',
      note='Nobody holds the "came up with the name Poures" badge yet. Open their member page and switch it on under Tags.',
      url=flask.url_for('user_list', order='-modified', active=True),
      icon='people',
      button='Members',
    ),
  ]
  setup_tasks = [t for t in setup_tasks if not t['done']]

  stats = dict(
    players=len(player_dbs),
    active_players=len(active_players),
    users=model.User.query().count(),
    new_users=model.User.query(model.User.created >= datetime.utcnow() - timedelta(days=30)).count(),
    matches=model.Match.query().count(),
    matches_year=model.Match.query(model.Match.date >= date(today.year, 1, 1)).count(),
    matches_30=model.Match.query(model.Match.date >= today - timedelta(days=30)).count(),
    days=model.Day.query().count(),
    courts=model.Court.query().count(),
    last_match=last_match_db.date if last_match_db else None,
    too_long=sum(1 for m in match_cache.matches() if match_split.too_long(m.player1_sets, m.player2_sets)),
  )

  return flask.render_template(
    'admin/admin.html',
    title='Admin',
    html_class='admin',
    localhost=localhost,
    config_db=config_db,
    stats=stats,
    today=today,
    recent_match_dbs=recent_match_dbs,
    users=users,
    wants_dbs=wants_dbs,
    unverified_dbs=unverified_dbs,
    birthday_dbs=birthday_dbs,
    setup_tasks=setup_tasks,
  )


@app.route('/admin/user/<int:user_id>/player/', methods=['POST'])
@auth.admin_required
def admin_make_player(user_id):
  """Wants to play -> on the ranking, in one click."""
  user_db = model.User.get_by_id(user_id)
  if not user_db:
    flask.abort(404)
  if 'player' not in user_db.permissions:
    user_db.permissions = sorted(set(user_db.permissions) | {'player'})
    user_db.clubs = clubs.clean(user_db.clubs, player=True)
    user_db.put()
    task.task_calculate_rank()
  flask.flash('%s is a player now.' % user_db.name, category='success')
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
  analytics_id = wtforms.StringField(model.Config.analytics_id._verbose_name, filters=[util.strip_filter])
  announcement_html = wtforms.TextAreaField(model.Config.announcement_html._verbose_name, filters=[util.strip_filter])
  announcement_type = wtforms.SelectField(model.Config.announcement_type._verbose_name, choices=[(t, t.title()) for t in model.Config.announcement_type._choices])
  anonymous_recaptcha = wtforms.BooleanField(model.Config.anonymous_recaptcha._verbose_name)
  brand_name = wtforms.StringField(model.Config.brand_name._verbose_name, [wtforms.validators.DataRequired()], filters=[util.strip_filter])
  check_unique_email = wtforms.BooleanField(model.Config.check_unique_email._verbose_name)
  email_authentication = wtforms.BooleanField(model.Config.email_authentication._verbose_name)
  founder_emails = wtforms.TextAreaField(
    model.Config.founder_emails._verbose_name,
    description='One per line. Members with these emails get the Founder tag when they sign in. Private.',
  )
  feedback_email = wtforms.StringField(model.Config.feedback_email._verbose_name, [wtforms.validators.Optional(), wtforms.validators.Email()], filters=[util.email_filter])
  flask_secret_key = wtforms.StringField(model.Config.flask_secret_key._verbose_name, [wtforms.validators.Optional()], filters=[util.strip_filter])
  notify_on_new_user = wtforms.BooleanField(model.Config.notify_on_new_user._verbose_name)
  recaptcha_private_key = wtforms.StringField(model.Config.recaptcha_private_key._verbose_name, filters=[util.strip_filter])
  recaptcha_public_key = wtforms.StringField(model.Config.recaptcha_public_key._verbose_name, filters=[util.strip_filter])
  salt = wtforms.StringField(model.Config.salt._verbose_name, [wtforms.validators.Optional()], filters=[util.strip_filter])
  trusted_hosts = wtforms.StringField(model.Config.trusted_hosts._verbose_name, [wtforms.validators.Optional()], description='Comma separated: 127.0.0.1, example.com, etc')
  verify_email = wtforms.BooleanField(model.Config.verify_email._verbose_name)
  k = wtforms.IntegerField(model.Config.k._verbose_name, [wtforms.validators.DataRequired()])
  elo = wtforms.IntegerField(model.Config.elo._verbose_name, [wtforms.validators.DataRequired()])
  days = wtforms.IntegerField(model.Config.days._verbose_name, [wtforms.validators.DataRequired()])
  edit_days = wtforms.IntegerField(
    model.Config.edit_days._verbose_name,
    [wtforms.validators.InputRequired(), wtforms.validators.NumberRange(min=0, max=365)],
    description='Players can fix or delete a match they played or logged if it was played in the last N days, the match day included (3 = until two days after, 1 = same day only, 0 = admins only). Older matches are admin only.',
  )


def tag_founders(emails):
  """Members who already signed up with a founder email get the tag now."""
  if not emails:
    return
  user_dbs = [u for u in model.User.query(model.User.founder == False) if u.is_founder_email(emails)]
  for user_db in user_dbs:
    user_db.founder = True
  ndb.put_multi(user_dbs)


@app.route('/admin/config/', methods=['GET', 'POST'])
@auth.admin_required
def admin_config():
  config_db = model.Config.get_master_db()
  form = ConfigUpdateForm(obj=config_db)
  if form.validate_on_submit():
    if form.trusted_hosts.data:
      form.trusted_hosts.data = set(
        [e.strip() for e in form.trusted_hosts.data.split(',')])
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
  return flask.render_template(
    'admin/admin_emails.html',
    title='Emails',
    html_class='admin-emails',
    previews=mail_preview.previews(auth.current_user_db(), lang),
    lang=lang,
    device=device,
    sender=task.mail_sender(),
  )


@app.route('/admin/invite/chess/', methods=['GET', 'POST'])
@auth.admin_required
def admin_invite_chess():
  """One email to everyone on the chess.com list (chess_club.PLAYERS) who
  isn't in the chess club on the site yet: the admin types their emails, each
  gets an invite to join the club and the chess club. Emails aren't stored."""
  import chess_club
  import club_mail
  import i18n
  import importlib
  history = importlib.import_module('control.history')
  rows = [dict(handle=handle, name=name, stats=chess_club.stats_for(handle))
          for handle, name in chess_club.invitees(history.chess_members())]
  form = flask_wtf.FlaskForm()
  errors = {}
  if flask.request.method == 'POST' and form.validate_on_submit():
    invites = []
    for row in rows:
      address = (flask.request.form.get('email-%s' % row['handle'].lower()) or '').strip().lower()
      if not address:
        continue
      if not util.is_valid_email(address):
        errors[row['handle']] = address
        continue
      lang = flask.request.form.get('lang-%s' % row['handle'].lower())
      invites.append((address, lang if lang in i18n.LANGUAGES else i18n.DEFAULT, row['handle'], row['name']))
    if errors:
      flask.flash('Check the email for %s.' % ', '.join(sorted(errors)), category='danger')
    elif not invites:
      flask.flash('Type at least one email.', category='warning')
    elif not config.CONFIG_DB.feedback_email:
      flask.flash('Emails are off: set the feedback email in Config first.', category='danger')
    else:
      count = club_mail.send_chess_invites(invites)
      flask.flash('Sent %d chess invite%s. Each person got their own email.' % (count, '' if count == 1 else 's'), category='success')
      return flask.redirect(flask.url_for('admin_invite_chess'))
  return flask.render_template(
    'admin/admin_invite_chess.html',
    title='Invite chess players',
    html_class='admin-invite-chess',
    form=form,
    rows=rows,
    errors=errors,
    values=flask.request.form,
    mail_on=bool(config.CONFIG_DB.feedback_email),
  )


@app.route('/admin/mail/test/', methods=['POST'])
@auth.admin_required
def admin_mail_test():
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  if not config.CONFIG_DB.feedback_email:
    flask.flash('Set the feedback email first.', category='danger')
    return flask.redirect(flask.url_for('admin_config'))
  task.send_mail_notification('Test email', task.test_body())
  flask.flash('Test email sent to %s. Check spam too.' % config.CONFIG_DB.feedback_email, category='success')
  return flask.redirect(flask.url_for('admin_config'))


###############################################################################
# Auth Stuff
###############################################################################
class AuthUpdateForm(flask_wtf.FlaskForm):
  bitbucket_key = wtforms.StringField(model.Config.bitbucket_key._verbose_name, filters=[util.strip_filter])
  bitbucket_secret = wtforms.StringField(model.Config.bitbucket_secret._verbose_name, filters=[util.strip_filter])
  facebook_app_id = wtforms.StringField(model.Config.facebook_app_id._verbose_name, filters=[util.strip_filter])
  facebook_app_secret = wtforms.StringField(model.Config.facebook_app_secret._verbose_name, filters=[util.strip_filter])
  github_client_id = wtforms.StringField(model.Config.github_client_id._verbose_name, filters=[util.strip_filter])
  github_client_secret = wtforms.StringField(model.Config.github_client_secret._verbose_name, filters=[util.strip_filter])
  google_client_id = wtforms.StringField(model.Config.google_client_id._verbose_name, filters=[util.strip_filter])
  google_client_secret = wtforms.StringField(model.Config.google_client_secret._verbose_name, filters=[util.strip_filter])
  linkedin_api_key = wtforms.StringField(model.Config.linkedin_api_key._verbose_name, filters=[util.strip_filter])
  linkedin_secret_key = wtforms.StringField(model.Config.linkedin_secret_key._verbose_name, filters=[util.strip_filter])
  microsoft_client_id = wtforms.StringField(model.Config.microsoft_client_id._verbose_name, filters=[util.strip_filter])
  microsoft_client_secret = wtforms.StringField(model.Config.microsoft_client_secret._verbose_name, filters=[util.strip_filter])
  twitter_consumer_key = wtforms.StringField(model.Config.twitter_consumer_key._verbose_name, filters=[util.strip_filter])
  twitter_consumer_secret = wtforms.StringField(model.Config.twitter_consumer_secret._verbose_name, filters=[util.strip_filter])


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
    title='Auth Config',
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
  if config_db.elo_recalculate_status == 'running' and \
      config_db.elo_recalculate_started > datetime.utcnow() - timedelta(minutes=30):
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
  return 'queued %d, birthdays %d' % (club_mail.queue_weekly(force=bool(flask.request.args.get('force'))), birthdays)


@app.route('/admin/cron/rank/')
@auth.cron_required
def admin_cron_rank():
  task.calculate_rank()
  return 'OK'
