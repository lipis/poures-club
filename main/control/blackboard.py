"""The blackboard on the page of the Academy (blackboard.py): what each of us finds on it, what
whoever writes on it does there, and the address of its photo."""

from datetime import datetime
import random

import flask

import academy
import academy_store
import auth
import blackboard
import outings
import photo
import slam_store

from i18n import gettext as _
from main import app
from .academy import may_or_404
from .google_photos import Place
from .history import viewer
from .team import TeamTapForm
from .team import tapped_or_400


class PhotoOfCrew(Place, name='blackboard'):
  """There is one, so there is no ref."""

  def may_add(self):
    return bool(academy_store.branch() and academy.runs_garmin(auth.current_user_db()))

  def add(self, picked):
    full, small, size = photo.full_and_thumb(picked.jpeg())
    at, _hour = picked.taken()
    day = at.date() if at else slam_store.today()
    blackboard.hang(auth.current_user_db(), (full, small), size, day)


@app.template_global('blackboard')
def shown():
  """What macro/blackboard.html shows to whoever is looking, None when there is nothing on it
  for them."""
  me, board_db, now = viewer(), blackboard.read(), datetime.utcnow()
  line, writes = blackboard.says(board_db, now), academy.runs_garmin(me)
  has_photo = bool(board_db.photo and outings.sees(me))
  if not (line or has_photo or writes):
    return None
  return {
    'line': line,
    'by': board_db.line_by.get() if line else None,
    'day': slam_store.local_date(board_db.line_at) if line else None,
    'photo': {
      'day': board_db.photo_day,
      'width': board_db.width,
      'height': board_db.height,
      **{size: photo_url(board_db.photo, size) for size in blackboard.SIZES},
    }
    if has_photo
    else None,
    'writes': writes,
    'last': blackboard.last(board_db, now),
    'longest': blackboard.LINE,
    'ideas': random.sample([_(idea) for idea in blackboard.IDEAS], len(blackboard.IDEAS)),
    'tap': TeamTapForm() if writes else None,
  }


def photo_url(version, size):
  return flask.url_for('blackboard_photo', version=version, size=size)


@app.route('/academy/board/<version>-<any(full, small):size>.jpg')
def blackboard_photo(version, size):
  """It has the door that it has on the page."""
  sees = academy_store.branch() and outings.sees(viewer())
  data = blackboard.image(version, size) if sees else None
  if not data:
    flask.abort(404)
  response = flask.Response(data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


###############################################################################
# For whoever writes on it
###############################################################################
def there():
  return flask.redirect(flask.url_for('academy_home', _anchor='board'))


@app.route('/academy/board/', methods=['POST'])
def blackboard_write():
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  blackboard.write(me, flask.request.form.get('text'), datetime.utcnow())
  return there()


@app.route('/academy/board/<any(wipe, bring_back):do>/', methods=['POST'])
def blackboard_wipe(do):
  """bring_back is the Undo of it."""
  may_or_404(academy.runs_garmin)
  tapped_or_400()
  blackboard.wipe(do == 'wipe')
  return there()


@app.route('/academy/board/photo/down/', methods=['POST'])
def blackboard_photo_down():
  may_or_404(academy.runs_garmin)
  tapped_or_400()
  blackboard.take_down()
  return there()
