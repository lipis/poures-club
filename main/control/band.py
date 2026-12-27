"""/4/, a friend and their band (band.py). A hidden page: only the list in the admin
leads to it, and for anybody but the one who made it it isn't there. They add its file
with the form at the bottom. /4/bus/ is the inside of the bus, for whoever gets on it
there, and for the admins."""

import base64
import json
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import band
import i18n
import model
import photo
import slam_store

from main import app
from .history import viewer
from .road import hidden

MOST_BYTES = 9 * 1024 * 1024  # of the file, which is saved in one go
FILE = 'band'  # the model.RunLog with the words and the songs
PICTURE = 'band-%s'  # the model.RunPicture of each picture
# Goes up with every change to what band.clean() makes of a file. The page then
# waits for the file again, with the form there to add it.
EDITION = 1


class BandForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def only_who(may):
  if not may(viewer()):
    flask.abort(404)


def saved():
  """What was in the file, or None."""
  file_db = model.RunLog.get_by_id(FILE)
  return file_db.data if file_db and file_db.data['edition'] == EDITION else None


def pictures_in(data, names):
  """The pictures of a file, JPEGs in base64: {name: (data, (width, height))}.
  ValueError when one is missing or isn't one."""
  found = {}
  for name in names:
    try:
      raw = base64.b64decode(data['pictures'][name], validate=True)
      full, _thumb, size = photo.full_and_thumb(raw)
    except (LookupError, TypeError, photo.PhotoError) as error:
      raise ValueError('No picture: %s' % name) from error
    found[name] = (full, size)
  return found


@ndb.transactional(xg=True)
def save(data, found):
  """A new file in the place of the old one, with its pictures."""
  before = model.RunLog.get_by_id(FILE)
  gone = set(before.data.get('pictures') or {}) - set(found) if before else ()
  ndb.delete_multi([ndb.Key(model.RunPicture, PICTURE % name) for name in gone])
  pictures = {}
  for name, (full, (width, height)) in found.items():
    pictures[name] = {'version': uuid.uuid4().hex, 'width': width, 'height': height}
    model.RunPicture(id=PICTURE % name, version=pictures[name]['version'], data=full).put()
  model.RunLog(id=FILE, data=data | {'edition': EDITION, 'pictures': pictures}).put()


@app.route(band.ADDRESS)
def band_page():
  only_who(band.can_see)
  data = saved()
  lang = i18n.get_lang()
  more = {}
  if data:
    words = band.told(data['words'], lang)
    share = data['pictures']['share']
    more = {
      'data': data,
      'words': words,
      'waited': max(0, slam_store.today().year - data['since']),
      'description': words['motto'],
      'og_image': flask.url_for('band_picture', name='share', version=share['version']),
      'og_image_alt': data['band'],
    }
  return hidden(
    flask.render_template(
      'band.html',
      html_class='band-page',
      title='%s | %s' % (data['name'], data['band']) if data else '4',
      band=band,
      told=lambda value: band.told(value, lang),
      form=BandForm(),
      **more,
    )
  )


@app.route(band.ADDRESS + 'bus/')
def band_bus():
  """Old photos on the wall of the bus, in the order of the file and without a word."""
  only_who(band.can_ride)
  data = saved()
  may_leave = band.can_see(viewer())
  if not data:
    # Its file is added on the other page.
    return flask.redirect(flask.url_for('band_page')) if may_leave else flask.abort(404)
  return hidden(
    flask.render_template(
      'band_bus.html',
      html_class='band-page',
      title=band.told(data['words'], i18n.get_lang())['fan'],
      data=data,
      may_leave=may_leave,
    )
  )


@app.route(band.ADDRESS + '<name>-<version>.jpg')
def band_picture(name, version):
  only_who(band.can_ride if name.startswith('photo') else band.can_see)
  picture_db = model.RunPicture.get_by_id(PICTURE % name)
  if not picture_db or picture_db.version != version:
    flask.abort(404)
  response = hidden(flask.Response(picture_db.data, mimetype='image/jpeg'))
  # Every picture has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route(band.ADDRESS, methods=['POST'])
def band_save():
  only_who(band.can_see)
  if not BandForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('band')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  try:
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    file = json.loads(raw)
    data = band.clean(file)
    found = pictures_in(file, band.pictures(data))
  except ValueError:
    flask.flash('This is not a file of a band.', category='danger')
  else:
    save(data, found)
    flask.flash('The band is on stage.', category='success')
  return flask.redirect(flask.url_for('band_page'))
