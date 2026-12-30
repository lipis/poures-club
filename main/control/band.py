"""A friend and their band (band.py). A hidden page: only the list in the admin and their
own profile (own_pages.py) lead to it. Its address is a secret, who gets in is in
control/secret_page.py, and only the one who made it adds its file, with the form at the
bottom. Under it, bus/ is the inside of the bus, for whoever gets on it there, and for the
admins."""

import base64
import json
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import band
import gigs
import i18n
import model
import og_cards
import photo
import secret_pages
import slam_store

from main import app
from .history import viewer
from .og import jpg
from .road import hidden
from .secret_page import ALSO
from .secret_page import opens_here
from .secret_page import page_title

MOST_BYTES = 9 * 1024 * 1024  # of the file, which is saved in one go
FILE = 'band'  # the model.RunLog with the words and the songs
PICTURE = 'band-%s'  # the model.RunPicture of each picture
# Goes up with every change to what band.clean() makes of a file. The page then
# waits for the file again, with the form there to add it.
EDITION = 1


class BandForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


# The inside of the bus, with its photos and its picture.
ALSO['/@band/bus/'] = band.can_ride


def saved():
  """What was in the file, or None."""
  file_db = model.RunLog.get_by_id(FILE)
  return file_db.data if file_db and file_db.data['edition'] == EDITION else None


def concerts():
  """What the band has coming (gigs.py), the real ones first."""
  room_db = model.Backstage.get_by_id('band')
  return gigs.coming(room_db.gigs, slam_store.today()) if room_db else []


def band_stage():
  """For the small stage on the profile of whoever the page is about
  (bit/band_stage.html), or None before the page has its file."""
  data = saved()
  if not data:
    return None
  real = next((one for one in concerts() if one['day']), None)
  return {
    'data': data,
    'words': band.told(data['words'], i18n.get_lang()),
    'next': real and dict(real, day=gigs.day_of(real)),
  }


app.jinja_env.globals['band_stage'] = band_stage


def band_share():
  """The picture of a link to the page: the one of its file, and until there is one the
  bus at its stop."""
  data = saved()
  if not data:
    return flask.url_for('og_band')
  version = data['pictures']['share']['version']
  return flask.url_for('band_picture', name='share', version=version)


@app.route('/@band/link.jpg')
def og_band():
  return jpg(og_cards.drawing('band'), 86400, private=True)


@app.route('/@band/bus/link.jpg')
def og_bus():
  return jpg(og_cards.drawing('bus'), 86400, private=True)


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


@app.route('/@band/')
def band_page():
  data = saved()
  may_add = band.can_add(viewer())
  if not data and not may_add:
    flask.abort(404)
  lang = i18n.get_lang()
  more = {}
  if data:
    words = band.told(data['words'], lang)
    more = {
      'data': data,
      'words': words,
      'waited': max(0, slam_store.today().year - data['since']),
      'member': model.User.known(secret_pages.member_of('band')),
      'tour': gigs.tour(concerts(), slam_store.today()),
      'description': words['motto'],
      'og_image_alt': data['band'],
    }
  return hidden(
    flask.render_template(
      'band.html',
      html_class='band-page',
      title='%s | %s' % (data['name'], data['band']) if data else page_title('band'),
      og_image=band_share(),
      band=band,
      told=lambda value: band.told(value, lang),
      form=BandForm() if may_add else None,
      **more,
    )
  )


@app.route('/@band/bus/')
def band_bus():
  """Old photos on the wall of the bus, in the order of the file and without a word."""
  data = saved()
  may_leave = opens_here('band_page')
  if not data:
    # Its file is added on the other page.
    return flask.redirect(flask.url_for('band_page')) if may_leave else flask.abort(404)
  return hidden(
    flask.render_template(
      'band_bus.html',
      html_class='band-page',
      title=band.told(data['words'], i18n.get_lang())['fan'],
      og_image=flask.url_for('og_bus'),
      data=data,
      may_leave=may_leave,
    )
  )


@app.route('/@band/bus/<name>-<version>.jpg')
def band_photo(name, version):
  """One of those on the wall."""
  return band_picture(name, version) if name.startswith('photo') else flask.abort(404)


@app.route('/@band/<name>-<version>.jpg')
def band_picture(name, version):
  picture_db = model.RunPicture.get_by_id(PICTURE % name)
  if not picture_db or picture_db.version != version:
    flask.abort(404)
  response = hidden(flask.Response(picture_db.data, mimetype='image/jpeg'))
  # Every picture has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/@band/', methods=['POST'])
def band_save():
  if not band.can_add(viewer()):
    flask.abort(404)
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
    is_first = not model.RunLog.get_by_id(FILE)
    save(data, found)
    if is_first:
      secret_pages.give('band', data['name'])
    flask.flash('The band is on stage.', category='success')
  return flask.redirect(flask.url_for('band_page'))
