"""The flyers of the band (flyers.py): one after the other on Poures TV, and the desk in the
room where the music director puts them up, takes them down and writes their own.

On the channel each is a spot like all the others (tv_spots.py, templates/tv/spot/flyer.html).
Their pictures have addresses of their own, because those of the page of the band would tell
where that page is. A picture is for everybody only while it is on something that is on the
channel."""

from datetime import datetime
import uuid

import flask
from google.appengine.ext import ndb

import band
import branches
import flyers
import gigs
import i18n
from i18n import gettext as _
import model
import photo
import tracks
import util

from . import tv_spots
from .band import PICTURE
from .band import saved as band_file
from .gigs import KEY
from .gigs import about_band
from .gigs import name_version
from .gigs import on_tv
from .gigs import part_sound
from .gigs import picture_url
from .google_photos import Place
from .history import viewer
from .music import change
from .music import director_only
from .music import door
from .music import stamp

from main import app


def about_flyer(flyer, room_db, file):
  """All that the channel needs to know about one (tv_spots.Spot)."""
  row, lang = flyer.row, i18n.get_lang()
  song = flyers.song_of(flyer, room_db.tracks)
  show = dict(
    about_band(file),
    flyer=flyer,
    picture=picture_url(flyer.picture, file),
    sound=song and part_sound(song),
    instagram=room_db.instagram,
  )
  if flyer.kind == 'record':
    songs = row['songs']
    minutes = max(1, round(band.length(songs) / 60))
    line = (
      _('{n} τραγούδια, {minutes} λεπτά', n=len(songs), minutes=minutes)
      if len(songs) > 1
      else _('Ένα τραγούδι, {clock}', clock=band.clock(songs[0]['s']))
    )
    show.update(top=str(row['year']), head=row['title'], line=line, url=row['url'])
    why = _('Το βλέπεις γιατί ένας καλός δίσκος δεν έχει ημερομηνία λήξης.')
  elif flyer.kind == 'story':
    show.update(
      top=str(row['year'] or ''),
      head=band.told(row['title'], lang),
      line=band.told(row['text'], lang),
      note=row['source'],
      url=row['url'],
    )
    why = _('Το βλέπεις γιατί είναι αληθινή ιστορία.')
  else:
    show.update(top='', head=row['head'], line=row['line'], url=row['url'])
    why = _('Το βλέπεις γιατί η μπάντα έχει κάτι να πει.')
  news = '%s: %s' % (file['band'], show['head'])
  return dict(show, near=tv_spots.REST, why=why, news=news)


@tv_spots.spot('flyer', None, 'THE BAND', 'Η μπάντα')
def flyer(viewer):
  """One of those that are up, and in a few minutes the next one."""
  room_db, file = on_tv()
  one = flyers.whose_turn(room_db.flyers, file, datetime.utcnow()) if file else None
  return about_flyer(one, room_db, file) if one else None


###############################################################################
# In the room
###############################################################################
def choices(room_db, file):
  """The pictures that one of their own can have, theirs first: [(name, its address)]."""
  names = [one['name'] for one in room_db.pictures]
  names += [name for name in file['pictures'] if band.OPEN.fullmatch(name)]
  return [(name, picture_url(name, file)) for name in names]


def change_flyers(fn):
  """The flyers become what fn() makes of them."""

  def set_them(room_db):
    room_db.flyers = fn(flyers.swept(room_db.flyers, datetime.utcnow()))

  change(set_them)


@app.route('/tv/backstage/flyer/all/', methods=['POST'])
@director_only
def backstage_flyers_all():
  """All the ready ones go up at once, or they all come down."""
  file = band_file()
  change_flyers(lambda rows: flyers.all_ready(rows, file, datetime.utcnow()))
  return at_the_flyers()


@app.route('/tv/backstage/flyer/<id>/', methods=['POST'])
@director_only
def backstage_flyer_turn(id):
  """A ready one goes up, or any of them comes down."""
  room_db, file = model.Backstage.get_by_id(KEY) or model.Backstage(), band_file()
  there = {one.id: one for one in flyers.up(room_db.flyers, file)}
  if id in there:
    change_flyers(lambda rows: gigs.taken_down(rows, id, datetime.utcnow()))
    if there[id].kind == 'own':
      text = _('Κατέβηκε: {title}', title=there[id].row['head'])
      util.flash_undo(text, _('Αναίρεση'), flask.url_for('backstage_flyer_back', id=id))
  elif any(one.id == id for one in flyers.ready(file)):
    change_flyers(lambda rows: flyers.added(rows, {'id': id, 'at': stamp()}))
  else:
    flask.abort(404)
  return at_the_flyers()


@app.route('/tv/backstage/flyer/<id>/undo/', methods=['POST'])
@director_only
def backstage_flyer_back(id):
  change_flyers(lambda rows: gigs.put_back(rows, id))
  return at_the_flyers()


def at_the_flyers():
  return flask.redirect(flask.url_for('backstage', _anchor='flyers'))


class PictureOfBand(Place, name='band-flyer'):
  """A picture of theirs for a flyer, from Google Photos. It waits in the room."""

  def may_add(self):
    return door()

  def add(self, picked):
    full, _thumb, _size = photo.full_and_thumb(picked.jpeg())
    name = 'own-%s' % uuid.uuid4().hex[:12]
    model.RunPicture(id=PICTURE % name, version='1', data=full).put()
    gone = []

    def put_in(room_db):
      before = [{'name': name, 'at': stamp()}, *room_db.pictures]
      room_db.pictures = flyers.kept_pictures(before, room_db.flyers)
      gone[:] = [one['name'] for one in before if one not in room_db.pictures]

    change(put_in)
    ndb.delete_multi([ndb.Key(model.RunPicture, PICTURE % one) for one in gone])


###############################################################################
# The pictures
###############################################################################
def is_on_tv(name):
  """Whether a picture is on something that the channel has now."""
  room_db, file = on_tv()
  if not file:
    return False
  names = {one.picture for one in flyers.up(room_db.flyers, file)}
  # And the covers of what plays on the channel with the music (mtv_acts.py).
  for one in tracks.there(room_db.tracks):
    has_yes = one['on'] or one.get('mtv')
    record = tracks.record_of(one['title'], file) if has_yes else None
    names |= {'cover%d' % record[0]} if record else set()
  return name in names


@app.route('/tv/band/<name>-<version>.jpg')
def tv_band_picture(name, version):
  can_be = band.OPEN.fullmatch(name) or flyers.OWN.fullmatch(name)
  # Whoever runs the channel with the music has the records in its studio (mtv_studio.py), and
  # nothing more than their covers.
  is_theirs = name.startswith('cover') and branches.runs(viewer(), 'mtv')
  sees_it = is_on_tv(name) or door() or is_theirs
  if not can_be or not sees_it:
    flask.abort(404)
  picture_db = model.RunPicture.get_by_id(PICTURE % name)
  if not picture_db or picture_db.version[:12] != version:
    flask.abort(404)
  return as_picture(picture_db.data, 'image/jpeg')


@app.route('/tv/band/name-<version>.svg')
def tv_band_name(version):
  """The name of the band as they paint it (gigs.about_band())."""
  file = band_file() if door() else on_tv()[1]
  if not file or name_version(file) != version:
    flask.abort(404)
  painted = file['lettering']
  page = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %s %s"><path id="name" d="%s"/></svg>'
  )
  return as_picture(page % (painted['width'], painted['height'], painted['path']), 'image/svg+xml')


def as_picture(data, mimetype):
  response = flask.Response(data, mimetype=mimetype)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response
