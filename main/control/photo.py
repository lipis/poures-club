"""Player photos (one per player, a new one replaces the old): from Google Photos
or straight from the phone's camera, remove, and serve. The image itself lives in
model.UserPhoto, resized by photo.py."""

import time

import flask
import flask_wtf
import wtforms

import auth
import i18n
import model
import photo
import slam_store
import util

from main import app
from .google_photos import Place

_ = i18n.gettext


class PhotoForm(flask_wtf.FlaskForm):
  photo = wtforms.FileField()


app.jinja_env.globals['photo_form'] = PhotoForm

# The homepage "finish your profile" card asks for what's missing: a photo
# (the default robot/initials) and a phone for the club's WhatsApp. After
# "Later" it stays away for NUDGE_DAYS, then comes back while anything's missing.
NUDGE_DAYS = 7


class PhoneForm(flask_wtf.FlaskForm):
  phone = wtforms.StringField(filters=[util.phone_filter])


app.jinja_env.globals['phone_form'] = PhoneForm


def profile_missing(user_db):
  """What the card asks for, in order: 'photo', 'phone'."""
  missing = []
  if not user_db.has_photo():
    missing.append('photo')
  if not util.whatsapp_url(user_db.phone):
    missing.append('phone')
  return missing


def profile_nudge(user_db, today=None):
  """The missing bits to ask for on the homepage, [] when there's nothing to
  ask or the member closed the card less than NUDGE_DAYS ago. Nobody asks a new user
  for their phone."""
  if not user_db or not user_db.active or user_db.in_lobby:
    return []
  hidden = user_db.photo_hidden
  if hidden and ((today or slam_store.today()) - hidden).days < NUDGE_DAYS:
    return []
  return profile_missing(user_db)


app.jinja_env.globals['profile_nudge'] = profile_nudge


@app.route('/profile/photo/later/', methods=['POST'])
@auth.login_required
def photo_later():
  """The member closed the "finish your profile" card."""
  form = PhotoForm()
  if not form.validate_on_submit():
    flask.abort(400)
  user_db = auth.current_user_db()
  user_db.photo_hidden = slam_store.today()
  user_db.put()
  if flask.request.headers.get('X-Photo-Upload'):
    return flask.jsonify(hidden=True)
  return flask.redirect(flask.url_for('welcome'))


def _phone_back():
  """Back to the page the phone box was on, else home."""
  back = flask.request.form.get('next', '')
  if back.startswith('/') and not back.startswith('//'):
    return back
  return flask.url_for('welcome')


@app.route('/profile/phone/', methods=['POST'])
@auth.login_required
def phone_save():
  """The phone box on the "finish your profile" card and the founders' homepage card."""
  form = PhoneForm()
  if not form.validate_on_submit():
    flask.abort(400)
  phone = form.phone.data or ''
  if not util.is_valid_phone(phone):
    flask.flash(_('Γράψε το κινητό σου, π.χ. 69xxxxxxxx ή +44…'), category='danger')
    return flask.redirect(_phone_back())
  user_db = auth.current_user_db()
  user_db.phone = phone
  user_db.put()
  flask.flash(
    _('Το κινητό σου αποθηκεύτηκε. Το βλέπουν μόνο τα μέλη των Πουρέδων.'), category='success'
  )
  return flask.redirect(_phone_back())


def _user_for_photo(user_id):
  """The user whose photo changes: yourself, or anyone if you're an admin."""
  me = auth.account_db()
  if not user_id or user_id == me.key.id():
    return me
  if not me.admin:
    flask.abort(403)
  user_db = model.User.get_by_id(user_id)
  if not user_db:
    flask.abort(404)
  return user_db


def _back():
  url = flask.request.form.get('next') or ''
  if not url.startswith('/') or url.startswith('//'):
    url = flask.url_for('profile')
  if flask.request.headers.get('X-Photo-Upload'):
    # The upload script follows this itself, so the flash message waits for it.
    return flask.jsonify(next=url)
  return flask.redirect(url)


class ProfilePhoto(Place, name='photo'):
  """Goes to the page, where they choose a square of it, and comes back to
  photo_upload as one from the camera does."""

  guests = True  # so do the ones in the teams

  def may_add(self):
    me = auth.account_db()
    if not me:
      return False
    if self.ref == str(me.key.id()):
      return True
    return me.admin and self.ref.isdecimal() and bool(model.User.get_by_id(int(self.ref)))

  def about(self):
    return [int(self.ref)] if self.ref.isdecimal() else []

  def add(self, picked):
    return picked.jpeg()


@app.route('/profile/photo/', methods=['POST'])
@app.route('/profile/photo/<int:user_id>/', methods=['POST'])
@auth.account_required
def photo_upload(user_id=0):
  """The square of a photo, chosen in site/photo.ts."""
  user_db = _user_for_photo(user_id)
  form = PhotoForm()
  if not form.validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('photo')
  try:
    data = photo.square_jpeg(upload.read() if upload else b'')
  except photo.PhotoError:
    flask.flash(_('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
    return _back()

  model.UserPhoto(id=user_db.key.id(), data=data).put()
  user_db.photo = int(time.time() * 1000)
  user_db.put()
  flask.flash(_('Η φωτογραφία άλλαξε.'), category='success')
  return _back()


@app.route('/profile/photo/remove/', methods=['POST'])
@app.route('/profile/photo/<int:user_id>/remove/', methods=['POST'])
@auth.account_required
def photo_remove(user_id=0):
  user_db = _user_for_photo(user_id)
  form = PhotoForm()
  if not form.validate_on_submit():
    flask.abort(400)
  model.UserPhoto(id=user_db.key.id()).key.delete()
  user_db.photo = 0
  user_db.put()
  flask.flash(_('Η φωτογραφία αφαιρέθηκε.'), category='success')
  return _back()


@app.route('/photo/<int:user_id>/<int:version>.jpg')
def photo_serve(user_id, version):
  user_db = model.User.get_by_id(user_id)
  if not user_db or not user_db.photo:
    flask.abort(404)
  if version != user_db.photo:
    # An old link: send it to the current photo.
    return flask.redirect(user_db.avatar_url)
  photo_db = model.UserPhoto.get_by_id(user_id)
  if not photo_db:
    flask.abort(404)
  response = flask.make_response(photo_db.data)
  response.headers['Content-Type'] = 'image/jpeg'
  # The version in the URL changes with every upload, so cache for good.
  response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
  return response
