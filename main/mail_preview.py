"""Admin > Emails: every email the site sends, rendered with real club data
in the chosen language, without sending anything or saving anything."""

from datetime import date
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import club_mail
import clubs
import config
import i18n
import match_cache
import model


def _players():
  ranked = model.User.ranked(20)
  return ranked or model.User.players()[:20]


# The groups on the left of Admin > Emails, in order.
GROUPS = ('Tennis', 'Members', 'Welcome by club', 'Admin')


def _club(key, title, when, to_db, rendered, note='', group='Tennis'):
  subject, html, text = rendered
  return dict(
    key=key,
    group=group,
    title=title,
    when=when,
    note=note,
    subject=subject,
    html=html,
    text=text,
    to='%s <%s>' % (to_db.nickname or to_db.name, to_db.email or 'no email'),
  )


def _admin(key, title, when, rendered):
  subject, html, text = rendered
  return dict(
    key=key,
    group='Admin',
    title=title,
    when=when,
    note='',
    subject=subject,
    html=html,
    text=text,
    to=config.CONFIG_DB.feedback_email or '(feedback email not set)',
  )


def previews(viewer_db, lang):
  """[dict(key, group, title, when, to, subject, html, text)] in lang."""
  club_mail.ensure_config()
  club_mail._preview_lang = lang
  try:
    return _previews(viewer_db)
  finally:
    club_mail._preview_lang = None


def _previews(viewer_db):
  players = _players()
  me = viewer_db if viewer_db.is_player else (players[0] if players else viewer_db)
  other = next((p for p in players if p.key != me.key), me)
  out = []

  # A match logged with you in it: the latest match one of its players logged.
  match_db = next(
    (m for m in reversed(match_cache.matches()) if m.user_key in (m.player1_key, m.player2_key)),
    None,
  )
  if match_db:
    logger_key = match_db.user_key
    to_key = match_db.player2_key if logger_key == match_db.player1_key else match_db.player1_key
    logger_db, to_db = ndb.get_multi([logger_key, to_key])
    out.append(
      _club(
        'match',
        'Match logged',
        '10 minutes after a player logs a match, to the opponent',
        to_db,
        club_mail.match_logged_email(match_db, logger_db, to_db, logger_db),
        note='The latest match a player logged.',
      )
    )

  # The ranking every two weeks.
  start, end = club_mail.week_dates()
  out.append(
    _club(
      'weekly',
      'Ranking every two weeks',
      "Every other Monday 09:00, to active players who didn't play in the two weeks",
      me,
      club_mail.weekly_email(me, start, end),
      note='The two weeks that just ended, as %s would see it.' % (me.nickname or me.name),
    )
  )

  # Challenges: new, accepted, declined.
  import challenges

  now = datetime.utcnow()
  for status, title, when, reason in (
    ('open', 'Challenge received', 'When someone challenges you', ''),
    ('accepted', 'Challenge accepted', 'When your challenge is accepted', ''),
    (
      'declined',
      'Challenge declined',
      'When your challenge is declined, with the reason',
      challenges.REASON_KEYS[0],
    ),
  ):
    challenge_db = model.Challenge(
      challenger_key=other.key,
      challenged_key=me.key,
      status=status,
      reason=reason,
      created=now - timedelta(hours=3),
      answered=now if status != 'open' else None,
    )
    to_db, from_db = (me, other) if status == 'open' else (other, me)
    out.append(
      _club(
        'challenge-' + status,
        title,
        when,
        to_db,
        club_mail.challenge_email(challenge_db, to_db, from_db),
      )
    )

  # Slam: draw, opponents, drop-outs, results, settling up.
  import slam_notify

  out.append(
    _club(
      'slam',
      'Slam',
      'Draw, opponents, drop-outs, results and settling up, when no phone took the notification',
      me,
      slam_notify.sample_email(me, other, club_mail._preview_lang),
      note='Every Slam email looks like this one: the notification as a card.',
    )
  )

  # Confirm your email (the token is never saved).
  token = me.token
  me.token = 'preview'
  try:
    out.append(
      _club(
        'verify',
        'Confirm your email',
        'When a member taps "Send me the link" or changes their email',
        me,
        club_mail.verify_email(me),
        group='Members',
      )
    )
  finally:
    me.token = token

  # The founders' welcome (Admin home), and the special one for the member
  # who came up with the name.
  founder_db = next((p for p in players if p.founder and not p.named_poures), me)
  out.append(
    _club(
      'founder-welcome',
      'Welcome the founders',
      'When the admin sends it from the Admin home, once per founder',
      founder_db,
      club_mail.welcome_email(founder_db),
      group='Members',
    )
  )
  namer_db = model.User.query(model.User.named_poures == True).get() or other  # noqa: E712
  named = namer_db.named_poures
  namer_db.named_poures = True
  try:
    out.append(
      _club(
        'founder-welcome-name',
        'Welcome, to the Godfather',
        'Same time, instead of the one above',
        namer_db,
        club_mail.welcome_email(namer_db),
        group='Members',
      )
    )
  finally:
    namer_db.named_poures = named

  # A new member's welcome, one per club, to someone who is in it.
  member_dbs = [db for db in model.User.query().fetch() if db.active and not db.founder]
  for club_key, _, name in clubs.all_clubs():
    member_db = next((db for db in member_dbs if club_key in db.club_tags_keys()), me)
    out.append(
      _club(
        'welcome-' + club_key,
        'Welcome to ' + i18n.EN.get(name, name),
        'When the admin ticks "Send the welcome" on a member, once each',
        member_db,
        club_mail.member_welcome_email(member_db, [club_key]),
        note='A member in more clubs gets one email with all of them.',
        group='Welcome by club',
      )
    )

  # Emails to the admins (Config.feedback_email), in English.
  import admin_mail

  out.append(
    _admin(
      'feedback',
      'Feedback',
      'When someone sends the feedback form',
      admin_mail.feedback(
        'Τα γήπεδα στο Σέιχ Σου είναι κλειστά αυτή την εβδομάδα. Παίζουμε Πέμπτη στο Πανόραμα;',
        other.email or 'someone@example.com',
        other,
      ),
    )
  )
  out.append(
    _admin(
      'signup',
      'New member',
      'When someone signs up (if enabled in Config)',
      admin_mail.signup(viewer_db),
    )
  )
  import types

  today = date.today()
  found = [
    (
      today + timedelta(9 + i),
      types.SimpleNamespace(
        nickname=p.nickname,
        name=p.name,
        birthday=p.birthday
        or date(1984 - i, (today + timedelta(9 + i)).month, (today + timedelta(9 + i)).day),
      ),
    )
    for i, p in enumerate(players[:2] or [viewer_db])
  ]
  out.append(
    _admin(
      'birthdays',
      'Birthdays next week',
      'Mondays, when a tennis member has a birthday the week after',
      admin_mail.birthdays(found),
    )
  )
  out.append(
    _admin('test', 'Test email', 'Admin > Config > Send a test email', admin_mail.test(viewer_db))
  )
  return sorted(out, key=lambda p: GROUPS.index(p['group']))
