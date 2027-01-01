"""The pages of all that is off the tour (off_tour.py): the schedule and what has been played, of
everybody or of one player, and the two forms, for a match that starts now and for a training.

Everybody sees them, with an account or without one. The match itself is a live one from its
first ball (control/live.py)."""

import collections
from datetime import datetime

import flask

import auth
import former
import i18n
import live_store
import model
import off_tour
import slam_store
import util

from i18n import gettext as _

from main import app
from . import live
from .history import viewer
from .og import scene_url
from .team import TeamTapForm
from .team import tapped_or_400

AT = '%Y-%m-%dT%H:%M'  # of a datetime-local
LAST = 30  # of what is over, on a page

# One line of the schedule, or of what is over. kind: 'court', 'gym' or 'match'. there: the
# off_tour.There of whoever was there with them. score: of a match, [(its two numbers, who won)].
Line = collections.namedtuple('Line', 'kind at user there is_on score url remove')


###############################################################################
# Looking
###############################################################################
@app.route('/off-tour/', endpoint='off_tour')
def off_tour_home():
  since = datetime.utcnow() - off_tour.BACK * 3
  return page(None, off_tour.everything(since), off_tour.matches())


@app.route('/off-tour/<username>/')
def off_tour_player(username):
  user_db = model.User.get_by('username', username)
  if not user_db or not user_db.active or user_db.outsider or not user_db.plays_tennis:
    flask.abort(404)
  return page(user_db, off_tour.of_player(user_db), off_tour.matches_of(user_db))


def page(user_db, practice_dbs, match_dbs):
  """user_db: whose it is, or None for that of everybody."""
  me, now = viewer(), datetime.utcnow()
  ahead = [db for db in practice_dbs if not off_tour.is_over(db, now)][::-1]
  over = [db for db in practice_dbs if off_tour.is_over(db, now)]
  lines = [training_line(db, me, now) for db in over] + [match_line(db) for db in match_dbs]
  lines = sorted((one for one in lines if one), key=lambda one: one.at, reverse=True)
  on_dbs = [db for db in live_store.on() if db.off_tour]
  if user_db:
    on_dbs = [db for db in on_dbs if user_db.key in db.player_keys]
  name = user_db.nickname if user_db else ''
  return flask.render_template(
    'off_tour/home.html',
    html_class='off-tour-page',
    title='%s · Off tour' % name if user_db else 'Off tour',
    description=(
      _('{name}: οι προπονήσεις και τα ματς εκτός tour.', name=name)
      if user_db
      else _('Προπονήσεις και ματς με καλεσμένους. Δεν μετράνε πουθενά, και τα βλέπουν όλοι.')
    ),
    og_image=scene_url('og_off_tour'),
    user_db=user_db,
    is_mine=bool(me and user_db and me.key == user_db.key),
    can_add=off_tour.can(me),
    shows=[live.show(db, now) for db in on_dbs],
    days=by_day(line for line in (training_line(db, me, now) for db in ahead) if line),
    lines=lines[:LAST],
    numbers=user_db
    and off_tour.numbers(user_db, practice_dbs, match_dbs, now, slam_store.local_date),
    year=slam_store.today().year,
    tap=TeamTapForm(),
  )


def training_line(practice_db, me, now):
  """None once the account of whoever it is of is closed."""
  user_db = practice_db.user_key.get()
  if not user_db or not user_db.active:
    return None
  can = may_change(me, practice_db)
  return Line(
    kind='gym' if off_tour.is_gym(practice_db) else 'court',
    at=slam_store.to_local(practice_db.starts_at),
    user=user_db,
    there=off_tour.there(practice_db),
    is_on=off_tour.is_on(practice_db, now),
    score=None,
    url=None,
    remove=flask.url_for('off_tour_off', practice_id=practice_db.key.id()) if can else None,
  )


def match_line(live_db):
  """Whoever the two are, the one from the club comes first."""
  first_db, second_db = former.members(live_db.player_keys)
  return Line(
    kind='match',
    at=slam_store.to_local(live_db.created),
    user=first_db,
    there=[off_tour.There(second_db, None)],
    is_on=False,
    score=[(numbers, won) for numbers, _small, won in live.columns(live_store.score_of(live_db))],
    url=live.live_url(live_db),
    remove=None,
  )


def by_day(lines):
  """[(the day, [Line])], the next one first."""
  days = {}
  for line in lines:
    days.setdefault(line.at.date(), []).append(line)
  return list(days.items())


@app.template_global('off_tour_day')
def day_text(day):
  """'Σήμερα', 'Αύριο' or the day of the week."""
  ahead = (day - slam_store.today()).days
  return {0: _('Σήμερα'), 1: _('Αύριο')}.get(ahead) or i18n.format_date(day, 'weekday')


@app.template_global('can_off_tour')
def can_off_tour():
  return off_tour.can(viewer())


###############################################################################
# A match, which starts now
###############################################################################
def player_or_403():
  me = viewer()
  if not off_tour.can(me):
    flask.abort(403)
  return me


def form_of(me, kind, error='', **more):
  form = flask.request.form
  # Both an opponent and a guest: only the name can be taken out again, so that one stays.
  ids = [] if kind == 'match' and form.get('guest') else form.getlist('with', type=int)
  return flask.render_template(
    'off_tour/new.html',
    html_class='live-new',
    title='Off tour',
    kind=kind,
    box=off_tour.box(me),
    players=off_tour.players(me),
    picked=ids,
    guest=form.get('guest', ''),
    name_max=off_tour.NAME_MAX,
    error=error,
    tap=TeamTapForm(),
    **more,
  )


def people_of(me):
  form = flask.request.form
  return off_tour.picked(me, set(form.getlist('with', type=int)), form.get('guest'))


@app.route('/off-tour/match/', methods=['GET', 'POST'])
@auth.login_required
def off_tour_match():
  """The one who opens it plays. It is on the air at once, like any other live match."""
  me = player_or_403()
  surface, error = me.last_surface or 'hard', ''
  if flask.request.method == 'POST':
    tapped_or_400()
    surface, people = flask.request.form.get('surface'), people_of(me)
    if surface not in live.SURFACES:
      flask.abort(400)
    if len(people) == 1:
      live_db = start(me, people[0][0], surface)
      return flask.redirect(flask.url_for('live_chair', ref=live_db.ref))
    error = _('Διάλεξε έναν αντίπαλο.')
  return form_of(me, 'match', error, surface=surface)


def start(me, other_key, surface):
  """If the two have one on already, or have forgotten it, it is that one."""
  keys = [me.key, other_key]
  live_db = live_store.of_players(keys, off_tour=True)
  if live_db:
    return live_store.restart(live_db, live_store.by_of(me))[0]
  return live_store.create(me, keys, surface, slam={}, off_tour=True)


###############################################################################
# A training
###############################################################################
@app.route('/off-tour/training/', methods=['GET', 'POST'])
@auth.login_required
def off_tour_training():
  me, now = player_or_403(), datetime.utcnow()
  error, typed = '', flask.request.form.get('at', '')
  if flask.request.method == 'POST':
    tapped_or_400()
    try:
      at = slam_store.to_utc(datetime.strptime(typed, AT))
    except ValueError, OverflowError:
      at = None
    people = people_of(me)
    error = off_tour.problem(me, at, people, now)
    if not error:
      off_tour.add(me, at, people)
      flask.flash(_('Μπήκε στο πρόγραμμα.'), category='success')
      return flask.redirect(flask.url_for('off_tour_player', username=me.username))
  at = typed or off_tour.suggested(me, now, slam_store.to_local).strftime(AT)
  return form_of(me, 'training', _(error) if error else '', at=at)


def may_change(me, practice_db):
  """Whose it is, and whoever runs Tennis."""
  return bool(me) and (me.key == practice_db.user_key or live_store.runs_club(me))


@app.route('/off-tour/training/<int:practice_id>/<do>/', methods=['POST'])
@app.route('/off-tour/training/<int:practice_id>/', methods=['POST'], defaults={'do': 'off'})
@auth.login_required
def off_tour_off(practice_id, do):
  """Takes one out, or with `on` puts it back: the Undo of it."""
  tapped_or_400()
  practice_db = model.Practice.get_by_id(practice_id)
  if not practice_db or do not in ('off', 'on'):
    flask.abort(404)
  if not may_change(viewer(), practice_db):
    flask.abort(403)
  practice_db.off = do == 'off'
  practice_db.put()
  if practice_db.off:
    undo_url = flask.url_for('off_tour_off', practice_id=practice_id, do='on')
    util.flash_undo(_('Η προπόνηση βγήκε από το πρόγραμμα.'), _('Αναίρεση'), undo_url)
  user_db = practice_db.user_key.get()
  return flask.redirect(flask.url_for('off_tour_player', username=user_db.username))
