"""Photos from Google Photos (google_photos.py): the only way one gets on the site,
but for the camera on a profile (Lipis, 2026-12-27). Step by step:

1. The button (macro/google_photos.html) asks Google for the permission, once for
   everyone, and never at sign-in. The first time a page of ours says why (heads_up). The answer comes to the address sign-in has
   (auth/google.py), so nothing more has to be set up at Google.
2. Back on the page the button opens Google's own page to pick in.
3. site/google-photos.ts asks here until they are done, then for one photo at a
   time.

Whatever takes photos is a Place, next to the pages it is for. What is needed in
between is in their own cookie, for an hour at most.
"""

import base64
import functools
import logging
import time

import flask
import flask_wtf
from authlib.common.security import generate_token
from authlib.integrations.flask_client import OAuthError

import auth
from auth.google import google_config
from auth.google import heads_up
from auth.google import said_yes
import config
import google_photos
from i18n import gettext as _
import util

from main import app

PICKING = 'google_photos'
ASKED = 'google_photos_state'
PLACES = {}  # by name

google_photos_app = auth.create_oauth_app(
  dict(google_config, client_kwargs={'scope': google_photos.SCOPE}), 'google_photos'
)


class Place:
  """Somewhere that takes photos: class SummitPhotos(Place, name='summit'). `ref`
  is which one, where there are many. Together they are its `where`: summit/<ref>."""

  guests = False  # whether it asks may_add of those who are no members too

  def __init_subclass__(cls, name):
    super().__init_subclass__()
    PLACES[name] = cls

  def __init__(self, ref):
    self.ref = ref

  def may_add(self):
    """Whether whoever is signed in may. For the rest there is no such place."""
    raise NotImplementedError

  def room(self):
    """How many more fit. One that takes the place of another always does."""
    return 1

  def about(self):
    """The ids of the members who are going to be in it, where that is known."""
    return []

  def add(self, picked):
    """Keeps a google_photos.Photo. Returned, a JPEG goes to the page instead: it
    isn't kept yet."""
    raise NotImplementedError


class PickForm(flask_wtf.FlaskForm):
  """Only for the CSRF token. It outlasts a page left open on a phone: the usual
  hour doesn't."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def who():
  """Whose account it is, by its id, or whoever is only in the family (auth.FAMILY)."""
  return auth.account_id() or flask.session.get(auth.FAMILY)


def signed_in(f):
  """auth.account_required, and those who are only in the family are in too."""
  with_account = auth.account_required(f)

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    return (f if who() else with_account)(*args, **kwargs)

  decorated_function.takes_outsiders = True  # to the places that ask them (Place.guests)
  return decorated_function


def place_of(where):
  name, _slash, ref = (where or '').partition('/')
  return PLACES[name](ref) if name in PLACES else None


def place_or_404(where):
  place = place_of(where)
  if not place or not (auth.is_logged_in() or place.guests) or not place.may_add():
    flask.abort(404)
  return place


def picking(where):
  """The picking of theirs that is still open for this place, or None. One that
  is over, or of whoever had the browser before, is forgotten."""
  now = flask.session.get(PICKING)
  if now and (now['user'] != who() or now['until'] < time.time()):
    flask.session.pop(PICKING)
    return None
  return now if now and now.get('where') == where else None


app.jinja_env.globals.update(google_picking=picking, google_photos_form=PickForm)


def sorry(back):
  flask.session.pop(PICKING, None)
  flask.flash(_('Το Google Photos δεν άνοιξε. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(back)


@app.route('/google-photos/', methods=['POST'])
@signed_in
def google_photos_ask():
  where = flask.request.form.get('where')
  place_or_404(where)
  if not PickForm().validate_on_submit():
    flask.abort(400)
  if not config.CONFIG_DB.has_google:
    flask.abort(404)
  first = heads_up(
    'photos', _('Για να διαλέξεις φωτογραφίες. Βλέπουμε μόνο όσες διαλέξεις, και μόνο τώρα.')
  )
  if first:
    return first
  back = util.get_next_url()  # the page with the button
  state = generate_token()
  flask.session[ASKED] = {'state': state, 'where': where, 'back': back}
  try:
    return google_photos_app.authorize_redirect(
      flask.url_for('google_authorized', _external=True), state=state
    )
  except Exception:  # Google can't be reached
    logging.exception('google photos')
    return sorry(back)


@app.route('/google-photos/back/')
@signed_in
def google_photos_back():
  asked = flask.session.pop(ASKED, None)
  if not asked or asked['state'] != flask.request.args.get('state'):
    flask.abort(404)
  room = place_or_404(asked['where']).room()
  if room < 1:
    return flask.redirect(asked['back'])
  try:
    token = google_photos_app.authorize_access_token()
    session_id, uri = google_photos.open_session(token['access_token'], room)
  except OAuthError, google_photos.GooglePhotosError, KeyError:
    logging.exception('google photos')
    return sorry(asked['back'])
  said_yes('photos')
  flask.session[PICKING] = {
    'user': who(),
    'where': asked['where'],
    'token': token['access_token'],
    'id': session_id,
    'uri': uri,
    'until': int(time.time()) + min(int(token.get('expires_in') or 3600), 3600) - 60,
  }
  return flask.redirect(asked['back'])


def close(now):
  google_photos.close_session(now['token'], now['id'])
  flask.session.pop(PICKING, None)


@app.route('/google-photos/add/', methods=['POST'])
@signed_in
def google_photos_add():
  """Without `n`, whether they are done and how many they picked; then the nth of
  them, from 0."""
  where = flask.request.form.get('where')
  place = place_or_404(where)
  if not PickForm().validate_on_submit():
    flask.abort(400)
  now = picking(where)
  n = flask.request.form.get('n', type=int)
  if not now:
    if n:  # the hour was over before they were all in
      flask.flash(_('Κάποιες δεν ανέβηκαν. Δοκίμασε ξανά.'), category='danger')
    return flask.jsonify(gone=True)
  try:
    if n is None and not google_photos.is_done(now['token'], now['id']):
      return flask.jsonify(waiting=True)
    items = google_photos.picked(now['token'], now['id'])
  except google_photos.GooglePhotosError:
    logging.exception('google photos')
    return flask.jsonify(error=True)
  if n is None:
    if not items:
      flask.flash(_('Μόνο φωτογραφίες, όχι βίντεο.'), category='danger')
      close(now)
    return flask.jsonify(total=len(items))

  answer = {}
  if 0 <= n < len(items):
    try:
      jpeg = place.add(google_photos.Photo(now['token'], items[n]))
      if jpeg:
        answer['photo'] = base64.b64encode(jpeg).decode()
    except Exception:  # whatever is wrong with this one, the rest still come in
      logging.exception('google photos')
      flask.session[PICKING] = now = {**now, 'failed': True}
  if n + 1 >= len(items):
    if now.get('failed'):
      flask.flash(
        _('Κάποιες δεν ανέβηκαν. Δοκίμασε ξανά.')
        if len(items) > 1
        else _('Δεν έγινε. Δοκίμασε ξανά.'),
        category='danger',
      )
    close(now)
  return flask.jsonify(answer)
