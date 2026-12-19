# coding: utf-8
"""Admin > Emails: every email the site sends, rendered with real club data
in the chosen language, without sending anything or saving anything."""

from datetime import date
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import club_mail
import config
import match_cache
import model
import task


def _players():
  ranked = model.User.query(ndb.AND(
    model.User.permissions == 'player', model.User.rank < config.MAX_PLAYERS,
  )).order(model.User.rank).fetch(20)
  return ranked or model.User.query(model.User.permissions == 'player').fetch(20)


def _club(key, title, when, to_db, rendered, note=''):
  subject, html, text = rendered
  return dict(
    key=key, title=title, when=when, note=note, subject=subject, html=html, text=text,
    to='%s <%s>' % (to_db.nickname or to_db.name, to_db.email or 'no email'),
  )


def _admin(key, title, when, subject, body):
  brand = config.CONFIG_DB.brand_name
  return dict(
    key=key, title=title, when=when, note='', subject=' '.join(('[%s] %s' % (brand, subject)).split()),
    html=None, text=body, to=config.CONFIG_DB.feedback_email or '(feedback email not set)',
  )


def previews(viewer_db, lang):
  """[dict(key, title, when, to, subject, html, text)] in lang."""
  club_mail.ensure_config()
  club_mail._preview_lang = lang
  try:
    return _previews(viewer_db)
  finally:
    club_mail._preview_lang = None


def _previews(viewer_db):
  players = _players()
  me = viewer_db if 'player' in viewer_db.permissions else (players[0] if players else viewer_db)
  other = next((p for p in players if p.key != me.key), me)
  out = []

  # A match logged with you in it: the latest match one of its players logged.
  match_db = next((m for m in reversed(match_cache.matches())
                   if m.user_key in (m.player1_key, m.player2_key)), None)
  if match_db:
    logger_key = match_db.user_key
    to_key = match_db.player2_key if logger_key == match_db.player1_key else match_db.player1_key
    logger_db, to_db = ndb.get_multi([logger_key, to_key])
    out.append(_club(
      'match', 'Match logged', '10 minutes after a player logs a match, to the opponent',
      to_db, club_mail.match_logged_email(match_db, logger_db, to_db, logger_db),
      note='The latest match a player logged.'))

  # The ranking every two weeks.
  start, end = club_mail.week_dates()
  out.append(_club(
    'weekly', 'Ranking every two weeks',
    'Every other Monday 09:00, to active players who didn\'t play in the two weeks',
    me, club_mail.weekly_email(me, start, end),
    note='The two weeks that just ended, as %s would see it.' % (me.nickname or me.name)))

  # Challenges: new, accepted, declined.
  import challenges
  now = datetime.utcnow()
  for status, title, when, reason in (
    ('open', 'Challenge received', 'When someone challenges you', ''),
    ('accepted', 'Challenge accepted', 'When your challenge is accepted', ''),
    ('declined', 'Challenge declined', 'When your challenge is declined, with the reason', challenges.REASON_KEYS[0]),
  ):
    challenge_db = model.Challenge(
      challenger_key=other.key, challenged_key=me.key, status=status, reason=reason,
      created=now - timedelta(hours=3), answered=now if status != 'open' else None)
    to_db, from_db = (me, other) if status == 'open' else (other, me)
    out.append(_club('challenge-' + status, title, when, to_db,
                     club_mail.challenge_email(challenge_db, to_db, from_db)))

  # Confirm your email (the token is never saved).
  token = me.token
  me.token = 'preview'
  try:
    out.append(_club('verify', 'Confirm your email', 'When a member taps "Send me the link" or changes their email',
                     me, club_mail.verify_email(me)))
  finally:
    me.token = token

  # Invite to the chess club (Admin > Invite chess players), in the language shown.
  import chess_club
  import i18n
  import importlib
  history = importlib.import_module('control.history')
  handle, name = (chess_club.invitees(history.chess_members()) or chess_club.PLAYERS)[0]
  guest_db = model.User(name=handle, nickname='', email='their.email@example.com',
                        lang=club_mail._preview_lang or i18n.DEFAULT)
  out.append(_club('chess-invite', 'Chess invite', 'When an admin sends invites from Admin > Invite chess players',
                   guest_db, club_mail.chess_invite_email(guest_db, handle, name),
                   note='To %s, the first on the chess.com list not in the chess club yet.' % handle))

  # Plain-text emails to the admins (Config.feedback_email).
  out.append(_admin('feedback', 'Feedback', 'When someone sends the feedback form',
                    'Τα γήπεδα στο Σέιχ Σου είναι...',
                    'Τα γήπεδα στο Σέιχ Σου είναι κλειστά αυτή την εβδομάδα.\n\nsomeone@example.com'))
  out.append(_admin('new-user', 'New member', 'When someone signs up (if enabled in Config)',
                    'New user: %s' % viewer_db.name, task.new_user_body(viewer_db)))
  today = date.today()
  found = [(today + timedelta(9 + i), p) for i, p in enumerate(players[:2]) if p.birthday] or \
          [(today + timedelta(9), viewer_db)]
  subject, body = club_mail.birthdays_text(found) if all(p.birthday for _, p in found) else (
    'Birthdays next week: %s' % viewer_db.nickname,
    'Birthdays next week. Time to arrange a few birthday sets!\n\n- %s: %s (%s), turns ...\n\n'
    'Private: only admins get this email.' % (
      (today + timedelta(9)).strftime('%a %d %b'), viewer_db.name, viewer_db.nickname))
  out.append(_admin('birthdays', 'Birthdays next week', 'Mondays, when a tennis member has a birthday the week after',
                    subject, body))
  out.append(_admin('test', 'Test email', 'Admin > Config > Send a test email', 'Test email', task.test_body()))
  return out
