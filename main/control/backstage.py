"""The room that a band runs its side of Poures TV from (gigs.py), at /tv/backstage/.

On top is the room itself, and on its TV all that the band has on the channel now, what has
changed last before the rest. Under it is a desk for each of the three: the concerts, the show
at half-time and the blackboard. Whatever is done there goes on the channel at once, and what is
taken down comes back with one tap. The fourth desk is their chess, for a music director who
plays in the club.

Music says who the music director is and what comes with the title. Everybody else hears that
there is no such page, the admins too: what they need to know of it is on the channel."""

import collections
from datetime import datetime
import functools
import random

import flask
from google.appengine.ext import ndb

import branches
import chess_club
import club_elo
import gigs
from i18n import gettext as _
import model
import secret_pages
import slam_store
import util

from . import tv_spots
from .band import saved as band_file
from .gigs import KEY
from .gigs import about_gig
from .gigs import about_show
from .gigs import board
from .gigs import spot_by
from .gigs import the_show
from .history import chess_running
from .history import moved_ago
from .history import viewer
from .secret_page import TapForm
from .secret_page import is_open

from main import app


class Music(branches.Branch, key='music'):
  """It goes with the page of the band: whoever that one is about has it, and it is there only
  for those who see the page while it is private."""

  name = 'Η μουσική της Poures TV'
  icon = 'sliders'
  title = 'Μουσικός διευθυντής'
  room = 'backstage'
  nobody = 'Nobody with an account yet, so it is yours to run.'
  first = 'It goes with the page of the band. Pick whose that is in Hidden pages.'
  fixed = True
  can = (
    'Βάζεις συναυλίες στην Poures TV, αληθινές και από άλλα σύμπαντα.',
    'Ανοίγεις και κλείνεις το show του ημιχρόνου, και διαλέγεις το τραγούδι.',
    'Γράφεις στον πίνακα ό,τι σκεφτείς.',
  )
  cannot = (
    'Το υπόλοιπο κανάλι παίζει μόνο του, και κάθε αγώνας είναι των παιχτών του.',
    'Τα κουμπιά του admin τα έχουν οι admin. Κανένας rock star δεν τα ζήτησε ποτέ.',
  )
  asks = (
    'Μέρα βάζουμε μόνο σε συναυλία που θα γίνει. Κάποιος μπορεί να έρθει.',
    'Για τους άλλους γράφουμε μόνο ό,τι θα τους λέγαμε και μπροστά τους.',
  )
  steps = (
    branches.Step(
      'gig',
      'Βάλε μια συναυλία στην Poures TV',
      'Αληθινή ή από άλλο σύμπαν. Παίζει μόνη της, ανάμεσα στους αγώνες.',
      tap=branches.Tap('Βάλ’ τη', 'Στην TV', (('Οι Τηγανητές', 'Απόψε, στην κουζίνα.'),)),
      at='#gigs',
    ),
  )

  def url(self):
    """Without the file of the band there is nothing to run."""
    return super().url() if band_file() else ''

  def has(self, user_db):
    return secret_pages.is_about(KEY, user_db)

  def query(self):
    return [user_db] if (user_db := director()) else []

  def is_run_by(self, user_db):
    return secret_pages.has_switch(KEY, user_db)

  def shows_to(self, admin_db):
    return secret_pages.always_sees(KEY, admin_db)


@app.template_global('backstage_door')
def door():
  """Whether whoever is looking has a way into the room."""
  me = viewer()
  return bool(me and branches.runs(me, 'music') and band_file())


@app.template_global()
def directs(user_db):
  """Whether somebody is the one whose room it is, and not only has the keys."""
  return secret_pages.is_about(KEY, user_db) and bool(band_file())


@app.template_global()
def shows_director():
  """Whether whoever is looking may know who the music director is: everybody while the page of
  the band is public."""
  return is_open(KEY) or door()


def director_only(view):
  @functools.wraps(view)
  def wrapper(*args, **kwargs):
    if not door():
      flask.abort(404)
    if flask.request.method == 'POST' and not TapForm().validate_on_submit():
      flask.abort(400)
    return view(*args, **kwargs)

  return wrapper


###############################################################################
# What is in it
###############################################################################
def director():
  """The member whose room it is, or None when they have no account."""
  username = secret_pages.member_of(KEY)
  return model.User.get_by('username', username) if username else None


def on_air(room_db, file):
  """A spot for each thing that is on the channel, the last change first, and the posters
  alone in the order of the wall: ([Spot], [(gig, Spot)])."""
  viewer_now, now = tv_spots.viewer_now(), datetime.utcnow()
  wall = []
  for one in gigs.coming(room_db.gigs, viewer_now.today):
    build = functools.partial(about_gig, one, file)
    wall.append((one, spot_by('gig', build)))
  found = [(one.get('at', ''), spot) for one, spot in wall]
  if gigs.chalk(room_db.line, now):
    found.append((room_db.line['at'], spot_by('board', board)))
  if room_db.halftime.get('on'):
    found.append((room_db.halftime.get('at', ''), spot_by('halftime', the_show)))
  found.sort(key=lambda pair: pair[0], reverse=True)
  return [spot for _at, spot in found if spot], [pair for pair in wall if pair[1]]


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


def room(typed=None, wrong=''):
  """The page. typed: what they had written when something was `wrong` with it."""
  room_db, file, now = model.Backstage.get_by_id(KEY), band_file(), datetime.utcnow()
  room_db = room_db or model.Backstage(id=KEY)
  person_db = director()
  playing, wall = on_air(room_db, file)
  line = gigs.chalk(room_db.line, now)
  return flask.render_template(
    'backstage.html',
    html_class='backstage-page',
    title='Backstage',
    og_image=flask.url_for('og_tv'),
    # Their own name, and without an account the first of the ones in the file.
    name=person_db.nickname if person_db else file['name'].split()[0],
    band=file['band'],
    door=file['door'],
    named=bool(person_db) and is_open(KEY),
    spots=playing,
    wall=wall,
    stages=gigs.STAGES.values(),
    songs=[(record['title'], record['songs']) for record in file['records']],
    song=gigs.song_of(file, room_db.halftime),
    halftime=bool(room_db.halftime.get('on')),
    show=spot_by('halftime', lambda viewer: about_show(file, room_db.halftime)),
    line=line,
    hours=max(1, round(gigs.hours_left(line, now))) if line else 0,
    ideas=random.sample([_(one) for one in gigs.IDEAS], len(gigs.IDEAS)),
    chess=chess_of(person_db),
    typed=typed or {},
    wrong=wrong,
    today=slam_store.today(),
    rules=gigs,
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


###############################################################################
# What they do in it
###############################################################################
@ndb.transactional()
def change(fn):
  """Whatever fn() does to what the band has on the channel, also when two do it at once."""
  room_db = model.Backstage.get_by_id(KEY) or model.Backstage(id=KEY)
  fn(room_db)
  room_db.put()


def back():
  """To the top, where the TV has what they have just done."""
  return flask.redirect(flask.url_for('backstage'))


def stamp():
  return datetime.utcnow().isoformat()


@app.route('/tv/backstage/gig/', methods=['POST'])
@director_only
def backstage_gig():
  values = flask.request.form

  def put_up(room_db):
    today = slam_store.today()
    there = gigs.swept(room_db.gigs, today, datetime.utcnow())
    room_db.gigs = gigs.added(there, gigs.clean(values, today) | {'at': stamp()})

  try:
    change(put_up)
  except gigs.Wrong as wrong:
    return room(values, _(str(wrong)))
  flask.flash(_('Βγήκε στον αέρα: {where}', where=values['where'].strip()), category='success')
  return back()


@app.route('/tv/backstage/gig/<id>/', methods=['POST'])
@director_only
def backstage_gig_down(id):
  def take_down(room_db):
    room_db.gigs = gigs.taken_down(room_db.gigs, id, datetime.utcnow())
    where.extend(one['where'] for one in room_db.gigs if one['id'] == id)

  where = []
  change(take_down)
  if not where:
    flask.abort(404)
  text = _('Κατέβηκε η αφίσα: {where}', where=where[-1])
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('backstage_gig_up', id=id))
  return back()


@app.route('/tv/backstage/gig/<id>/undo/', methods=['POST'])
@director_only
def backstage_gig_up(id):
  def put_back(room_db):
    room_db.gigs = gigs.put_back(room_db.gigs, id)

  change(put_back)
  return back()


@app.route('/tv/backstage/halftime/', methods=['POST'])
@director_only
def backstage_halftime():
  """The switch of the show, or its song: whichever they have touched."""
  values = flask.request.form
  known = {song['video'] for song in gigs.songs(band_file())}

  def set_it(room_db):
    touched = {'at': stamp()}
    if 'on' in values:
      touched['on'] = values['on'] == '1'
    if values.get('song') in known:
      touched['song'] = values['song']
    room_db.halftime = room_db.halftime | touched

  change(set_it)
  return back()


@app.route('/tv/backstage/line/', methods=['POST'])
@director_only
def backstage_line():
  """Something in chalk, in the place of what was there, or nothing: then it is wiped."""
  text = gigs.one_line(flask.request.form.get('text'), gigs.LINE)
  mine = secret_pages.is_about(KEY, viewer())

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
