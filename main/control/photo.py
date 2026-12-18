# coding: utf-8
"""Player photos: upload (one per player, a new one replaces the old), remove,
and serve. The image itself lives in model.UserPhoto, resized by photo.py."""

import time
from datetime import date

import flask
import flask_wtf
import wtforms

import auth
import i18n
import model
import photo

from main import app

_ = i18n.gettext


class PhotoForm(flask_wtf.FlaskForm):
  photo = wtforms.FileField()


app.jinja_env.globals['photo_form'] = PhotoForm

PHOTO_NUDGE_DAYS = 30


def photo_nudge(user_db):
  """The homepage "add your photo" card: for players without an uploaded photo.
  After they close it, it stays away for PHOTO_NUDGE_DAYS."""
  if not user_db or user_db.photo:
    return False
  hidden = user_db.photo_hidden
  return not hidden or (date.today() - hidden).days >= PHOTO_NUDGE_DAYS


app.jinja_env.globals['photo_nudge'] = photo_nudge


@app.route('/profile/photo/later/', methods=['POST'])
@auth.login_required
def photo_later():
  """The player closed the "add your photo" card."""
  form = PhotoForm()
  if not form.validate_on_submit():
    flask.abort(400)
  user_db = auth.current_user_db()
  user_db.photo_hidden = date.today()
  user_db.put()
  if flask.request.headers.get('X-Photo-Upload'):
    return flask.jsonify(hidden=True)
  return flask.redirect(flask.url_for('welcome'))


def _user_for_photo(user_id):
  """The user whose photo changes: yourself, or anyone if you're an admin."""
  me = auth.current_user_db()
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


@app.route('/profile/photo/', methods=['POST'])
@app.route('/profile/photo/<int:user_id>/', methods=['POST'])
@auth.login_required
def photo_upload(user_id=0):
  user_db = _user_for_photo(user_id)
  form = PhotoForm()
  if not form.validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('photo')
  try:
    data = photo.square_jpeg(upload.read() if upload else b'')
  except photo.PhotoError:
    flask.flash(_(u'Αυτό δεν άνοιξε σαν φωτογραφία. Δοκίμασε ένα JPG ή PNG.'), category='danger')
    return _back()

  model.UserPhoto(id=user_db.key.id(), data=data).put()
  user_db.photo = int(time.time() * 1000)
  user_db.put()
  flask.flash(_(u'Η φωτογραφία άλλαξε.'), category='success')
  return _back()


@app.route('/profile/photo/remove/', methods=['POST'])
@app.route('/profile/photo/<int:user_id>/remove/', methods=['POST'])
@auth.login_required
def photo_remove(user_id=0):
  user_db = _user_for_photo(user_id)
  form = PhotoForm()
  if not form.validate_on_submit():
    flask.abort(400)
  model.UserPhoto(id=user_db.key.id()).key.delete()
  user_db.photo = 0
  user_db.put()
  flask.flash(_(u'Η φωτογραφία αφαιρέθηκε.'), category='success')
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
