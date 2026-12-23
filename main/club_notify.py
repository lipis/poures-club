"""What the club tells its members on their phones (push.py): a match was
logged with you in it, the ranking every two weeks, challenges and a new
captain. Slams have their own (slam_notify.py). Never by email (Lipis,
2026-12-23: "people don't read emails anymore"): whoever has no device on
finds it all on the site.

Everything here runs in deferred tasks, outside a Flask request."""

from datetime import date
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import clubs
import config
import i18n
import model
import push

# Seconds after a match is logged before its notification goes out: time to
# fix a typo, and for the Elo of the day to be calculated.
MATCH_DELAY = 10 * 60


###############################################################################
# Helpers
###############################################################################
def ensure_config():
  # Deferred tasks skip the Flask middleware that loads the Config.
  if not config.CONFIG_DB_LOADED:
    config.load_config_db()


###############################################################################
# A match was logged with you in it
###############################################################################
def queue_match_logged(match_db):
  """Call after a new match is saved."""
  deferred.defer(match_logged, match_db.key, _countdown=MATCH_DELAY)


def match_logged(match_key):
  ensure_config()
  match_db = match_key.get()
  if not match_db:
    return  # deleted in the meantime
  logger_db = match_db.user_key.get()
  player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
  if not player1_db or not player2_db:
    return
  for user_db, opponent_db in ((player1_db, player2_db), (player2_db, player1_db)):
    if user_db.key != match_db.user_key:  # they logged it themselves
      push.match_logged(match_db, logger_db, user_db, opponent_db)


###############################################################################
# The Monday ranking
###############################################################################
def queue_weekly(today=None, force=False):
  """Cron, every Monday: on every other Monday, if any match was played in
  the two weeks, one task per active player who didn't play in them
  and has a device on."""
  ensure_config()
  today = today or date.today()
  if not force and not is_send_monday(today):
    return 0
  week = week_dates(today)
  if not model.Match.query(model.Match.date >= week[0], model.Match.date <= week[1]).get(
    keys_only=True
  ):
    return 0
  count = 0
  for user_db in model.User.players():
    if is_quiet(user_db, week[0]) and push.has_devices(user_db):
      deferred.defer(weekly, user_db.key, week[0], week[1])
      count += 1
  return count


# The ranking goes out every two weeks, on the Mondays an even number of
# weeks from this one (App Engine cron can't say "every other Monday").
FIRST_MONDAY = date(2026, 12, 21)
WEEKS = 2


def is_send_monday(today):
  return today.weekday() == 0 and (today - FIRST_MONDAY).days // 7 % WEEKS == 0


def is_active(user_db):
  """On the ranking: played in the last config.ACTIVE_DAYS days (see task.calculate_rank)."""
  return bool(user_db.rank and 0 < user_db.rank < config.MAX_PLAYERS and user_db.elo > 0)


def is_quiet(user_db, start):
  """Who hears the ranking: active players who haven't played since
  start. The ones who play often already know, so they aren't nudged."""
  return is_active(user_db) and not (user_db.seen and user_db.seen >= start)


def week_dates(today=None):
  """Monday to Sunday of the two weeks that just ended."""
  today = today or date.today()
  end = today - timedelta(today.weekday() + 1)
  return end - timedelta(7 * WEEKS - 1), end


def weekly(user_key, start, end):
  ensure_config()
  user_db = user_key.get()
  if not user_db or not is_quiet(user_db, start):
    return
  count = model.Match.query(model.Match.date >= start, model.Match.date <= end).count()
  with push.in_lang(user_db):
    title = weekly_title(count)
    body = i18n.gettext('Δεν έπαιξες αυτές τις δύο εβδομάδες. Κλείσε ένα παιχνίδι με την ομάδα!')
    url = flask.url_for('welcome')
  push.send(user_db, title, body, url, tag='weekly')


def weekly_title(count):
  """In the current language."""
  if count == 1:
    return i18n.gettext('Δύο εβδομάδες στο {brand}: 1 αγώνας', brand=config.BRAND_NAME)
  return i18n.gettext(
    'Δύο εβδομάδες στο {brand}: {count} αγώνες', brand=config.BRAND_NAME, count=count
  )


###############################################################################
# Challenges (challenges.py)
###############################################################################
def queue_challenge(challenge_db):
  """A new challenge: tell the challenged player. After an answer: tell the
  challenger whether it was accepted, or the reason it was declined."""
  deferred.defer(challenge, challenge_db.key)


def challenge(challenge_key):
  ensure_config()
  import challenges  # noqa: F401 (registers the Challenge model for key.get())

  challenge_db = challenge_key.get()
  if not challenge_db:
    return  # already played or gone
  challenger_db, challenged_db = ndb.get_multi(
    [challenge_db.challenger_key, challenge_db.challenged_key]
  )
  if not challenger_db or not challenged_db:
    return
  if challenge_db.status == 'open':
    user_db, other_db = challenged_db, challenger_db
  else:
    user_db, other_db = challenger_db, challenged_db
  push.challenge(challenge_db, user_db, other_db)


###############################################################################
# Birthdays a week ahead (admins only)
###############################################################################
def birthdays_ahead(today=None):
  """[(day, user_db)] of active tennis members whose birthday falls in the
  week after next Monday's: a week to arrange a few birthday sets."""

  today = today or date.today()
  start = today + timedelta(7 - today.weekday())
  end = start + timedelta(6)
  found = []
  for user_db in model.User.query(model.User.active == True):  # noqa: E712
    if clubs.TENNIS not in user_db.club_tags_keys():
      continue
    day = user_db.next_birthday(start)
    if day and day <= end:
      found.append((day, user_db))
  found.sort(key=lambda pair: (pair[0], pair[1].name))
  return found


def queue_birthdays(today=None):
  """Cron, every Monday: one notification to the admins when a tennis member
  has a birthday next week. Never the year. Returns how many."""
  ensure_config()
  found = birthdays_ahead(today)
  if found:
    push.queue_admins(
      'Birthdays next week' if len(found) > 1 else 'Birthday next week',
      ', '.join(
        '%s %s' % (user_db.nickname or user_db.name, day.strftime('%a %-d %b'))
        for day, user_db in found
      ),
      flask.url_for('admin'),
      tag='birthdays',
    )
  return len(found)


###############################################################################
# You're a club's captain now
###############################################################################
def queue_new_captain(user_db, club_key, by_db):
  deferred.defer(new_captain, user_db.key, club_key, by_db.key)


def new_captain(user_key, club_key, by_key):
  ensure_config()
  user_db, by_db = ndb.get_multi([user_key, by_key])
  if not user_db or not by_db or club_key not in user_db.owns:
    return  # it changed hands again in the meantime
  push.new_captain(user_db, club_key, by_db)
