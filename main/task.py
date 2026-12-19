# coding: utf-8

import email.utils
import logging
import sys
from datetime import date
from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.api import mail
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import config
import model
import rating
import util


###############################################################################
# Helpers
###############################################################################
def mail_sender():
  """Who the club's emails come from.

  Any address @<project id>.appspotmail.com is an authorized sender of the
  App Engine Mail API with no setup, unlike a Gmail address, which would have
  to be added in the console and often lands in spam."""
  return email.utils.formataddr((
    config.CONFIG_DB.brand_name,
    'noreply@%s.appspotmail.com' % config.APPLICATION_ID,
  ))


def send_mail_notification(subject, body, to=None, brand_prefix=True, **kwargs):
  """Email someone, or the admins (Config.feedback_email) when to is None.

  Nothing is sent while Config.feedback_email is empty: it is the on switch."""
  if not config.CONFIG_DB.feedback_email:
    return
  brand_name = config.CONFIG_DB.brand_name
  sender = mail_sender()
  to = to or config.CONFIG_DB.feedback_email
  # A subject is one line.
  if brand_prefix:
    subject = '[%s] %s' % (brand_name, subject)
  subject = ' '.join(subject.split())
  if config.DEVELOPMENT:
    logging.info(
      '\n'
      '######### Deferring sending this email: #############################'
      '\nFrom: %s\nTo: %s\nSubject: %s\n\n%s\n'
      '#####################################################################',
      sender, to, subject, body
    )
  deferred.defer(send_mail, sender, to, subject, body, **kwargs)


def send_mail(sender, to, subject, body, **kwargs):
  """Runs in a task. A bad address will never work, so don't retry it."""
  try:
    mail.send_mail(sender, to, subject, body, **kwargs)
  except (mail.InvalidSenderError, mail.InvalidEmailError) as error:
    logging.error('Email to %s not sent: %r', to, error)
    raise deferred.PermanentTaskFailure(repr(error))


###############################################################################
# Admin Notifications
###############################################################################
def new_user_notification(user_db):
  if not config.CONFIG_DB.notify_on_new_user:
    return
  body = 'name: %s\nusername: %s\nemail: %s\n%s\n%s' % (
    user_db.name,
    user_db.username,
    user_db.email,
    ''.join([': '.join(('%s\n' % a).split('_')) for a in user_db.auth_ids]),
    flask.url_for('user_update', user_id=user_db.key.id(), _external=True),
  )
  send_mail_notification('New user: %s' % user_db.name, body)


###############################################################################
# User Related
###############################################################################
def verify_email_notification(user_db):
  if not (config.CONFIG_DB.verify_email and user_db.email) or user_db.verified:
    return
  user_db.token = util.uuid()
  user_db.put()

  to = '%s <%s>' % (user_db.name, user_db.email)
  body = '''Hello %(name)s,

It seems someone (hopefully you) tried to verify your email with %(brand)s.

If it was you, please verify it by following this link:

%(link)s

If it wasn't you, we apologize. You can either ignore this email or reply to it
so we can take a look.

Best regards,
%(brand)s
''' % {
    'name': user_db.name,
    'link': flask.url_for('user_verify', token=user_db.token, _external=True),
    'brand': config.CONFIG_DB.brand_name,
  }

  flask.flash(
    'A verification link has been sent to your email address.',
    category='success',
  )
  send_mail_notification('Verify your email.', body, to)


def reset_password_notification(user_db):
  if not user_db.email:
    return
  user_db.token = util.uuid()
  user_db.put()

  to = '%s <%s>' % (user_db.name, user_db.email)
  body = '''Hello %(name)s,

It seems someone (hopefully you) tried to reset your password with %(brand)s.

If it was you, please reset it by following this link:

%(link)s

If it wasn't you, we apologize. You can either ignore this email or reply to it
so we can take a look.

Best regards,
%(brand)s
''' % {
    'name': user_db.name,
    'link': flask.url_for('user_reset', token=user_db.token, _external=True),
    'brand': config.CONFIG_DB.brand_name,
  }

  flask.flash(
    'A reset link has been sent to your email address.',
    category='success',
  )
  send_mail_notification('Reset your password', body, to)


def activate_user_notification(user_db):
  if not user_db.email:
    return
  user_db.token = util.uuid()
  user_db.put()

  to = user_db.email
  body = '''Welcome to %(brand)s.

Follow the link below to confirm your email address and activate your account:

%(link)s

If it wasn't you, we apologize. You can either ignore this email or reply to it
so we can take a look.

Best regards,
%(brand)s
''' % {
    'link': flask.url_for('user_activate', token=user_db.token, _external=True),
    'brand': config.CONFIG_DB.brand_name,
  }

  flask.flash(
    'An activation link has been sent to your email address.',
    category='success',
  )
  send_mail_notification('Activate your account', body, to)


###############################################################################
# Admin Related
###############################################################################
def email_conflict_notification(email):
  body = 'There is a conflict with %s\n\n%s' % (
    email,
    flask.url_for('user_list', email=email, _external=True),
  )
  send_mail_notification('Conflict with: %s' % email, body)


###############################################################################
# Elo stuff
###############################################################################
# Matches are the source of truth. Day and Elo entities are a cache of the
# start-of-day rating of every player, rebuilt day by day from the earliest
# date that changed up to the latest one. The rating maths lives in rating.py.
def task_calculate_day(day, old_date=None):
  """Recalculate from the earliest of day and old_date onwards.

  Call it after a match is created (old_date=None), moved (old_date is the
  previous date) or deleted (day is the date it had)."""
  dates = [d for d in (day, old_date) if d]
  if not dates:
    return
  deferred.defer(calculate_day, min(dates), _countdown=2)


def calculate_day(day, old_date=None):
  # old_date is kept so that tasks queued by older versions still run.
  if old_date and old_date < day:
    day = old_date

  match_dbs = model.Match.query(model.Match.date == day).fetch()
  day_dbs = model.Day.query(model.Day.date == day).fetch()

  if not match_dbs:
    # No matches left on this day: its Day (and Elo, see Day._pre_delete_hook)
    # must go, but the following days still need to be recalculated.
    for day_db in day_dbs:
      day_db.key.delete()
    calculate_next_day(day)
    return

  day_db = get_or_create_day(day, day_dbs)

  start_elos = {}
  last_day_db = model.Day.query(model.Day.date < day).order(-model.Day.date).get()
  if last_day_db:
    for elo_db in model.Elo.query(model.Elo.day_key == last_day_db.key):
      start_elos[elo_db.user_key] = elo_db.elo + elo_db.elo_diff

  results, day_elos = rating.rate_day(
    start_elos,
    [(m.player1_key, m.player2_key, m.player1_sets or 0, m.player2_sets or 0) for m in match_dbs],
    config.CONFIG_DB.k,
    config.CONFIG_DB.elo,
  )
  for match_db, (elo1, elo2, elo1_diff, elo2_diff) in zip(match_dbs, results):
    match_db.elo1 = elo1
    match_db.elo2 = elo2
    match_db.elo1_diff = elo1_diff
    match_db.elo2_diff = elo2_diff
  ndb.put_multi(match_dbs)

  # Reuse the Elo entity of each player on this day (and drop extras), so
  # recalculating a day updates it in place instead of piling up duplicates.
  existing_dbs = {}
  stale_keys = []
  for elo_db in model.Elo.query(model.Elo.day_key == day_db.key):
    if elo_db.user_key in day_elos and elo_db.user_key not in existing_dbs:
      existing_dbs[elo_db.user_key] = elo_db
    else:
      stale_keys.append(elo_db.key)
  elo_dbs = []
  for user_key, (start_elo, elo_diff) in day_elos.items():
    elo_db = existing_dbs.get(user_key) or model.Elo(day_key=day_db.key, user_key=user_key)
    elo_db.elo = start_elo
    elo_db.elo_diff = elo_diff
    elo_dbs.append(elo_db)
  ndb.delete_multi(stale_keys)
  ndb.put_multi(elo_dbs)

  calculate_next_day(day, dict((key, elo + diff) for key, (elo, diff) in day_elos.items()))


def get_or_create_day(day, day_dbs):
  """One Day per date. Removes duplicates and creates new days atomically."""
  day_dbs = sorted(day_dbs, key=lambda day_db: day_db.created)
  if day_dbs:
    for duplicate_db in day_dbs[1:]:
      duplicate_db.key.delete()
    return day_dbs[0]
  return create_day(day)


@ndb.transactional
def create_day(day):
  """Get or create the Day of a date in a transaction, so two tasks for the
  same date can't both create one. The id is the date as a number (20261217),
  which keeps the admin URLs (/admin/day/<int:day_id>/) working."""
  day_key = ndb.Key(model.Day, int(day.strftime('%Y%m%d')))
  day_db = day_key.get()
  if not day_db:
    day_db = model.Day(key=day_key, date=day)
    day_db.put()
  return day_db


def calculate_next_day(day, final_elos=None):
  """Continue with the next date that has a match or a Day, or finish."""
  next_match_db = model.Match.query(model.Match.date > day).order(model.Match.date).get()
  next_day_db = model.Day.query(model.Day.date > day).order(model.Day.date).get()
  next_dates = [db.date for db in (next_match_db, next_day_db) if db]
  if next_dates:
    deferred.defer(calculate_day, min(next_dates), _countdown=2)
    return
  update_player_elos(final_elos)
  task_calculate_rank()
  mark_recalculation_done()


def mark_recalculation_done():
  # Read the Config fresh: config.CONFIG_DB may be stale on this instance.
  config_db = model.Config.get_master_db()
  if config_db.elo_recalculate_status == 'running':
    config_db.elo_recalculate_done = datetime.utcnow()
    config_db.put()


def update_player_elos(final_elos=None):
  if final_elos is None:
    final_elos = {}
    last_day_db = model.Day.query().order(-model.Day.date).get()
    if last_day_db:
      for elo_db in model.Elo.query(model.Elo.day_key == last_day_db.key):
        final_elos[elo_db.user_key] = elo_db.elo + elo_db.elo_diff

  player_dbs = model.User.query(model.User.permissions == 'player').fetch()
  changed_dbs = []
  for player_db in player_dbs:
    # A player with no matches left goes back to 0 (no games).
    elo = final_elos.get(player_db.key, 0)
    if player_db.elo != elo:
      player_db.elo = elo
      changed_dbs.append(player_db)
  ndb.put_multi(changed_dbs)


def task_calculate_rank():
  deferred.defer(calculate_rank, _countdown=2)


def calculate_rank():
  player_dbs = model.User.query(model.User.permissions == 'player').order(-model.User.elo).fetch()
  rank = 1
  rank_inactive = config.MAX_PLAYERS
  active_day = date.today() - timedelta(config.CONFIG_DB.days)
  for index, player_db in enumerate(player_dbs):
    if player_db.elo > 0 and player_db.seen >= active_day:
      player_db.rank = rank
      rank += 1
    elif player_db.elo == 0:
      player_db.rank = config.MAX_PLAYERS ** 2
    else:
      player_db.rank = rank_inactive
      rank_inactive += 1
    player_db.put()
    task_calculate_sets(player_db)
  config_db = model.Config.get_master_db()
  config_db.rank_calculated = datetime.utcnow()
  config_db.put()


def task_calculate_sets(player_db):
  deferred.defer(calculate_sets, player_db, _countdown=2)


def calculate_sets(player_db):
  match_qry = model.Match.query(ndb.OR(model.Match.player1_key == player_db.key, model.Match.player2_key == player_db.key))
  match_qry = match_qry.order(-model.Match.date)

  match_dbs = match_qry.fetch()
  sets_won = 0
  sets_lost = 0
  streak = 0
  results = []
  seen = match_dbs[0].date if match_dbs else date(2020, 1, 1)

  for match_db in match_dbs:
    if player_db.key == match_db.player1_key:
      sets_won += match_db.player1_sets
      sets_lost += match_db.player2_sets
      results.append(match_db.player1_result)
    else:
      sets_won += match_db.player2_sets
      sets_lost += match_db.player1_sets
      results.append(match_db.player2_result)

  results = [result for result in results if result != 'draw']
  if results:
    current = results[0]
    last_result = results[0]
    for result in results:
      if last_result and last_result != result:
        break
      else:
        if result == 'win':
          streak += 1
        else:
          streak -= 1
      last_result = result

  player_db.sets_won = sets_won
  player_db.sets_lost = sets_lost
  player_db.streak = streak
  player_db.seen = seen
  player_db.put()
