from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import config
import match_cache
import model
import rating
import slam_store


# Slow work (Elo days, ranking) runs later via deferred, App Engine's
# task queue for plain Python functions, so requests stay fast.


###############################################################################
# Admin Notifications
###############################################################################
def new_user_notification(user_db, connected=False):
  """connected: their first sign-in, to an account the admin had made."""
  import newcomers
  import push

  # signin_user_db runs next, in the same request: one notification is enough.
  flask.g.admins_told = True
  push.queue_admins(
    ('%s signed in for the first time' if connected else '%s joined') % user_db.name,
    'Their account is now connected to their Google sign-in.'
    if connected
    else 'Open their page to see their clubs and add them to Tennis.',
    flask.url_for('user_update', user_id=user_db.key.id()),
    tag='signup-%s' % user_db.key.id(),
    skip=user_db.key.id(),
  )
  newcomers.came(user_db)


def new_outsider_notification(user_db, alone=False):
  """alone: nobody from the crew has added them."""
  import diplomas
  import push

  title = '%s is on the staff list' if alone else '%s signed a contract'
  body = 'Somebody new on the staff. Open their page to see what they do.'
  if diplomas.lacks(user_db):
    title = '%s would like to be in a box' if alone else title
    body = 'Only the members see them until the Academy has signed their diploma.'
  elif alone:
    body = 'They added themselves. Only the members see them until somebody hires them.'
  push.queue_admins(
    title % user_db.name,
    body,
    flask.url_for('player_profile', username=user_db.username),
    tag='signup-%s' % user_db.key.id(),
  )


def sign_in_notification(user_db):
  """Every later sign-in. A new one replaces the member's last one, if it's
  still on the screen. Admins don't hear about their own."""
  if flask.g.get('admins_told'):
    return
  import push

  push.queue_admins(
    '%s signed in' % user_db.name,
    '%s is back on the site.' % user_db.nickname,
    flask.url_for('user_update', user_id=user_db.key.id()),
    tag='signin-%s' % user_db.key.id(),
    skip=user_db.key.id(),
  )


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


def recalculate_all():
  """Rate every match again, from the first one (Admin > Actions). Whoever calls
  it has marked the Config as started."""
  first_match_db = model.Match.query().order(model.Match.date).get()
  if first_match_db:
    task_calculate_day(first_match_db.date)
  else:
    update_player_elos({})
    mark_recalculation_done()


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
    config.K_FACTOR,
    config.START_ELO,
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
  same date can't both create one. The id is the date as a number (20261217)."""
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

  player_dbs = model.User.players()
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
  player_dbs = sorted(model.User.players(), key=lambda u: -u.elo)
  rank = 1
  rank_inactive = config.MAX_PLAYERS
  active_day = slam_store.today() - timedelta(config.ACTIVE_DAYS)
  winless = rating.winless(match_cache.rows(), config.FIRST_WIN_SINCE)
  for index, player_db in enumerate(player_dbs):
    if player_db.key in winless:
      player_db.rank = config.MAX_PLAYERS**2
    elif player_db.elo > 0 and player_db.seen and player_db.seen >= active_day:
      player_db.rank = rank
      rank += 1
    elif player_db.elo == 0 or not player_db.seen:
      player_db.rank = config.MAX_PLAYERS**2
    else:
      player_db.rank = rank_inactive
      rank_inactive += 1
    player_db.put()
    task_calculate_sets(player_db)
  config_db = model.Config.get_master_db()
  config_db.rank_calculated = datetime.utcnow()
  config_db.put()
  import club_notify

  club_notify.rackets_hung_up()


def task_calculate_sets(player_db):
  deferred.defer(calculate_sets, player_db, _countdown=2)


def calculate_sets(player_db):
  match_qry = model.Match.query(
    ndb.OR(model.Match.player1_key == player_db.key, model.Match.player2_key == player_db.key)
  )
  match_qry = match_qry.order(-model.Match.date)

  match_dbs = match_qry.fetch()
  sets_won = 0
  sets_lost = 0
  streak = 0
  results = []
  seen = match_dbs[0].date if match_dbs else None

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
