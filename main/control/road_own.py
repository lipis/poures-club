"""How whoever rides adds to the page of road.py by themselves (road_own.py): what they are
asked today, their photos, their lines, and the way to take one back.

The page itself asks nothing. question() is for a page of theirs where they look at it in
peace, with a form for each of its answers: a photo with the button of macro/google_photos.html
for 'road/<key>', and road_say or road_later with the key, which go back to where they were."""

import uuid

import flask

import auth
import photo
import road_own
import road_own_store
import secret_pages
import slam_store
import util

from main import app
from .google_photos import Place
from .road import hidden
from .road import page_file
from .road import with_rider
from .secret_page import TapForm

AT_ONCE = 50  # photos
SIZE = 1400  # pixels: as big as the page ever shows one


def is_rider(user_db):
  return secret_pages.is_about('road', user_db)


def may_add(user_db):
  """Whoever it is about, and whoever made the page."""
  return bool(user_db) and secret_pages.always_sees('road', user_db)


###############################################################################
# What they are asked
###############################################################################
def question(user_db, others=()):
  """The one of today for them, one of road_own.asks(), or None. others: more dicts with a key,
  for whatever else there is to ask them. Those come first, so that there is always one in
  all."""
  today = slam_store.today()
  own = road_own_store.saved() if is_rider(user_db) else None
  if own is None or road_own.is_over(own, today):
    return None
  first = road_own.due(others, own, today)
  data = page_file(user_db) if not first else None
  return first or (road_own.due(road_own.asks(data, own, today), own, today) if data else None)


def new_today():
  """Where on the page they find what they just gave, or None."""
  last = road_own_store.saved().get('last', {})
  if last.get('day') != slam_store.today().isoformat() or not last.get('spot'):
    return None
  return '%s#%s' % (flask.url_for('road_page'), last['spot'])


def given_today(user_db):
  """(the photo or the line that they gave today, where it is on their page), or None."""
  own = road_own_store.saved() if is_rider(user_db) else {}
  one = road_own.given(own, slam_store.today())
  return (one, new_today()) if one else None


def is_put_off(user_db):
  """Whether they said "later" today."""
  return is_rider(user_db) and road_own.is_put_off(road_own_store.saved(), slam_store.today())


def checked(may, *args):
  """The form of somebody who may, on the way to change something."""
  if not may(auth.current_user_db()) or not all(args):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)


@app.route('/@road/say/<key>/', methods=['POST'])
@auth.login_required
@with_rider
def road_say(rider_db, key):
  checked(is_rider, road_own.takes_line(key))
  text = ' '.join(flask.request.form.get('text', '').split())[: road_own.LETTERS]
  if text:
    road_own_store.change(road_own.say, key, text, slam_store.today(), uuid.uuid4().hex)
  return flask.redirect(util.get_next_url())


@app.route('/@road/later/<key>/', methods=['POST'])
@auth.login_required
@with_rider
def road_later(rider_db, key):
  checked(is_rider, road_own.KEY.fullmatch(key))
  road_own_store.change(road_own.put_off, key, slam_store.today())
  return flask.redirect(util.get_next_url())


###############################################################################
# The photos
###############################################################################
class RoadPhotos(Place, name='road'):
  """ref: the key of the question that they answer, or nothing from the end of the page."""

  def may_add(self):
    return may_add(auth.current_user_db()) and (not self.ref or road_own.takes_photo(self.ref))

  def room(self):
    return min(AT_ONCE, road_own.MOST - len(road_own_store.saved().get('photos', [])))

  def about(self):
    user_db = secret_pages.person_of('road')
    return [user_db.key.id()] if user_db else []

  def add(self, picked):
    """One that is there already isn't added twice, also when two of them have it."""
    known = road_own_store.saved().get('photos', [])
    one = next((one for one in known if one['google'] == picked.id), None)
    if not one:
      jpeg, (width, height) = photo.one_size(picked.jpeg(), SIZE)
      look = photo.look(jpeg)
      one = next((one for one in known if photo.alike(look, one['look'])), None)
    if not one:
      if self.room() < 1:
        raise photo.PhotoError('no room')
      is_sure = bool(picked.says[0])
      one = {
        'id': uuid.uuid4().hex,
        'google': picked.id,
        'look': look,
        'width': width,
        'height': height,
        'at': road_own.minute_of(picked.taken(), is_sure, self.ref, slam_store.today()),
        'for': self.ref,
        'added': slam_store.today().isoformat(),
      }
      road_own_store.add_photo(one, jpeg)
    if is_rider(auth.current_user_db()):
      road_own_store.change(road_own.answered, slam_store.today(), 'photo', 'photo-' + one['id'])


@app.route('/@road/own-<photo_id>.jpg')
@with_rider
def road_own_photo(rider_db, photo_id):
  photo_db = road_own_store.photo_key(photo_id).get()
  if not photo_db:
    flask.abort(404)
  response = hidden(flask.Response(photo_db.data, mimetype='image/jpeg'))
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/@road/own/<what>/delete/', methods=['POST'])
@auth.login_required
@with_rider
def road_take_back(rider_db, what):
  """what: the id of a photo or of a line of the day, or the part of the page with a line."""
  checked(may_add)
  road_own_store.take_back(what)
  return flask.redirect(flask.url_for('road_page') + '#own')
