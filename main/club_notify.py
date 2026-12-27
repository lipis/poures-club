"""What the club tells its members on their phones (push.py): a match was
logged with you in it, the ranking every two weeks, bets, a new captain and a
new host.
Slams have their own (slam_notify.py). Never by email (Lipis, 2026-12-23:
"people don't read emails anymore"): whoever has no device on finds it all on
the site.

Everything here runs in deferred tasks, outside a Flask request."""

from datetime import date
from datetime import timedelta

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import bets
import clubs
import config
import i18n
import model
import push
import slam_store
import slips

# Seconds after a match is logged before its notification goes out: time to
# fix a typo, and for the Elo of the day to be calculated.
MATCH_DELAY = 10 * 60
DINNER_DELAY = 60  # the same, after somebody says when a dinner is
BILL_DELAY = 10  # they are at the table, and look at the bill together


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
  if not match_db or match_db.is_on:
    return  # deleted in the meantime, or they still play
  logger_db = match_db.user_key.get()
  player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
  if not player1_db or not player2_db:
    return
  for user_db, opponent_db in ((player1_db, player2_db), (player2_db, player1_db)):
    if user_db.key != match_db.user_key:  # they logged it themselves
      push.match_logged(match_db, logger_db, user_db, opponent_db)
  tell_settled(bets.settled_by(match_db), match_db)


def tell_settled(ended, match_db=None):
  """The bets that are over, to the two that played, and the money on them (slips.py)."""
  for shown in ended:
    for user_db in shown.players:
      push.bet_settled(shown, user_db)
  for shown in slips.settled_by(ended, match_db):
    for user_db in shown.people:
      push.slip_settled(shown, user_db)


###############################################################################
# The Monday ranking
###############################################################################
def queue_weekly(today=None, force=False):
  """Cron, every Monday: on every other Monday, if any match was played in
  the two weeks, one task per active player who didn't play in them
  and has a device on."""
  ensure_config()
  today = today or slam_store.today()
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
  today = today or slam_store.today()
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
    body = i18n.gettext('Δύο εβδομάδες χωρίς ματς. Κλείσε ένα με την παρέα!')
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
# Bets (bets.py)
###############################################################################
def queue_bet(bet_db, by_db):
  """Call after every step of a bet, with whoever took it."""
  deferred.defer(bet_moved, bet_db.key, bet_db.status, by_db.key)


def bet_moved(bet_key, status, by_key):
  """An offer goes to whoever has to answer it, the answer to whoever made it, and a bet
  that the two agreed on to whoever can set it."""
  ensure_config()

  bet_db = bet_key.get()
  if not bet_db or bet_db.status != status:
    return  # gone, or one step further already
  challenger_db, challenged_db = ndb.get_multi([bet_db.challenger_key, bet_db.challenged_key])
  if not challenger_db or not challenged_db:
    return
  pair = ((challenger_db, challenged_db), (challenged_db, challenger_db))
  if status == 'open':
    news = 'new' if bet_db.turn_key == bet_db.challenged_key else 'counter'
    for user_db, other_db in pair:
      if user_db.key == bet_db.turn_key:
        push.bet(bet_db, user_db, other_db, news)
    return
  for user_db, other_db in pair:
    if user_db.key != by_key:
      news = {'agreed': 'yes', 'chicken': 'chicken', 'on': 'on'}[status]
      push.bet(bet_db, user_db, other_db, news)
  if status == 'agreed':
    for user_db in bets.setters():
      push.bet(bet_db, user_db, challenger_db, 'set')


def rackets_hung_up():
  """After the ranking is counted again: whoever isn't on it any more has lost their bets."""
  ended = bets.retire()
  if ended:
    ensure_config()
    tell_settled(ended)


def queue_dinner_time(ref, at, by_db):
  """Call when one of the two says when their dinner is."""
  deferred.defer(dinner_time, ref, at, by_db.key, _countdown=DINNER_DELAY)


def dinner_time(ref, at, by_key):
  """The first time, every member hears: it is an open invitation. When it moves, only
  the ones who are at the table or want to be."""
  ensure_config()
  news = bets.table_news(ref, at)
  if not news:
    return 0
  shown, everybody = news
  table_dbs = [*shown.players, *(guest.user for guest in shown.guests if guest.answer != bets.NO)]
  table = {user_db.key: user_db for user_db in table_dbs if user_db}
  sent = sum(push.dinner_time(shown, user_db) for key, user_db in table.items() if key != by_key)
  if everybody:
    for user_db in ndb.get_multi(list(push.on_keys() - set(table))):
      if bets.is_member(user_db):
        sent += push.dinner_open(shown, user_db)
  return sent


def queue_guest(ref, user_db, said):
  """Call when somebody asks to come to a dinner, when one of the two answers, and when a
  guest who was coming can't after all (said is None)."""
  deferred.defer(guest_moved, ref, user_db.key, said)


def guest_moved(ref, user_key, said):
  """To the two, but for their own answer, which is for the guest."""
  ensure_config()
  shown, user_db = bets.by_ref(ref), user_key.get()
  if not shown or not user_db or not bets.owes(shown):
    return
  guest = bets.guest_of(shown, user_db)
  if (guest.answer if guest else None) != said:
    return  # something else has happened since
  for to_db in [user_db] if said in (bets.YES, bets.NO) else shown.players:
    push.dinner_guest(shown, to_db, user_db, said)


def queue_bill(ref, bill, by_db):
  """Call when one of the two types the bill, with it in cents."""
  deferred.defer(bill_in, ref, bill, by_db.key, _countdown=BILL_DELAY)


def bill_in(ref, bill, by_key):
  """To everybody else at the table: each hears only what they put."""
  ensure_config()
  shown = bets.by_ref(ref)
  if not shown or shown.stage != 'over' or shown.table.bill != bill:
    return  # they typed another one right after it
  coming = [guest.user for guest in shown.guests if guest.answer == bets.YES]
  for user_db in [*shown.players, *coming]:
    if user_db and user_db.key != by_key:
      push.dinner_bill(shown, user_db)


def queue_dinner(ref, by_db):
  """Call when the first picture of a dinner is in, with whoever added it."""
  deferred.defer(dinner_added, ref, by_db.key)


def dinner_added(ref, by_key):
  ensure_config()
  shown = bets.by_ref(ref)
  if not shown or not shown.dinner:
    return  # gone again
  for user_db in shown.players:
    if user_db.key != by_key:
      push.dinner(shown, user_db)


###############################################################################
# Money on a bet (slips.py)
###############################################################################
SLIP_DELAY = 10 * 60  # time to take a new one back before anybody hears of it
FAN_DELAY = 2 * 60
FAN_QUIET = 24 * 3600  # with them, not with them and with them again is one piece of news


def queue_slip(slip_db):
  """Call after every step of a slip: a new one, the other side of it, a comeback."""
  stage, delay = ('on', 0) if slip_db.taker_key else ('open', SLIP_DELAY)
  deferred.defer(slip_moved, slip_db.key, stage, len(slip_db.goes), _countdown=delay)


def slip_moved(slip_key, stage, goes):
  ensure_config()
  shown = next((shown for shown in slips.everything() if shown.db.key == slip_key), None)
  if not shown or (shown.stage, len(shown.db.goes)) != (stage, goes):
    return  # gone, or one step further already
  if stage == 'open':
    if shown.picks[1].key not in shown.not_for:
      push.slip_asks(shown)
  elif shown.comeback:
    push.slip_comeback(shown)
  else:
    push.slip_taken(shown)


def queue_fan(slip_db, user_db):
  """Call when somebody says that they are with whoever is behind."""
  deferred.defer(fan_added, slip_db.key, user_db.key, _countdown=FAN_DELAY)


def fan_added(slip_key, user_key):
  ensure_config()
  shown, user_db = slips.by_id(slip_key.id()), user_key.get()
  if not shown or not user_db or user_key not in shown.db.fan_keys:
    return  # not any more
  tag = 'fan-%s-%s' % (slip_key.id(), user_key.id())
  if slips.can_be_fan(shown, user_db) and memcache.add(tag, 1, time=FAN_QUIET):
    push.slip_fan(shown, user_db)


###############################################################################
# Birthdays a week ahead (admins only)
###############################################################################
def birthdays_ahead(today=None):
  """[(day, user_db)] of active tennis members whose birthday falls in the
  week after next Monday's: a week to arrange a few birthday sets."""

  today = today or slam_store.today()
  start = today + timedelta(7 - today.weekday())
  end = start + timedelta(6)
  found = []
  for user_db in model.User.members():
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


###############################################################################
# You're the host of a poker night now
###############################################################################
HOST_DELAY = 60  # the Undo is right there on the page


def queue_new_host(night_db, by_db):
  """Call after a night changed hands. The demo tells nobody."""
  if not night_db.demo and night_db.user_key != by_db.key:
    deferred.defer(new_host, night_db.key, night_db.user_key, by_db.key, _countdown=HOST_DELAY)


def new_host(night_key, user_key, by_key):
  ensure_config()
  night_db, user_db, by_db = ndb.get_multi([night_key, user_key, by_key])
  if not night_db or night_db.user_key != user_key or night_db.status == 'closed':
    return  # back where it was, in other hands, or over
  if user_db and by_db:
    push.new_host(night_db, user_db, by_db)
