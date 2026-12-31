"""The room that a band runs its side of Poures TV from (gigs.py), at /tv/backstage/.

On top is the room itself, and on its TV all that the band has on the channel now, what has
changed last before the rest. Under it is a desk for each thing: their songs (tracks.py), the
concerts, what the band says about itself (flyers.py), the show at half-time and the
blackboard. Whatever is done there goes on the channel at once, and what is taken down comes
back with one tap. What is on the channel can go to their Instagram as well (band_story.py). The
last desk is their chess, for a music director who plays in the club.

Who gets in is in music.py."""

import collections
from datetime import datetime
import functools
import random

import flask

import band
import branches
import chess_club
import club_elo
import flyers
import gigs
from i18n import gettext as _
import model
import slam_store
import tracks
import util

from . import og
from . import tv_spots
from .band import saved as band_file
from .band_story import drawing
from .band_story import known_name
from .band_story import picture_of
from .band_story import stories_of
from .band_story import story_of
from .flyers import about_flyer
from .flyers import change_flyers
from .flyers import choices
from .gigs import KEY
from .gigs import about_gig
from .gigs import about_show
from .gigs import board
from .gigs import show_sound
from .gigs import spot_by
from .gigs import the_show
from .history import chess_running
from .history import moved_ago
from .music import back
from .music import change
from .music import director
from .music import director_only
from .music import is_director
from .music import stamp
from .secret_page import TapForm
from .secret_page import is_open
from .tracks import about_track
from .tracks import rows as track_rows

from main import app


###############################################################################
# What is in it
###############################################################################
def on_air(room_db, file):
  """A spot for each thing that is on the channel, the last change first, and the posters
  alone in the order of the wall: ([Spot], [(gig, Spot)])."""
  viewer_now, now = tv_spots.viewer_now(), datetime.utcnow()
  wall = []
  for one in gigs.coming(room_db.gigs, viewer_now.today):
    build = functools.partial(about_gig, one, file)
    wall.append((one, spot_by('gig', build)))
  found = [(one.get('at', ''), spot) for one, spot in wall]
  for one in tracks.on_air(room_db.tracks):
    build = functools.partial(about_track, one, file)
    found.append((one['at'], spot_by('track', lambda viewer, build=build: build())))
  for one in flyers.up(room_db.flyers, file):
    found.append((flyers.stamp_of(one, room_db.flyers), flyer_spot(one, room_db, file)))
  if gigs.chalk(room_db.line, now):
    found.append((room_db.line['at'], spot_by('board', board)))
  if room_db.halftime.get('on'):
    found.append((room_db.halftime.get('at', ''), spot_by('halftime', the_show)))
  found.sort(key=lambda pair: pair[0], reverse=True)
  return [spot for _at, spot in found if spot], [pair for pair in wall if pair[1]]


def flyer_spot(one, room_db, file):
  return spot_by('flyer', lambda viewer: about_flyer(one, room_db, file))


# place: in the Elo of the chess club. won, drawn, lost: against the rest of the club. board and
# clock: how they have lost, checkmated or out of time.
Chess = collections.namedtuple('Chess', 'name place elo games won drawn lost board clock')


def chess_names():
  return [handle.lower() for handle, _name, _member in players()]


def players():
  return chess_club.handles(club_elo.chess_members())


def chess_of(user_db):
  """How somebody does in the chess club, None for whoever hasn't played there."""
  rows = chess_club.elo_table(players())
  place = next(
    (n for n, row in enumerate(rows) if user_db and row['member'].key == user_db.key), -1
  )
  if place < 0:
    return None
  row, names = rows[place], chess_names()
  won, drawn, lost = next(
    one['total']
    for one in chess_club.table(players=players())
    if one['username'] == row['username']
  )
  return Chess(
    row['username'],
    place + 1,
    round(row['elo']),
    won + drawn + lost,
    won,
    drawn,
    lost,
    *chess_club.defeats(row['username'], names),
  )


def chair_of(person_db):
  """What is on the back of their chair, under the name. They may have all of the TV."""
  has_all = person_db and branches.BRANCHES['tv'].has(person_db)
  return 'POURES TV DIRECTOR' if has_all else 'MUSIC DIRECTOR'


def room(typed=None, wrong='', flyer_typed=None, flyer_wrong=''):
  """The page. typed: what they had written about a concert when something was `wrong` with
  it. The other two are the same for a flyer of their own."""
  room_db, file, now = model.Backstage.get_by_id(KEY), band_file(), datetime.utcnow()
  room_db = room_db or model.Backstage(id=KEY)
  person_db = director()
  playing, wall = on_air(room_db, file)
  line = gigs.chalk(room_db.line, now)
  song = tracks.of_show(file, room_db.tracks, room_db.halftime)
  up = {one.id for one in flyers.up(room_db.flyers, file)}
  # What a new one looks like before it has any words, or with those that they had written.
  draft = {key: (flyer_typed or {}).get(key, '') for key in ('head', 'line', 'url', 'picture')}
  sample = flyers.Flyer('', 'own', draft | {'song': ''}, draft['picture'])
  return flask.render_template(
    'backstage.html',
    html_class='backstage-page',
    title='Backstage',
    og_image=flask.url_for('og_tv'),
    # Their own name, and without an account the first of the ones in the file.
    name=person_db.nickname if person_db else file['name'].split()[0],
    chair=chair_of(person_db),
    band=file['band'],
    door=file['door'],
    named=bool(person_db) and is_open(KEY),
    spots=playing,
    songs=track_rows(room_db),
    says_yes=is_director(),
    all_shared=tracks.is_shared(room_db.tracks),
    wall=wall,
    past=gigs.past(room_db.gigs, slam_store.today()),
    known=gigs.known(file, room_db.gigs),
    stages=gigs.STAGES.values(),
    flyers=[
      (one, flyer_spot(one, room_db, file), one.id in up)
      for one in flyers.own(room_db.flyers) + flyers.ready(file)
    ],
    all_up=up.issuperset(one.id for one in flyers.ready(file)),
    pictures=choices(room_db, file),
    flyer_songs=tracks.on_air(room_db.tracks),
    show_songs=tracks.for_show(file, room_db.tracks),
    song=song,
    song_sound=show_sound(song, room_db.halftime),
    halftime=bool(room_db.halftime.get('on')),
    instagram=room_db.instagram,
    known_name=known_name(file),
    stories=stories_of(playing, file, room_db.instagram),
    show=spot_by('halftime', lambda viewer: about_show(file, room_db.halftime, room_db.tracks)),
    line=line,
    hours=max(1, round(gigs.hours_left(line, now))) if line else 0,
    ideas=random.sample([_(one) for one in gigs.IDEAS], len(gigs.IDEAS)),
    chess=chess_of(person_db),
    typed=typed or {},
    wrong=wrong,
    sample=flyer_spot(sample, room_db, file),
    flyer_typed=flyer_typed or {},
    flyer_wrong=flyer_wrong,
    clock=band.clock,
    today=slam_store.today(),
    rules=gigs,
    track_rules=tracks,
    flyer_rules=flyers,
    form=TapForm(),
  )


@app.route('/tv/backstage/')
@director_only
def backstage():
  return room()


@app.route('/tv/backstage/chess/')
@director_only
def backstage_chess():
  """The games that they are playing now, those that wait for them first. chess.com takes its
  time to say, so the page asks for them once it is there (site/backstage.ts)."""
  person_db = director()
  chess = chess_of(person_db)
  mine = []
  for game in chess_running(chess_names()) if chess else []:
    if chess.name in (game['white'], game['black']):
      side = 'white' if game['white'] == chess.name else 'black'
      rows = chess_club.board(game['fen'])
      if rows:
        other = game['black' if side == 'white' else 'white']
        # As they see it from their own side.
        rows = rows if side == 'white' else [row[::-1] for row in rows[::-1]]
        mine.append(dict(game, rows=rows, waits=game['turn'] == side, other=other))
  names = {handle.lower(): member.nickname for handle, _name, member in players()}
  mine.sort(key=lambda game: not game['waits'])
  return flask.render_template(
    'bit/backstage_chess.html', games=mine[:2], names=names, moved_ago=moved_ago
  )


@app.route('/tv/backstage/story/<id>.jpg')
@director_only
def backstage_story(id):
  """The story of something that the band has on the channel now."""
  room_db, file = model.Backstage.get_by_id(KEY), band_file()
  spots = on_air(room_db, file)[0] if room_db and room_db.instagram else []
  spot = next((spot for spot in spots if drawing(spot, file).id == id), None)
  if not spot:
    flask.abort(404)
  response = og.jpg(picture_of(spot, file, room_db.instagram), 86400, private=True)
  if flask.request.args.get('download'):
    name = story_of(spot, file, room_db.instagram).file
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % name
  return response


###############################################################################
# What they do in it
###############################################################################
@app.route('/tv/backstage/gig/', methods=['POST'])
@director_only
def backstage_gig():
  values, today = flask.request.form, slam_store.today()

  def put_up(room_db):
    there = gigs.swept(room_db.gigs, datetime.utcnow())
    room_db.gigs = gigs.added(there, one, today)

  try:
    one = gigs.clean(values, today) | {'at': stamp()}
    change(put_up)
  except gigs.Wrong as wrong:
    return room(values, _(str(wrong)))
  says = 'Έγραψε ιστορία: {where}' if gigs.is_over(one, today) else 'Βγήκε στον αέρα: {where}'
  flask.flash(_(says, where=one['where']), category='success')
  return back()


@app.route('/tv/backstage/gig/<id>/', methods=['POST'])
@director_only
def backstage_gig_down(id):
  def take_down(room_db):
    room_db.gigs = gigs.taken_down(room_db.gigs, id, datetime.utcnow())
    found.extend(one for one in room_db.gigs if one['id'] == id)

  found = []
  change(take_down)
  if not found:
    flask.abort(404)
  is_over = gigs.is_over(found[-1], slam_store.today())
  says = 'Βγήκε από την ιστορία: {where}' if is_over else 'Κατέβηκε η αφίσα: {where}'
  text = _(says, where=found[-1]['where'])
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('backstage_gig_up', id=id))
  return back()


@app.route('/tv/backstage/gig/<id>/undo/', methods=['POST'])
@director_only
def backstage_gig_up(id):
  def put_back(room_db):
    room_db.gigs = gigs.put_back(room_db.gigs, id)

  change(put_back)
  return back()


@app.route('/tv/backstage/flyer/', methods=['POST'])
@director_only
def backstage_flyer():
  """One of their own. The ready ones are in flyers.py."""
  room_db, file, values = model.Backstage.get_by_id(KEY), band_file(), flask.request.form
  room_db = room_db or model.Backstage()
  pictures = {name for name, _url in choices(room_db, file)}
  songs = {one['id'] for one in tracks.on_air(room_db.tracks)}
  try:
    one = flyers.clean(values, pictures, songs) | {'at': stamp()}
    change_flyers(lambda there: flyers.added(there, one))
  except gigs.Wrong as wrong:
    return room(flyer_typed=values, flyer_wrong=_(str(wrong)))
  flask.flash(_('Βγήκε στον αέρα: {where}', where=one['head']), category='success')
  return back()


@app.route('/tv/backstage/halftime/', methods=['POST'])
@director_only
def backstage_halftime():
  """The switch of the show, or its song: whichever they have touched."""
  values, file, mine = flask.request.form, band_file(), is_director()

  def set_it(room_db):
    touched = {'at': stamp()}
    if 'on' in values:
      touched['on'] = values['on'] == '1'
    found = tracks.for_show(file, room_db.tracks)
    if any(song['id'] == values.get('song') for _record, songs in found for song in songs):
      touched.update(song=values['song'], own=mine)
    room_db.halftime = room_db.halftime | touched

  change(set_it)
  return back()


@app.route('/tv/backstage/line/', methods=['POST'])
@director_only
def backstage_line():
  """Something in chalk, in the place of what was there, or nothing: then it is wiped."""
  text = gigs.one_line(flask.request.form.get('text'), gigs.LINE)
  mine = is_director()

  def write(room_db):
    if text:
      room_db.line = {'text': text, 'at': stamp(), 'own': mine}
    elif room_db.line:
      room_db.line = room_db.line | {'gone': stamp()}

  change(write)
  if not text:
    url = flask.url_for('backstage_line_back')
    util.flash_undo(_('Ο πίνακας σβήστηκε.'), _('Αναίρεση'), url)
  return back()


@app.route('/tv/backstage/line/undo/', methods=['POST'])
@director_only
def backstage_line_back():
  def write_again(room_db):
    room_db.line = {key: value for key, value in room_db.line.items() if key != 'gone'}

  change(write_again)
  return back()
