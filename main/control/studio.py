"""The Studio, the club that produces bands (studio.py), at /clubs/studio/.

- The page of the club has the bands, each as the sleeve of its newest record, and the concerts that
  are ahead, of all of them together.
- The page of a band has all that it has ever made: every record from the newest to the oldest, from
  the start of each song to the end. A song that hasn't been brought yet is there with its name, and
  of a record that isn't out yet the page says only that something is coming. Next to it is the tour, the nights that are ahead and the ones
  that are over. Nobody but the Studio sees it before the band has said yes to the deal.
- Its desk is where all of that comes from, and it is for whoever runs the club and for the band
  itself, with its pass and with no account (mtv_pass.py). The records are on the same shelf as in
  the studio of Poures MTV (mtv_studio.py), so an MP3 is brought once.

A song of the band goes out from here whole. Every address of one asks whether the deal is still on,
and whether its premiere is over (mtv_acts.is_secret()).

The bands have an ad on Poures TV with their next concert (of_the_studio()), which the radio reads out
with its news, and a few whole songs in every hour of Poures Radio (guests()). Poures MTV plays them
as all of its bands, and has their concerts along the bottom (tv_mtv.py)."""

import collections
from datetime import datetime
import functools
import time
import urllib.parse

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import band
import clubs
import config
import fans
import gigs
from i18n import format_date
from i18n import gettext as _
import model
import mtv_bands
from once import asking_once
import slam_store
import station
import studio
import studio_notify
import tracks
import tv_guide
import util

from . import mtv_acts
from . import mtv_pass
from . import pieces
from .history import club_owners
from .history import garmin_members
from .history import viewer
from .mtv_pass import is_band
from .mtv_pass import way
from .mtv_studio import change as change_band
from .mtv_studio import shelf_of
from .mtv_studio import sweep
from .secret_page import TapForm
from .tracks import MIME
from .tracks import said
from .tv_programme import channel_url
from .tv_spots import spot

from main import app

COVERS = 3  # of a band, one on the other
HOURS = 3  # of the radio that a page knows, with the one that is on
TURN = 5 * 60  # seconds of one band on the TV, and then it is the next one's
PACE = 100  # beats in a minute, for what moves with a song that nobody has counted

# A band on the page of the club. date: its next concert. is_out: whether everybody sees it.
Card = collections.namedtuple('Card', 'ref name covers songs years date is_out')


def rows():
  """Every band of the Studio, the last one that signed first."""
  found = [row for row in mtv_acts.rows() if row.signed]
  return sorted(found, key=lambda row: row.signed, reverse=True)


def out():
  """The ones that everybody can see."""
  return [row for row in rows() if studio.is_out(row)]


def row_or_404(ref):
  row = mtv_acts.row_of(ref)
  return row if row and row.signed and not row.gone else flask.abort(404)


def runner_only(view):
  """Whoever runs the club."""
  return mtv_pass.runner_only(view, runs=lambda _ref: mtv_acts.runs_studio())


def band_too(view):
  """What the band does as well, with its pass."""
  return mtv_pass.runner_only(view, takes_bands=True, runs=lambda _ref: mtv_acts.runs_studio())


###############################################################################
# The page of the club
###############################################################################
def card_of(row):
  ref, shelf = row.key.id(), studio.discography(row.records, row.songs)
  covers = [mtv_acts.cover_url(ref, record) for record, _songs in shelf if record['cover']]
  return Card(
    ref,
    row.name,
    covers[:COVERS],
    sum(len(songs) for _record, songs in shelf),
    studio.years([record for record, _songs in shelf]),
    studio.next_date(row.dates, slam_store.today()),
    studio.is_out(row),
  )


def concerts():
  """[(a date, its band)] of all the bands, the next one first."""
  today = slam_store.today()
  found = [(date, row) for row in out() for date in gigs.coming(row.dates, today)]
  return sorted(found, key=lambda one: one[0]['day'])


@app.route('/clubs/studio/')
@asking_once()
def club_studio():
  runs = mtv_acts.runs_studio()
  cards = [card_of(row) for row in (rows() if runs else out())]
  return flask.render_template(
    'club_studio.html',
    html_class='clubs-page',
    title='Studio',
    share_title=_('Studio: οι μπάντες των Πουρέδων | {brand}', brand=config.BRAND_NAME),
    description=_(
      'Το club που βγάζει μπάντες: όλοι οι δίσκοι τους, και οι συναυλίες που έρχονται.'
    ),
    og_image=flask.url_for('og_studio', v=len(out())),
    og_image_alt=_('Ένα στούντιο τη νύχτα: κονσόλα, μικρόφωνο, και το φως που λέει ON AIR.'),
    cards=cards,
    concerts=concerts(),
    day_of=gigs.day_of,
    runs=runs,
    members=clubs.member_order(garmin_members(studio.CLUB), studio.CLUB),
    owner=club_owners().get(studio.CLUB),
    has_more=len(mtv_acts.rows()) < mtv_bands.MOST_BANDS,
    longest=mtv_bands.NAME,
    channel=channel_url(tv_guide.BY_KEY[tv_guide.MTV]),
    form=TapForm(),
  )


@app.route('/clubs/studio/sign/', methods=['POST'])
@runner_only
def studio_sign():
  """A new band, with nothing but its name. One that is on Poures MTV already comes with all of its
  songs, and it says its yes again, because this one is for more."""
  sweep()
  try:
    name = mtv_bands.clean('name', flask.request.form.get('name'))
  except gigs.Wrong as wrong:
    flask.flash(_(str(wrong)), category='warning')
    return flask.redirect(flask.url_for('club_studio', _anchor='bands'))
  others = [row for row in mtv_acts.rows() if row.key.id() != mtv_bands.FIRST]
  known, now = studio.same(name, others), datetime.utcnow()
  if known:
    if not known.signed:
      change_band(known.key.id(), lambda row: row.populate(signed=now, deal=None))
    return flask.redirect(flask.url_for('studio_desk', ref=known.key.id()))
  if len(mtv_acts.rows()) >= mtv_bands.MOST_BANDS:
    flask.abort(400)
  ref = mtv_bands.new_id()
  model.MtvBand(id=ref, name=name, signed=now).put()
  return flask.redirect(flask.url_for('studio_desk', ref=ref))


###############################################################################
# The page of a band
###############################################################################
def records_of(row):
  """Its records for whoever listens: [{title, year, picture, songs: [{title, s, src, video,
  is_secret}]}]. A song without a file is on YouTube."""
  ref = row.key.id()

  def song_of(one):
    is_secret = mtv_acts.is_secret(ref, one)
    has_file = one['mp3'] and not is_secret
    return {
      'id': one['id'],
      'title': one['title'],
      's': one['s'],
      'src': flask.url_for('studio_song', ref=ref, id=one['mp3']['id']) if has_file else '',
      'video': '' if is_secret else one['video'],
      'is_secret': is_secret,
    }

  return [
    {
      'id': record['id'],
      'title': record['title'],
      'year': record['year'],
      'picture': mtv_acts.cover_url(ref, record),
      'songs': [song_of(one) for one in songs],
      's': sum(one['s'] for one in songs),
    }
    for record, songs in studio.discography(row.records, row.songs)
  ]


# As long as the ref of every band, so that it is never one of the other pages of a club.
@app.route('/clubs/studio/<string(length=8):ref>/')
@asking_once()
def studio_band(ref):
  row = row_or_404(ref)
  runs, is_out, today = mtv_acts.runs_studio(), studio.is_out(row), slam_store.today()
  if not is_out and not runs:
    flask.abort(404)
  records = records_of(row)
  return flask.render_template(
    'studio/band.html',
    html_class='clubs-page',
    title=row.name,
    share_title='%s | Studio' % row.name,
    description=row.line or _('Όλοι οι δίσκοι τους, από την αρχή ως το τέλος, και η περιοδεία.'),
    og_image=flask.url_for('og_studio_band', ref=ref, v=og_version(row)),
    og_image_alt=row.name,
    ref=ref,
    row=row,
    is_out=is_out,
    runs=runs,
    records=records,
    years=studio.years([record for record, _songs in studio.discography(row.records, row.songs)]),
    count=sum(len(record['songs']) for record in records),
    has_soon=mtv_bands.has_soon(row.records),
    coming=gigs.coming(row.dates, today),
    past=studio.by_year(row.dates, today),
    clock=band.clock,
    day_of=gigs.day_of,
    channel=channel_url(tv_guide.BY_KEY[tv_guide.MTV]),
    is_on_air=bool(mtv_acts.songs_on(ref)),
  )


def og_version(row):
  """Another one for every picture that a chat could show of it."""
  covers = [record['cover'] for record in mtv_bands.out(row.records) if record['cover']]
  return '-'.join([str(len(mtv_bands.songs_out(row.records, row.songs))), *covers[:1]])


@app.route('/clubs/studio/<string(length=8):ref>/<id>.mp3')
@asking_once()
def studio_song(ref, id):
  """A whole song, for everybody while the deal is on."""
  row = row_or_404(ref)
  song = mtv_bands.has_mp3(row.songs, id)
  is_heard = (
    song in mtv_bands.songs_out(row.records, row.songs)
    and studio.is_out(row)
    and not mtv_acts.is_secret(ref, song)
  )
  if not song or not (is_heard or mtv_acts.looks_after(ref, id)):
    flask.abort(404)
  version = mtv_bands.version(ref, id)
  track_db = model.Track.get_by_id(version) or flask.abort(404)
  response = pieces.answer(version, track_db.marks[0], track_db.marks[-1], MIME)
  # Whoever takes their song back takes it back from the phones too, by the next day.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response


###############################################################################
# The desk
###############################################################################
def link_of(row):
  return util.site_root() + flask.url_for('studio_desk', ref=mtv_acts.way_of(row))


def chat_of(row):
  """Opens WhatsApp to pick whom to send it to, with the message written in it."""
  text = _(
    'Σας θέλουμε στο Studio! Αυτό είναι το πάσο σας: ανεβάζετε όλους τους δίσκους σας, γράφετε πού '
    'παίζετε, και βγαίνετε στο Poures TV και στο Poures Radio. Χωρίς λογαριασμό και χωρίς λεφτά, '
    'και η μουσική μένει δική σας.'
  )
  return 'https://wa.me/?text=' + urllib.parse.quote('%s\n\n%s' % (text, link_of(row)), safe='')


def said_on(row):
  """The day that the band said yes by itself, or None."""
  if not row.deal or row.deal['by'] != mtv_bands.BAND:
    return None
  return slam_store.local_date(datetime.fromisoformat(row.deal['at']))


@app.route('/clubs/studio/<ref>/desk/', methods=['GET', 'POST'])
@band_too
def studio_desk(ref):
  row, today = row_or_404(ref), slam_store.today()
  if flask.request.method == 'POST':
    return set_deal(ref)
  more = {'og_image': flask.url_for('mtv_pass_picture', ref=mtv_acts.way_of(row))}
  return flask.render_template(
    'studio/desk.html',
    html_class='clubs-page',
    title=row.name,
    description=_('Το πάσο σας για το Studio. Ανεβάστε τους δίσκους σας και πείτε πού παίζετε.'),
    ref=way(ref),
    row=row,
    is_band=is_band(),
    at_studio=True,
    its_pass=mtv_pass.card_of(row),
    chat='' if is_band() else chat_of(row),
    said_on=said_on(row),
    is_out=studio.is_out(row),
    shelf=shelf_of(row),
    has_songs=not all(map(mtv_bands.is_empty, tracks.there(row.songs))),
    coming=gigs.coming(row.dates, today),
    past=studio.by_year(row.dates, today),
    today=today,
    first=gigs.FIRST,
    longest=gigs.WHERE,
    rules=mtv_bands,
    titles=tracks.TITLE,
    clock=band.clock,
    day_of=gigs.day_of,
    most=tracks.MOST_BYTES,
    channel=channel_url(tv_guide.BY_KEY[tv_guide.MTV]),
    form=TapForm(),
    **(more if is_band() else {}),
  )


def set_deal(ref):
  """The yes of the band to all of it, or it takes that back. Poures MTV is a part of it."""
  yes = flask.request.form.get('deal')
  if yes not in ('0', '1'):
    flask.abort(400)
  by = mtv_bands.BAND if is_band() else viewer().key.id()
  deal = {'by': by, 'at': datetime.utcnow().isoformat()} if yes == '1' else None
  was = row_or_404(ref).deal
  change_band(ref, lambda row: row.populate(deal=deal, yes=deal))
  if deal and not was and is_band():
    studio_notify.queue(ref)
  return said()


def tour_page(ref):
  return flask.redirect(flask.url_for('studio_desk', ref=way(ref), _anchor='tour'))


def change_dates(ref, fn):
  """fn(dates) returns the new ones, without those that nobody can put back any more. The songs are
  as they were, so nobody has to hear of it."""

  @ndb.transactional()
  def change():
    row = model.MtvBand.get_by_id(ref)
    if not row or not row.signed or row.gone:
      flask.abort(404)
    row.dates = fn(gigs.swept(row.dates, datetime.utcnow()))
    row.put()

  change()
  memcache.delete(fans.MUSIC)


@app.route('/clubs/studio/<ref>/desk/dates/', methods=['POST'])
@band_too
def studio_date(ref):
  """One more night, ahead or over."""
  row_or_404(ref)
  today = slam_store.today()
  try:
    date = studio.clean(flask.request.form, today)
    change_dates(ref, lambda dates: studio.added(dates, date, today))
  except gigs.Wrong as wrong:
    flask.flash(_(str(wrong)), category='warning')
  return tour_page(ref)


@app.route('/clubs/studio/<ref>/desk/dates/<id>/down/', methods=['POST'])
@band_too
def studio_date_down(ref, id):
  one = tracks.by_id(row_or_404(ref).dates, id) or flask.abort(404)
  now = datetime.utcnow()
  change_dates(ref, lambda dates: gigs.taken_down(dates, id, now))
  back = flask.url_for('studio_date_back', ref=way(ref), id=id)
  util.flash_undo(_('Έφυγε: {title}', title=one['where']), _('Αναίρεση'), back)
  return tour_page(ref)


@app.route('/clubs/studio/<ref>/desk/dates/<id>/undo/', methods=['POST'])
@band_too
def studio_date_back(ref, id):
  row_or_404(ref)
  change_dates(ref, lambda dates: gigs.put_back(dates, id))
  return tour_page(ref)


@app.route('/clubs/studio/<ref>/desk/down/', methods=['POST'])
@runner_only
def studio_down(ref):
  """The band leaves the Studio. One that was on Poures MTV before stays there, and of any other
  nothing is left after an hour."""
  row, now = row_or_404(ref), datetime.utcnow()
  if studio.was_on_mtv(row):
    change_band(ref, lambda row: row.populate(signed=None))
  else:
    change_band(ref, lambda row: row.populate(gone=now))
  back = flask.url_for('studio_back', ref=ref)
  util.flash_undo(_('Έφυγε από το Studio: {name}', name=row.name), _('Αναίρεση'), back)
  return flask.redirect(flask.url_for('club_studio', _anchor='bands'))


@app.route('/clubs/studio/<ref>/desk/undo/', methods=['POST'])
@runner_only
def studio_back(ref):
  row, now = mtv_acts.row_of(ref) or flask.abort(404), datetime.utcnow()
  if row.gone:
    change_band(ref, lambda row: row.populate(gone=None), is_gone=True)
  elif not row.signed:
    change_band(ref, lambda row: row.populate(signed=now))
  return flask.redirect(flask.url_for('studio_desk', ref=ref))


###############################################################################
# On Poures TV
###############################################################################
def when_and_where(date):
  """A concert in one line, for a screen and for a voice."""
  return '%s, %s' % (format_date(gigs.day_of(date), 'weekday'), date['where'])


@spot('studio', clubs.STUDIO, 'FRESH PRESSED', 'Η μπάντα της ημέρας')
def of_the_studio(viewer):
  """One band after the other, a few minutes each: its next concert, or else its newest record.
  Without any band it looks for one, which is no news for the radio."""
  found = {
    'near': viewer.near(club=clubs.STUDIO),
    'url': flask.url_for('club_studio'),
    'why': _('Το βλέπεις γιατί όλοι ξέρουμε κάποιον με μπάντα.'),
    'news': '',
  }
  cards = [card for card in map(card_of, out()) if card.songs]
  if not cards:
    return found
  card = cards[int(time.time() // TURN) % len(cards)]
  row = mtv_acts.row_of(card.ref)
  shelf = studio.discography(row.records, row.songs)
  newest = _('Ο δίσκος τους: {title}', title=shelf[0][0]['title'])
  line = when_and_where(card.date) if card.date else newest
  return found | {
    'url': flask.url_for('studio_band', ref=card.ref),
    'why': _('Το βλέπεις γιατί αυτή την μπάντα τη βγάζουμε εμείς.'),
    'news': '%s, %s' % (card.name, line),
    'band': card.name,
    'covers': card.covers,
    'is_live': bool(card.date),
    'line': line,
    'records': len(shelf),
  }


###############################################################################
# On Poures Radio
###############################################################################
def places(songs, hour, now):
  """[(its place, the ref of a band, its song)] of one hour (studio.on_radio()). From the moment that
  the hour begins nothing new comes into it, or whoever is listening would jump to somewhere else.
  What a band has taken back is gone at once. now: the hour that is on."""
  found = studio.on_radio(songs, hour)
  if hour > now:
    return found
  key = 'studio:radio:%d' % hour
  told = [(place, ref, song['id']) for place, ref, song in found]
  if not memcache.add(key, told, time=HOURS * 3600):
    began = memcache.get(key)
    told = told if began is None else began  # it may have begun without any
  by_id = {(ref, song['id']): song for ref, song in songs}
  return [(place, ref, by_id[ref, id]) for place, ref, id in told if (ref, id) in by_id]


def says_of(row, song):
  """What they say on the radio before a song, and where the band plays next."""
  line = _('Από το Studio, {band}. Το τραγούδι, {title}.', band=row.name, title=song['title'])
  date = studio.next_date(row.dates, slam_store.today())
  if not date:
    return line
  live = _('Τους βλέπετε και από κοντά: {date}.', date=when_and_where(date))
  return '%s %s' % (line, live)


def guests():
  """The songs of the bands that the radio plays (control/station.py), each from the start to the
  end: in the hour that is on and the next ones, and in the last one, because an hour begins with
  none of the songs that the one before it ended with. [(a song, what makes the line before it)],
  the line in the language that is on at that moment."""
  rows_by_ref = {row.key.id(): row for row in out()}
  songs = [
    (ref, one)
    for ref, row in rows_by_ref.items()
    for one in mtv_bands.songs_out(row.records, row.songs)
    if one['mp3'] and not mtv_acts.is_secret(ref, one)
  ]
  now = int(time.time() + station.PIPS) // 3600
  found = [
    (hour, *place) for hour in range(now - 1, now + HOURS) for place in places(songs, hour, now)
  ]
  keys = [
    ndb.Key(model.Track, mtv_bands.version(ref, song['mp3']['id']))
    for _hour, _place, ref, song in found
  ]
  return [
    (
      {
        'key': '%s-%s' % (ref, song['mp3']['id']),
        's': song['s'],
        'url': flask.url_for('studio_song', ref=ref, id=song['mp3']['id']),
        'hour': hour,
        'place': place,
        'title': song['title'],
        'by': rows_by_ref[ref].name,
        'now': 'Studio',
        'pace': PACE,
        'loud': studio.picture(track_db.loud),
      },
      functools.partial(says_of, rows_by_ref[ref], song),
    )
    for (hour, place, ref, song), track_db in zip(found, ndb.get_multi(keys))
    if track_db
  ]
