"""At the door of a club, on the club's own page and in the lobby (Lipis, 2026-12-23, 27
and 30).

One tap asks to get in, another takes it back, and both bring back the same page
(macro/club_join.html). Its captain opens (invites.py). Whoever was called finds there who
wants them in, and says yes or no (invite.py). A locked club (clubs.LOCKED) has no door: its
page only says so.

Once they are in, Chess needs a chess.com username, and the clubs of the watches a Garmin
profile or a file in its place (watch.py): their pages ask for it right there, and it
can wait. Poker asks where they play online, and "nowhere" will do (poker_online.py).
The Agents are by invitation only. Leaving a club is on the profile."""

from datetime import datetime

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import auth
import clubs
import flow_store
import garmin_club
import i18n
import invites
import meetings
import model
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
  """The door of a club, for whoever is outside: how they stand (invites.stand())."""
  me, now = auth.current_user_db() if auth.is_logged_in() else None, datetime.utcnow()
  return door_of(me, key, invites.stand(me, key, invites.of(me, key, now), now))


def door_of(me, key, stand):
  """What macro/club_join.html says to somebody who stands there like this: whether it
  opens with the knock, who called them (by, and caller to start a sentence with) and who has
  the last word (captain). For whoever was called there is a captain only when their yes isn't
  the end of it. The captain of a closed club has no name out here (hushed)."""
  how = stand.how
  by_db = model.User.get_by_id(stand.by) if how == 'called' else None
  if how == 'called' and not by_db:
    how = 'out'  # whoever wanted them in is gone, and with a knock they are in just the same
  waits = how == 'waits'
  asks = waits or (by_db and invites.needs_captain(key, stand.by))
  return {
    'how': how,
    'name': invites.club_name(key),
    'again': stand.again and meetings.to_local(stand.again),
    'opens': how == 'out' and invites.opens(me, key),
    'by': by_db,
    'caller': invites.caller(key, by_db) if by_db else None,
    'captain': invites.captain(key) if asks else None,
    'hushed': key in poker_store.closed_clubs(me),
    'deaf': waits and not push.has_devices(me),
  }


def hears_of(me, key, now):
  """Whether there is such a club for them. A closed one is only for the crew to hear of,
  and for whoever it has called."""
  if key not in poker_store.unheard_clubs(me):
    return True
  how = invites.stand(me, key, invites.of(me, key, now), now).how
  return how in ('called', 'waits', 'shut')


@app.route('/clubs/<key>/join/', methods=['POST'])
@auth.login_required
def club_join(key):
  """They want in, or not any more (off). back=lobby: they ask from there, and maybe not
  only for this one."""
  me, now = auth.current_user_db(), datetime.utcnow()
  if not club_for(key) or key in clubs.BY_INVITATION or not hears_of(me, key, now):
    flask.abort(404)
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  if flask.request.form.get('off'):
    invites.walk_away(key, me, now)
  else:
    invite = invites.knock(key, me, now)
    if invite and invite.state == invites.IN:
      say_in(key)
      return club_page(key)
  if flask.request.form.get('back') == 'lobby':
    return flask.redirect(flask.url_for('welcome'))
  if key in poker_store.unheard_clubs(me):  # there is no other page of it for them
    return flask.redirect(flask.url_for('club_invitation', key=key))
  return club_page(key)


@app.route('/clubs/<key>/connect/', methods=['POST'])
@auth.login_required
def club_connect(key):
  """The chess.com username or the Garmin profile of a member, typed on the club's page."""
  field = NEEDS.get(key)
  if not field:
    flask.abort(404)
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  user_db = auth.current_user_db()
  if not invites.is_member(user_db, key):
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
  """The state 'It's public now' was said for, on the page of this club or on that of
  flow_store.py: a new pull or another Garmin brings the button back."""
  in_flow = club == flow_store.PAGE
  return '%s %s %s' % (
    user_db.garmin,
    watch.garmin_missing(user_db, club),
    (flow_store.pulled().get('until') if in_flow else garmin_club.updated()) or '',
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
  if flask.request.form.get('club') in (*clubs.GARMIN, flow_store.PAGE):
    key = flask.request.form['club']
  if watch.garmin_missing(user_db, key):
    step = garmin_step(user_db, key)
    if memcache.add('garmin-told-%s-%s' % (user_db.key.id(), step), 1, time=push.JOINED_QUIET):
      deferred.defer(push.garmin_opened, user_db.key)
    flask.session['garmin-told'] = step
  return flask.redirect(flask.url_for('club_flow')) if key == flow_store.PAGE else club_page(key)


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
  connect_answer=connect_answer,
  garmin_told=garmin_told,
)
