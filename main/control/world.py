"""Panta Rhei, /panta-rhei/: a member's life running (panta_rhei.py) and what
each of their clubs makes of it (worlds.py). Everyone has their own, and opens
it to the other members themselves; the admins open everyone's (Lipis,
2026-12-23). For the members only, not for the new users."""

from datetime import datetime
import functools

import flask
from google.appengine.ext import ndb

import auth
import clubs
import i18n
import model
import panta_rhei
import poker_store
import push
import worlds

from main import app
from .club_join import ClubTapForm

app.jinja_env.globals['sees_panta_rhei'] = panta_rhei.can_see


def insiders_only(f):
  """Whoever is signed out goes to sign in; for a new user none of it
  exists."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not panta_rhei.can_see(auth.current_user_db()):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


def keys_of(user_db, viewer_db):
  """The clubs of a member that this visitor may know of."""
  hidden = poker_store.closed_clubs(viewer_db)
  return [key for key in user_db.club_tags_keys() if key not in hidden]


def crowned(user_dbs, viewer_db, now):
  """Whoever has the best poker hand right now, out of the poker players who
  let the others see theirs. Only for the poker players."""
  players = [
    (user_db, panta_rhei.born(user_db))
    for user_db in user_dbs
    if user_db.world_open
    and panta_rhei.has_world(user_db)
    and clubs.POKER in keys_of(user_db, viewer_db)
  ]
  return worlds.best_hands(players, now)


def glance(user_db, viewer_db, crowned_dbs, now):
  """(world, line) for somebody's card: the world their page opens on and what
  it sees in today. It is the Poker one while they hold the best hand, and
  just their days when they are in no club."""
  keys = keys_of(user_db, viewer_db)
  if any(user_db.key == crowned_db.key for crowned_db in crowned_dbs):
    keys = [clubs.POKER]
  born = panta_rhei.born(user_db)
  world = worlds.front(born, keys, now)
  if not world:
    return None, panta_rhei.amount(worlds.Life(born, now).days, 'days')
  if world.reached:
    return world, '🎉 %s' % world.reached[0].note
  return world, world.today.line


def neighbours(viewer_db, user_dbs, crowned_dbs, now):
  """[(member, world, line)] of everybody the viewer may visit. Whose number
  comes up today first, and last the ones only an admin opens."""
  found = [
    (user_db, *glance(user_db, viewer_db, crowned_dbs, now))
    for user_db in user_dbs
    if user_db.key != viewer_db.key and panta_rhei.can_visit(viewer_db, user_db)
  ]

  def order(row):
    user_db, world, _line = row
    name = (user_db.nickname or user_db.name).lower()
    return not user_db.world_open, not (world and world.reached), name

  return sorted(found, key=order)


def life_page(user_db):
  """A member's page: for themselves, and for whoever may visit."""
  now = datetime.utcnow()
  viewer_db = auth.current_user_db()
  mine = viewer_db.key == user_db.key
  title = 'Τα πάντα ρει'
  if not mine:
    title = '%s, %s' % (user_db.nickname or user_db.name, i18n.gettext(title))
  born = panta_rhei.born(user_db)
  start, found, shown = None, [], None
  if born:
    keys = keys_of(user_db, viewer_db)
    start = panta_rhei.to_utc(born)
    found = worlds.of(born, keys, now)
    shown = flask.request.args.get('club')
    if shown not in [world.key for world in found]:
      shown = worlds.front(born, keys, now).key if found else None
  user_dbs = model.User.members()
  crowned_dbs = crowned(user_dbs, viewer_db, now)
  best_hand = ''
  if crowned_dbs:
    best_hand = worlds.hand(worlds.Life(panta_rhei.born(crowned_dbs[0]), now).days)
  return flask.render_template(
    'panta_rhei.html',
    html_class='panta-rhei',
    title=title,
    user_db=user_db,
    viewer_db=viewer_db,
    mine=mine,
    start=panta_rhei.stamp(start) if start else None,
    rows=panta_rhei.reading(start, now) if start else [],
    worlds=found,
    shown=shown,
    others=[
      row for row in neighbours(viewer_db, user_dbs, crowned_dbs, now) if row[0].key != user_db.key
    ],
    crowned_dbs=crowned_dbs,
    best_hand=best_hand,
    # The way back to their own, on somebody else's page.
    my_card=glance(viewer_db, viewer_db, crowned_dbs, now)
    if viewer_db.birthday and not mine
    else None,
    told=mine and push.has_devices(viewer_db),
    panta_rhei=panta_rhei,
  )


@app.route('/panta-rhei/', endpoint='panta_rhei')
@insiders_only
def panta_rhei_page():
  return life_page(auth.current_user_db())


@ndb.transactional()
def save(user_key, name, value):
  user_db = user_key.get(use_cache=False)
  if getattr(user_db, name) != value:
    setattr(user_db, name, value)
    user_db.put()


@app.route('/panta-rhei/', methods=['POST'], endpoint='panta_rhei_save')
@insiders_only
def panta_rhei_save():
  """The two things a member says here: the hour they were born, or nothing
  for noon again, and whether the others may come into their worlds."""
  form = flask.request.form
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)
  if 'birth_time' in form:
    try:
      hour = datetime.strptime(form['birth_time'], '%H:%M').time() if form['birth_time'] else None
    except ValueError:
      flask.abort(400)
    save(auth.current_user_key(), 'birth_time', hour)
  else:
    save(auth.current_user_key(), 'world_open', form.get('open') == '1')
  return flask.redirect(flask.url_for('panta_rhei', club=form.get('club') or None))


@app.route('/panta-rhei/<username>/', endpoint='panta_rhei_member')
@insiders_only
def panta_rhei_member(username):
  """Somebody else's. One that is closed looks the same as one that isn't
  there."""
  viewer_db = auth.current_user_db()
  user_db = model.User.get_by('username', username)
  if user_db and user_db.key == viewer_db.key:
    return flask.redirect(flask.url_for('panta_rhei', club=flask.request.args.get('club')))
  if not panta_rhei.can_visit(viewer_db, user_db):
    flask.abort(404)
  return life_page(user_db)
