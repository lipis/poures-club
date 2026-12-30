"""The tour of the band of gigs.py, for whoever goes to its concerts: /tv/tour/. The posters on
the channel lead here, and it is there only while the band has a real concert, one that is coming
or one that has been.

When and where they play is for everybody, like on the posters, and so is how many of us are
coming. Who that is stays between us: only one of the crew sees the names, and only one of the
crew can say that they are coming. That takes one tap. Once the night is over the same tap means
that they were there, and for one from before they can still say it.

Every such night is on the back of their own T-shirt (tour_shirt.py), which hangs next to the
list. It comes as a PDF for a print shop, and as a story. Nobody has one before their first
night, and nobody sees that of somebody else. Whoever plays in the band has been to all of them
and doesn't have to say so.

Like the channel it says the name of the band and nothing more about it (control/gigs.py)."""

import collections
import functools
import zlib

import flask
from google.appengine.ext import ndb

import auth
import band_story
import gigs
import greek
from i18n import gettext as _
import model
import slam_store
import tour_shirt
import util

from . import og
from .gigs import about_band
from .gigs import about_gig
from .gigs import on_tv
from .gigs import spot_by
from .history import viewer
from .music import change
from .music import is_director
from .secret_page import TapForm

from main import app

# One concert on the page. spot: its poster (tv_spots.Spot), None once it is over. fans: whoever
# is coming or was there, in the order that they said so. there: whoever looks is one of them.
Stop = collections.namedtuple('Stop', 'gig day spot fans there')
# Somebody's own. name: on it. nights: gigs.nights(). version: another one for every other shirt.
Shirt = collections.namedtuple('Shirt', 'name nights version')


@app.template_global('on_tour')
def is_on():
  """Whether the page has anything on it."""
  room_db, _file = on_tv()
  return bool(room_db) and any(one['day'] and not one.get('gone') for one in room_db.gigs)


def crew_of(room_db):
  """Whoever has said that they go to any of them: {the id of their account: User}. Those who
  have left are in none."""
  ids = {fan for one in room_db.gigs for fan in one.get('fans', ())}
  keys = [ndb.Key(model.User, one) for one in ids]
  return {
    user_db.key.id(): user_db for user_db in ndb.get_multi(keys) if user_db and user_db.in_crew
  }


def shirt_of(user_db, room_db):
  """The T-shirt of one of the crew, or None before their first night."""
  today = slam_store.today()
  if is_director():
    nights = [(gigs.day_of(one), one['where']) for one in gigs.past(room_db.gigs, today)]
  else:
    nights = gigs.nights(room_db.gigs, user_db.key.id(), today)
  if not nights:
    return None
  told = repr((user_db.key.id(), user_db.nickname, nights, room_db.instagram))
  version = '%08x' % zlib.crc32(told.encode())
  return Shirt(user_db.nickname, nights, version)


@app.route('/tv/tour/')
def band_tour():
  if not is_on():
    flask.abort(404)
  (room_db, file), today, me = on_tv(), slam_store.today(), viewer()
  crew, mine = crew_of(room_db), me.key.id() if me else 0

  def stop(one, spot=None):
    fans = [crew[fan] for fan in one.get('fans', ()) if fan in crew]
    return Stop(one, gigs.day_of(one), spot, fans, any(fan.key.id() == mine for fan in fans))

  coming = [
    stop(one, spot_by('gig', functools.partial(about_gig, one, file)))
    for one in gigs.coming(room_db.gigs, today)
    if one['day']
  ]
  return flask.render_template(
    'tv/band_tour.html',
    html_class='tour-page',
    title='%s, on tour' % file['band'],
    og_image=flask.url_for('band_tour_link'),
    description=_('Πότε και πού παίζουν, και ποιες βραδιές γράφει το T-shirt σου.'),
    band=about_band(file),
    coming=coming,
    past=[stop(one) for one in gigs.past(room_db.gigs, today)],
    me=me if me and me.in_crew else None,
    is_visitor=not auth.account_db(),
    plays=is_director(),
    instagram=room_db.instagram,
    shirt=shirt_of(me, room_db) if me and me.in_crew else None,
    form=TapForm(),
  )


@app.route('/tv/tour/link.jpg')
def band_tour_link():
  return og.jpg(og.drawn(tour_shirt.link), 86400)


@app.route('/tv/tour/<id>/', methods=['POST'])
@auth.crew_required
def band_tour_tap(id):
  """Whoever taps goes to this one, or doesn't."""
  if not TapForm().validate_on_submit():
    flask.abort(400)
  who, there = auth.current_user_key().id(), flask.request.form.get('there') == '1'

  def tell(room_db):
    found.extend(one for one in room_db.gigs if one['id'] == id and not one.get('gone'))
    room_db.gigs = gigs.told(room_db.gigs, id, who, there)

  found = []
  change(tell)
  if not found:
    flask.flash(_('Αυτή η συναυλία κατέβηκε.'), category='info')
  return flask.redirect(flask.url_for('band_tour' if is_on() else 'tv_home'))


###############################################################################
# The T-shirt
###############################################################################
def with_a_shirt(view):
  """What only somebody with a T-shirt of their own can have: view() gets it."""

  @auth.crew_required
  @functools.wraps(view)
  def wrapper():
    room_db, me = on_tv()[0], viewer()
    shirt = shirt_of(me, room_db) if room_db else None
    return view(shirt) if shirt else flask.abort(404)

  return wrapper


def for_print(data, name, kind):
  """A file for the print shop: under a name that says what it is, once they save it."""
  mime = 'application/pdf' if kind == 'pdf' else 'image/png'
  response = flask.Response(data, mimetype=mime)
  response.headers['Cache-Control'] = 'private, max-age=86400'
  if flask.request.args.get('download'):
    file = '%s.%s' % (name, kind)
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % file
  return response


@app.template_global('shirt_file')
def file_name(shirt, side=''):
  """What a file of somebody's T-shirt is called, in Latin letters."""
  return '-'.join(filter(None, ('tour-t-shirt', util.slugify(greek.latin(shirt.name)), side)))


@app.route('/tv/tour/shirt.jpg')
@with_a_shirt
def band_tour_shirt(shirt):
  """The back of it, on the wall."""
  return og.jpg(og.drawn(tour_shirt.picture, *shirt[:2]), 86400, private=True)


@app.route('/tv/tour/story.jpg')
@with_a_shirt
def band_tour_story(shirt):
  """The same for their own Instagram, on a wall that says whose tour it was."""
  room_db, file = on_tv()
  band = {'band': file['band'], 'lettering': file['lettering'], 'at': room_db.instagram}
  response = og.jpg(og.drawn(band_story.shirt, band, *shirt[:2]), 86400, private=True)
  if flask.request.args.get('download'):
    file = '%s.jpg' % file_name(shirt, 'story')
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % file
  return response


@app.route('/tv/tour/front.png')
@with_a_shirt
def band_tour_front(shirt):
  return for_print(tour_shirt.front(), file_name(shirt, 'front'), 'png')


@app.route('/tv/tour/back.png')
@with_a_shirt
def band_tour_back(shirt):
  return for_print(og.drawn(tour_shirt.back, *shirt[:2]), file_name(shirt, 'back'), 'png')


@app.route('/tv/tour/shirt.pdf')
@with_a_shirt
def band_tour_pdf(shirt):
  back = og.drawn(tour_shirt.back, *shirt[:2])
  return for_print(tour_shirt.pdf(tour_shirt.front(), back), file_name(shirt), 'pdf')
