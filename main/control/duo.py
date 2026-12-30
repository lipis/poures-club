"""The two big days of one member (duo.py). A hidden page: only the list in the
admin and their own profile (own_pages.py) lead to it. Its address is a secret, who gets
in is in control/secret_page.py, and only the one who made it may add to it."""

import functools
import hashlib
import itertools
import json
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
import avatars
import config
import doors
import duo
import garmin_club
import i18n
import model
import my_runs
import og_image
import photo
import road
import secret_pages

from i18n import gettext as _

from main import app
from . import watch
from .google_photos import Place
from .history import viewer
from .og import brand
from .og import png
from .road import FAR
from .road import FEET
from .road import FOREST
from .road import WHEELS
from .road import hidden
from .secret_page import page_title

MOST_BYTES = 20 * 1024 * 1024  # of the file

# The file in the datastore: one entity knows the rest of it and how many there are
# with so many runs or rides each, as an entity holds 1 MB.
REST = 'duo'
ROWS = 1000
# Goes up with every change to what duo.clean() makes of a file. Until the file
# comes again, the page has only what the records say.
EDITION = 3
PHOTO = 'duo-photo'  # the model.RunPicture with their photo
PICTURE = 3  # goes up when the picture of the page changes


class DuoForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def with_rider(f):
  """Hands over the member it is about, without whom there is no page."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    rider_db = model.User.get_by('username', duo.RIDER)
    if not rider_db or not rider_db.active:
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
  if rest_db.data.get('doors') != doors.EDITION:
    rest_db = hide_again()
  data = dict(rest_db.data)
  for name, keys in part_keys(data).items():
    data[name] = [row for part in ndb.get_multi(keys) for row in part.data]
  return data


@ndb.transactional(xg=True)
def hide_again():
  """The file that is there goes through doors.py once more, after a change to it."""
  rest_db = model.RunLog.get_by_id(REST)
  parts = {name: ndb.get_multi(keys) for name, keys in part_keys(rest_db.data).items()}
  # The rows change where they are.
  runs, rides = ([row for part in some for row in part.data] for some in parts.values())
  duo.hide_doors(runs, rides, rest_db.data, config.SECRET_KEY)
  rest_db.data['doors'] = doors.EDITION
  ndb.put_multi([rest_db, *parts['runs'], *parts['rides']])
  return rest_db


def page_file(rider_db):
  """The same with what came since from their watch, if it isn't a Garmin (watches.py)."""
  return watch.fresh(rider_db, saved())


@ndb.transactional(xg=True)
def save(runs, rides, rest):
  """A new file in the place of the old one, all of it or nothing, with no door on its
  maps (doors.py)."""
  old_db = model.RunLog.get_by_id(REST)
  if old_db:  # a door keeps its circle
    rest = {'squares': old_db.data.get('squares', [])} | rest
  duo.hide_doors(runs, rides, rest, config.SECRET_KEY)
  parts = {
    name: [list(some) for some in itertools.batched(rows, ROWS, strict=False)]
    for name, rows in (('runs', runs), ('rides', rides))
  }
  sizes = {name: len(some) for name, some in parts.items()}
  rest = rest | {'edition': EDITION, 'version': uuid.uuid4().hex, 'parts': sizes}
  rest['doors'] = doors.EDITION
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
  data = page_file(rider_db)
  runs, rides = (data['runs'], data['rides']) if data else ([], [])
  linked, known = watch.linked([rider_db])
  records, total = duo.records_of(linked[0][0] if linked else '', known)
  run, ride = duo.two_days(records, runs, rides, data and data['stages'])
  words = lambda name: duo.said_in(data[name], i18n.get_lang()) if data and data[name] else None
  page = {
    'run': run,
    'ride': ride,
    'total': total / 1000,
    'bests': duo.bests(records),
    # Only next to the two days that it is about.
    'met': data['met'] if data and run and ride and ride['stage'] else None,
    'file': None,
    'way': None,
    'other': words('other'),
    'motto': words('motto'),
  }
  if data and data['story']:
    story = data['story']
    page['story'] = story | {'words': duo.said_in(story['words'], i18n.get_lang())}
    page['way'] = duo.way_to(runs, data['stages'])
  if data:
    until = my_runs.date.fromisoformat(data['until'])
    every = runs + rides
    # The file of another watch may know less than the page: only what came after a Garmin.
    page['total'] = page['total'] and max(page['total'], road.km(every))
    page['file'] = {
      'version': data['version'],
      'until': until,
      'watch': data['watch'],
      'box': data['box'],
      'first': min(map(my_runs.day_of, every)),
      'last': max(map(my_runs.day_of, every)),
      'runs': len(runs),
      'rides': len(rides),
      'run_km': road.km(runs),
      'ride_km': road.km(rides),
      # Without the routes of the rest, there is nothing to see on the big map.
      'routes': sum(bool(row['path']) for row in every) > len(data['stages']),
      'hours': road.hours(every),
      'climbed': sum(row['up'] for row in every),
      'burned': sum(row['kcal'] for row in every),
      'years': road.years(runs, rides),
    }
  return page


def picture_facts(page):
  """(the kilometres in all, the two days) on the picture of a link to the page. In
  Greek, like the others."""
  file, run, ride = page['file'], page['run'], page['ride']
  stats = []
  if run:
    stats.append(('Μαραθώνιος', garmin_club.format_time(run['time'])))
  if ride:
    stats.append(('Στη σέλα', '%s χλμ.' % dotted(ride['m'] / 1000)))
  return (file['run_km'] + file['ride_km'] if file and file['routes'] else page['total']), stats


def dotted(value):
  return f'{round(value):,}'.replace(',', '.')


def picture_version(rider_db, page):
  """Changes with whatever is on that picture."""
  total, stats = picture_facts(page)
  said = repr((page['file'] and page['file']['version'], round(total), stats, rider_db.name))
  said = hashlib.md5(said.encode('utf-8')).hexdigest()
  return '%s-%d-%d' % (said, avatars.version(rider_db), PICTURE)


@app.route('/@duo/')
@with_rider
def duo_page(rider_db):
  page = page_data(rider_db)
  photo_db = model.RunPicture.get_by_id(PHOTO)
  return hidden(
    flask.render_template(
      'duo.html',
      html_class='duo-page',
      title=page_title('duo'),
      share_title=_('{name}: δύο μεγάλες μέρες', name=rider_db.name),
      description=_('Μία με τα πόδια και μία στη σέλα.'),
      og_image=flask.url_for('og_duo', v=picture_version(rider_db, page)),
      og_image_alt=_('Δύο μεγάλες μέρες'),
      rider=rider_db,
      photo_version=photo_db.version if photo_db else None,
      form=DuoForm() if duo.can_add(viewer()) else None,
      sees_doors=secret_pages.always_sees('duo', viewer()),
      log=my_runs,
      maker=model.User.get_by('username', my_runs.OWNER) if page['other'] else None,
      garmin=garmin_club,
      page=page,
    )
  )


@app.route('/@duo/replay.json')
@with_rider
def duo_replay(rider_db):
  data = page_file(rider_db)
  if not data:
    flask.abort(404)
  return hidden(flask.jsonify(duo.replay(data['runs'], data['rides'], data['box'])))


@app.route('/@duo/<version>.jpg')
@with_rider
def duo_photo(rider_db, version):
  photo_db = model.RunPicture.get_by_id(PHOTO)
  if not photo_db or photo_db.version != version:
    flask.abort(404)
  response = hidden(flask.Response(photo_db.data, mimetype='image/jpeg'))
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


def picture_response(data):
  response = png(data, 86400)
  response.headers['X-Robots-Tag'] = 'noindex'
  return response


@app.route('/@duo/link.png')
@with_rider
def og_duo(rider_db):
  """The picture of a link to the page: all the lines, once they are there, or those of
  the two days, and both in numbers. Kept, as it takes a while to draw and a chat
  doesn't wait."""
  page = page_data(rider_db)
  file, (total, stats) = page['file'], picture_facts(page)
  version = picture_version(rider_db, page)
  picture_db = model.RunPicture.get_by_id(REST)
  if picture_db and picture_db.version == version:
    return picture_response(picture_db.data)
  layers, box = [], [0, 0, 1, 1]
  data = page_file(rider_db) if file else None
  routes = lambda rows: [piece for row in rows for piece in my_runs.pieces(row)]
  if file and file['routes']:
    is_long = lambda row: row['m'] >= my_runs.MARATHON
    layers = [
      (routes(data['rides']), *WHEELS),
      (routes(row for row in data['runs'] if not is_long(row)), *FEET),
      (routes(row for row in data['runs'] if is_long(row)), *FAR),
    ]
    box = file['box'] or box
  elif data:
    # Only those of the two days: each with all of its light, on a map of its own.
    days = [
      ([row for row in rows if row['path'] and str(row['id']) in data['stages']], colour)
      for rows, (colour, _strength) in ((data['runs'], FAR), (data['rides'], WHEELS))
    ]
    layers = [(routes(rows), colour, 1) for rows, colour in days if rows]
    box = None if layers else box
  face = avatars.one(rider_db)
  drawn = og_image.routes_card(
    layers,
    box,
    name=rider_db.name,
    big=dotted(total),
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
  return picture_response(drawn)


@app.route('/@duo/', methods=['POST'])
@with_rider
def duo_save(rider_db):
  """The file with the runs and the rides."""
  if not duo.can_add(viewer()):
    flask.abort(404)
  if not DuoForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('duo')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  try:
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    runs, rides, rest = duo.clean(json.loads(raw))
  except ValueError:
    flask.flash('This is not a file of runs and rides.', category='danger')
  else:
    save(runs, rides, rest)
    flask.flash('%d runs and %d rides are in.' % (len(runs), len(rides)), category='success')
  return flask.redirect(flask.url_for('duo_page'))


class DuoPhoto(Place, name='duo'):
  """The photo of the member it is about, in the place of the one before."""

  def may_add(self):
    return duo.can_add(auth.current_user_db())

  def add(self, picked):
    full = photo.full_and_thumb(picked.jpeg())[0]
    model.RunPicture(id=PHOTO, version=uuid.uuid4().hex, data=full).put()
