"""What members bring from their Apple Watch or from Strava (watches.py). Their own
device reads the file and sends its runs, rides and hikes here. They take them away again
from the same place, on their profile."""

import json

import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
import clubs
import flow_store
import garmin_club
import i18n
import model
import my_runs
import own_pages
import slam_store
import trails
import watches
from i18n import gettext as _

from main import app

# The pages made for one member that go on with their file (fresh()).
PAGES = ('my_runs_page', 'road_page', 'duo_page', 'rafters_page')


class WatchForm(flask_wtf.FlaskForm):
  """Only the CSRF token."""

  class Meta:
    # The page stays open until their file comes, and Strava takes hours to send it.
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def file_of(user_db):
  """What they brought last, also while their records come from Garmin. Or None."""
  return model.Watch.get_by_id(user_db.key.id()) if user_db else None


def linked(user_dbs):
  """Whoever of them has something to rank, from wherever it comes, as
  garmin_club.py wants it: ([(whose, member)], the records and the totals)."""
  ids = [db.key.id() for db in user_dbs if db.watch in watches.FILES]
  file_dbs = ndb.get_multi([ndb.Key(model.Watch, member_id) for member_id in ids])
  files = {member_id: file_db for member_id, file_db in zip(ids, file_dbs) if file_db}
  return watches.mix([(db.key.id(), db.garmin, db) for db in user_dbs], files)


def ranks_of(club):
  """Whoever knows the records of one of the watches' clubs: they are asked for the same."""
  return trails if club in trails.RECORDS else garmin_club


def rankings(club, user_dbs):
  """One ranking for each record of the club, with these members in it."""
  return ranks_of(club).rankings(club, *linked(user_dbs))


@app.template_global('sub_3_of')
def sub_3_of(user_db):
  """Their marathon under three hours, as its row in the ranking, or None. Only of whoever is in
  the Marathon club, as on its page."""
  if not (user_db.key and user_db.active and garmin_club.MARATHON in user_db.clubs):
    return None
  return next(iter(garmin_club.sub_3(rankings(garmin_club.MARATHON, [user_db]))), None)


@app.template_global('sub_3_spare')
def sub_3_spare(row):
  """How much of the three hours was left."""
  return garmin_club.format_time(garmin_club.THREE_HOURS - round(row['value']))


def fresh(user_db, data):
  """What a page made for them has, with the days since from the file they brought, if
  that is where their records come from, and `watch`, where the last of it is from.
  Nothing stays nothing."""
  if not data:
    return data
  file_db = rows_db = None
  if user_db.watch in watches.FILES:
    file_db, rows_db = ndb.get_multi(model.Watch.keys_of(user_db.key.id()))
  if not file_db or not rows_db:
    return data | {'watch': watches.NAMES[watches.GARMIN]}
  data = watches.fresh(data, rows_db.data, file_db.brought)
  for run in data['runs']:
    if run['id'] < 0:
      run['name'] = name_of(run)
  return data | {'watch': watches.NAMES[file_db.source]}


def name_of(run):
  """What a long run of a file is called on a page: the names in there stay with them."""
  if run['m'] >= my_runs.ULTRA:
    return 'Ultra'
  if run['m'] >= my_runs.MARATHON:
    return _('Μαραθώνιος')
  return _('Ημιμαραθώνιος') if my_runs.HALF <= run['m'] < my_runs.HALF * 1.05 else ''


def page_of(user_db):
  """The endpoint of such a page of theirs, or None."""
  return next((page for page in own_pages.PAGES.get(user_db.known_as, []) if page in PAGES), None)


def garmin_missing(user_db, club=None):
  """garmin_club.missing(), or that of trails.py or flow_store.py on their pages, for those whose
  records come from there."""
  if not user_db or user_db.watch != watches.GARMIN:
    return ''
  return (flow_store if club == flow_store.PAGE else ranks_of(club)).missing(user_db.garmin)


def garmin_notice(user_db):
  """(what is missing, the club that misses it) for their profile, which has one place for all
  of them: the first of their clubs that needs something, and then their last twelve months."""
  theirs = [key for key in clubs.GARMIN if key in user_db.club_tags_keys()]
  for club in theirs or [None]:
    missing = garmin_missing(user_db, club)
    if missing:
      return missing, club or ''
  if theirs and garmin_missing(user_db, flow_store.PAGE) == flow_store.MONTHS:
    return flow_store.MONTHS, flow_store.PAGE
  return '', theirs[0] if theirs else ''


def has(user_db, source):
  """Whether there is something of theirs from there, so that they can switch to it with
  one tap. Otherwise it waits for it: a Garmin without an id says nothing."""
  if source == watches.GARMIN:
    return bool(user_db.garmin)
  file_db = file_of(user_db)
  return bool(file_db and file_db.source == source)


def waiting(user_db):
  return [key for key, _, _ in watches.SOURCES if not has(user_db, key)]


@ndb.transactional(xg=True)
def save(user_key, log):
  """All of it takes the place of what was there, and their records come from it."""
  user_db = user_key.get(use_cache=False)
  if not user_db:
    return
  user_db.watch = log['source']
  file_key, rows_key = model.Watch.keys_of(user_key.id())
  ndb.put_multi(
    [
      user_db,
      model.Watch(
        key=file_key,
        source=log['source'],
        records=watches.records(log),
        trails=trails.of_file(log),
        total=log['total'],
        brought=slam_store.today(),
        **{sport: len(log[sport]) for sport in watches.LISTS},
      ),
      model.RunLog(key=rows_key, data={sport: log[sport] for sport in watches.LISTS}),
    ]
  )


@ndb.transactional(xg=True)
def forget(user_key):
  user_db = user_key.get(use_cache=False)
  if user_db and user_db.watch in watches.FILES:
    user_db.watch = watches.GARMIN
    user_db.put()
  ndb.delete_multi(model.Watch.keys_of(user_key.id()))


@app.route('/profile/watch/', methods=['POST'])
@auth.login_required
def watch_bring():
  if not WatchForm().validate_on_submit():
    flask.abort(400)
  sent = flask.request.files.get('log')
  raw = sent.read(watches.MOST_BYTES + 1) if sent else b''
  try:
    if len(raw) > watches.MOST_BYTES:
      raise ValueError('Too big')
    log = watches.clean(json.loads(raw), slam_store.today())
  except RecursionError, ValueError:
    flask.abort(400)
  save(auth.current_user_key(), log)
  flask.session['watch-brought'] = True
  return flask.jsonify(saved=True)


@app.route('/profile/watch/forget/', methods=['POST'])
@auth.login_required
def watch_forget():
  if not WatchForm().validate_on_submit():
    flask.abort(400)
  forget(auth.current_user_key())
  return flask.jsonify(saved=True)


def counted(file_db):
  """'214 runs, 31 rides and 9 hikes', or only what there is."""
  parts = [
    i18n.plural(many, *words).format(n=i18n.format_number(many))
    for many, words in (
      (file_db.runs, ('{n} τρέξιμο', '{n} τρεξίματα')),
      (file_db.rides, ('{n} ποδηλατάδα', '{n} ποδηλατάδες')),
      (file_db.hikes, ('{n} πεζοπορία', '{n} πεζοπορίες')),
    )
    if many
  ]
  if len(parts) < 2:
    return parts[0]
  return _('{names} και {last}', names=', '.join(parts[:-1]), last=parts[-1])


def just_brought():
  """Whether their file came in a moment ago, once."""
  return bool(flask.session.pop('watch-brought', False))


app.jinja_env.globals.update(
  watch_count=counted,
  watch_file=file_of,
  watch_names=watches.NAMES,
  watch_page=page_of,
  watch_sources=watches.SOURCES,
)
