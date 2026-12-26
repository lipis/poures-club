"""/2/, the two big days of one member (duo.py). A hidden page: only the one it is
about and the one who made it can open it, and see it in the list of the admin. For
everybody else none of its addresses is there."""

import functools
import itertools
import json
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import avatars
import duo
import garmin_club
import model
import my_runs
import og_image
import photo
import road

from i18n import gettext as _

from main import app
from .history import viewer
from .og import brand
from .og import png
from .road import FAR
from .road import FEET
from .road import FOREST
from .road import WHEELS
from .road import hidden

MOST_BYTES = 20 * 1024 * 1024  # of the file or the photo

# The file in the datastore: one entity knows the rest of it and how many there are
# with so many runs or rides each, as an entity holds 1 MB.
REST = 'duo'
ROWS = 1000
# Goes up with every change to what duo.clean() makes of a file. Until the file
# comes again, the page has only what the records say.
EDITION = 1
PHOTO = 'duo-photo'  # the model.RunPicture with their photo
PICTURE = 1  # goes up when the picture of the page changes


class DuoForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def for_two(f):
  """Hands over the member it is about, to the two who can open it."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    rider_db = model.User.get_by('username', duo.RIDER)
    if not rider_db or not rider_db.active or not duo.can_see(viewer()):
      flask.abort(404)
    return f(rider_db, *args, **kwargs)

  return decorated_function


def part_keys(rest):
  return {
    name: [ndb.Key(model.RunLog, '%s-%s-%d' % (REST, name, n)) for n in range(rest['parts'][name])]
    for name in ('runs', 'rides')
  }


def saved():
  """What duo.clean() found in the file, or None."""
  rest_db = model.RunLog.get_by_id(REST)
  if not rest_db or rest_db.data['edition'] != EDITION:
    return None
  data = dict(rest_db.data)
  for name, keys in part_keys(data).items():
    data[name] = [row for part in ndb.get_multi(keys) for row in part.data]
  return data


@ndb.transactional(xg=True)
def save(runs, rides, rest):
  """A new file in the place of the old one, all of it or nothing."""
  parts = {
    name: [list(some) for some in itertools.batched(rows, ROWS, strict=False)]
    for name, rows in (('runs', runs), ('rides', rides))
  }
  sizes = {name: len(some) for name, some in parts.items()}
  rest = rest | {'edition': EDITION, 'version': uuid.uuid4().hex, 'parts': sizes}
  keys = part_keys(rest)
  ndb.put_multi(
    [model.RunLog(id=REST, data=rest)]
    + [
      model.RunLog(key=key, data=data)
      for name in keys
      for key, data in zip(keys[name], parts[name], strict=True)
    ]
  )


def page_data(rider_db):
  data = saved()
  runs, rides = (data['runs'], data['rides']) if data else ([], [])
  records, total = duo.records_of(rider_db.garmin)
  run, ride = duo.two_days(records, runs, rides, data and data['stages'])
  page = {
    'run': run,
    'ride': ride,
    'total': total / 1000,
    'bests': duo.bests(records),
    # Only next to the two days that it is about.
    'met': data['met'] if data and run and ride and ride['stage'] else None,
    'file': None,
  }
  if data:
    until = my_runs.date.fromisoformat(data['until'])
    every = runs + rides
    page['file'] = {
      'version': data['version'],
      'until': until,
      'box': data['box'],
      'first': min(map(my_runs.day_of, every)),
      'last': max(map(my_runs.day_of, every)),
      'runs': len(runs),
      'rides': len(rides),
      'run_km': road.km(runs),
      'ride_km': road.km(rides),
      'hours': road.hours(every),
      'climbed': sum(row['up'] for row in every),
      'burned': sum(row['kcal'] for row in every),
      'years': road.years(runs, rides, until),
    }
  return page


@app.route('/2/')
@for_two
def duo_page(rider_db):
  photo_db = model.RunPicture.get_by_id(PHOTO)
  return hidden(
    flask.render_template(
      'duo.html',
      html_class='duo-page',
      title='2',
      rider=rider_db,
      photo_version=photo_db.version if photo_db else None,
      form=DuoForm() if duo.can_add(viewer()) else None,
      log=my_runs,
      garmin=garmin_club,
      page=page_data(rider_db),
    )
  )


@app.route('/2/replay.json')
@for_two
def duo_replay(rider_db):
  data = saved()
  if not data:
    flask.abort(404)
  return hidden(flask.jsonify(duo.replay(data['runs'], data['rides'], data['box'])))


@app.route('/2/<version>.jpg')
@for_two
def duo_photo(rider_db, version):
  photo_db = model.RunPicture.get_by_id(PHOTO)
  if not photo_db or photo_db.version != version:
    flask.abort(404)
  response = hidden(flask.Response(photo_db.data, mimetype='image/jpeg'))
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/og/2.png')
@for_two
def og_duo(rider_db):
  """The picture of the page, for the two: all the lines, once they are there, and
  the two days in numbers. Kept, as it takes a while to draw."""
  page = page_data(rider_db)
  file, run, ride = page['file'], page['run'], page['ride']
  number = lambda value: f'{round(value):,}'.replace(',', '.')
  total = file['run_km'] + file['ride_km'] if file else page['total']
  stats = []
  if run:
    stats.append(('Μαραθώνιος', garmin_club.format_time(run['time'])))
  if ride:
    stats.append(('Στη σέλα', '%s χλμ.' % number(ride['m'] / 1000)))
  said = '%s-%s-%s' % (file and file['version'], round(total), stats)
  version = '%s-%d-%d' % (said, avatars.version(rider_db), PICTURE)
  picture_db = model.RunPicture.get_by_id(REST)
  if picture_db and picture_db.version == version:
    return hidden(png(picture_db.data, 0))
  layers = []
  if file:
    data = saved()
    routes = lambda rows: [my_runs.decode(row['path']) for row in rows]
    is_long = lambda row: row['m'] >= my_runs.MARATHON
    layers = [
      (routes(data['rides']), *WHEELS),
      (routes(row for row in data['runs'] if not is_long(row)), *FEET),
      (routes(row for row in data['runs'] if is_long(row)), *FAR),
    ]
  face = avatars.one(rider_db)
  drawn = og_image.routes_card(
    layers,
    (file and file['box']) or [0, 0, 1, 1],
    name=rider_db.name,
    big=number(total),
    unit='χλμ.',
    line='Δύο μεγάλες μέρες, και όλες οι άλλες',
    stats=stats,
    photo=face,
    founder=rider_db.founder,
    ground=FOREST,
    crowded=True,
    brand=brand(),
  )
  if face:  # else its place has initials, for this time
    model.RunPicture(id=REST, version=version, data=drawn).put()
  return hidden(png(drawn, 0))


@app.route('/2/', methods=['POST'])
@for_two
def duo_save(rider_db):
  """The file with the runs and the rides, or their photo: whichever it is."""
  if not duo.can_add(viewer()):
    flask.abort(404)
  if not DuoForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('duo')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  if raw.lstrip()[:1] == b'{' and len(raw) <= MOST_BYTES:
    try:
      runs, rides, rest = duo.clean(json.loads(raw))
    except ValueError:
      flask.flash('This is not a file of runs and rides.', category='danger')
    else:
      save(runs, rides, rest)
      flask.flash('%d runs and %d rides are in.' % (len(runs), len(rides)), category='success')
    return flask.redirect(flask.url_for('duo_page'))
  try:
    full = photo.full_and_thumb(raw)[0]
  except photo.PhotoError:
    flask.flash(_('Αυτό δεν είναι φωτογραφία.'), category='danger')
  else:
    model.RunPicture(id=PHOTO, version=uuid.uuid4().hex, data=full).put()
    flask.flash('The photo is in.', category='success')
  return flask.redirect(flask.url_for('duo_page'))
