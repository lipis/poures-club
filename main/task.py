# coding: utf-8

import logging
import sys
from datetime import date
from datetime import timedelta

import flask
from google.appengine.api import mail
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import config
import util
import model


###############################################################################
# Helpers
###############################################################################
def send_mail_notification(subject, body, to=None, **kwargs):
  if not config.CONFIG_DB.feedback_email:
    return
  brand_name = config.CONFIG_DB.brand_name
  sender = '%s <%s>' % (brand_name, config.CONFIG_DB.feedback_email)
  subject = '[%s] %s' % (brand_name, subject)
  if config.DEVELOPMENT:
    logging.info(
      '\n'
      '######### Deferring sending this email: #############################'
      '\nFrom: %s\nTo: %s\nSubject: %s\n\n%s\n'
      '#####################################################################',
      sender, to or sender, subject, body
    )
  deferred.defer(mail.send_mail, sender, to or sender, subject, body, **kwargs)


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
def task_calculate_day(day, old_date):
  deferred.defer(calculate_day, day, old_date, _countdown=2)


def calculate_day(day, old_date):
  # delete the Day with no matches
  if old_date:
    match_keys = model.Match.query(model.Match.date == old_date).fetch(keys_only=True, limit=1)
    if not match_keys:
      day_dbs = model.Day.query(model.Day.date == old_date).fetch(keys_only=True)
      ndb.delete_multi(day_dbs)

  match_dbs = model.Match.query(model.Match.date == day).fetch()

  # if there are no matches on that day.. do nothing
  if not match_dbs:
    return

  # get all players of that day as a set of keys and their diffs
  player_keys = set()
  for match_db in match_dbs:
    player_keys.add(match_db.player1_key)
    player_keys.add(match_db.player2_key)

  # try to get at most 2 days. Day of the match and the previous one.
  # if there are no day_dbs <= 1 that means that it should be the first day of the tour
  day_dbs = model.Day.query(model.Day.date <= day).order(-model.Day.date).fetch(limit=2)

  day_db = None
  last_day = None
  # if there are no day_dbs <= 1 that means that it should be the first day of the tour

  if len(day_dbs) == 0:
    # if no day_dbs that means it's the first entry
    day_db = model.Day(date=day)
    day_db.put()
  else:
    if day == day_dbs[0].date:
      day_db = day_dbs[0]
      if len(day_dbs) == 2:
        last_day = day_dbs[1]
    else:
      last_day = day_dbs[0]
      day_db = model.Day(date=day)
      day_db.put()

  last_elo_dbs = []
  if last_day:
    last_elo_dbs = model.Elo.query(model.Elo.day_key == last_day.key).fetch()

  # clear today's elos and prefill with last_day's
  elo_dbs = model.Elo.query(model.Elo.day_key == day_db.key).fetch()
  if elo_dbs:
    elo_keys = model.Elo.query(model.Elo.day_key == day_db.key).fetch(keys_only=True)
    ndb.delete_multi(elo_keys)

  elo_dbs = []
  for last_elo_db in last_elo_dbs:
    elo_db = model.Elo(day_key=day_db.key, user_key=last_elo_db.user_key, elo=last_elo_db.elo + last_elo_db.elo_diff)
    elo_db.put()
    elo_dbs.append(elo_db)

  # add the missing players from today!
  for player_key in player_keys:
    found = False
    for elo_db in elo_dbs:
      if elo_db.user_key == player_key:
        found = True
        break
    if not found:
      elo_db = model.Elo(day_key=day_db.key, user_key=player_key, elo=config.CONFIG_DB.elo)
      elo_db.put()
      elo_dbs.append(elo_db)

  # update Elos per game
  for match_db in match_dbs:
    for elo_db in elo_dbs:
      if match_db.player1_key == elo_db.user_key:
        match_db.elo1 = elo_db.elo
        match_db.elo1_diff = 0
      elif match_db.player2_key == elo_db.user_key:
        match_db.elo2 = elo_db.elo
        match_db.elo2_diff = 0

  for match_db in match_dbs:
    if match_db.player1_sets > 0:
      new_elo1_diff, new_elo2_diff = util.elo_diff(match_db.elo1, match_db.elo2, 1)
      match_db.elo1_diff += new_elo1_diff * match_db.player1_sets
      match_db.elo2_diff += new_elo2_diff * match_db.player1_sets

    if match_db.player2_sets > 0:
      new_elo1_diff, new_elo2_diff = util.elo_diff(match_db.elo1, match_db.elo2, 0)
      match_db.elo1_diff += new_elo1_diff * match_db.player2_sets
      match_db.elo2_diff += new_elo2_diff * match_db.player2_sets
    match_db.put()
    for elo_db in elo_dbs:
      if elo_db.user_key == match_db.player1_key:
        elo_db.elo_diff += match_db.elo1_diff
        elo_db.put()
      elif elo_db.user_key == match_db.player2_key:
        elo_db.elo_diff += match_db.elo2_diff
        elo_db.put()

  # Update Ranking
  # Calculate all the consecutive days otherwise calculate ranking
  earliest_day = day if not old_date or old_date > day else old_date
  future_day_dbs = model.Day.query(model.Day.date > earliest_day).fetch(limit=1)
  if future_day_dbs:
    for future_day_db in future_day_dbs:
      task_calculate_day(future_day_db.date, None)
  else:
    player_dbs = model.User.query(model.User.permissions == 'player').fetch()
    for elo_db in elo_dbs:
      for player_db in player_dbs:
        if player_db.key == elo_db.user_key:
          player_db.elo = elo_db.elo + elo_db.elo_diff
          player_db.put()
          break

    task_calculate_rank()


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
