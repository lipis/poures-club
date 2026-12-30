"""The badge of a founder on their page, and the switch that turns it off (founders.py)."""

import flask

import auth
import founders
import poker_store
import slam_store

from .history import founder_members
from .history import viewer
from .secret_page import TapForm
from .watch import sub_3_of

from main import app


@app.template_global()
def founder_badge(user_db):
  """The badge of a founder for whoever is looking, or None: of one that is turned off only the
  founder still sees it."""
  if not user_db.founder or not user_db.active:
    return None
  me = viewer()
  if user_db.founder_badge_off and not (me and me.key == user_db.key):
    return None
  return founders.badge(
    user_db,
    founder_members(),
    slam_store.today(),
    poker_store.closed_clubs(me),
    sub_3_of(user_db),
  )


@app.template_global()
def founder_switch(user_db):
  """The form of the switch, for a founder on their own page once there is one."""
  me = viewer()
  mine = me and me.key == user_db.key
  return TapForm() if mine and founders.can_turn_off(me, slam_store.today()) else None


@app.route('/profile/founder/', methods=['POST'])
@auth.login_required
def founder_badge_save():
  """A founder turns their own badge off, or on again."""
  me = auth.current_user_db()
  if not founders.can_turn_off(me, slam_store.today()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  me.founder_badge_off = flask.request.form.get('show') != '1'
  me.put()
  return flask.redirect(flask.url_for('player_profile', username=me.username))
