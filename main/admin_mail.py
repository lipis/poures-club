# coding: utf-8
"""Emails only the admins get (Config.feedback_email): feedback, new member,
email conflict, birthdays and the test email. Nerdy but modern: a clean card
with key/value facts in monospace, the payload in a dark code block and
deep links into Admin. Always in English, like the admin pages."""

import platform
import uuid
from datetime import datetime

import flask

import config
import task

try:
  from zoneinfo import ZoneInfo
  ATHENS = ZoneInfo('Europe/Athens')
except Exception:  # no tz database: show UTC only
  ATHENS = None


def event_id():
  return uuid.uuid4().hex[:8]


def now_fields():
  now = datetime.utcnow().replace(microsecond=0)
  fields = [('ts', now.isoformat() + 'Z')]
  if ATHENS:
    local = now.replace(tzinfo=ZoneInfo('UTC')).astimezone(ATHENS)
    fields.append(('ts_athens', local.strftime('%a %d %b %H:%M %Z')))
  return fields


def request_fields():
  """Where a request came from, captured while it's still there."""
  if not flask.has_request_context():
    return []
  request = flask.request
  headers = request.headers
  ip = headers.get('X-Forwarded-For', request.remote_addr or '').split(',')[0].strip()
  place = ', '.join(x for x in (headers.get('X-Appengine-City', '').title(), headers.get('X-Appengine-Country', '')) if x and x != 'ZZ')
  fields = [
    ('ip', ip),
    ('geo', place),
    ('ua', headers.get('User-Agent', '')[:160]),
    ('lang', request.cookies.get('lang') or request.accept_languages.best or ''),
    ('referer', headers.get('Referer', '')),
    ('route', '%s %s' % (request.method, request.path)),
  ]
  return [(k, v) for k, v in fields if v]


def app_fields():
  return [
    ('app', config.APPLICATION_ID),
    ('version', config.CURRENT_VERSION_ID),
    ('runtime', 'python %s' % platform.python_version()),
  ]


def user_fields(user_db, prefix='user'):
  if not user_db or not user_db.key:
    return [(prefix, 'anonymous')]
  return [
    (prefix, '%s (@%s)' % (user_db.name, user_db.username)),
    ('%s.id' % prefix, str(user_db.key.id())),
    ('%s.email' % prefix, '%s%s' % (user_db.email or 'none', ' ✓' if user_db.verified else ' (unverified)')),
    ('%s.auth' % prefix, ', '.join(a.split('_')[0] for a in user_db.auth_ids) or 'none'),
    ('%s.roles' % prefix, ', '.join(
      [r for r in ('admin',) if user_db.admin] + list(user_db.permissions or [])) or 'member'),
  ]


def render(kind, subject, fields, payload=None, rows=None, links=(), note=''):
  """(subject, html, text). kind is a short tag: feedback, signup, ..."""
  from main import app
  fields = [(k, v) for k, v in fields if v not in (None, '')]
  subject = '[%s] %s: %s' % (config.CONFIG_DB.brand_name, kind, subject)
  subject = ' '.join(subject.split())
  context = dict(
    kind=kind, subject=subject, fields=fields, payload=payload, rows=rows,
    note=note, brand=config.CONFIG_DB.brand_name, root=config.CANONICAL_ROOT,
    key_width=max([len(k) for k, _ in fields] + [4]),
    col_widths=[max(len(r[i]) for r in rows) for i in range(len(rows[0]))] if rows else [],
  )
  with app.app_context(), app.test_request_context('/', base_url=config.CANONICAL_ROOT):
    flask.g.lang = 'en'
    context['links'] = [
      (label, target if isinstance(target, str) else flask.url_for(target[0], _external=True, **target[1]))
      for label, target in links]
    html = flask.render_template('mail/admin.html', **context)
    text = flask.render_template('mail/admin.txt', **context)
  return subject, html, text


def link(endpoint, **values):
  """A link into the site, resolved on the public address in render()."""
  return (endpoint, values)


def send(rendered, **kwargs):
  subject, html, text = rendered
  task.send_mail_notification(subject, text, brand_prefix=False, html=html, **kwargs)


###############################################################################
# The emails
###############################################################################
def feedback(message, reply_to, user_db, extra_fields=None):
  first = ' '.join(message.split())
  first = first if len(first) <= 48 else first[:48].strip() + '…'
  fields = [('event', 'feedback#%s' % event_id())] + now_fields() + [('reply_to', reply_to or 'none')]
  fields += user_fields(user_db) + (extra_fields if extra_fields is not None else request_fields()) + app_fields()
  links = [('reply', 'mailto:%s' % reply_to)] if reply_to else []
  if user_db and user_db.key:
    links.append(('admin/user/%d' % user_db.key.id(), link('user_update', user_id=user_db.key.id())))
  return render('feedback', first, fields, payload=message, links=links)


def signup(user_db, extra_fields=None):
  fields = [('event', 'signup#%s' % event_id())] + now_fields() + user_fields(user_db)
  fields += [('created', user_db.created.replace(microsecond=0).isoformat() + 'Z' if user_db.created else '')]
  fields += (extra_fields if extra_fields is not None else request_fields()) + app_fields()
  links = [
    ('admin/user/%d' % user_db.key.id(), link('user_update', user_id=user_db.key.id())),
    ('admin/users?order=-created', link('user_list', order='-created')),
  ]
  return render('signup', '%s joined' % user_db.name, fields, links=links,
                note='Not on the ranking yet: tick "player" (or Make player on the dashboard) when they want to play.')


def conflict(email, extra_fields=None):
  fields = [('event', 'conflict#%s' % event_id())] + now_fields() + [('email', email)]
  fields += (extra_fields if extra_fields is not None else request_fields()) + app_fields()
  return render('conflict', '2+ accounts share %s' % email, fields,
                links=[('admin/users?email=%s' % email, link('user_list', email=email))],
                note='More than one verified account has this email. Merge them in Admin > Users.')


def birthdays(found):
  if not found:
    return None
  rows = [[day.strftime('%a %d %b'), user_db.nickname, user_db.name, str(day.year - user_db.birthday.year)]
          for day, user_db in found]
  fields = [('event', 'cron.birthdays#%s' % event_id())] + now_fields() + [('count', str(len(rows)))] + app_fields()
  return render('birthdays', 'next week: %s' % ', '.join(r[1] for r in rows), fields,
                rows=[['day', 'nick', 'name', 'turns']] + rows,
                links=[('admin', link('admin'))],
                note='Private: only admins get this. Time to arrange a few birthday sets.')


def test(user_db=None):
  fields = [('event', 'test#%s' % event_id())] + now_fields() + [
    ('from', task.mail_sender()),
    ('to', config.CONFIG_DB.feedback_email),
    ('via', 'App Engine Mail API (bundled services)'),
  ] + (user_fields(user_db, 'sent_by') if user_db else []) + app_fields()
  return render('test', 'it works', fields, payload='200 OK\nIf you can read this, emails work.',
                links=[('admin/config', link('admin_config')), ('admin/emails', link('admin_emails'))])
