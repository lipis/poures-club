"""Phone notifications (Web Push) for challenges, matches and club meetings.

A member turns them on with one tap on /profile/ (control/push.py); each
phone or computer is a model.PushSubscription. Android and computers get them
in the browser; an iPhone gets them once the site is on its Home Screen
(iOS 16.4 and later). No app store and no outside service: the browsers'
own push services carry them, signed with the club's VAPID key pair, which is
made on the first use and kept in the Config.

When a notification reaches at least one of a member's devices, club_mail.py
skips the email about the same thing."""

import base64
from datetime import datetime
from datetime import timedelta
import contextlib
import hashlib
import json
import logging

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import clubs
import config
import i18n
import model

TTL = 24 * 3600  # a notification nobody got within a day is stale


def _b64(data):
  return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def make_keys():
  """(public, private) VAPID keys, base64url: the raw P-256 point and number."""
  from cryptography.hazmat.primitives import serialization
  from cryptography.hazmat.primitives.asymmetric import ec

  private = ec.generate_private_key(ec.SECP256R1())
  public = private.public_key().public_bytes(
    serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
  )
  return _b64(public), _b64(private.private_numbers().private_value.to_bytes(32, 'big'))


def public_key():
  """The key the browsers need to subscribe. Made and saved on the first call."""
  config_db = config.CONFIG_DB
  if not config_db.push_public_key or not config_db.push_private_key:
    config_db.push_public_key, config_db.push_private_key = make_keys()
    config_db.put()
  return config_db.push_public_key


def subscription_id(endpoint):
  return hashlib.sha256(endpoint.encode()).hexdigest()


def subscribe(user_db, data):
  """Saves a browser's PushSubscription JSON for user_db. None if it's bad."""
  try:
    endpoint = data['endpoint']
    p256dh, auth = data['keys']['p256dh'], data['keys']['auth']
  except KeyError, TypeError:
    return None
  if not isinstance(endpoint, str) or not endpoint.startswith('https://') or len(endpoint) > 1000:
    return None
  sub_db = model.PushSubscription(
    id=subscription_id(endpoint), user_key=user_db.key, endpoint=endpoint, p256dh=p256dh, auth=auth
  )
  sub_db.put()
  return sub_db


def unsubscribe(user_db, endpoint):
  sub_db = model.PushSubscription.get_by_id(subscription_id(endpoint or ''))
  if sub_db and sub_db.user_key == user_db.key:
    sub_db.key.delete()


def has_devices(user_db):
  return bool(
    user_db
    and model.PushSubscription.query(model.PushSubscription.user_key == user_db.key).get(
      keys_only=True
    )
  )


def send(user_db, title, body='', url='/', tag=''):
  """Sends to every device of user_db. True if at least one took it. Devices
  the push service says are gone (404/410) are deleted."""
  if not user_db or not user_db.active:
    return False
  sub_dbs = model.PushSubscription.of(user_db.key)
  if not sub_dbs:
    return False
  from pywebpush import WebPushException
  from pywebpush import webpush

  payload = json.dumps({'title': title, 'body': body, 'url': url, 'tag': tag})
  public_key()  # makes the keys if this is the very first notification
  delivered = False
  for sub_db in sub_dbs:
    try:
      webpush(
        {'endpoint': sub_db.endpoint, 'keys': {'p256dh': sub_db.p256dh, 'auth': sub_db.auth}},
        payload,
        vapid_private_key=config.CONFIG_DB.push_private_key,
        vapid_claims={'sub': config.CANONICAL_ROOT},
        ttl=TTL,
        headers={'Urgency': 'high'},
        timeout=10,
      )
      delivered = True
      logging.info('push.sent user=%s tag=%s', user_db.key.id(), tag)
    except WebPushException as error:
      status = error.response.status_code if error.response is not None else None
      if status in (404, 410):
        sub_db.key.delete()
        logging.info('push.gone user=%s status=%s', user_db.key.id(), status)
      else:
        logging.warning('push.failed user=%s status=%s error=%r', user_db.key.id(), status, error)
    except Exception as error:  # a push service that's down mustn't stop the email
      logging.warning('push.failed user=%s error=%r', user_db.key.id(), error)
  return delivered


@contextlib.contextmanager
def in_lang(user_db):
  """Texts and URLs for user_db, in their language, outside a request too."""
  from main import app

  with app.app_context(), app.test_request_context('/', base_url=config.CANONICAL_ROOT):
    flask.g.lang = user_db.lang if user_db.lang in i18n.LANGUAGES else i18n.DEFAULT
    yield


###############################################################################
# What gets sent
###############################################################################
def challenge(challenge_db, user_db, other_db):
  """The challenged player while it's open, the challenger once answered."""
  import challenges

  _ = i18n.gettext
  with in_lang(user_db):
    if challenge_db.status == 'open':
      title = _('{name} σε προκαλεί σε αγώνα', name=other_db.nickname)
      body = _('Πες ναι ή όχι.')
      url = flask.url_for('challenge_list')
    elif challenge_db.status == 'accepted':
      title = _('{name} δέχτηκε την πρόκλησή σου', name=other_db.nickname)
      body = _('Κανονίστε μέρα και γήπεδο.')
      url = flask.url_for('player_profile', username=other_db.username)
    else:
      emoji, reason = challenges.reason(challenge_db.reason)
      title = _(
        '{name} είπε όχι: {emoji} {reason}', name=other_db.nickname, emoji=emoji, reason=_(reason)
      )
      body = _('Την επόμενη φορά.')
      url = flask.url_for('challenge_list')
  return send(user_db, title, body, url, tag='challenge-%s' % challenge_db.key.id())


def new_captain_text(club_key, by_db):
  """(title, body, url) for the member who was just made a club's captain, in
  the current language."""
  _ = i18n.gettext
  name = next(name for key, _icon, name in clubs.CLUBS if key == club_key)
  return (
    _('Είσαι ο νέος αρχηγός: {club}', club=_(name)),
    _(
      'Η αρχηγία ήρθε σε σένα από: {name}. Από εδώ και πέρα εσύ βάζεις και βγάζεις μέλη.',
      name=by_db.nickname or by_db.name,
    ),
    flask.url_for('club_manage', key=club_key),
  )


def new_captain(user_db, club_key, by_db):
  with in_lang(user_db):
    title, body, url = new_captain_text(club_key, by_db)
  return send(user_db, title, body, url, tag='captain-%s' % club_key)


def match_logged(match_db, logger_db, user_db, opponent_db):
  """The opponent of whoever logged the match: the score and their Elo."""
  _ = i18n.gettext
  mine = user_db.key == match_db.player1_key
  my_sets = match_db.player1_sets if mine else match_db.player2_sets
  their_sets = match_db.player2_sets if mine else match_db.player1_sets
  elo_diff = match_db.elo1_diff if mine else match_db.elo2_diff
  with in_lang(user_db):
    title = _(
      '{logger} κατέγραψε τον αγώνα σας',
      logger=logger_db.nickname if logger_db else config.BRAND_NAME,
    )
    body = '%s %s-%s %s' % (user_db.nickname, my_sets, their_sets, opponent_db.nickname)
    if elo_diff:
      body += ' · Elo %s%s' % ('+' if elo_diff >= 0 else '', i18n.format_number(round(elo_diff, 1)))
    url = flask.url_for('match_view', match_id=match_db.key.id())
  return send(user_db, title, body, url, tag='match-%s' % match_db.key.id())


###############################################################################
# A match edited by a player or the admin: a notification only, no email.
# Deletions send nothing (Lipis).
###############################################################################
CHANGE_DELAY = 2 * 60  # time for the Elo of the day to be recalculated


def queue_match_changed(match_db, by_key):
  """The players who didn't make the change hear about it. A match edited
  within club_mail.MATCH_DELAY of being logged needs nothing: its "logged"
  notification hasn't gone out yet and shows how it ends up."""
  import club_mail

  if match_db.created and match_db.created > datetime.utcnow() - timedelta(
    seconds=club_mail.MATCH_DELAY
  ):
    return
  before = [match_db.player1_key, match_db.player2_key]
  deferred.defer(match_changed, match_db.key, by_key, before, _countdown=CHANGE_DELAY)


def match_changed(match_key, by_key, before):
  import club_mail

  club_mail.ensure_config()
  _ = i18n.gettext
  match_db = match_key.get()
  if not match_db:
    return  # deleted in the meantime
  # Players swapped out in the edit hear about it too.
  player_keys = {match_db.player1_key, match_db.player2_key, *before}
  user_dbs = [u for u in ndb.get_multi(list(player_keys | {by_key})) if u]
  names = {u.key: u.nickname or u.name for u in user_dbs}
  by_name = names.get(by_key) or config.BRAND_NAME
  for user_db in user_dbs:
    if user_db.key == by_key or user_db.key not in player_keys:
      continue
    mine = user_db.key != match_db.player2_key
    a_key, b_key = (
      (match_db.player1_key, match_db.player2_key)
      if mine
      else (match_db.player2_key, match_db.player1_key)
    )
    a_sets, b_sets = (
      (match_db.player1_sets, match_db.player2_sets)
      if mine
      else (match_db.player2_sets, match_db.player1_sets)
    )
    with in_lang(user_db):
      title = _('{name} άλλαξε τον αγώνα σας', name=by_name)
      body = '%s %s-%s %s · %s' % (
        names.get(a_key, ''),
        a_sets,
        b_sets,
        names.get(b_key, ''),
        i18n.format_date(match_db.date, 'short'),
      )
      url = flask.url_for('match_view', match_id=match_db.key.id())
    send(user_db, title, body, url, tag='match-%s' % match_db.key.id())


###############################################################################
# Every club match, to everyone with notifications on (one switch, Lipis)
###############################################################################
def queue_club_match(match_db):
  """A new match: after club_mail.MATCH_DELAY (typo fixes, Elo of the day),
  every active member with a device on hears about it, except its players
  (they get their own one from club_mail.match_logged)."""
  import club_mail

  deferred.defer(club_match, match_db.key, _countdown=club_mail.MATCH_DELAY)


def club_match(match_key):
  import club_mail

  club_mail.ensure_config()
  _ = i18n.gettext
  match_db = match_key.get()
  if not match_db:
    return
  keys = {
    s.user_key
    for s in model.PushSubscription.query().fetch(projection=[model.PushSubscription.user_key])
  }
  keys -= {match_db.player1_key, match_db.player2_key}
  fans = [u for u in ndb.get_multi(list(keys)) if u and u.active]
  if not fans:
    return
  player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
  if not player1_db or not player2_db:
    return
  # The winner first.
  winner_first = match_db.player1_sets >= match_db.player2_sets
  a, b = (player1_db, player2_db) if winner_first else (player2_db, player1_db)
  sets_a, sets_b = sorted([match_db.player1_sets, match_db.player2_sets], reverse=True)
  diff = (match_db.elo1_diff if winner_first else match_db.elo2_diff) or 0
  for user_db in fans:
    with in_lang(user_db):
      title = '%s %s-%s %s' % (a.nickname, sets_a, sets_b, b.nickname)
      body = i18n.format_date(match_db.date, 'short')
      if diff:
        body += ' · %s Elo %s%s' % (
          a.nickname,
          '+' if diff >= 0 else '',
          i18n.format_number(round(diff, 1)),
        )
      url = flask.url_for('match_view', match_id=match_db.key.id())
    send(user_db, title, body, url, tag='club-match-%s' % match_db.key.id())


###############################################################################
# A club's meetings (meetings.py), to the club's members only
###############################################################################
SOON = timedelta(hours=2)  # a meeting this close to its start is "about to begin"


def meeting_text(meeting_db, asker_db=None):
  """(title, body, url) about a club's coming meeting, in the language of
  the moment: somebody asked for it (asker_db), or it is about to begin."""
  import meetings

  _ = i18n.gettext
  local = meetings.to_local(meeting_db.starts_at)
  club_name = clubs.SECOND_NAMES.get(meeting_db.club) or dict(
    (key, name) for key, _icon, name in clubs.CLUBS
  ).get(meeting_db.club, '')
  when = _(
    '{day} στις {time}', day=i18n.format_date(local, 'weekday'), time=local.strftime('%H:%M')
  )
  if asker_db:
    title = _('{name} ζήτησε Meeting', name=asker_db.nickname or asker_db.name)
    body = '%s · %s' % (club_name, when)
    if meeting_db.topic:
      body += ' · %s' % meeting_db.topic
    body += '. ' + _('Είσαι μέσα;')
  else:
    title = _('{club} στις {time}', club=club_name, time=local.strftime('%H:%M'))
    body = meeting_db.topic or _('Το Meeting αρχίζει σε λίγο.')
  return title, body, flask.url_for('club_%s' % meeting_db.club) + '#meetings'


def queue_meeting_asked(meeting_db):
  """A member asked for the club's next meeting, so it is on: the other
  members hear about it."""
  deferred.defer(meeting_asked, meeting_db.key)


def meeting_asked(meeting_key):
  import meetings

  meeting_db = meeting_key.get()
  asker_db = meeting_db.user_key.get() if meeting_db and meeting_db.user_key else None
  if not asker_db:
    return 0
  sent = 0
  for user_db in meetings.members(meeting_db.club):
    if user_db.key == asker_db.key:
      continue
    with in_lang(user_db):
      title, body, url = meeting_text(meeting_db, asker_db)
    sent += bool(send(user_db, title, body, url, tag='meeting-%s' % meeting_db.key.id()))
  return sent


def meetings_soon(now=None):
  """Half an hour before a club's slot (cron.yaml): when its meeting is on,
  the members hear that it is about to begin. A slot nobody asked for stays
  quiet. Returns how many heard."""
  import meetings

  now = now or datetime.utcnow()
  sent = 0
  for club in meetings.CLUBS:
    start, meeting_db = meetings.next_up(club, now)
    if not meeting_db or not now <= start <= now + SOON:
      continue
    for user_db in meetings.members(club):
      with in_lang(user_db):
        title, body, url = meeting_text(meeting_db)
      sent += bool(send(user_db, title, body, url, tag='meeting-%s' % meeting_db.key.id()))
  return sent


###############################################################################
# A special poker night with no place yet: its host, on the day it is due
###############################################################################
def queue_poker_invite(night_db, user_id):
  deferred.defer(poker_invite, night_db.key, user_id)


def poker_invite(night_key, user_id):
  """An invitation only night: just this member hears, while it stands."""
  import poker_store

  _ = i18n.gettext
  night_db = night_key.get()
  user_db = model.User.get_by_id(user_id)
  if not night_db or not user_db or (night_db.invited or {}).get(str(user_id)) != 'asked':
    return False
  with in_lang(user_db):
    title = poker_store.name_text(night_db) or _('Βραδιά πόκερ')
    body = _('{when}. Έχεις πρόσκληση: έρχεσαι;', when=poker_store.when_text(night_db))
    url = flask.url_for('poker_night', ref=night_db.ref)
  return send(user_db, title, body, url, tag='poker-invite-%s' % night_db.ref)


def poker_places(today):
  import poker_store

  _ = i18n.gettext
  sent = 0
  for night_db in poker_store.places_due(today):
    host_db = night_db.user_key.get() if night_db.user_key else None
    if not host_db:
      continue
    with in_lang(host_db):
      title = poker_store.name_text(night_db)
      body = _('Πού παίζουμε; Σήμερα επιβεβαιώνεται το μέρος.')
      url = flask.url_for('poker_edit', ref=night_db.ref)
    sent += bool(send(host_db, title, body, url, tag='poker-place-%s' % night_db.ref))
  return sent


###############################################################################
# Their own year in review (my_year.py), once, at noon on Christmas Day
###############################################################################
def year_text(stats, year):
  """(title, body, url) for a member whose year is ready, in the language of
  the moment."""
  _ = i18n.gettext
  body = i18n.plural(stats['matches'], '1 αγώνας', '{n} αγώνες').format(n=stats['matches'])
  if stats['wins']:
    body += ', ' + i18n.plural(stats['wins'], '1 νίκη', '{n} νίκες').format(n=stats['wins'])
  return (
    _('Το {year} σου είναι έτοιμο', year=year),
    _('{numbers} και μια εικόνα για το Instagram.', numbers=body),
    flask.url_for('my_year', year=year),
  )


def year_ready(today=None):
  """Everyone who played this year and has a device on. Each year is told
  once, whatever happens to the job. No email. Returns how many heard."""
  import match_cache
  import my_year
  import review
  import slam_store

  today = today or slam_store.today()
  if not my_year.is_ready_day(today):
    return 0
  story = review.year_review(match_cache.rows(), today.year)
  if not story:
    return 0
  sent = 0
  for stats in story['players']:
    user_db = stats['player'].get()
    if not user_db or not user_db.active or (user_db.year_told or 0) >= today.year:
      continue
    if not has_devices(user_db):
      continue
    user_db.year_told = today.year
    user_db.put()
    with in_lang(user_db):
      title, body, url = year_text(stats, today.year)
    sent += bool(send(user_db, title, body, url, tag='year-%d' % today.year))
  return sent


###############################################################################
# Ideas for changing the poker rules (rule_changes.py)
###############################################################################
def queue_rule_change(change_db, what):
  """what: 'new' tells the founders and the admins; 'answered' (a founder's
  first comment) and 'decided' tell the member whose idea it is."""
  deferred.defer(rule_change, change_db.key, what)


def rule_change_text(change_db, what, author_db):
  """(title, body, url), in the language of the moment."""
  _ = i18n.gettext
  url = flask.url_for('rules_poker') + '#changes'
  if what == 'new':
    title = _(
      '{name} προτείνει αλλαγή στους κανόνες πόκερ', name=author_db.nickname or author_db.name
    )
  elif what == 'answered':
    title = _('Ένας ιδρυτής απάντησε στην πρότασή σου')
  elif change_db.status == 'accepted':
    title = _('Η πρότασή σου για τους κανόνες εγκρίθηκε')
  else:
    title = _('Η πρότασή σου για τους κανόνες δεν πέρασε')
  return title, change_db.text, url


def rule_change(change_key, what):
  """Returns how many heard."""
  import club_mail

  club_mail.ensure_config()
  change_db = change_key.get()
  author_db = change_db.user_key.get() if change_db else None
  if not author_db:
    return 0
  if what == 'new':
    found = {}
    for query in (model.User.founder == True, model.User.admin == True):  # noqa: E712
      found.update((db.key, db) for db in model.User.query(query))
    found.pop(author_db.key, None)
    user_dbs = list(found.values())
  else:
    user_dbs = [author_db]
  sent = 0
  for user_db in user_dbs:
    with in_lang(user_db):
      title, body, url = rule_change_text(change_db, what, author_db)
    sent += bool(send(user_db, title, body, url, tag='rule-change-%s' % change_db.key.id()))
  return sent


###############################################################################
# To the admins: someone joined, next week's birthdays. In English,
# like the admin pages, and never an email (Lipis): whoever has no device on
# finds the same things on the Admin home.
###############################################################################
def queue_admins(title, body, url, tag):
  deferred.defer(to_admins, title, body, url, tag)


def to_admins(title, body, url, tag):
  """Returns how many admins heard."""
  import club_mail

  club_mail.ensure_config()
  admin_dbs = model.User.query(model.User.admin == True).fetch()  # noqa: E712
  return sum(send(user_db, title, body, url, tag=tag) for user_db in admin_dbs)


def test(user_db):
  """Right after turning them on, so the member sees that it works."""
  _ = i18n.gettext
  with in_lang(user_db):
    title = _('Οι ειδοποιήσεις άνοιξαν')
    body = _('Θα μαθαίνεις εδώ για προκλήσεις και αγώνες, αντί για email.')
    url = flask.url_for('profile')
  return send(user_db, title, body, url, tag='push-on')
