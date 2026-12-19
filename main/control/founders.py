# coding: utf-8
"""Welcoming the founders (Lipis, 2026-12-19).

For the very first admin of a brand-new club: the site is set up (name,
founding date and the rest are in Admin > Config), only the people are
missing. On the Admin home page the admin adds the founders by email, one per
line, and sends them one welcome email each: it was talked over in private,
here's what the site is, and here are the final touches left (sign in, mobile).
Whoever came up with the name gets a special one. The email's button goes to
the homepage (?welcome=1), where a card lists what's left and shows a
one-time welcome once it's done.
Founders are not admins: they're the crew.
"""

from datetime import datetime
import importlib
import re

import flask
import flask_wtf
import unidecode

import auth
import club_mail
import clubs
import config
import model
import util

from main import app


###############################################################################
# The homepage card: the founders' final touches
###############################################################################
@app.route('/start/')
def founder_start():
  """Old link from the first welcome emails: the card lives on the homepage."""
  return flask.redirect(flask.url_for('welcome', welcome=1))


def founder_landing():
  """Which founders' card the homepage shows, from the person's flags, or None.

  - 'signin': a visitor who came from the welcome email (?welcome=1).
  - 'steps': a founder who got the email (or came from it) and has no mobile
    yet: sign in is done, add the mobile right there.
  - 'welcome': all done, shown once (User.welcome_seen); the member who came
    up with the name gets their own words.
  """
  from_mail = bool(flask.request.args.get('welcome'))
  if not auth.is_logged_in():
    return {'mode': 'signin', 'me': None} if from_mail else None
  me = auth.current_user_db()
  if not me.founder or not (me.welcomed or from_mail) or me.welcome_seen:
    return None
  if not me.phone:
    return {
      'mode': 'steps',
      'me': me,
      'phone_form': importlib.import_module('control.photo').PhoneForm(),
    }
  me.welcome_seen = datetime.utcnow()
  me.put()
  return {'mode': 'welcome', 'me': me}


app.jinja_env.globals['founder_landing'] = founder_landing


###############################################################################
# Admin home: "Welcome the founders"
###############################################################################
class FoundersForm(flask_wtf.FlaskForm):
  pass


def onboard(emails):
  """Founders the admin pastes in, one email per line. A member with that
  email becomes a founder; anyone else gets a founder account ready for them
  (no sign-in yet), which their first sign-in with a provider that confirms
  the same email lands in. The emails also join Config.founder_emails.
  Returns how many accounts were made."""
  emails = clubs.founder_emails(emails)
  made = 0
  for email in emails:
    user_db = model.User.query(model.User.email == email).get()
    if user_db:
      if not user_db.founder:
        user_db.founder = True
        user_db.prospect = False
        user_db.put()
      continue
    local = email.split('@')[0]
    base = re.sub(r'[\W_]+', '.', unidecode.unidecode(local.lower())).strip('.') or 'founder'
    if base.isdigit():
      base = 'player.' + base
    username, n = base, 1
    while not model.User.is_username_available(username):
      username = '%s%d' % (base, n)
      n += 1
    name = re.sub(r'[._-]+', ' ', local).strip().title() or username
    model.User(
      name=name, nickname=name, email=email, username=username, auth_ids=[],
      verified=True, active=True, founder=True, prospect=False, token=util.uuid(),
      elo=float(config.CONFIG_DB.elo),
    ).put()
    made += 1
  if emails:
    config_db = model.Config.get_master_db()
    listed = clubs.founder_emails('\n'.join(list(config_db.founder_emails or []) + emails))
    if listed != list(config_db.founder_emails or []):
      config_db.founder_emails = listed
      config_db.put()
      config.CONFIG_DB.founder_emails = listed
  return made


def founders_card():
  """What the Admin home card needs."""
  founder_dbs = sorted(
    [db for db in model.User.query(model.User.founder == True) if db.active],  # noqa: E712
    key=lambda db: (db.nickname or db.name or '').lower())
  return dict(
    founders=founder_dbs,
    to_send=club_mail.welcome_invitees(auth.current_user_key()),
    form=FoundersForm(),
  )


app.jinja_env.globals['founders_card'] = founders_card


@app.route('/admin/founders/', methods=['POST'])
@auth.admin_required
def admin_founders():
  if not FoundersForm().validate_on_submit():
    flask.abort(400)
  made = onboard(flask.request.form.get('emails', ''))
  if made:
    flask.flash('%d founder %s ready for them.' % (made, 'account' if made == 1 else 'accounts'), category='info')
  if flask.request.form.get('action') == 'send':
    count = club_mail.queue_welcome(auth.current_user_key())
    flask.flash('Welcome email on its way to %d %s.' % (count, 'founder' if count == 1 else 'founders'),
                category='success')
  return flask.redirect(flask.url_for('admin') + '#founders')
