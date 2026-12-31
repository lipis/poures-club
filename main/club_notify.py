"""What the club tells its members on their phones (push.py): a match was
logged with you in it, the ranking every two weeks, bets, a new captain and a
new host.
Slams have their own (slam_notify.py). Never by email (Lipis, 2026-12-23:
"people don't read emails anymore"): whoever has no device on finds it all on
the site.

Everything here runs in deferred tasks, outside a Flask request."""

from datetime import date
from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import bet_guests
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
QUIET = bet_guests.QUIET  # the same, for what the two decide about their dinner
BILL_DELAY = 10  # they are at the table, and look at the bill together
DEMO_DELAY = 4  # before somebody who is in a demo without knowing it says yes
TREAT_DELAY = 60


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
  """The bets that are over, to the two that played, and what the match decided for the money
  of the others (slips.py)."""
  for shown in ended:
    for user_db in shown.players:
      push.bet_settled(shown, user_db)
  for shown in slips.settled_by(ended, match_db):
    for user_db in shown.people:
      push.slip_settled(shown, user_db)


def tell_settled_demo():
  """What the end of a demo decided, only to whoever runs Tennis: nobody else knows that they
  were in it."""
  import live_store  # which needs this

  for shown in slips.everything(demo=True):
    if shown.stage in slips.DECIDED:
      for user_db in filter(live_store.runs_club, shown.people):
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
  left = (at - datetime.utcnow()).total_seconds()
  deferred.defer(
    dinner_time, ref, at, by_db.key, _countdown=max(min(QUIET.total_seconds(), left / 2), 0)
  )


def dinner_time(ref, at, by_key):
  """The first time, every member hears: it is an open invitation. When it moves, only
  the ones who are at the table or want to be."""
  ensure_config()
  news = bets.table_news(ref, at)
  if not news:
    return 0
  shown, everybody = news
  plan_start(ref, at)
  table = {
    user_db.key: user_db for user_db in _table(shown, bet_guests.KEEPS + (bet_guests.ASKED,))
  }
  sent = sum(push.dinner_time(shown, user_db) for key, user_db in table.items() if key != by_key)
  if everybody:
    no = {guest.user.key for guest in shown.guests if guest.user}  # they know of it already
    for user_db in ndb.get_multi(list(push.on_keys() - set(table) - no)):
      if bets.is_member(user_db):
        sent += push.dinner_open(shown, user_db)
  return sent


def _table(shown, stands=(bet_guests.YES,)):
  """The members to tell something: the two, and the guests who are there."""
  guests = [guest.user for guest in shown.guests if bets.stand(shown, guest.id) in stands]
  return [*shown.players, *(user_db for user_db in guests if user_db)]


def plan_start(ref, at):
  """On the day of a dinner, for whatever happens at the time that it starts."""
  left = at - datetime.utcnow()
  if timedelta(0) < left < timedelta(1):
    deferred.defer(dinner_starts, ref, at, _countdown=left.total_seconds())


def dinner_starts(ref, at):
  """The two get the code for the waiter, once."""
  ensure_config()
  shown = bets.by_ref(ref)
  if not shown or not bets.owes(shown) or shown.at != at:
    return  # it's on another day by now
  if memcache.add('dinner-%s-%s' % (ref, at.isoformat()), 1, time=2 * 24 * 3600):
    for user_db in shown.players:
      push.dinner_starts(shown, user_db)


def dinners_today():
  """Cron, every morning: whoever goes to a dinner today hears about it, and whoever hasn't
  answered is asked once more. Returns how many notifications left."""
  ensure_config()
  sent = 0
  for shown in bets.everything():
    if bets.phase(shown) != bets.SET or slam_store.local_date(shown.at) != slam_store.today():
      continue
    plan_start(bets.ref_of(shown.db), shown.at)
    for user_db in _table(shown, bet_guests.KEEPS):
      sent += push.dinner_today(shown, user_db)
  return sent


def queue_guest(shown, guest, by_db):
  """Call after a step of a guest that somebody has to hear of, with whoever took it when that
  is one of the two. What can wait does, for as long as it can be taken back."""
  wait = timedelta(0) if guest.said in bet_guests.AT_ONCE else QUIET
  if wait and bets.phase(shown) == bets.SET:
    wait = min(wait, shown.at - datetime.utcnow())
  deferred.defer(
    guest_moved,
    bets.ref_of(shown.db),
    guest.id,
    guest.said,
    guest.at,
    by_db and by_db.key,
    _countdown=wait.total_seconds() + 1 if wait else 0,
  )


def guest_moved(ref, guest_id, said, at, by_key):
  """An invitation, a no, and a yes to whoever asked are for the guest. The rest is for the
  two, but not for the one who did it."""
  ensure_config()
  news = bets.guest_news(ref, guest_id, said, at)
  if not news:
    return  # something else has happened since
  shown, guest = news
  asked = said == bet_guests.YES and guest.was in (bet_guests.ASKED, bet_guests.NO)
  for_guest = asked or said in (bet_guests.INVITED, bet_guests.NO)
  for user_db in [guest.user] if for_guest else shown.players:
    if user_db and user_db.key != by_key:
      push.dinner_guest(shown, user_db, guest)


def queue_bill(ref, bill, by_db):
  """Call when one of the two types the bill, with it in cents."""
  deferred.defer(bill_in, ref, bill, by_db.key, _countdown=BILL_DELAY)


def bill_in(ref, bill, by_key):
  """To everybody else at the table: what they put, and who pays the waiter."""
  ensure_config()
  shown = bets.by_ref(ref)
  if not shown or shown.stage != 'over' or shown.table.bill != bill:
    return  # they typed another one right after it
  for user_db in _table(shown):
    if user_db.key != by_key:
      push.dinner_bill(shown, user_db)


def queue_treat(ref, who):
  """Call when somebody takes the whole bill, with who that is at the table."""
  deferred.defer(treated, ref, who, _countdown=TREAT_DELAY)


def treated(ref, who):
  """To everybody else there."""
  ensure_config()
  shown = bets.by_ref(ref)
  if not shown or not shown.table.bill or bets.treat_of(shown) != who:
    return  # they didn't mean it
  for user_db in _table(shown):
    if bets.id_of(user_db) != who:
      push.dinner_treat(shown, user_db)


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
# Stoixismash (slips.py)
###############################################################################
def queue_slip(slip_db, news):
  """Call when somebody is asked to be on the other side of a slip ('asked'), and when they say
  'yes' or 'no'."""
  is_demo = isinstance(slip_db, model.DemoSlip)
  deferred.defer(slip_news, slip_db.key, news, _countdown=DEMO_DELAY if is_demo else 0)


def slip_news(slip_key, news):
  import live_store  # which needs this

  ensure_config()
  shown = slips.by_id(slip_key.id())
  if not shown or shown.stage != {'yes': 'on'}.get(news, news):
    return  # taken back, or one step further already
  if news != 'asked':
    push.slip_answered(shown)
  elif not shown.is_demo or live_store.runs_club(shown.friend):
    push.slip_asked(shown)
  elif not shown.is_shut:
    # Whoever tries a demo is alone, so this one says yes without knowing it.
    slips.answer(slip_key, shown.friend, shown.percents[0])
    slip_news(slip_key, 'yes')


def queue_smash(user_db, news):
  """Call when somebody has signed the contract ('asked'), and when they are on the roster
  ('in')."""
  deferred.defer(smash_news, user_db.key, news)


def smash_news(user_key, news):
  ensure_config()
  user_db = user_key.get()
  if not user_db or user_db.smash != news:
    return
  if news == 'asked':
    owner_db = slips.owner()
    push.smash_signed(user_db, owner_db if owner_db and owner_db.runs_smash else None)
  else:
    push.smash_agreed(user_db)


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
# Something is somebody else's to run now
###############################################################################
def hears(user_db, at, by_db):
  """For by_db, who gave it to them: when their phone says so (branch_talk.py), if it does. ''
  while nothing rings between the two (push.is_held())."""
  if push.is_held(user_db, by_db.key):
    return ''
  if not push.has_devices(user_db):
    return i18n.gettext('Δεν έχει ειδοποιήσεις στο κινητό, οπότε πες το εσύ.')
  time = slam_store.to_local(at).strftime('%H:%M')
  return i18n.gettext('Θα το μάθει στις {time}', time=time) + '.'


###############################################################################
# You're the host of a poker night now
###############################################################################
AT_THE_TABLE = 60  # seconds: they are all there and wait for whoever taps for them


def queue_new_host(night_db, by_db):
  """Call after a night changed hands. Its new host hears of it after QUIET, like whoever gets
  anything else to run, and sooner when it is on or about to be. The demo tells nobody. Returns
  when, None when there is nobody to tell."""
  if night_db.demo or night_db.user_key == by_db.key:
    return None
  now = datetime.utcnow()
  left = 0 if night_db.status == 'live' else (night_db.starts_at - now).total_seconds()
  wait = max(min(QUIET.total_seconds(), left / 2), AT_THE_TABLE)
  deferred.defer(new_host, night_db.key, night_db.user_key, by_db.key, _countdown=wait)
  return now + timedelta(seconds=wait)


def new_host(night_key, user_key, by_key):
  ensure_config()
  night_db, user_db, by_db = ndb.get_multi([night_key, user_key, by_key])
  if not night_db or night_db.user_key != user_key or night_db.status == 'closed':
    return  # back where it was, in other hands, or over
  if user_db and by_db:
    push.new_host(night_db, user_db, by_db)
