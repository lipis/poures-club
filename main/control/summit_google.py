"""Photos of a summit from Google Photos (google_photos.py), step by step:

1. The button asks Google for the permission, once for each member, and never
   at sign-in. The answer comes to the address sign-in has (auth/google.py), so
   nothing more has to be set up at Google.
2. Back on the summit the button opens Google's page to pick in.
3. site/summits.ts asks here until they are done, then for one photo at a time.

What is needed in between is in the member's own cookie, for an hour at most.
"""

import logging
import time

import flask
from authlib.common.security import generate_token
from authlib.integrations.flask_client import OAuthError

import auth
from auth.google import google_config
import config
import google_photos
from i18n import gettext as _
import photo

from main import app
from .summit import (
  SummitTapForm,
  can_open,
  get_summit,
  photos_of,
  readers_only,
  room_for,
  save_photo,
  set_cover,
  summit_url,
  wants_cover,
)

PICKING = 'google_photos'
ASKED = 'google_photos_state'

google_photos_app = auth.create_oauth_app(
  dict(google_config, client_kwargs={'scope': google_photos.SCOPE}), 'google_photos'
)


def picking(ref):
  """The picking of this member that is still open for this summit, or None. One
  that is over, or of whoever had the browser before, is forgotten."""
  now = flask.session.get(PICKING)
  if now and (now['user'] != auth.current_user_id() or now['until'] < time.time()):
    flask.session.pop(PICKING)
    return None
  return now if now and now['ref'] == ref else None


def sorry(ref):
  flask.session.pop(PICKING, None)
  flask.flash(_('Το Google Photos δεν άνοιξε. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(summit_url(ref))


@app.route('/summits/<ref>/google/', methods=['POST'])
@readers_only
def summit_google(ref):
  get_summit(ref)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  if not config.CONFIG_DB.has_google:
    flask.abort(404)
  state = generate_token()
  flask.session[ASKED] = {'state': state, 'ref': ref, 'cover': wants_cover()}
  try:
    return google_photos_app.authorize_redirect(
      flask.url_for('google_authorized', _external=True), state=state
    )
  except Exception:  # Google can't be reached
    logging.exception('google photos')
    return sorry(ref)


@app.route('/summits/google/back/')
@auth.login_required
def summit_google_back():
  asked = flask.session.pop(ASKED, None) or {}
  if not asked or asked['state'] != flask.request.args.get('state'):
    flask.abort(404)
  ref = asked['ref']
  summit_db = get_summit(ref)
  if not can_open(auth.current_user_db(), summit_db):
    flask.abort(404)
  cover = asked.get('cover', False)
  room = room_for(summit_db, cover)
  if room < 1:
    return flask.redirect(summit_url(ref))
  try:
    token = google_photos_app.authorize_access_token()
    session_id, uri = google_photos.open_session(token['access_token'], room)
  except OAuthError, google_photos.GooglePhotosError, KeyError:
    logging.exception('google photos')
    return sorry(ref)
  flask.session[PICKING] = {
    'user': auth.current_user_id(),
    'ref': ref,
    'cover': cover,
    'token': token['access_token'],
    'id': session_id,
    'uri': uri,
    'until': int(time.time()) + min(int(token.get('expires_in') or 3600), 3600) - 60,
  }
  return flask.redirect(flask.url_for('summit_view', ref=ref) if cover else summit_url(ref))


@app.route('/summits/<ref>/google/add/', methods=['POST'])
@readers_only
def summit_google_add(ref):
  """The nth photo of what they picked. {'waiting'} while they are at it."""
  summit_db = get_summit(ref)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  now = picking(ref)
  if not now:
    return flask.jsonify(gone=True)
  n = max(0, flask.request.form.get('n', 0, type=int))
  try:
    if n == 0 and not google_photos.is_done(now['token'], now['id']):
      return flask.jsonify(waiting=True)
    items = google_photos.picked(now['token'], now['id'])
  except google_photos.GooglePhotosError:
    logging.exception('google photos')
    return flask.jsonify(error=True)
  failed = 0
  if n < len(items):
    cover = now.get('cover', False)
    photo_id = add_picked(summit_db, now['token'], items[n], room_for(summit_db, cover))
    failed = int(not photo_id)
    if photo_id and cover:
      set_cover(summit_db, photo_id)
  if failed:
    flask.session[PICKING] = now = {**now, 'failed': now.get('failed', 0) + 1}
  if n + 1 >= len(items):
    if now.get('failed'):
      flask.flash(_('Κάποιες δεν ανέβηκαν. Δοκίμασε ξανά.'), category='danger')
    google_photos.close_session(now['token'], now['id'])
    flask.session.pop(PICKING, None)
  return flask.jsonify(total=len(items))


def add_picked(summit_db, token, item, room):
  """The id of its photo, or None when it can't be added. One that is here
  already, from another tap or another day, isn't added twice."""
  for photo_db in photos_of(summit_db):
    if photo_db.google_id == item['id']:
      return photo_db.key.id()
  if room < 1:
    return None
  try:
    return save_photo(
      summit_db,
      google_photos.download(token, item),
      google_photos.taken(token, item, summit_db.lon),
      google_id=item['id'],
    )
  except google_photos.GooglePhotosError, photo.PhotoError, KeyError:
    logging.exception('google photos')
    return None


def picking_for(ref, cover):
  """The button to pick is where they asked: on the big photo or at the photos."""
  now = picking(ref)
  return now if now and now.get('cover', False) == cover else None


app.jinja_env.globals['google_picking'] = picking_for
