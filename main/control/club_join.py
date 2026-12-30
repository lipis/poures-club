"""At the door of a club, on the club's own page (Lipis, 2026-12-23 and 27).

One tap asks to get in, another takes it back, and both bring back the same page
(macro/club_join.html). Its captain opens (invites.py). For Marathon, Cycling and Trails a
Garmin profile is the key: whoever puts theirs in, on that page, is in at once. A locked
club (clubs.LOCKED) has no door: its page only says so.

Once they are in, Chess needs a chess.com username, and the clubs of the watches a Garmin
profile or a file in its place (watch.py): their pages ask for it right there, and it
can wait. Poker asks where they play online, and "nowhere" will do (poker_online.py).
The Agents are by invitation only (invite.py). Leaving a club is on the profile."""

from datetime import datetime

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import auth
import clubs
import garmin_club
import i18n
import invites
import meetings
import poker_online
import poker_store
import push
import util
import watches

from main import app
from .club import club_for
from .club import say_in
from .club_home import url_of
from .profile import check_chess
from .profile import check_garmin
from .profile import check_poker_username
from . import watch

# The field of the member each club can't do without.
NEEDS = {key: 'garmin' for key in clubs.GARMIN}
NEEDS[clubs.CHESS] = 'chess'


class ClubTapForm(flask_wtf.FlaskForm):
  pass  # only the CSRF token


def club_page(key):
  return flask.redirect(url_of(key))


def club_door(key):
  """The door of a club, for whoever is outside: how they stand (invites.stand()),
  whether it opens with the knock or takes a Garmin, and who opens it. Whoever hasn't
  signed in may well have a Garmin, and that opens the doors of its clubs."""
  me, now = auth.current_user_db() if auth.is_logged_in() else None, datetime.utcnow()
  stand = invites.stand(me, key, invites.of(me, key, now), now)
  waits = stand.how == 'waits'
  return {
    'how': stand.how,
    'again': stand.again and meetings.to_local(stand.again),
    'opens': stand.how == 'out' and (invites.opens(me, key) if me else key in clubs.GARMIN),
    'takes_garmin': takes_garmin(key, stand),
    'captain': invites.captain(key) if waits else None,
    'deaf': waits and not push.has_devices(me),
  }


def takes_garmin(key, stand):
  """Whether a Garmin is the key for somebody who stands there like this: not in a
  locked club, and not after the captain's no."""
  return key in clubs.GARMIN and not clubs.is_locked(key) and stand.how in ('out', 'waits')


@app.route('/clubs/<key>/join/', methods=['POST'])
@auth.login_required
def club_join(key):
  """They want in, or not any more (off)."""
  me, now = auth.current_user_db(), datetime.utcnow()
  if not club_for(key) or key in clubs.BY_INVITATION or key in poker_store.unheard_clubs(me):
    flask.abort(404)
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  if flask.request.form.get('off'):
    invites.walk_away(key, me, now)
  else:
    invite = invites.knock(key, me, now)
    if invite and invite.state == invites.IN:
      say_in([key])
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
  user_db, now = auth.current_user_db(), datetime.utcnow()
  stand = invites.stand(user_db, key, invites.of(user_db, key, now), now)
  if stand.how != 'in' and not takes_garmin(key, stand):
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
  before = user_db.garmin
  needed = {field: value}
  if field == 'chess':
    needed['chess_flag'] = user_db.chess_flag
  saved_db = save_need(user_db.key, **needed)
  if field == 'garmin':
    push.queue_garmin(saved_db, before)
    say_in(invites.bring_key(saved_db, now, club=key))
  flask.session['club-connect'] = {'key': key, 'done': True}
  return club_page(key)


@app.route('/clubs/poker/online/', methods=['POST'])
@auth.login_required
def club_poker_online():
  """Where they play online and their name there, or that they don't."""
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  user_db = auth.current_user_db()
  if clubs.POKER not in user_db.club_tags_keys():
    return club_page(clubs.POKER)
  site = flask.request.form.get('poker_site')
  typed = flask.request.form.get('poker_username') or ''
  username = poker_online.username_filter(typed)
  error = None
  if flask.request.form.get('nowhere'):
    site, username = poker_online.NOWHERE, ''
  elif site not in poker_online.KEYS or not username:
    error = i18n.gettext('Διάλεξε πού παίζεις και γράψε το όνομά σου.')
  else:
    error = check_poker_username(site, username, user_db)
  if error:
    flask.session['club-connect'] = {
      'key': clubs.POKER,
      'site': site,
      'value': typed[:200],
      'error': error,
    }
    return club_page(clubs.POKER)
  save_poker_online(user_db.key, site, username)
  flask.session['club-connect'] = {'key': clubs.POKER, 'done': site}
  return club_page(clubs.POKER)


@ndb.transactional()
def save_poker_online(user_key, site, username):
  user_db = user_key.get(use_cache=False)
  user_db.poker_site, user_db.poker_username = site, username
  user_db.put()


@ndb.transactional()
def save_need(user_key, **needed):
  user_db = user_key.get(use_cache=False)
  user_db.populate(**needed)
  if 'garmin' in needed:
    user_db.watch = watches.GARMIN
  user_db.put()
  return user_db


def garmin_step(user_db, club):
  """The state 'It's public now' was said for, on the page of this club: a new pull or
  another Garmin brings the button back."""
  return '%s %s %s' % (
    user_db.garmin,
    watch.ranks_of(club).missing(user_db.garmin),
    garmin_club.updated() or '',
  )


def garmin_told(user_db, club):
  return flask.session.get('garmin-told') == garmin_step(user_db, club)


@app.route('/clubs/garmin/public/', methods=['POST'])
@auth.login_required
def garmin_public():
  """'It's public now', on the notice about their Garmin: the admins hear, once
  for each pull."""
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  user_db = auth.current_user_db()
  key = next((key for key in clubs.GARMIN if key in user_db.club_tags_keys()), clubs.MARATHON)
  if flask.request.form.get('club') in clubs.GARMIN:
    key = flask.request.form['club']
  if watch.garmin_missing(user_db, key):
    step = garmin_step(user_db, key)
    if memcache.add('garmin-told-%s-%s' % (user_db.key.id(), step), 1, time=push.JOINED_QUIET):
      deferred.defer(push.garmin_opened, user_db.key)
    flask.session['garmin-told'] = step
  return club_page(key)


def connect_answer(key):
  """How the box on this club's page went a moment ago, once: {'done': True},
  or the value that was refused and the error. On the Poker page also the site
  (poker_online.py): 'done' is the one they said."""
  answer = flask.session.get('club-connect')
  if not answer or answer.get('key') != key:
    return {}
  return flask.session.pop('club-connect')


app.jinja_env.globals.update(
  club_tap_form=ClubTapForm,
  club_door=club_door,
  clubs_open=clubs.any_open,
  is_locked=clubs.is_locked,
  garmin_opens=clubs.garmin_opens,
  connect_answer=connect_answer,
  garmin_told=garmin_told,
)
