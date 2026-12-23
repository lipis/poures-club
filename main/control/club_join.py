"""Joining a club with one tap, on the club's own page (Lipis, 2026-12-23).

The join button (macro/club_join.html) puts the member in and brings back the
same page. Chess needs a chess.com username, Marathon and Cycling a Garmin
profile: their pages ask for it right there, and it can wait. Tennis is the
ranking, so its captain or the admin adds people. Leaving a club is on the
profile."""

import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
import clubs
import garmin_club
import i18n
import push
import util

from main import app
from .club import club_for
from .club_home import ENDPOINTS
from .profile import check_chess
from .profile import check_garmin

# The field of the member each club can't do without.
NEEDS = {key: 'garmin' for key in clubs.GARMIN}
NEEDS[clubs.CHESS] = 'chess'


class ClubTapForm(flask_wtf.FlaskForm):
  pass  # only the CSRF token


def club_page(key):
  return flask.redirect(flask.url_for(ENDPOINTS.get(key, 'clubs')))


@ndb.transactional()
def put_in(user_key, key):
  """Puts the member in the club; returns (member, their clubs before)."""
  user_db = user_key.get(use_cache=False)
  was_in = user_db.club_tags_keys()
  if key not in was_in:
    user_db.clubs = clubs.clean(list(user_db.clubs) + [key], owns=user_db.owns)
    user_db.put()
  return user_db, was_in


@app.route('/clubs/<key>/join/', methods=['POST'])
@auth.login_required
def club_join(key):
  club = club_for(key)
  if not club or key == clubs.TENNIS:
    flask.abort(404)
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  user_db, was_in = put_in(auth.current_user_key(), key)
  if key not in was_in:
    push.queue_joined(user_db, was_in)
    flask.flash(
      i18n.gettext('Είσαι μέσα στο club {club}.', club=i18n.gettext(club[2])), category='success'
    )
  return club_page(key)


@app.route('/clubs/<key>/connect/', methods=['POST'])
@auth.login_required
def club_connect(key):
  """The chess.com username or the Garmin profile, typed on the club's page."""
  field = NEEDS.get(key)
  if not field:
    flask.abort(404)
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  user_db = auth.current_user_db()
  if key not in user_db.club_tags_keys():
    return club_page(key)
  typed = flask.request.form.get('value') or ''
  if field == 'chess':
    value, error = check_chess(util.chess_filter(typed), user_db)
  else:
    value = garmin_club.id_filter(typed)
    error = check_garmin(value, user_db)
  if not value:
    error = i18n.gettext('Γράψε το πρώτα.')
  if error:
    # The page comes back with what they typed and what is wrong with it.
    flask.session['club-connect'] = {'key': key, 'value': typed[:200], 'error': error}
    return club_page(key)
  save_need(user_db.key, field, value)
  flask.session['club-connect'] = {'key': key, 'done': True}
  return club_page(key)


@ndb.transactional()
def save_need(user_key, field, value):
  user_db = user_key.get(use_cache=False)
  setattr(user_db, field, value)
  user_db.put()


def connect_answer(key):
  """How the box on this club's page went a moment ago, once: {'done': True},
  or the value that was refused and the error."""
  answer = flask.session.get('club-connect')
  if not answer or answer.get('key') != key:
    return {}
  return flask.session.pop('club-connect')


app.jinja_env.globals.update(club_tap_form=ClubTapForm, connect_answer=connect_answer)
