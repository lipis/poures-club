# coding: utf-8
"""Welcoming the founders (Lipis, 2026-12-19).

For the very first admin of a brand-new club: the site is set up (name,
founding date and the rest are in Admin > Config), only the people are
missing. The admin adds the members as usual (Admin > Users) and tags the
founders; on the Admin home page they send them one welcome email each: it
was talked over in private, here's the crew's story, and here are the final touches left (sign in, mobile).
Whoever came up with the name gets a special one. The email's button goes to
History (?welcome=1; Lipis: invite founders for the history, not
tennis), where a card (also on the homepage) lists what's left and shows a
one-time welcome once it's done.
Founders are not admins: they're the crew.
"""

from datetime import datetime
import importlib

import flask
import flask_wtf

import auth
import club_mail
import config
import model

from main import app


###############################################################################
# The homepage card: the founders' final touches
###############################################################################
@app.route('/start/')
def founder_start():
  """Old link from the first welcome emails: the card lives on the homepage."""
  return flask.redirect(flask.url_for('history', welcome=1))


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
  count = club_mail.queue_welcome(auth.current_user_key())
  flask.flash('Welcome email on its way to %d %s.' % (count, 'founder' if count == 1 else 'founders'),
              category='success')
  return flask.redirect(flask.url_for('admin') + '#founders')
