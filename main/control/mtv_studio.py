"""The studio of Poures MTV, at /tv/mtv/studio/, for whoever runs that channel (Mtv, below) and the
admins (Lipis, 2026-12-31: "special controls", "very modern", "for adding bands", "how the bands
want to advertise or being played and shown").

On top is the channel as a strip that moves: what is on, and what comes in the next minutes. Under
it are the bands, a card for each, and an empty one for whoever has a band and wants to share its
music for free. Behind a card is all that the band has here:

- its records and its songs, from MP3s that they drop on the page, as many as they like at once and
  with the covers that are in them, or from the videos that the band has on YouTube (mtv_bands.py),
  with a switch for each,
- the yes of the band, without which no MP3 is on the air,
- how it is on the channel, next to a screen that shows it with whatever they have just picked,
- and the premiere of one of its songs, for everybody at the same moment (mtv_desk.py).

A band can do all of that but the switches and the premiere by itself, with its pass
(mtv_pass.py). It sees the same page as its own, and nothing else of the studio. Whoever runs the
Studio does the same for the bands of that, from a page over there (studio.py) with the same shelf.

The first band has its songs in a file of its own, so in here it has only the rest. Its MP3s come
in where they did before (tracks.py), and each has a yes of its own there.

Whatever they touch is saved at once (site/mtv-studio.ts), and every set that has the channel on
hears of it in some seconds, without losing the song that it plays."""

import collections
from datetime import datetime
from datetime import UTC
import io
import uuid

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import band
import branches
import dj_sets
import fans
import gigs
from i18n import gettext as _
import model
import mtv_bands
import mtv_desk
import mtv_notify
import photo
import slam_store
import studio
import tracks
import tv_guide
import util

from . import mtv_acts
from . import mtv_pass
from . import pieces
from . import tv_mtv
from .band import saved as band_file
from .gigs import KEY
from .google_photos import Place
from .history import viewer
from .mtv_pass import band_too
from .mtv_pass import is_band
from .mtv_pass import is_from_outside
from .mtv_pass import runner_only
from .mtv_pass import studio_too
from .mtv_pass import way
from .music import door as has_room
from .music import is_director
from .secret_page import TapForm
from .tracks import said
from .tracks import share_all
from .tracks import upload
from .tv_programme import channel_url

from main import app

COVER = 600  # pixels
SONG = 200  # seconds of the one that nobody has written yet
# What of a band it can set by itself (mtv_bands.clean()), and what is about the channel.
ITS_OWN = ('name', 'line', 'url', 'facts', 'look')
OURS = ('often', 'is_on')

# A card on the first page. count: how many of its songs are on the air. songs: and how many it
# has. waits: how many MP3s nobody hears before the band says yes. covers: of its records.
Card = collections.namedtuple('Card', 'ref name count songs waits covers')
# A song on the page of its band. sound: where its MP3 is, for whoever may hear it. is_on: its
# switch. waits: it has an MP3 that needs a yes. is_empty: it has neither that nor a video yet.
Line = collections.namedtuple('Line', 'id title s video sound is_on waits is_empty')


class Mtv(branches.Branch, key='mtv'):
  """The only channel with somebody of its own. All the others are of whoever runs the TV
  (tv_owner.Tv)."""

  name = 'Poures MTV'
  icon = '/p/img/tv/mtv.svg'
  room = 'mtv_studio'
  nobody = 'Nobody. It plays by itself, and the admins can change it.'
  can = (
    'Βάζεις μπάντες στο Poures MTV, με τους δίσκους και τα τραγούδια τους.',
    'Ανεβάζεις τα MP3 τους μόλις πουν το ναι, και βγάζεις από τον αέρα όποιο τραγούδι θέλεις.',
    'Ή τους στέλνεις το πάσο τους στο WhatsApp, και φέρνουν τα τραγούδια και το ναι τους μόνοι τους.',
    'Λες πώς βγαίνει κάθε μπάντα: σε ποιο σκηνικό, πόσο συχνά και με τι λόγια.',
    'Κάνεις παγκόσμια πρεμιέρα. Το τραγούδι παίζει ολόκληρο, για όλους την ίδια στιγμή.',
  )
  cannot = (
    'Τα άλλα κανάλια της Poures TV τα έχει ο διευθυντής της.',
    'Διαφημίσεις εδώ δεν μπαίνουν. Ούτε για πλάκα.',
  )
  asks = (
    'Μουσική βάζουμε μόνο με το ναι της μπάντας, και δωρεάν.',
    'Όποιος ζητήσει πίσω το τραγούδι του, το παίρνει την ίδια στιγμή.',
    'Για τις μπάντες λέμε μόνο αλήθειες. Τα αστεία τα λένε οι πατάτες.',
  )
  small = 'Το συμβόλαιο έχει και ρεφρέν. Υπογράφεις στο δεύτερο.'
  why = 'Μουσική τηλεόραση, με μουσική.'
  under = 'tv'
  known = True
  steps = (
    branches.Step(
      'band',
      'Βάλε μια μπάντα στο Poures MTV',
      'Γράφεις πώς τη λένε και ρίχνεις τα MP3 της. Τίτλοι, δίσκοι και χρονιές μπαίνουν μόνα τους.',
      tap=branches.Tap(
        'Βάλ’ την', 'Στο Poures MTV', (('Οι Τηγανητές', 'Πέντε τραγούδια και μια φριτέζα.'),)
      ),
      at='#bands',
    ),
    branches.Step(
      'premiere',
      'Κάνε μια παγκόσμια πρεμιέρα',
      'Λες την ώρα, και το μαθαίνουν όλα τα κανάλια. Κανείς δεν το ακούει πριν από τους άλλους.',
      tap=branches.Tap(
        'Πρεμιέρα', 'Απόψε, για όλους μαζί', (('Μπλουζ της κατσαρόλας', 'Οι Τηγανητές'),)
      ),
      at='#bands',
    ),
  )

  def is_room(self, endpoint, args):
    return endpoint in (self.room, 'mtv_studio_band')


def row_or_404(ref):
  row = mtv_acts.row_of(ref)
  return row if row and not row.gone else flask.abort(404)


@ndb.transactional()
def _change(ref, fn, is_gone):
  row = model.MtvBand.get_by_id(ref)
  if not row and ref == mtv_bands.FIRST:
    row = model.MtvBand(id=ref)
  if not row or bool(row.gone) != is_gone:
    flask.abort(404)
  fn(row)
  if is_from_outside():
    row.came = datetime.utcnow()
  else:
    row.heard = mtv_bands.on_air(row)  # they know what they have just done themselves
  row.put()
  return row


def change(ref, fn, is_gone=False):
  """Whatever fn() does to a band, also when two do it at once. Every set hears of it, and so
  does whoever runs the channel when it was somebody else."""
  row = _change(ref, fn, is_gone)
  mtv_desk.touch()
  memcache.delete(fans.MUSIC)
  if is_from_outside():
    mtv_notify.queue(row)


def page_of(ref, **more):
  """Where whoever has pressed a button goes back to: the page of the band here, or the one that it
  has in the Studio, which has the same songs."""
  if flask.request.values.get('desk') == studio.CLUB:
    return flask.url_for('studio_desk', ref=way(ref), **more)
  return flask.url_for('mtv_studio_band', ref=way(ref), **more)


def undo_url(endpoint, **values):
  """Of the one tap that brings something back, to the same page."""
  return flask.url_for(endpoint, desk=flask.request.values.get('desk') or None, **values)


def drop(ref, song):
  """Nothing is left of an MP3."""
  if song['mp3']:
    version = mtv_bands.version(ref, song['mp3']['id'])
    pieces.drop(version, song['mp3']['bytes'])
    ndb.Key(model.Track, version).delete()


def change_songs(ref, fn):
  """fn(row, songs) returns the new songs. Nothing is left of those that nobody can put back."""
  over = []

  def set_them(row):
    keep, over[:] = tracks.swept(row.songs, datetime.utcnow())
    row.songs = fn(row, keep)

  change(ref, set_them)
  for song in over:
    drop(ref, song)


###############################################################################
# The first page
###############################################################################
def card_of(ref, name, row, shelf):
  lines = [line for _record, its in shelf for line in its]
  out = [line for record, its in shelf for line in its if not (record.get('soon') or line.is_empty)]
  on = [one for one in out if row.is_on and one.is_on and (one.video or not one.waits)]
  waits = sum(one.waits for one in lines)
  covers = [record['picture'] for record, _lines in shelf if record['picture']]
  return Card(ref, name, len(on), len(lines), waits, covers)


def cards():
  found = []
  if file := band_file():
    row = mtv_acts.row_of(mtv_bands.FIRST)
    found.append(card_of(mtv_bands.FIRST, file['band'], row, first_shelf(file, row)))
  for row in mtv_acts.rows():
    if row.key.id() != mtv_bands.FIRST:
      found.append(card_of(row.key.id(), row.name, row, shelf_of(row)))
  return found


def premiere_card():
  """The premiere that is ahead, for the top of the page."""
  found = tv_mtv.premiere()
  if not found:
    return None
  act, song, at = found
  at = at.isoformat() + 'Z'
  return {'ref': act.ref, 'band': act.file['band'], 'title': song['title'], 'at': at}


@app.route('/tv/mtv/studio/', methods=['GET', 'POST'])
@runner_only
def mtv_studio():
  if flask.request.method == 'POST':
    return add_band()
  return flask.render_template(
    'tv/studio.html',
    html_class='tv-page',
    title='Poures MTV',
    owner=branches.runner('mtv'),
    channel=channel_url(tv_guide.BY_KEY[tv_guide.MTV]),
    air=tv_mtv.air(),
    cards=cards(),
    has_more=len(mtv_acts.rows()) < mtv_bands.MOST_BANDS,
    longest=mtv_bands.NAME,
    premiere=premiere_card(),
    form=TapForm(),
  )


def add_band():
  """A new one, with nothing but its name."""
  sweep()
  try:
    name = mtv_bands.clean('name', flask.request.form.get('name'))
  except gigs.Wrong as wrong:
    flask.flash(_(str(wrong)), category='warning')
    return flask.redirect(flask.url_for('mtv_studio', _anchor='bands'))
  if len(mtv_acts.rows()) >= mtv_bands.MOST_BANDS:
    flask.abort(400)
  ref = mtv_bands.new_id()
  model.MtvBand(id=ref, name=name).put()
  return flask.redirect(flask.url_for('mtv_studio_band', ref=ref))


def sweep():
  """Of a band that nobody can put back any more nothing is left."""
  for row in model.MtvBand.query():
    if row.gone and row.gone < datetime.utcnow() - gigs.BACK:
      for song in row.songs:
        drop(row.key.id(), song)
      ndb.delete_multi(
        [
          row.key,
          *(ndb.Key(model.RunPicture, cover_id(row.key.id(), one['id'])) for one in row.records),
        ]
      )


###############################################################################
# The page of a band
###############################################################################
def cover_id(ref, id):
  return mtv_acts.COVER % (ref, id)


def shelf_of(row):
  """[(record, its Lines)] of a band of the studio, the newest record first."""
  ref = way(row.key.id())
  return [
    (
      {**record, 'picture': mtv_acts.cover_url(ref, record)},
      [
        Line(
          one['id'],
          one['title'],
          one['s'],
          one['video'],
          mtv_acts.sound_url(ref, one['mp3'] and one['mp3']['id']),
          one['id'] not in row.off,
          bool(one['mp3']) and not row.yes,
          mtv_bands.is_empty(one),
        )
        for one in songs
      ],
    )
    for record, songs in mtv_bands.in_order(row.records, row.songs)
  ]


def first_shelf(file, row):
  """The same of the first one. Whoever has the desk of its MP3s sees in here how each is doing."""
  room_db = model.Backstage.get_by_id(KEY) if has_room() else None
  mine = {one['id']: one for one in tracks.there(room_db.tracks)} if room_db else {}
  mp3s = [*mine.values()] if room_db else mtv_acts.own_tracks()
  found = []
  for record, songs in mtv_acts.first_songs(file, mp3s):
    lines = [
      Line(
        one['id'],
        one['title'],
        one['s'],
        one['video'],
        mtv_acts.sound_url(mtv_bands.FIRST, one['mp3']) if room_db else '',
        one['id'] not in row.off,
        bool(one['mp3'] and room_db and not mine[one['mp3']].get('mtv')),
        False,
      )
      for one in songs
    ]
    found.append((record, lines))
  return found


def yes_of(ref, row):
  """Whether the band shares its MP3s, or None when that isn't said here."""
  if ref != mtv_bands.FIRST:
    return bool(row.yes)
  room_db = model.Backstage.get_by_id(KEY) if is_director() else None
  return tracks.is_shared(room_db.tracks) if room_db and tracks.there(room_db.tracks) else None


def monitor_of(ref, name, row):
  """All that a screen needs to show the band as it would be on the channel, with whatever it has
  already, or with a song that nobody has written yet."""
  if ref == mtv_bands.FIRST:
    act = mtv_acts.first() or mtv_acts.Act(ref, {'band': name, 'records': []}, row, False)
  else:
    everything = mtv_bands.file_of(name, row.records, row.songs, (), True)
    act = mtv_acts.Act(ref, mtv_acts.with_sounds(everything, way(ref)), row, False)
    for record in act.file['records']:
      record['picture'] = mtv_acts.cover_url(way(ref), record)
  if not act.file['records']:
    song = {
      'id': 'new',
      'title': _('Το πρώτο σας τραγούδι') if mtv_pass.is_band() else _('Το πρώτο τους τραγούδι'),
      's': SONG,
      'video': '',
      'note': None,
    }
    record = {'title': song['title'], 'year': 0, 'picture': '', 'songs': [{**song, 'sound': '-'}]}
    act = act._replace(file={'band': name, 'records': [record], 'stories': []})
  return tv_mtv.air_of([act])


def its_premiere(ref):
  """The one that is ahead, for the page of a band. The band itself hears only of its own."""
  found = premiere_card()
  return found if found and (found['ref'] == ref or not is_band()) else None


@app.route('/tv/mtv/studio/<ref>/', methods=['GET', 'POST'])
@band_too
def mtv_studio_band(ref):
  if flask.request.method == 'POST':
    return set_band(ref)
  row, file = row_or_404(ref), band_file() if ref == mtv_bands.FIRST else None
  name = file['band'] if file else row.name
  return flask.render_template(
    'tv/studio_band.html',
    html_class='tv-page',
    title=name,
    ref=way(ref),
    name=name,
    row=row,
    is_first=bool(file),
    is_band=is_band(),
    runs_channel=not is_band(),
    at_studio=False,
    channel=channel_url(tv_guide.BY_KEY[tv_guide.MTV]),
    **mtv_pass.about(row),
    has_room=bool(file) and has_room(),
    yes=yes_of(ref, row),
    part=tracks.PART,
    shelf=first_shelf(file, row) if file else shelf_of(row),
    monitor=monitor_of(ref, name, row),
    on_air=bool(mtv_acts.songs_on(ref)),
    stars={song['id'] for song in mtv_acts.for_premiere(ref, row)},
    rules=mtv_bands,
    titles=tracks.TITLE,
    clock=band.clock,
    most=tracks.MOST_BYTES,
    premiere=its_premiere(ref),
    form=TapForm(),
  )


def set_band(ref):
  """One of the things that they set, whichever they have touched."""
  row_or_404(ref)
  values, new = flask.request.form, {}
  try:
    for what in ITS_OWN if is_from_outside() else ITS_OWN + OURS:
      if what in values:
        new[what] = mtv_bands.clean(what, values[what])
  except gigs.Wrong as wrong:
    return said(_(str(wrong)))
  except ValueError:
    flask.abort(400)
  if 'yes' in values:
    if ref == mtv_bands.FIRST:
      # Its MP3s have a yes each, and nobody else can say it.
      if not is_director():
        flask.abort(403)
      share_all(values['yes'] == '1')
      return said()
    by = mtv_bands.BAND if is_band() else viewer().key.id()
    said_it = {'by': by, 'at': datetime.utcnow().isoformat()}
    new['yes'] = said_it if values['yes'] == '1' else None
  # That one has its name in its file.
  if not new or (ref == mtv_bands.FIRST and 'name' in new):
    flask.abort(400)
  change(ref, lambda row: row.populate(**new))
  return said()


@app.route('/tv/mtv/studio/<ref>/down/', methods=['POST'])
@runner_only
def mtv_studio_band_down(ref):
  """The whole band, with everything that it has here. One of the Studio has a switch for the channel,
  and leaves only from over there."""
  row = row_or_404(ref)
  if ref == mtv_bands.FIRST or row.signed:
    flask.abort(404)
  name = row.name
  change(ref, lambda row: row.populate(gone=datetime.utcnow()))
  text = _('Έφυγε από το Poures MTV: {name}', name=name)
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('mtv_studio_band_back', ref=ref))
  return flask.redirect(flask.url_for('mtv_studio'))


@app.route('/tv/mtv/studio/<ref>/undo/', methods=['POST'])
@runner_only
def mtv_studio_band_back(ref):
  change(ref, lambda row: row.populate(gone=None), is_gone=True)
  return flask.redirect(flask.url_for('mtv_studio_band', ref=ref))


@app.route('/tv/mtv/studio/<ref>/pass/<int:n>/', methods=['POST'])
@studio_too
def mtv_studio_pass(ref, n):
  """Which of its passes opens now (mtv_pass.py): the next one, or the last one again. A second tap
  on the same button is the same one."""
  was = ours_or_404(ref).passes
  if abs(n - was) > 1:
    flask.abort(400)
  change(ref, lambda row: row.populate(passes=n))
  if n > was:
    text = _('Το παλιό πάσο δεν ανοίγει πια. Στείλε τους το καινούριο.')
    util.flash_undo(text, _('Αναίρεση'), undo_url('mtv_studio_pass', ref=ref, n=was))
  return flask.redirect(page_of(ref))


def ours_or_404(ref):
  """A band whose songs are kept here."""
  return flask.abort(404) if ref == mtv_bands.FIRST else row_or_404(ref)


@app.route('/tv/mtv/studio/<ref>/mp3/', methods=['POST'])
@band_too
def mtv_studio_mp3(ref):
  """An MP3 for one of its records, or for the record that it says itself."""
  ours_or_404(ref)
  try:
    data, song, loud = upload()
  except gigs.Wrong as wrong:
    return said(str(wrong))
  id, record = tracks.id_of(data), flask.request.form.get('record') or ''

  def put_in(row, songs):
    if record and not tracks.by_id(row.records, record):
      raise gigs.Wrong('Αυτός ο δίσκος δεν είναι πια εδώ.')
    new = {
      'id': id,
      'title': tracks.called(song.title, mtv_bands.titles(songs)) or 'MP3',
      's': int(song.seconds),
      'place': song.place,
      'video': '',
      'mp3': {'id': id, 'bytes': len(data)},
      'came': slam_store.today().isoformat(),
    }
    row.records, songs = mtv_bands.with_song(
      row.records, songs, new, at=record, record=song.record, year=song.year
    )
    return songs

  try:
    # Nothing is kept of one that doesn't fit.
    row = row_or_404(ref)
    put_in(row, row.songs)
    version = mtv_bands.version(ref, id)
    # Its pieces may be those of the same song that was taken away an hour ago.
    change_songs(ref, lambda _row, songs: songs)
    pieces.store(io.BytesIO(data), version)
    model.Track(id=version, marks=song.marks, loud=loud).put()
    change_songs(ref, put_in)
    cover_from(ref, id, song.cover)
  except gigs.Wrong as wrong:
    return said(_(str(wrong)))
  return said()


@app.route('/tv/mtv/studio/<ref>/video/', methods=['POST'])
@band_too
def mtv_studio_video(ref):
  """A song that the band has on YouTube. How long it is and what it is called says the player on
  the page, or whoever types it."""
  name, values = ours_or_404(ref).name, flask.request.form
  record = values.get('record') or ''
  try:
    video = video_of(values.get('link'))
    new = {
      'id': video,
      'title': mtv_bands.title_of(mtv_bands.of_video(values.get('title'), name)),
      's': mtv_bands.seconds_of(values.get('clock')),
      'place': 0,
      'video': video,
      'mp3': None,
      'came': slam_store.today().isoformat(),
    }
    year = mtv_bands.year_of(values.get('year'))

    def put_in(row, songs):
      if record and not tracks.by_id(row.records, record):
        raise gigs.Wrong('Αυτός ο δίσκος δεν είναι πια εδώ.')
      row.records, songs = mtv_bands.with_song(row.records, songs, new, at=record, year=year)
      return songs

    change_songs(ref, put_in)
  except gigs.Wrong as wrong:
    return said(_(str(wrong)))
  return said()


@app.route('/tv/mtv/studio/<ref>/list/', methods=['POST'])
@band_too
def mtv_studio_list(ref):
  """Its records and their songs as a list, before or after the MP3s (mtv_bands.read_list())."""
  ours_or_404(ref)

  def put_in(row, songs):
    row.records, songs = mtv_bands.with_list(row.records, songs, found, video_of)
    return songs

  try:
    found = mtv_bands.read_list(flask.request.form.get('list'))
    change_songs(ref, put_in)
  except gigs.Wrong as wrong:
    what, *line = wrong.args
    return said(' '.join([_(what), *line]))
  return said()


def video_of(text):
  """The id of a video, out of its link."""
  try:
    site, _url, video = dj_sets.find(text)
  except gigs.Wrong:
    site, video = '', ''
  if site != 'youtube':
    raise gigs.Wrong('Θέλει το link ενός βίντεο από το YouTube.')
  return video


@app.route('/tv/mtv/studio/<ref>/record/<id>/', methods=['POST'])
@band_too
def mtv_studio_record(ref, id):
  """Its title, its year or whether it is out, whichever they have touched."""
  if not tracks.by_id(ours_or_404(ref).records, id):
    flask.abort(404)
  values, new = flask.request.form, {}
  try:
    if 'title' in values:
      new['title'] = mtv_bands.title_of(values['title'])
    if 'year' in values:
      new['year'] = mtv_bands.year_of(values['year'])
  except gigs.Wrong as wrong:
    return said(_(str(wrong)))
  if 'soon' in values:
    new['soon'] = values['soon'] == '1'

  def set_it(row):
    was = tracks.by_id(row.records, id) or {}
    row.records = tracks.changed(row.records, id, **new)
    if was.get('soon') and not new.get('soon', True):
      row.songs = mtv_bands.came_out(row.songs, id, slam_store.today().isoformat())

  change(ref, set_it)
  return said()


@app.route('/tv/mtv/studio/<ref>/song/<id>/', methods=['POST'])
@band_too
def mtv_studio_song(ref, id):
  """Its title, or its switch, which is for whoever runs the channel."""
  row, values = row_or_404(ref), flask.request.form
  if 'on' in values and is_from_outside():
    flask.abort(400)
  if ref == mtv_bands.FIRST:
    known = [line.id for _record, its in first_shelf(band_file(), row) for line in its]
    if id not in known or 'title' in values:
      flask.abort(404)
  elif not tracks.by_id(row.songs, id):
    flask.abort(404)
  try:
    title = mtv_bands.title_of(values['title']) if 'title' in values else ''
  except gigs.Wrong as wrong:
    return said(_(str(wrong)))

  def set_it(row):
    if title:
      row.songs = tracks.changed(row.songs, id, title=title)
    if 'on' in values:
      rest = [one for one in row.off if one != id]
      row.off = rest if values['on'] == '1' else [*rest, id]

  change(ref, set_it)
  return said()


@app.route('/tv/mtv/studio/<ref>/<any(song, record):kind>/<id>/down/', methods=['POST'])
@band_too
def mtv_studio_down(ref, kind, id):
  """A song, or a record with all that is on it."""
  row = ours_or_404(ref)
  one = tracks.by_id(row.songs if kind == 'song' else row.records, id) or flask.abort(404)
  if kind == 'song' and mtv_bands.is_alone(row.records, row.songs, one):
    # Nothing is left of a record that was only this song.
    kind, id = 'record', one['record']
  now = datetime.utcnow()
  if kind == 'song':
    change_songs(ref, lambda _row, songs: gigs.taken_down(songs, id, now))
  else:

    def take(row, songs):
      row.records = gigs.taken_down(row.records, id, now)
      its = [song['id'] for song in tracks.there(songs) if song['record'] == id]
      for song_id in its:
        songs = gigs.taken_down(songs, song_id, now)
      return songs

    change_songs(ref, take)
  text = _('Έφυγε: {title}', title=one['title'])
  back = undo_url('mtv_studio_back', ref=way(ref), kind=kind, id=id)
  util.flash_undo(text, _('Αναίρεση'), back)
  return flask.redirect(page_of(ref))


@app.route('/tv/mtv/studio/<ref>/<any(song, record):kind>/<id>/undo/', methods=['POST'])
@band_too
def mtv_studio_back(ref, kind, id):
  """It comes back, and a record brings the songs that left together with it."""
  row = ours_or_404(ref)
  rows = row.songs if kind == 'song' else row.records
  gone = next((one.get('gone') for one in rows if one['id'] == id), None)
  if gone and kind == 'song':
    change_songs(ref, lambda _row, songs: gigs.put_back(songs, id))
  elif gone:

    def put_back(row, songs):
      row.records = gigs.put_back(row.records, id)
      for song in songs:
        if song['record'] == id and song.get('gone') == gone:
          songs = gigs.put_back(songs, song['id'])
      return songs

    change_songs(ref, put_back)
  return flask.redirect(page_of(ref))


class CoverOfRecord(Place, name='mtv-cover'):
  """The cover of a record. Its ref is that of the band and the one of the record."""

  def record(self):
    ref, _dot, id = (self.ref or '').partition('.')
    row = mtv_acts.row_of(ref) if ref != mtv_bands.FIRST else None
    return (ref, tracks.by_id(row.records, id)) if row and not row.gone else (ref, None)

  def may_add(self):
    ref, record = self.record()
    return record is not None and (mtv_acts.runs_it() or mtv_acts.produces(ref))

  def add(self, picked):
    ref, record = self.record()
    put_cover(ref, record['id'], picked.jpeg())


def put_cover(ref, id, data):
  """A record gets its cover, from the bytes of any picture."""
  version = uuid.uuid4().hex[:8]
  data, _size = photo.one_size(data, COVER)
  model.RunPicture(id=cover_id(ref, id), version=version, data=data).put()
  change(ref, lambda row: row.populate(records=tracks.changed(row.records, id, cover=version)))


def cover_from(ref, mp3, data):
  """The cover that an MP3 has brought along, when its record has none yet. One that nobody can open
  is no reason to say no to the song."""
  row = row_or_404(ref)
  song = mtv_bands.has_mp3(row.songs, mp3)
  record = song and tracks.by_id(row.records, song['record'])
  if data and record and not record['cover']:
    try:
      put_cover(ref, record['id'], data)
    except photo.PhotoError:
      pass


###############################################################################
# The premiere
###############################################################################
@app.route('/tv/mtv/studio/premiere/', methods=['POST'])
@runner_only
def mtv_studio_premiere():
  """One song, for everybody, now or at an hour of the next day. at: in UTC, from the clock of
  whoever says it, or '' for now."""
  values = flask.request.form
  ref, id, at = values.get('band') or '', values.get('song') or '', values.get('at') or ''
  row = row_or_404(ref)
  song = next((one for one in mtv_acts.for_premiere(ref, row) if one['id'] == id), None)
  if not song:
    flask.flash(_('Αυτό το τραγούδι δεν είναι έτοιμο για πρεμιέρα.'), category='warning')
    return flask.redirect(flask.url_for('mtv_studio_band', ref=ref))
  try:
    when = datetime.fromisoformat(at).astimezone(UTC).replace(tzinfo=None) if at else None
    mtv_desk.announce(ref, song, when, viewer())
  except ValueError:
    flask.flash(_('Αυτή η ώρα δεν γίνεται. Διάλεξε μία από τώρα ως αύριο.'), category='warning')
    return flask.redirect(flask.url_for('mtv_studio_band', ref=ref))
  # One that was off has waited for just this.
  change(ref, lambda row: row.populate(off=[one for one in row.off if one != id]))
  return flask.redirect(flask.url_for('mtv_studio', _anchor='premiere'))


@app.route('/tv/mtv/studio/premiere/off/', methods=['POST'])
@runner_only
def mtv_studio_premiere_off():
  mtv_desk.call_off()
  return flask.redirect(flask.url_for('mtv_studio'))
