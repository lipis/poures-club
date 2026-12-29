"""/42195/, every run of one member (my_runs.py). A hidden page: only an easter egg
(eggs.py), the list in the admin and its owner's own profile (own_pages.py) lead to
it. Everybody may look, and only the one who runs may add to it."""

import functools
import io
import itertools
import json
import re
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
import avatars
import config
import doors
import garmin_club
import i18n
import model
import my_runs
import og_image
import run_story
import slam_store

from i18n import gettext as _

from main import app
from . import watch
from .history import viewer
from .og import brand
from .og import png

MOST_BYTES = 8 * 1024 * 1024  # of a file with runs

# What the film is made of, and in what pieces it is saved and sent. A player that
# asks for all the rest of it gets the next few seconds, and asks again.
FILES = {'film.mp4': 'video/mp4', 'cover.jpg': 'image/jpeg', 'medals.jpg': 'image/jpeg'}
PART = 1000 * 1000
SIP = 4 * PART

# The line of a run on the picture of the link, and of one with a marathon in it:
# the colour, oc-orange-7 or oc-yellow-6, and how much of it. The same as on the big
# map of the page (my-runs.css, my-runs.ts).
LINE = (247, 103, 7), 0.13
LONG = (250, 176, 5), 0.35
# Goes up when that picture changes, so that chat apps fetch the new one.
PICTURE = 2
STORY = 3  # the same for the story pictures


class RunsForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def with_owner(f):
  """Hands over the member whose runs they are. Without one there is no page."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    owner_db = model.User.get_by('username', my_runs.OWNER)
    if not my_runs.is_owner(owner_db):
      flask.abort(404)
    return f(owner_db, *args, **kwargs)

  return decorated_function


def saved(owner_db):
  log_db = model.RunLog.get_by_id(owner_db.key.id())
  if log_db and log_db.data.get('doors') != doors.EDITION:
    # Again, after a change to it, and not over a file that comes in at the same time.
    log_db = ndb.transaction(lambda: save(owner_db, log_db.key.get().data))
  return log_db.data if log_db else None


def save(owner_db, data):
  """Keeps the runs, with no door on their maps (doors.py)."""
  doors.hide(data['runs'], [], config.SECRET_KEY)
  log_db = model.RunLog(id=owner_db.key.id(), data=data | {'doors': doors.EDITION})
  log_db.put()
  return log_db


def page_file(owner_db):
  """The same with what came since from their watch, if it isn't a Garmin (watches.py)."""
  return watch.fresh(owner_db, saved(owner_db))


def saved_film(owner_db):
  """The film once all of it is here, else None."""
  film_db = model.RunFilm.get_by_id(owner_db.key.id())
  return film_db if film_db and film_db.data and set(FILES) <= set(film_db.files) else None


def part_keys(version, first, end):
  """Where the bytes from first up to end of a file are."""
  numbers = range(first // PART, (end - 1) // PART + 1)
  return [ndb.Key(model.RunFilmPart, '%s-%d' % (version, number)) for number in numbers]


def hidden(response):
  response = flask.make_response(response)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, no-cache'
  return response


def read_file(version, first, end):
  """The bytes from first up to end of a file, in pieces, or None if they are
  gone. A few pieces at a time, as Safari asks for the whole film at once and the
  server doesn't have the memory to hold it many times over."""
  data = []
  for keys in itertools.batched(part_keys(version, first, end), SIP // PART, strict=False):
    parts = ndb.get_multi(keys)
    if not all(parts):
      return None
    data += [part.data for part in parts]
  data[-1] = data[-1][: (end - 1) % PART + 1]
  data[0] = data[0][first % PART :]
  return data


def layers(runs):
  """The routes for a map of them all, the ones with a marathon on top."""
  marathon = lambda run: my_runs.marathons(run['m']) > 0
  routes = lambda wanted: (
    piece for run in runs if marathon(run) == wanted for piece in my_runs.pieces(run)
  )
  return [(routes(False), *LINE), (routes(True), *LONG)]


def story_link(endpoint, version, file, **kwargs):
  """What the box with a story picture needs (macro/story.html)."""
  url = functools.partial(
    flask.url_for, endpoint, lang=i18n.get_lang(), v='%s-%d' % (version, STORY), **kwargs
  )
  return {'url': url(), 'download': url(download=1), 'file': file}


def story_lang():
  """The language a story picture is asked in, else the reader's."""
  if flask.request.args.get('lang') in i18n.LANGUAGES:
    flask.g.lang = flask.request.args['lang']
  return i18n.get_lang()


def story_address(url):
  """The address of the page as it is written on its story picture."""
  return re.sub(r'^www\.', '', flask.request.host) + url.rstrip('/')


def story_answer(name, version, photo, draw, file):
  """A story picture, kept like the picture of the link. draw() makes it."""
  version = '%s-%d' % (version, STORY)
  name = '%s-story-%s' % (name, story_lang())
  picture_db = model.RunPicture.get_by_id(name)
  if picture_db and picture_db.version == version:
    drawn = picture_db.data
  else:
    drawn = draw()
    if photo:  # else its place has initials, for this time
      model.RunPicture(id=name, version=version, data=drawn).put()
  response = hidden(flask.Response(drawn, mimetype='image/jpeg'))
  # The address changes with the picture (v), so a copy can be kept long.
  age = 86400 if flask.request.args.get('v') else 300
  response.headers['Cache-Control'] = 'public, max-age=%d' % age
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % file
  return response


def picture_version(owner_db, data):
  """Changes with whatever is on the picture of the link."""
  face = avatars.version(owner_db)
  return '%s-%d-%d-%d' % (data['until'], len(data['runs']), face, PICTURE)


def picture(owner_db, data):
  """The picture of a link to the page, drawn only when there is something new on
  it. The words on it are always in Greek, like on all the others."""
  version = picture_version(owner_db, data)
  picture_db = model.RunPicture.get_by_id(owner_db.key.id())
  if picture_db and picture_db.version == version:
    return picture_db.data
  runs = data['runs']
  total = my_runs.count(runs)
  number = lambda value: f'{round(value):,}'.replace(',', '.')
  photo = avatars.one(owner_db)
  drawn = og_image.routes_card(
    layers(runs),
    my_runs.map_box(runs) or [0, 0, 1, 1],
    name=owner_db.nickname or owner_db.name,
    big=number(total['km']),
    unit='χλμ.',
    line='%s τρεξίματα' % number(total['runs']),
    stats=[
      ('Half', number(total['halves'])),
      ('Full', number(total['marathons'])),
      ('Ultra', number(total['ultras'])),
    ],
    photo=photo,
    founder=owner_db.founder,
    brand=brand(),
  )
  if photo:  # else its place has initials, for this time
    model.RunPicture(id=owner_db.key.id(), version=version, data=drawn).put()
  return drawn


def draw_story(owner_db, data, photo):
  """The routes, what they add up to and the marathon under three hours."""
  runs = data['runs']
  total, three = my_runs.count(runs), my_runs.under_three(runs)
  number = i18n.format_number
  return run_story.runs_story(
    layers(runs),
    my_runs.map_box(runs) or [0, 0, 1, 1],
    name=owner_db.nickname or owner_db.name,
    big=number(total['km']),
    unit=_('χλμ.'),
    line=_('{n} τρεξίματα', n=number(total['runs'])),
    stats=[
      ('Half', number(total['halves'])),
      ('Full', number(total['marathons'])),
      ('Ultra', number(total['ultras'])),
    ],
    photo=photo,
    founder=owner_db.founder,
    race={
      'route': my_runs.route_of(three['run']),
      'time': garmin_club.format_time(three['run']['s']),
      'name': three['run']['name'],
      'label': _('Κάτω από τρεις ώρες'),
    }
    if three
    else None,
    brand=brand(),
    link=story_address(flask.url_for('my_runs_page')),
  )


def seconds_ahead(point):
  return '%s%d″' % ('−' if point['ahead'] < 0 else '+', round(abs(point['ahead'])))


def lap_tips(points, what):
  """What each lap says under the pointer: where it ended, what(point), and its
  pace and heart rate."""
  tips = []
  for point in points:
    lap = point['lap']
    km = '%s %s' % (i18n.format_number(point['km'], 1 if point['km'] % 1 else 0), _('χλμ.'))
    pace = garmin_club.format_pace(lap[1] / lap[0] * 1000)
    beat = ', %d %s' % (lap[3], _('σφυγμοί')) if lap[3] else ''
    tips.append('|'.join([km, what(point), pace + beat]))
  return tips


@app.route('/42195/')
@with_owner
def my_runs_page(owner_db):
  data = page_file(owner_db)
  mine = my_runs.is_owner(viewer())
  if not data and not mine:
    flask.abort(404)
  page, link = {}, {}
  if data:
    runs, until = data['runs'], my_runs.date.fromisoformat(data['until'])
    marathon = lambda run: my_runs.marathons(run['m'])
    km = lambda run: run['m'] / 1000
    lines = my_runs.race_of_years(runs, until)
    three, long = my_runs.under_three(runs), my_runs.longest(runs)
    three_tips = lap_tips(three['points'], seconds_ahead) if three else []
    if three and three['more']:
      more = three['more']
      pace = garmin_club.format_pace(more['seconds'] / more['meters'] * 1000)
      three_tips.append('|'.join(['+%d %s' % (more['meters'], _('μ.')), seconds_ahead(more), pace]))
    film_db = saved_film(owner_db)
    # Not every run knows its heart rate.
    beats = sum(run['hr'] * run['s'] / 60 for run in runs)
    page = {
      'until': until,
      'watch': data['watch'],
      'first': my_runs.day_of(runs[0]),
      'last': my_runs.day_of(runs[-1]),
      'total': my_runs.total(runs, until),
      'share': story_link('my_runs_story', picture_version(owner_db, data), '42195.jpg'),
      'three': three,
      'three_tips': three_tips,
      'long': long,
      'long_tips': lap_tips(
        long['points'][1:], lambda point: my_runs.clock(long['run'], point['at'])
      )
      if long
      else [],
      'film': film_db and film_db.data | my_runs.timelapse(film_db.data, runs),
      'files': film_db and {name: version for name, (version, _size) in film_db.files.items()},
      'story': my_runs.story(runs),
      'years': my_runs.years(runs, until),
      'lines': lines,
      'labels': my_runs.end_labels(lines),
      'calendar': my_runs.calendar(runs, until),
      'paces': my_runs.paces(runs),
      'bests': my_runs.bests(runs),
      'wall': my_runs.wall(runs),
      'places': my_runs.places(runs),
      'today': my_runs.on_this_day(runs, slam_store.today()),
      'week': my_runs.best_days(runs, 7, km),
      'month': my_runs.best_days(runs, 30, km),
      'fortnight': my_runs.best_days(runs, 14, marathon),
      'streak': my_runs.streak(runs),
      'half_streak': my_runs.streak(runs, my_runs.HALF),
      'climbed': sum(run['up'] for run in runs),
      'steps': sum(run['steps'] for run in runs),
      'burned': sum(run['kcal'] for run in runs),
      'beats': beats,
      'pulse': beats / (sum(run['s'] for run in runs if run['hr']) / 60 or 1),
    }
    total = {key: i18n.format_number(page['total'][key]) for key in ('km', 'runs')}
    link = {
      'share_title': _(
        '{name}: {km} χλμ. με τα πόδια', name=owner_db.nickname or owner_db.name, km=total['km']
      ),
      'description': _(
        '{runs} τρεξίματα από τις {date}. Κάθε γραμμή είναι ένα από αυτά.',
        runs=total['runs'],
        date=i18n.format_date(page['first']),
      ),
      'og_image': flask.url_for('og_my_runs', v=picture_version(owner_db, data)),
      'og_image_alt': _('Όλες οι διαδρομές σε έναν χάρτη.'),
    }
  return hidden(
    flask.render_template(
      'my_runs.html',
      html_class='my-runs-page',
      title='42.195',
      **link,
      owner=owner_db,
      form=RunsForm() if mine else None,
      sees_doors=mine,
      log=my_runs,
      garmin=garmin_club,
      page=page,
    )
  )


@app.route('/og/42195.png')
@with_owner
def og_my_runs(owner_db):
  data = page_file(owner_db)
  if not data:
    flask.abort(404)
  response = png(picture(owner_db, data), 86400)
  response.headers['X-Robots-Tag'] = 'noindex'
  return response


@app.route('/42195/story.jpg')
@with_owner
def my_runs_story(owner_db):
  story_lang()  # also for the name of a run (watch.py)
  data = page_file(owner_db)
  if not data:
    flask.abort(404)
  photo = avatars.one(owner_db)
  return story_answer(
    owner_db.key.id(),
    picture_version(owner_db, data),
    photo,
    lambda: draw_story(owner_db, data, photo),
    '42195.jpg',
  )


@app.route('/42195/replay.json')
@with_owner
def my_runs_replay(owner_db):
  data = page_file(owner_db)
  if not data:
    flask.abort(404)
  return hidden(flask.jsonify(my_runs.replay(data['runs'])))


@app.route('/42195/<any("film.mp4", "cover.jpg", "medals.jpg"):name>')
@with_owner
def my_runs_file(owner_db, name):
  film_db = saved_film(owner_db)
  if not film_db:
    flask.abort(404)
  version, size = film_db.files[name]
  asked = flask.request.range
  span = asked.range_for_length(size) if asked else (0, size)
  if not span:
    flask.abort(416)
  first, end = span
  if asked and asked.ranges[0][1] is None:
    end = min(end, first + SIP)
  data = read_file(version, first, end)
  if not data:  # a new one is just taking its place
    flask.abort(404)
  response = hidden(flask.Response(data, 206 if asked else 200, mimetype=FILES[name]))
  response.content_length = end - first
  response.headers['Accept-Ranges'] = 'bytes'
  if asked:
    response.headers['Content-Range'] = 'bytes %d-%d/%d' % (first, end - 1, size)
  # The address has the version in it, so the browser can keep it for good, also
  # when their cookies change (Flask would say no to that).
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  response.set_etag(version)
  flask.session.accessed = False
  return response


def store(file):
  """Saves a file in its pieces: [version, bytes]."""
  version, size = uuid.uuid4().hex, 0
  for number, data in enumerate(iter(lambda: file.read(PART), b'')):
    model.RunFilmPart(id='%s-%d' % (version, number), data=data).put()
    size += len(data)
  return [version, size]


def save_film(owner_db, data, files):
  """The new facts and files of the film in the place of the ones it had."""
  member = owner_db.key.id()
  film_db = model.RunFilm.get_by_id(member) or model.RunFilm(id=member)
  old = [film_db.files[name] for name in files if name in film_db.files]
  film_db.data = data or film_db.data
  film_db.files = film_db.files | {name: store(file) for name, file in files.items()}
  film_db.put()
  for version, size in old:
    ndb.delete_multi(part_keys(version, 0, size))


def read_uploads(uploads):
  """What came with the form: the runs, the film's facts and the film's files.
  Raises ValueError for anything else."""
  runs, film, files = None, None, {}
  for upload in uploads:
    head = upload.read(16)
    upload.seek(0)
    if my_runs.is_film(head):
      files['film.mp4'] = upload
      continue
    raw = upload.read(MOST_BYTES + 1)
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    data = json.loads(raw)
    if not isinstance(data, dict):
      raise ValueError('Not a file of runs')
    if 'film' in data:
      film, pictures = my_runs.clean_film(data['film'])
      files.update({'%s.jpg' % name: io.BytesIO(jpeg) for name, jpeg in pictures.items()})
    if 'runs' in data or not film:
      runs = my_runs.clean(data)
  if not runs and not files:
    raise ValueError('Nothing in it')
  return runs, film, files


@app.route('/42195/', methods=['POST'])
@auth.login_required
@with_owner
def my_runs_save(owner_db):
  if not my_runs.is_owner(auth.current_user_db()):
    flask.abort(404)
  if not RunsForm().validate_on_submit():
    flask.abort(400)
  try:
    new, film, files = read_uploads(flask.request.files.getlist('runs'))
  except ValueError:
    flask.flash('This is not a file of runs.', category='danger')
    return flask.redirect(flask.url_for('my_runs_page'))
  if new:
    old = saved(owner_db)
    data = my_runs.merge(old, new)
    save(owner_db, data)
    added = len(data['runs']) - len(old['runs'] if old else [])
    flask.flash('%d new runs, %d in all.' % (added, len(data['runs'])), category='success')
  if files:
    save_film(owner_db, film, files)
    if saved_film(owner_db):
      flask.flash('The film is in.', category='success')
    else:
      flask.flash('The film is not whole yet, a file is missing.', category='warning')
  if new:
    picture(owner_db, page_file(owner_db))  # ready before a chat asks for it
  return flask.redirect(flask.url_for('my_runs_page'))
