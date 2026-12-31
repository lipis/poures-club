"""The songs of the band (tracks.py): how an MP3 comes into the room, the yes of the music
director, and PART seconds of it on Poures TV.

On the channel a song is a spot like all the others (tv_spots.py, templates/tv/spot/track.html).
It says the name of the band, as the rest of theirs does (gigs.py), and it is silent until
whoever watches taps it (site/tv-sound.ts).

Nobody else can hear a song before that yes, or more of it than the channel plays: every
address of one asks (song_or_404())."""

from datetime import datetime
import io

import flask
from google.appengine.ext import ndb

import gigs
from i18n import gettext as _
import model
import mp3
import mtv_desk
import track_notify
import tracks
import util

from . import pieces
from . import tv_spots
from .band import saved as band_file
from .gigs import KEY
from .gigs import about_band
from .gigs import on_tv
from .gigs import part_sound
from .gigs import picture_url
from .music import change
from .music import director_only
from .music import door
from .music import is_director
from .music import stamp

from main import app

MIME = 'audio/mpeg'
WAVE = 56  # bars in the drawing of a part, and of a whole song in the room
ROOM_WAVE = 150


###############################################################################
# On the channel
###############################################################################
def about_track(track, file):
  """All that the channel needs to know about a song (tv_spots.Spot)."""
  record = tracks.record_of(track['title'], file)
  return dict(
    about_band(file),
    id=track['id'],
    near=tv_spots.REST,
    url='',
    why=_('Το βλέπεις γιατί κάτι πρέπει να σου κολλήσει σήμερα.'),
    news='%s: %s' % (file['band'], track['title']),
    title=track['title'],
    record=record and record[1],
    cover=picture_url('cover%d' % record[0], file) if record else '',
    sound=part_sound(track),
    bars=tracks.bars(track['wave'], WAVE),
  )


@tv_spots.spot('track', None, 'NOW PLAYING', 'Μουσική', seconds=14)
def playing(viewer):
  """One of the songs, and in a few minutes the next one."""
  room_db, file = on_tv()
  one = tracks.whose_turn(room_db.tracks, datetime.utcnow()) if file else None
  return about_track(one, file) if one else None


###############################################################################
# In the room
###############################################################################
def rows(room_db):
  """The songs as the desk has them, those that wait for a yes first."""
  found = sorted(tracks.there(room_db.tracks), key=lambda one: one['on'])
  heavy = {one['id']: model.Track.get_by_id(one['id']) for one in found}
  return [
    {
      'track': one,
      'last': tracks.last_start(one['s']),
      'length': tracks.length(one),
      'bars': tracks.bars(heavy[one['id']].loud if heavy[one['id']] else '', ROOM_WAVE),
      'sound': part_sound(one),
    }
    for one in found
  ]


def said(error=''):
  """What the script of the room hears (site/backstage-tracks.ts)."""
  return flask.jsonify(error=error) if error else flask.jsonify(done=True)


def change_songs(fn):
  """The songs become what fn() makes of them, and nothing is left of those that nobody can
  put back any more."""
  over = []

  def set_them(room_db):
    keep, over[:] = tracks.swept(room_db.tracks, datetime.utcnow())
    room_db.tracks = fn(keep)

  change(set_them)
  for one in over:
    pieces.drop(tracks.version(one['id']), one['bytes'])
    ndb.Key(model.Track, one['id']).delete()


def upload():
  """(the bytes, the mp3.Song, how loud it is) of the MP3 that somebody has sent, or gigs.Wrong, in
  their own language. A song without a title has the one of its file."""
  sent_file = flask.request.files.get('mp3')
  data = sent_file.read(tracks.MOST_BYTES + 1) if sent_file else b''
  if len(data) > tracks.MOST_BYTES:
    raise gigs.Wrong(_('Είναι πολύ μεγάλο. Μέχρι {n} MB.', n=tracks.MOST_BYTES // 1000000))
  try:
    song = mp3.read(data)
  except ValueError:
    raise gigs.Wrong(_('Αυτό δεν είναι MP3.')) from None
  song = song._replace(title=song.title or mp3.name_of(sent_file.filename))
  return data, song, tracks.clean_loud(flask.request.form.get('loud'), song.seconds)


@app.route('/tv/backstage/track/', methods=['POST'])
@director_only
def backstage_track():
  """An MP3 for the room, with how loud it is."""
  try:
    data, song, loud = upload()
  except gigs.Wrong as wrong:
    return said(str(wrong))
  titles = [one['title'] for one in gigs.songs(band_file())]
  id = tracks.id_of(data)
  start = tracks.loudest(loud, song.seconds) if song.part is None else song.part
  track = {
    'id': id,
    'title': tracks.called(song.title, titles) or 'MP3',
    's': round(song.seconds, 2),
    'bytes': len(data),
    'on': False,
    'at': stamp(),
  } | tracks.part_from(start, song.seconds, song.marks, loud)
  room_db = model.Backstage.get_by_id(KEY)
  try:
    # As if it was in, so that nothing is kept of one that doesn't fit.
    tracks.added(room_db.tracks if room_db else [], track)
    # Its pieces may be those of the same song that was taken away an hour ago.
    change_songs(lambda songs: songs)
    pieces.store(io.BytesIO(data), tracks.version(id))
    model.Track(id=id, marks=song.marks, loud=loud).put()
    change_songs(lambda songs: tracks.added(songs, track))
  except gigs.Wrong as wrong:
    return said(_(str(wrong)))
  if not is_director():
    track_notify.queue_asked(id)
  return said()


def track_or_404(id):
  room_db = model.Backstage.get_by_id(KEY)
  return (tracks.by_id(room_db.tracks, id) if room_db else None) or flask.abort(404)


@app.route('/tv/backstage/track/<id>/', methods=['POST'])
@director_only
def backstage_track_change(id):
  """Its title, the second that its part begins at, or one of the two yeses, for a part of it
  between the ads and for all of it on the channel with the music (mtv_acts.py): whichever they
  have touched."""
  track, values = track_or_404(id), flask.request.form
  new = {}
  if gigs.one_line(values.get('title'), tracks.TITLE):
    new['title'] = gigs.one_line(values['title'], tracks.TITLE)
  second = values.get('from', type=int)
  if second is not None:
    track_db = model.Track.get_by_id(id)
    new.update(tracks.part_from(second, track['s'], track_db.marks, track_db.loud))
  if ('on' in values or 'mtv' in values) and not is_director():
    flask.abort(403)
  if 'on' in values:
    new.update(on=values['on'] == '1', at=stamp())
  if 'mtv' in values:
    new.update(mtv=values['mtv'] == '1')
  change_songs(lambda songs: tracks.changed(songs, id, **new))
  if track.get('mtv') or new.get('mtv'):
    mtv_desk.touch()
  return said()


@app.route('/tv/backstage/tracks/', methods=['POST'])
@director_only
def backstage_tracks_all():
  if not is_director():
    flask.abort(403)
  share_all(flask.request.form.get('yes') == '1')
  return at_the_songs()


def share_all(yes):
  """One yes for all of their music, or all of it back at once."""
  change_songs(lambda songs: tracks.all_shared(songs, yes, stamp()))
  mtv_desk.touch()


@app.route('/tv/backstage/track/<id>/down/', methods=['POST'])
@director_only
def backstage_track_down(id):
  track = track_or_404(id)
  change_songs(lambda songs: gigs.taken_down(songs, id, datetime.utcnow()))
  if track.get('mtv'):
    mtv_desk.touch()
  text = _('Έφυγε: {title}', title=track['title'])
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('backstage_track_back', id=id))
  return at_the_songs()


@app.route('/tv/backstage/track/<id>/undo/', methods=['POST'])
@director_only
def backstage_track_back(id):
  change_songs(lambda songs: gigs.put_back(songs, id))
  return at_the_songs()


def at_the_songs():
  return flask.redirect(flask.url_for('backstage', _anchor='tracks'))


###############################################################################
# The sound
###############################################################################
def song_or_404(id, *, whole=False):
  """A song for whoever may hear it: everybody the part of one that is on the channel, and
  all of the one that the show at half-time has. In the room they hear all of them."""
  room_db = model.Backstage.get_by_id(KEY)
  found = tracks.by_id(room_db.tracks, id) if room_db else None
  if found and not door():
    if not found['on'] or (whole and not is_in_show(found, room_db)):
      found = None
  return found or flask.abort(404)


def is_in_show(track, room_db):
  """Whether the show has all of it."""
  halftime = room_db.halftime
  song = tracks.of_show(band_file(), room_db.tracks, halftime)
  whole = tracks.whole_for_show(song, halftime) if halftime.get('on') else None
  return bool(whole and whole['id'] == track['id'])


def sent(track, first, end):
  response = pieces.answer(tracks.version(track['id']), first, end, MIME)
  # A song that was taken down is gone from the phones too, the day after.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response


@app.route('/tv/track/<id>/<int:second>.mp3')
def tv_track_part(id, second):
  """The part of a song that begins at a second. Outside of the room there is only one."""
  track = song_or_404(id)
  first, end = track['cut']
  if second != track['from']:
    if not door():
      flask.abort(404)
    track_db = model.Track.get_by_id(id)
    first, end = tracks.part_from(second, track['s'], track_db.marks, '')['cut']
  return sent(track, first, end)


@app.route('/tv/track/<id>.mp3')
def tv_track(id):
  track = song_or_404(id, whole=True)
  return sent(track, 0, track['bytes'])
