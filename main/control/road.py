"""/1/, the runs and the rides of one member (road.py). Nothing links to it but
the list of hidden pages in the admin, and only two get in."""

import functools
import itertools
import json
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
import garmin_club
import i18n
import model
import my_runs
import road

from main import app

MOST_BYTES = 16 * 1024 * 1024  # of the file

# An entity holds 1 MB, so the runs, the rides and the photos are in many. They
# belong to one version of the file, and the one with all the rest of it says
# which: the page has either the old file or the new one, never some of each.
REST = 'road'
PARTS = {'runs': model.RunLog, 'rides': model.RunLog, 'photos': model.RunFilmPart}
ROWS = 1000  # runs or rides in one, a few hundred bytes each
# Goes up with every change to what road.clean() makes of a file. The page then
# waits for the file again, with the form there to add it.
EDITION = 1


class RoadForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def for_two(f):
  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not road.can_see(auth.current_user_db()):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


def part_keys(rest, name):
  """Where the 'runs', 'rides' or 'photos' of a file are."""
  return [
    ndb.Key(PARTS[name], '%s-%s-%s-%d' % (REST, rest['version'], name, number))
    for number in range(rest['parts'][name])
  ]


def saved():
  """What road.clean() found in the file, or None when there is none."""
  rest_db = model.RunLog.get_by_id(REST)
  if not rest_db or rest_db.data['edition'] != EDITION:
    return None
  data = dict(rest_db.data)
  for name in ('runs', 'rides'):
    parts = ndb.get_multi(part_keys(data, name))
    if not all(parts):  # a new one is just taking its place
      return None
    data[name] = [row for part in parts for row in part.data]
  return data


def save(runs, rides, rest, jpegs):
  """A new file in the place of the old one."""
  in_parts = lambda rows: list(itertools.batched(rows, ROWS, strict=False))
  parts = {'runs': in_parts(runs), 'rides': in_parts(rides), 'photos': jpegs}
  sizes = {name: len(some) for name, some in parts.items()}
  rest = rest | {'edition': EDITION, 'version': uuid.uuid4().hex, 'parts': sizes}
  for name, some in parts.items():
    for key, data in zip(part_keys(rest, name), some, strict=True):
      PARTS[name](key=key, data=data).put()
  old_db = model.RunLog.get_by_id(REST)
  model.RunLog(id=REST, data=rest).put()
  if old_db:
    ndb.delete_multi([key for name in PARTS for key in part_keys(old_db.data, name)])


def hidden(response):
  response = flask.make_response(response)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, no-cache'
  return response


def friend_runs():
  """The runs on /42195/ and whose they are: (member, runs), or (None, [])."""
  friend_db = model.User.get_by('username', my_runs.OWNER)
  log_db = model.RunLog.get_by_id(friend_db.key.id()) if friend_db else None
  return (friend_db, log_db.data['runs']) if log_db else (None, [])


def page_data(data):
  runs, rides, trips, photos = (data[key] for key in ('runs', 'rides', 'trips', 'photos'))
  until = my_runs.date.fromisoformat(data['until'])
  friend_db, others = friend_runs()
  lang = i18n.get_lang()
  both = road.together(runs, others)
  for row in both:
    row['photo'] = road.photo_of(photos, row['run'])
  races = road.same_races(runs, others)
  for row in races:
    row['photo'] = road.photo_of(photos, row['run'])
  climbed = sum(run['up'] for run in runs)
  by_id = {ride['id']: ride for ride in rides}
  week = lambda rows: my_runs.best_days(rows, 7, lambda row: row['m'] / 1000)
  return {
    'version': data['version'],
    'words': data['words'][lang],
    'photos': photos,
    'friend': friend_db,
    'head_start': road.head_start(runs, others),
    'until': until,
    'first': min(my_runs.day_of(rows[0]) for rows in (runs, rides) if rows),
    'last': max(my_runs.day_of(rows[-1]) for rows in (runs, rides) if rows),
    'runs': len(runs),
    'rides': len(rides),
    'run_km': road.km(runs),
    'ride_km': road.km(rides),
    'hours': road.hours(runs) + road.hours(rides),
    'indoors': [ride for ride in rides if not ride['path']],
    'climbed': climbed,
    'climbed_all': climbed + sum(ride['up'] for ride in rides),
    'steep': sum(run['up'] >= road.STEEP for run in runs),
    'mountains': road.mountains(runs, data['heights']),
    'mountain_days': road.mountain_days(runs, data['heights']),
    'trips': [road.tell_trip(trip, rides, lang) for trip in trips],
    'long_rides': [(by_id[id], route) for id, route in data['long']],
    'races': races,
    'together': both,
    'wins': sum(row['first'] == 'run' for row in both),
    'losses': sum(row['first'] == 'other' for row in both),
    'years': road.years(runs, rides, until),
    'marathons': my_runs.wall(runs),
    'run_week': week(runs),
    'streak': my_runs.streak(sorted(runs + rides, key=lambda row: row['at'])),
    'burned': sum(row['kcal'] for row in runs + rides),
  }


@app.route('/1/')
@for_two
def road_page():
  data = saved()
  may_add = road.can_add(auth.current_user_db())
  if not data and not may_add:
    flask.abort(404)
  return hidden(
    flask.render_template(
      'road.html',
      html_class='road-page',
      title='1',
      rider=model.User.get_by('username', road.RIDER),
      form=RoadForm() if may_add else None,
      log=my_runs,
      road=road,
      garmin=garmin_club,
      page=page_data(data) if data else None,
    )
  )


@app.route('/1/replay.json')
@for_two
def road_replay():
  data = saved()
  if not data:
    flask.abort(404)
  return hidden(flask.jsonify(road.replay(data['runs'], data['rides'], data['trips'], data['box'])))


@app.route('/1/<int:index>-<version>.jpg')
@for_two
def road_photo(index, version):
  part_db = model.RunFilmPart.get_by_id('%s-%s-photos-%d' % (REST, version, index))
  if not part_db:
    flask.abort(404)
  response = hidden(flask.Response(part_db.data, mimetype='image/jpeg'))
  # Every file has its own addresses.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


def read_file():
  upload = flask.request.files.get('road')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  if not raw or len(raw) > MOST_BYTES:
    raise ValueError('No file, or too big')
  data = json.loads(raw)
  if not isinstance(data, dict):
    raise ValueError('Not a file of runs and rides')
  return road.clean(data)


@app.route('/1/', methods=['POST'])
@for_two
def road_save():
  if not road.can_add(auth.current_user_db()):
    flask.abort(404)
  if not RoadForm().validate_on_submit():
    flask.abort(400)
  try:
    runs, rides, rest, jpegs = read_file()
  except ValueError:
    flask.flash('This is not a file of runs and rides.', category='danger')
    return flask.redirect(flask.url_for('road_page'))
  save(runs, rides, rest, jpegs)
  flask.flash('%d runs and %d rides are in.' % (len(runs), len(rides)), category='success')
  return flask.redirect(flask.url_for('road_page'))
