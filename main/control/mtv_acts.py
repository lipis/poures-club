"""What each band has on Poures MTV right now (mtv_bands.py), and the files of its songs.

acts() is what the channel plays (tv_mtv.py). A band that whoever runs the channel has put in its
studio (mtv_studio.py) is there with whatever is on, and with its MP3s only after its yes. The
first one has its songs in a file of its own (band.py). An MP3 of that one comes from its desk
(tracks.py), and is here only after the yes that whoever made it has said for this channel. That
is one more than the yes for a part of it between the ads: here all of the song plays, a part at a
time, and in a premiere from the start to the end.

A set gets only the seconds that it plays next, and how loud the song is comes on its own, for the
picture that moves with it (site/mtv-clip.ts). Nobody gets more than that at once, except in a
premiere. Nobody else can hear or see what isn't on the channel, and a song that has its premiere
tonight isn't on before that: every address asks.

Whoever looks after a band has all that is its own at any time: whoever runs the channel, and the
band itself with its pass (mtv_pass.py), which stands behind its ref in every address. For a band of
the Studio so does whoever runs that (control/studio.py)."""

import collections
from datetime import datetime
from datetime import timedelta
import hmac

import flask
from google.appengine.ext import ndb

import branches
import config
import model
import mtv_bands
import mtv_desk
from once import asking_once
from once import once
import slam_store
import studio
import tracks

from . import pieces
from .band import saved as band_file
from .gigs import KEY
from .gigs import picture_url
from .history import viewer
from .music import door as has_room
from .tracks import MIME

from main import app

COVER = 'mtv-cover-%s-%s'  # of a record, as a model.RunPicture
READY = timedelta(seconds=35)  # before a premiere. Its curtain is up for less (site/mtv-order.ts)
LATE = timedelta(minutes=1)  # after it, for whoever gets to its end a little later than the rest
PART = 100  # seconds. No set needs more of a song at once (site/mtv-order.ts, SHORT and MORE)

# ref: which band it is. file: what of it is on the channel, as band.py has it. A
# song of it may have a sound, the address of its MP3 without the seconds, and its record a
# picture. row: how it is on the channel, a model.MtvBand. is_whole: whether all that the band has
# ever made is on, so that one can count.
Act = collections.namedtuple('Act', 'ref file row is_whole')


def runs_it():
  """Whether whoever is looking runs the channel (mtv_studio.Mtv)."""
  me = viewer()
  return bool(me and branches.runs(me, 'mtv'))


def runs_studio():
  """Whether they run the Studio, the club that produces bands."""
  me = viewer()
  return bool(me and branches.runs(me, studio.CLUB))


def produces(ref):
  """Whether they do, and this band is in it."""
  row = row_of(ref)
  return bool(row and row.signed) and runs_studio()


@once
def rows():
  """Every band of the studio, the one that came first on top."""
  found = [row for row in model.MtvBand.query() if not row.gone]
  return sorted(found, key=lambda row: row.created)


def row_of(ref):
  """How a band is on the channel, or None when there is no such band."""
  row = model.MtvBand.get_by_id(ref) if ref else None
  if ref == mtv_bands.FIRST:
    return (row or model.MtvBand(id=ref)) if band_file() else None
  return row


def way_of(row):
  """A band of the studio in the addresses that the band itself gets: with its pass."""
  return mtv_bands.with_pass(config.SECRET_KEY, row.key.id(), row.passes)


def has_pass(way):
  """Whether an address has the pass of its band behind it, and that isn't an old one. The first
  band has none: it has a room of its own."""
  ref = mtv_bands.ref_of(way)
  row = row_of(ref) if mtv_bands.is_with_pass(way) and ref != mtv_bands.FIRST else None
  return bool(row and not row.gone) and hmac.compare_digest(way.encode(), way_of(row).encode())


def sound_url(way, id):
  """Of an MP3, up to the seconds. way: its band, with the pass for whoever has only that."""
  return flask.url_for('mtv_loud', ref=way, id=id).removesuffix('loud.txt') if id else ''


def cover_url(way, record):
  if not record['cover']:
    return ''
  return flask.url_for('mtv_cover', ref=way, id=record['id'], version=record['cover'])


def covers_of(ref, records):
  """The pictures themselves, for whoever draws with them."""
  keys = [ndb.Key(model.RunPicture, COVER % (ref, record['id'])) for record in records]
  return [picture_db.data for picture_db in ndb.get_multi(keys) if picture_db]


###############################################################################
# On the channel
###############################################################################
def own_tracks():
  """The MP3s of the first band that may play here."""
  room_db = model.Backstage.get_by_id(KEY)
  return [one for one in tracks.there(room_db.tracks) if one.get('mtv')] if room_db else []


def first_songs(file, mp3s):
  """[(record, its songs)] of the first band, each with the MP3 that has its title. One that is on
  no record comes at the end, alone."""
  left = {tracks.plain(one['title']): one for one in reversed(mp3s)}
  found = []
  for n, record in enumerate(file['records']):
    songs = []
    for song in record['songs']:
      mp3 = left.pop(tracks.plain(song['title']), None)
      more = {'mp3': mp3['id'], 's': int(mp3['s'])} if mp3 else {'mp3': ''}
      songs.append({**song, 'id': song['video'], **more})
    found.append(({**record, 'picture': picture_url('cover%d' % n, file)}, songs))
  for mp3 in left.values():
    about = {'id': mp3['id'], 'mp3': mp3['id'], 's': int(mp3['s']), 'video': '', 'note': None}
    record = {'title': mp3['title'], 'year': 0, 'picture': ''}
    found.append((record, [{**about, 'title': mp3['title']}]))
  return found


def first():
  """The band with a file of its own, as an Act, or None."""
  file, row = band_file(), row_of(mtv_bands.FIRST)
  if not file or not row.is_on:
    return None
  found = [
    (record, [song for song in songs if song['id'] not in row.off])
    for record, songs in first_songs(file, own_tracks())
  ]
  records = [{**record, 'songs': songs} for record, songs in found if songs]
  return Act(mtv_bands.FIRST, with_sounds({**file, 'records': records}), row, not row.off)


def act_of(row):
  """A band of the studio as an Act."""
  file = mtv_bands.file_of(row.name, row.records, row.songs, row.off, bool(row.yes))
  file['records'] = [
    {**record, 'picture': cover_url(row.key.id(), record)} for record in file['records']
  ]
  return Act(row.key.id(), with_sounds(file, row.key.id()), row, False)


def with_sounds(file, way=mtv_bands.FIRST):
  records = [
    {**record, 'songs': [{**one, 'sound': sound_url(way, one['mp3'])} for one in record['songs']]}
    for record in file['records']
  ]
  return {**file, 'records': records}


@once
def acts():
  """The bands that have something on the channel now, the first one first."""
  others = [act_of(row) for row in rows() if row.key.id() != mtv_bands.FIRST and row.is_on]
  return [one for one in [first(), *others] if one and one.file['records']]


def songs_of(act):
  return [song for record in act.file['records'] for song in record['songs']] if act else []


def songs_on(ref):
  """What is on the channel of one band."""
  return songs_of(next((one for one in acts() if one.ref == ref), None))


def for_premiere(ref, row):
  """The songs of a band that may have a premiere: the new ones that the band shares, also when
  somebody has turned them off. An old one has had its own."""
  if not row.is_on:
    return []
  if ref == mtv_bands.FIRST:
    found = first_songs(band_file(), own_tracks())
  else:
    found = [
      (record, [one for one in songs if mtv_bands.plays(one, (), bool(row.yes))])
      for record, songs in mtv_bands.in_order(mtv_bands.out(row.records), row.songs)
    ]
  today = slam_store.today()
  return [
    song for record, songs in found for song in songs if mtv_bands.is_new(record['year'], today)
  ]


###############################################################################
# The files. way: the ref of the band in the address, with its pass or without
###############################################################################
def is_secret(ref, song):
  """Whether its premiere is still ahead. The curtain is up for a moment before it begins, and in
  that moment every set gets its song ready."""
  found = mtv_desk.premiere()
  if not found or (found['band'], found['song']) != (ref, song['id']):
    return False
  return datetime.utcnow() < datetime.fromisoformat(found['at']) - READY


def looks_after(way, id):
  """Whether whoever is looking has this MP3 in a room of their own."""
  ref = mtv_bands.ref_of(way)
  if ref == mtv_bands.FIRST:
    return has_room()
  row = row_of(ref) if runs_it() or has_pass(way) or produces(ref) else None
  return row is not None and bool(mtv_bands.has_mp3(row.songs, id))


def hears_all(way, id):
  """Whether whoever is looking may have all of a song at once: everybody while it has its
  premiere, and whoever looks after the band at any time."""
  ref, found = mtv_bands.ref_of(way), mtv_desk.premiere(datetime.utcnow() - LATE)
  is_on = found and found['band'] == ref
  its = [song['id'] for song in songs_on(ref) if song['mp3'] == id] if is_on else []
  return bool(its) and found['song'] in its or looks_after(way, id)


def sound_or_404(way, id):
  """(what its pieces are called, the model.Track) of an MP3 for whoever may hear it: everybody
  what is on the channel, and whoever looks after the band all that it has."""
  ref = mtv_bands.ref_of(way)
  is_on = any(song['mp3'] == id and not is_secret(ref, song) for song in songs_on(ref))
  if not is_on and not looks_after(way, id):
    flask.abort(404)
  is_first = ref == mtv_bands.FIRST
  version = tracks.version(id) if is_first else mtv_bands.version(ref, id)
  track_db = model.Track.get_by_id(id if is_first else version)
  return (version, track_db) if track_db else flask.abort(404)


@app.route('/tv/mtv/sound/<ref>/<id>/<int:first>-<int:last>.mp3')
@asking_once()
def mtv_sound(ref, id, first, last):
  """A song, from one second of it up to another."""
  version, track_db = sound_or_404(ref, id)
  marks = track_db.marks
  last = min(last, len(marks) - 1)
  if not first < last or (last - first > PART and not hears_all(ref, id)):
    flask.abort(404)
  response = pieces.answer(version, marks[first], marks[last], MIME)
  # Whoever takes their song back takes it back from the phones too, by the next day.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response


@app.route('/tv/mtv/sound/<ref>/<id>/loud.txt')
@asking_once()
def mtv_loud(ref, id):
  """How loud it is from its start to its end (tracks.LEVELS), or nothing when nobody knows."""
  _version, track_db = sound_or_404(ref, id)
  response = flask.Response(track_db.loud, mimetype='text/plain')
  response.headers['Cache-Control'] = 'private, max-age=86400'
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/tv/mtv/cover/<ref>/<id>-<version>.jpg')
@asking_once()
def mtv_cover(ref, id, version):
  """The cover of a record that has something on the channel, or that is of a band of the Studio."""
  way, ref = ref, mtv_bands.ref_of(ref)
  row = row_of(ref)
  is_on = any(
    record.get('id') == id for act in acts() if act.ref == ref for record in act.file['records']
  )
  is_out = bool(row) and studio.is_out(row) and bool(tracks.by_id(mtv_bands.out(row.records), id))
  may_see = is_on or is_out or runs_it() or has_pass(way) or produces(ref)
  picture_db = model.RunPicture.get_by_id(COVER % (ref, id)) if may_see else None
  if not picture_db or picture_db.version != version:
    flask.abort(404)
  response = flask.Response(picture_db.data, mimetype='image/jpeg')
  response.headers['Cache-Control'] = 'private, max-age=86400'
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response
