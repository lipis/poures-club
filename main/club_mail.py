"""The club's own emails: a match was logged with you in it, the ranking
every two weeks, challenges and Slams (slam_notify.py). All are HTML in the
site's look with a plain-text copy, in each member's language (User.lang),
and members turn each one off on /profile/ or with the link at the bottom of
the email (no sign-in needed).

Everything here runs in deferred tasks, outside a Flask request, so each
email is rendered in its own request context on the public address."""

import email.utils
import hashlib
import hmac
import logging
from datetime import date
from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import clubs
import config
import i18n
import match_cache
import model
import push
import task

KINDS = ('match', 'weekly', 'challenge', 'slam')
# Minutes after a match is logged before its email goes out: time to fix a
# typo, and for the Elo of the day to be calculated.
MATCH_DELAY = 10 * 60
WEEK_TOP = 10


###############################################################################
# Helpers
###############################################################################
def ensure_config():
  # Deferred tasks skip the Flask middleware that loads the Config.
  if not config.CONFIG_DB_LOADED:
    config.load_config_db()


def off_signature(user_id, kind):
  key = (config.CONFIG_DB.salt or config.CONFIG_DB.flask_secret_key).encode()
  message = ('email-off:%s:%s' % (user_id, kind)).encode()
  return hmac.new(key, message, hashlib.sha256).hexdigest()[:24]


def wants(user_db, kind):
  # Only verified addresses get club emails (the app works the same without).
  if not user_db or not user_db.email or not user_db.verified or not user_db.active:
    return False
  if kind == 'match':
    return user_db.email_match is not False
  if kind == 'challenge':
    return user_db.email_challenge is not False
  if kind == 'slam':
    return user_db.email_slam is not False
  return user_db.email_weekly is not False


# Admin > Emails renders every email in a chosen language (preview()).
_preview_lang = None


def skip_reason(user_db, kind):
  """Why wants() said no, for the logs."""
  if not user_db:
    return 'no_user'
  if not user_db.email:
    return 'no_email'
  if not user_db.verified:
    return 'unverified'
  if not user_db.active:
    return 'inactive'
  return 'opted_out'


def render(user_db, kind, template, **context):
  """(html, text) of mail/<template>.html and .txt in the member's language."""
  from main import app

  with app.app_context(), app.test_request_context('/', base_url=config.CANONICAL_ROOT):
    lang = _preview_lang or user_db.lang
    flask.g.lang = lang if lang in i18n.LANGUAGES else i18n.DEFAULT
    context.update(
      user_db=user_db,
      brand=config.CONFIG_DB.brand_name,
      root=config.CANONICAL_ROOT,
      founded=config.CONFIG_DB.founded_year,
      off_url=flask.url_for(
        'email_off',
        user_id=user_db.key.id(),
        kind=kind,
        signature=off_signature(user_db.key.id(), kind),
        _external=True,
      )
      if kind
      else None,
      profile_url=flask.url_for('profile', _external=True),
    )
    if callable(context.get('subject')):
      context['subject'] = context['subject']()
    context['abs_url'] = lambda path: path if '://' in path else config.CANONICAL_ROOT + path
    html = flask.render_template('mail/%s.html' % template, **context)
    text = flask.render_template('mail/%s.txt' % template, **context)
    return context['subject'], html, text


def send(user_db, subject, html, text):
  task.send_mail_notification(
    subject,
    text,
    email.utils.formataddr((user_db.nickname or user_db.name, user_db.email)),
    brand_prefix=False,
    html=html,
  )


###############################################################################
# A match was logged with you in it
###############################################################################
def queue_match_logged(match_db):
  """Call after a new match is saved. Runs even with email off, for the
  phone notifications (push.py)."""
  deferred.defer(match_logged, match_db.key, _countdown=MATCH_DELAY)


def match_logged(match_key):
  ensure_config()
  match_db = match_key.get()
  if not match_db:
    return  # deleted in the meantime
  logger_db = match_db.user_key.get()
  if match_db.user_key not in (match_db.player1_key, match_db.player2_key):
    # An admin logged it for others: no emails for admin work, only the
    # phone notifications.
    logging.info('mail.skip kind=match match=%s reason=logged_by_non_player', match_key.id())
    player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
    if player1_db and player2_db:
      push.match_logged(match_db, logger_db, player1_db, player2_db)
      push.match_logged(match_db, logger_db, player2_db, player1_db)
    return
  for me_key, opponent_key in (
    (match_db.player1_key, match_db.player2_key),
    (match_db.player2_key, match_db.player1_key),
  ):
    if me_key == match_db.user_key:
      continue  # they logged it themselves
    user_db, opponent_db = ndb.get_multi([me_key, opponent_key])
    if user_db and opponent_db and push.match_logged(match_db, logger_db, user_db, opponent_db):
      logging.info('mail.skip kind=match match=%s user=%s reason=push', match_key.id(), me_key.id())
      continue
    if not wants(user_db, 'match'):
      logging.info(
        'mail.skip kind=match match=%s user=%s reason=%s',
        match_key.id(),
        me_key.id(),
        skip_reason(user_db, 'match'),
      )
      continue
    subject, html, text = match_logged_email(match_db, logger_db, user_db, opponent_db)
    send(user_db, subject, html, text)


def match_logged_email(match_db, logger_db, user_db, opponent_db):
  """(subject, html, text) of the match-logged email to user_db."""
  me_key = user_db.key
  if me_key == match_db.player1_key:
    elo, elo_diff = match_db.elo1, match_db.elo1_diff
  else:
    elo, elo_diff = match_db.elo2, match_db.elo2_diff
  won = (me_key == match_db.player1_key) == (match_db.player1_sets > match_db.player2_sets)
  draw = match_db.player1_sets == match_db.player2_sets
  my_sets = match_db.player1_sets if me_key == match_db.player1_key else match_db.player2_sets
  their_sets = match_db.player2_sets if me_key == match_db.player1_key else match_db.player1_sets
  edit_until = match_db.date + timedelta(max(config.CONFIG_DB.edit_days, 1) - 1)
  rated = bool(elo or elo_diff)

  def subject():
    return i18n.gettext(
      '{logger} κατέγραψε τον αγώνα σας: {me} {a}-{b} {opponent}',
      logger=logger_db.nickname if logger_db else config.CONFIG_DB.brand_name,
      me=user_db.nickname,
      opponent=opponent_db.nickname,
      a=my_sets,
      b=their_sets,
    )

  return render(
    user_db,
    'match',
    'match_logged',
    subject=subject,
    match_db=match_db,
    logger_db=logger_db,
    opponent_db=opponent_db,
    result='draw' if draw else ('win' if won else 'loss'),
    my_sets=my_sets,
    their_sets=their_sets,
    rated=rated,
    elo_before=elo,
    elo_diff=elo_diff,
    can_fix=config.CONFIG_DB.edit_days > 0 and edit_until >= date.today(),
    edit_until=edit_until,
  )


###############################################################################
# The Monday ranking
###############################################################################
def queue_weekly(today=None, force=False):
  """Cron, every Monday: on every other Monday, if any match was played in
  the two weeks, one task per active player who didn't play in them."""
  ensure_config()
  today = today or date.today()
  if not config.CONFIG_DB.feedback_email:
    return 0
  if not force and not is_send_monday(today):
    return 0
  week = week_dates(today)
  if not model.Match.query(model.Match.date >= week[0], model.Match.date <= week[1]).get(
    keys_only=True
  ):
    return 0
  count = 0
  for user_db in model.User.players():
    if is_quiet(user_db, week[0]) and wants(user_db, 'weekly'):
      deferred.defer(weekly, user_db.key, week[0], week[1])
      count += 1
  return count


# The ranking email goes out every two weeks, on the Mondays an even number of
# weeks from this one (App Engine cron can't say "every other Monday").
FIRST_MONDAY = date(2026, 12, 21)
WEEKS = 2


def is_send_monday(today):
  return today.weekday() == 0 and (today - FIRST_MONDAY).days // 7 % WEEKS == 0


def is_active(user_db):
  """On the ranking: played in the last Config.days days (see task.calculate_rank)."""
  return bool(user_db.rank and 0 < user_db.rank < config.MAX_PLAYERS and user_db.elo > 0)


def is_quiet(user_db, start):
  """Who gets the ranking email: active players who haven't played since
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
  if not is_quiet(user_db, start) or not wants(user_db, 'weekly'):
    return
  subject, html, text = weekly_email(user_db, start, end)
  send(user_db, subject, html, text)


def weekly_email(user_db, start, end):
  """(subject, html, text) of the two-week ranking email to user_db."""
  user_key = user_db.key
  import importlib

  welcome = importlib.import_module('control.welcome')
  ranked_dbs = model.User.ranked()
  history = importlib.import_module('control.progress').elo_history()
  moves = welcome.rank_moves(ranked_dbs, history, since=start)

  match_dbs = model.Match.query(model.Match.date >= start, model.Match.date <= end).fetch()
  match_dbs.sort(key=lambda m: (m.date, m.created), reverse=True)
  ndb.get_multi({k for m in match_dbs for k in (m.player1_key, m.player2_key)})
  players = {k for m in match_dbs for k in (m.player1_key, m.player2_key)}
  my_dbs = [m for m in match_dbs if user_key in (m.player1_key, m.player2_key)]
  my_week = sum((m.elo1_diff if m.player1_key == user_key else m.elo2_diff) or 0 for m in my_dbs)
  me_ranked = user_db.rank and user_db.rank < config.MAX_PLAYERS

  def subject():
    return (
      i18n.gettext(
        'Δύο εβδομάδες στο {brand}: {count} αγώνες',
        brand=config.CONFIG_DB.brand_name,
        count=len(match_dbs),
      )
      if len(match_dbs) != 1
      else i18n.gettext(
        'Δύο εβδομάδες στο {brand}: 1 αγώνας',
        brand=config.CONFIG_DB.brand_name,
      )
    )

  return render(
    user_db,
    'weekly',
    'weekly',
    subject=subject,
    start=start,
    end=end,
    top_dbs=ranked_dbs[:WEEK_TOP],
    me_ranked=me_ranked,
    me_in_top=me_ranked and user_db.rank <= WEEK_TOP,
    moves=moves,
    match_dbs=match_dbs,
    player_count=len(players),
    my_count=len(my_dbs),
    my_week=my_week,
  )


###############################################################################
# Challenges (challenges.py)
###############################################################################
def queue_challenge(challenge_db):
  """A new challenge: tell the challenged player. After an answer: tell the
  challenger whether it was accepted, or the reason it was declined. A phone
  notification (push.py) goes first; the email only when none got through."""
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
  if push.challenge(challenge_db, user_db, other_db):
    logging.info('mail.skip kind=challenge user=%s reason=push', user_db.key.id())
    return
  if not wants(user_db, 'challenge'):
    return
  subject, html, text = challenge_email(challenge_db, user_db, other_db)
  send(user_db, subject, html, text)


def challenge_email(challenge_db, user_db, other_db):
  """(subject, html, text) of a challenge email: the challenged player
  while it's open, the challenger once it's answered."""
  import challenges

  together = [
    m
    for m in match_cache.player_matches(user_db.key)
    if other_db.key in (m.player1_key, m.player2_key)
  ]
  emoji, reason_text = challenges.reason(challenge_db.reason)

  def subject():
    if challenge_db.status == 'open':
      return i18n.gettext('{name} σε προκαλεί σε αγώνα', name=other_db.nickname)
    if challenge_db.status == 'accepted':
      return i18n.gettext('{name} δέχτηκε την πρόκλησή σου', name=other_db.nickname)
    return i18n.gettext(
      '{name} είπε όχι: {emoji} {reason}',
      name=other_db.nickname,
      emoji=emoji,
      reason=i18n.gettext(reason_text),
    )

  return render(
    user_db,
    'challenge',
    'challenge',
    subject=subject,
    challenge_db=challenge_db,
    other_db=other_db,
    together=len(together),
    last_played=together[0].date if together else None,
    emoji=emoji,
    reason_text=reason_text,
    expires=challenges.expires(challenge_db),
  )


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
  """Cron, every Monday: one private email to the admins (Config.feedback_email)
  when a tennis member has a birthday next week. Returns how many."""
  ensure_config()
  found = birthdays_ahead(today)
  if found and config.CONFIG_DB.feedback_email:
    deferred.defer(send_birthdays, [(day, user_db.key) for day, user_db in found])
  return len(found)


def send_birthdays(found):
  ensure_config()
  import admin_mail

  found = [(day, key.get()) for day, key in found]
  rendered = admin_mail.birthdays([(day, db) for day, db in found if db])
  if rendered:
    admin_mail.send(rendered)


###############################################################################
# Confirm your email (sent on request, so not gated by wants())
###############################################################################
def verify_email(user_db):
  return render(
    user_db,
    None,
    'verify',
    subject=lambda: i18n.gettext('Επιβεβαίωσε το email σου'),
  )


def send_verify(user_db):
  """The link that confirms the member's email, in their language."""
  subject, html, text = verify_email(user_db)
  task.send_mail_notification(
    subject,
    text,
    email.utils.formataddr((user_db.nickname or user_db.name, user_db.email)),
    brand_prefix=False,
    html=html,
  )


###############################################################################
# Welcome the founders (Admin home, control/founders.py)
###############################################################################
def can_invite(user_db):
  """A member who signed in needs a confirmed email, like every club email;
  a founder the admin added who hasn't signed in yet has the email the admin
  typed, so that one is used."""
  if not user_db or not user_db.active or not user_db.email:
    return False
  return bool(user_db.verified or not user_db.auth_ids)


def welcome_invitees(sender_key=None):
  """Founders only (Lipis), signed in yet or not, who haven't had the
  welcome yet, minus the admin sending it."""
  user_dbs = [
    db
    for db in model.User.query(model.User.founder == True)  # noqa: E712
    if db.key != sender_key and not db.welcomed and can_invite(db)
  ]
  return sorted(user_dbs, key=lambda db: (db.nickname or db.name or '').lower())


def queue_welcome(sender_key=None):
  """One welcome per founder, once each; returns how many go out."""
  if not config.CONFIG_DB.feedback_email:
    return 0
  user_dbs = welcome_invitees(sender_key)
  now = datetime.utcnow()
  for user_db in user_dbs:
    user_db.welcomed = now
    deferred.defer(founder_welcome, user_db.key)
  ndb.put_multi(user_dbs)
  return len(user_dbs)


def founder_welcome(user_key):
  ensure_config()
  user_db = user_key.get()
  if not can_invite(user_db):
    return
  subject, html, text = welcome_email(user_db)
  send(user_db, subject, html, text)


def welcome_email(user_db):
  """(subject, html, text) of the founders' welcome: we talked it over, the
  site is up, here's what's left for you. Whoever came up with the name gets
  a special one."""
  namer = bool(user_db.named_poures)

  def subject():
    brand = config.CONFIG_DB.brand_name
    if namer:
      return i18n.gettext('Το {brand} πήρε το όνομά του από σένα', brand=brand)
    return i18n.gettext('Καλώς ήρθες στο {brand}', brand=brand)

  return render(
    user_db,
    None,
    'welcome_founder',
    subject=subject,
    namer=namer,
    year=config.CONFIG_DB.founded_year,
    signed_in=bool(user_db.auth_ids) and not user_db.lost_sign_in,
    founders=founder_faces(),
  )


def founder_faces():
  """Every active founder, by username, for the row of photos in the email."""
  founder_dbs = [db for db in model.User.query(model.User.founder == True) if db.active]  # noqa: E712
  return sorted(founder_dbs, key=lambda db: db.username or '')


###############################################################################
# Welcome a new member to their clubs (Admin > Members > edit)
###############################################################################
# What the welcome says about each club: (emoji, page, what goes on there, the
# profile field it needs, what to do about it while that's empty). Greek source
# text with English in i18n.EN. Clubs with no page yet only say "coming soon".
CLUB_WELCOME = {
  clubs.TENNIS: (
    '🎾',
    '/',
    'Είσαι στη βαθμολογία με Elo. Γράφεις τους αγώνες σου, προκαλείς όποιον θέλεις και παίζεις στα Slam.',
    None,
    '',
  ),
  clubs.POKER: (
    '🃏',
    '/clubs/poker/',
    'Home games και τουρνουά, ζωντανά στο κινητό: θέσεις, μάρκες, ρολόι και ποιος κέρδισε.',
    None,
    '',
  ),
  clubs.CHESS: (
    '♟️',
    '/clubs/chess/',
    'Όλες οι παρτίδες μας στο chess.com, με δικό τους Elo.',
    'chess',
    'Γράψε στο προφίλ σου το όνομά σου στο chess.com, για να μπουν και οι δικές σου.',
  ),
  clubs.AGENTS: (
    '🤖',
    '/clubs/agents/',
    'Claude ή το δικό σου όπλο.',
    'weapon',
    'Γράψε το όπλο σου στο προφίλ σου.',
  ),
  clubs.MARATHON: (
    '🏃',
    '/clubs/marathon/',
    'Τα ρεκόρ μας στο τρέξιμο, σε κάθε απόσταση.',
    'garmin',
    'Βάλε το Garmin σου στο προφίλ σου, για να μπεις στην κατάταξη.',
  ),
  clubs.CYCLING: (
    '🚴',
    '/clubs/cycling/',
    'Τα ρεκόρ μας στο ποδήλατο.',
    'garmin',
    'Βάλε το Garmin σου στο προφίλ σου, για να μπεις στην κατάταξη.',
  ),
  clubs.WARCRAFT: (
    '⚔️',
    '/clubs/warcraft3/',
    'Εκεί που ξεκίνησαν όλα, το {year}.',
    'race',
    'Διάλεξε τη φυλή σου στο προφίλ σου.',
  ),
  'padel': ('🎾', None, '', None, ''),
  'beach-volley': ('🏐', None, '', None, ''),
  '3on3': ('🏀', None, '', None, ''),
}

# Why a member can't get the welcome now, for the admin (English).
WELCOME_BLOCKERS = {
  'mail_off': 'emails are off, set the admin email in Config',
  'founder': 'founders have their own welcome, on the Admin home',
  'sent': 'they already got it',
  'inactive': "they're not active",
  'no_email': 'they have no email',
  'unverified': "their email isn't confirmed",
  'prospect': "they're still a Prospect",
  'no_clubs': "they're not in a club yet",
}


def welcome_blocker(user_db):
  """The WELCOME_BLOCKERS key that stops the welcome, '' if it can go out."""
  checks = (
    ('mail_off', not config.CONFIG_DB.feedback_email),
    ('founder', user_db.founder),
    ('sent', user_db.club_welcomed),
    ('inactive', not user_db.active),
    ('no_email', not user_db.email),
    ('unverified', not user_db.verified),
    ('prospect', user_db.prospect),
    ('no_clubs', not user_db.club_tags_keys()),
  )
  return next((key for key, stops in checks if stops), '')


def queue_member_welcome(user_db):
  """The admin ticked "Send the welcome": it goes out once per member.
  Returns the WELCOME_BLOCKERS key if it can't, '' when it's on its way."""
  blocker = welcome_blocker(user_db)
  if not blocker:
    user_db.club_welcomed = datetime.utcnow()
    user_db.put()
    deferred.defer(member_welcome, user_db.key)
  return blocker


def member_welcome(user_key):
  ensure_config()
  user_db = user_key.get()
  if not user_db or not user_db.active or not user_db.email or not user_db.verified:
    logging.info('mail.skip kind=member_welcome user=%s', user_key.id())
    return
  subject, html, text = member_welcome_email(user_db)
  send(user_db, subject, html, text)


def member_welcome_email(user_db, club_keys=None):
  """(subject, html, text) of a new member's welcome: a part for each of their
  clubs, then the app and the notifications. club_keys: other clubs than
  theirs, for the previews."""
  keys = user_db.club_tags_keys() if club_keys is None else club_keys
  parts, asked = [], set()
  for key, _, name in clubs.all_clubs():
    if key not in keys:
      continue
    emoji, path, about, field, todo = CLUB_WELCOME[key]
    # Marathon and Cycling share the Garmin: ask for it once.
    ask = bool(field) and field not in asked and not getattr(user_db, field)
    if ask:
      asked.add(field)
    parts.append(
      dict(emoji=emoji, name=name, path=path, about=about, todo=todo if ask else ''),
    )
  return render(
    user_db,
    None,
    'welcome_member',
    subject=lambda: i18n.gettext('Καλώς ήρθες στο {brand}', brand=config.CONFIG_DB.brand_name),
    clubs=parts,
    signed_in=bool(user_db.auth_ids) and not user_db.lost_sign_in,
  )
