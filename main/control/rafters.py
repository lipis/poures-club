"""The marathons of one member and every run of theirs (rafters.py). A hidden
page: only the list in the admin and their own profile (own_pages.py) lead to it.
Its address is a secret, and who gets in is in control/secret_page.py."""

import base64
import json
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import avatars
import garmin_club
import i18n
import model
import my_runs
import og_cards
import photo
import rafters
import road
import slam_store

from i18n import gettext as _
from i18n import plural

from main import app
from . import watch
from .history import viewer
from .my_runs import lap_tips
from .my_runs import seconds_ahead
from .og import brand
from .og import drawn
from .og import jpg
from .road import hidden
from .secret_page import page_title

MOST_BYTES = 8 * 1024 * 1024  # of the file
FILE = 'rafters'  # the model.RunLog with all of it
PHOTO = 'rafters-photo'  # the model.RunPicture with the photo that came in it
# Goes up with every change to what rafters.clean() makes of a file. The page then
# waits for the file again, with the form there to add it.
EDITION = 1


class RaftersForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def rider_or_404():
  rider_db = model.User.get_by('username', rafters.RIDER)
  if not rider_db or not rider_db.active:
    flask.abort(404)
  return rider_db


def saved():
  """What rafters.clean() found in the file, or None."""
  file_db = model.RunLog.get_by_id(FILE)
  return file_db.data if file_db and file_db.data['edition'] == EDITION else None


def page_file(rider_db):
  """The same with what came since from their watch, if it isn't a Garmin (watches.py):
  the rides are among the other sports here."""
  data = watch.fresh(rider_db, saved())
  if data and data.get('more'):
    rides = [{key: ride[key] for key in ('at', 'm', 's')} for ride in data['rides']]
    data['others'] = data['others'] + [ride | {'kind': 'ride'} for ride in rides]
  return data


def photo_in(data):
  """The photo of the file, a JPEG in base64, as the page shows it: (data, (width,
  height)), or None. ValueError if it isn't one."""
  if not data.get('photo'):
    return None
  try:
    full, _thumb, size = photo.full_and_thumb(base64.b64decode(data['photo'], validate=True))
  except (TypeError, photo.PhotoError) as error:
    raise ValueError('Not a photo') from error
  return full, size


@ndb.transactional(xg=True)
def save(data, found):
  """A new file in the place of the old one, with its photo or without any."""
  picture = None
  if found:
    full, (width, height) = found
    picture = {'version': uuid.uuid4().hex, 'width': width, 'height': height}
    model.RunPicture(id=PHOTO, version=picture['version'], data=full).put()
  else:
    ndb.Key(model.RunPicture, PHOTO).delete()
  model.RunLog(id=FILE, data=data | {'edition': EDITION, 'photo': picture}).put()


def run_tip(run):
  """What a run of the timeline says when it is picked: its day, how far, its time,
  its pace and its name, or what they said about it."""
  return '|'.join(
    [
      i18n.format_date(my_runs.day_of(run)),
      '%s %s' % (i18n.format_number(run['m'] / 1000, 1), _('χλμ.')),
      garmin_club.format_time(run['s']),
      garmin_club.format_pace(my_runs.pace(run)),
      run['name'] or run['said'],
    ]
  )


def days_since(run):
  return max(0, (slam_store.today() - my_runs.day_of(run)).days)


def page_data(data):
  runs, others = data['runs'], data['others']
  lanes = rafters.lanes(runs)
  last = lanes[-1]['run']
  day = my_runs.day_of(last)
  goal = my_runs.against(last, data['goal']) if last['s'] < data['goal'] else None
  duel = rafters.duel(runs)
  after = rafters.since(runs, day)
  return {
    'words': data['words']['el' if i18n.get_lang() == 'el' else 'en'],
    'photo': data.get('photo'),
    'until': my_runs.date.fromisoformat(data['until']),
    'watch': data['watch'],
    'limit': data['goal'],
    'lanes': lanes,
    'last': last,
    'days': days_since(last),
    'goal': goal,
    'turn': rafters.turn(goal) if goal else None,
    'goal_tips': lap_tips(goal['points'], seconds_ahead) if goal else [],
    'timeline': rafters.timeline(runs),
    'first': my_runs.day_of(runs[0]),
    'runs': len(runs),
    'km': road.km(runs),
    'hours': road.hours(runs),
    'burned': sum(run['kcal'] for run in runs),
    'duel': duel,
    'score': rafters.score(duel),
    'after': {
      'runs': len(after),
      'km': road.km(after),
      'longest': max((run['m'] for run in after), default=0) / 1000,
      'sports': rafters.sports(rafters.since(others, day)),
    },
    'sports': rafters.sports(others),
  }


@app.route('/@rafters/')
def rafters_page():
  rider_db = rider_or_404()
  data = page_file(rider_db)
  may_add = rafters.can_add(viewer())
  if not data and not may_add:
    flask.abort(404)
  page = page_data(data) if data else None
  link = {}
  if page:
    since = plural(page['days'], 'μέρα χωρίς μαραθώνιο', 'μέρες χωρίς μαραθώνιο')
    link = {
      'share_title': '%s: %s %s' % (rider_db.name, i18n.format_number(page['days']), since),
      'description': page['words']['title'],
      'og_image_alt': rider_db.name,
    }
  return hidden(
    flask.render_template(
      'rafters.html',
      html_class='rafters-page',
      title=page_title('rafters'),
      og_image=flask.url_for('og_rafters'),
      rider=rider_db,
      form=RaftersForm() if may_add else None,
      log=my_runs,
      garmin=garmin_club,
      run_tip=run_tip,
      page=page,
      **link,
    )
  )


@app.route('/@rafters/link.jpg')
def og_rafters():
  """The top of the page: the marathons on the ceiling and the days since the last one."""
  rider_db = rider_or_404()
  data = page_file(rider_db)
  if not data:  # that of their profile, until the page has its file
    return flask.redirect(flask.url_for('og_player', username=rafters.RIDER))
  runs = rafters.marathons(data['runs'])
  first, last = runs[0]['at'][:4], runs[-1]['at'][:4]
  days = days_since(runs[-1])
  photo_db = model.RunPicture.get_by_id(PHOTO) if data.get('photo') else None
  card = drawn(
    og_cards.rafters_card,
    rider_db.name,
    '42.195',
    '%s–%s' % (first, last),
    [(run['at'][:4], garmin_club.format_time(run['s'])) for run in runs[-4:]],
    data['words']['el']['kicker'],
    i18n.format_number(days),
    'μέρα χωρίς μαραθώνιο' if days == 1 else 'μέρες χωρίς μαραθώνιο',
    photo_db.data if photo_db else None,
    (None if photo_db else avatars.one(rider_db), rider_db.name),
    brand(),
  )
  return jpg(card, 3600, private=True)


@app.route('/@rafters/<version>.jpg')
def rafters_photo(version):
  rider_or_404()
  photo_db = model.RunPicture.get_by_id(PHOTO)
  if not photo_db or photo_db.version != version:
    flask.abort(404)
  response = hidden(flask.Response(photo_db.data, mimetype='image/jpeg'))
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/@rafters/', methods=['POST'])
def rafters_save():
  rider_or_404()
  if not rafters.can_add(viewer()):
    flask.abort(404)
  if not RaftersForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('rafters')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  try:
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    file = json.loads(raw)
    data, found = rafters.clean(file), photo_in(file)
  except ValueError:
    flask.flash('This is not a file of runs with a marathon.', category='danger')
  else:
    save(data, found)
    flask.flash('%d runs are in.' % len(data['runs']), category='success')
  return flask.redirect(flask.url_for('rafters_page'))
