"""The T-shirts of the summits (summit_shirts.py): the pictures, the tap of whoever wants one
(summit_shirt_store.py) and the list for whoever orders them.

The next summit has them where it is decided (summit_vote.py), so that they are ordered in time.
They say the city and the days that are ahead, and so they change with the votes. Whoever votes can
ask for one until three weeks before, and the files are there once both are final. When a summit is
made out of them they go to its own page, for whoever comes, with everything that was asked for.

A summit of the past has its own on its page, for whoever was there. Nobody waits for those, so
there is no last day, and whoever takes one gets the file, to print it wherever they like. The
founding summit has one that is only its own.

Whoever runs the summits orders them (summit_crew.py). What somebody wants counts for as long as
they come: after a no it isn't in the list, and with a yes it is there again.

They are where their page is, and for whoever can't see that they don't exist. Nothing is ordered
or paid here."""

import collections
import hashlib
import logging

import flask
from google.appengine.ext import ndb
import requests

import auth
import i18n
from i18n import gettext as _
import model
import poker_store
import slam_store
import summit_crew
import summit_shirt_store
import summit_shirts
import summits
import terrain
import util

from main import app
from .og import DRAWING
from .og import drawing_alone
from .og import jpg
from .og import png
from .summit import SummitTapForm
from .summit import all_summits
from .summit import can_read
from .summit import people
from .summit import when_of
from .summit import word_first
from .summit_posters import YEAR
from .summit_posters import ground_of
from .summit_posters import kept
from .summit_posters import spot
from .summit_vote import ahead
from .summit_vote import can_see
from .summit_vote import made
from .summit_vote import next_year
from .summit_vote import only_for

# What is drawn. The last one is for a print shop.
KINDS = {
  'photo': summit_shirts.photo,
  'close': summit_shirts.close,
  'print': summit_shirts.file,
}

# The shirts of one summit. people can have one, until last_day if there is one. final: what they
# say won't change any more. page is where they are. unheard: more styles, of a club that whoever
# looks knows little of.
Rack = collections.namedtuple('Rack', 'ref trip styles unheard people last_day final page')


def styles_of(me, there, **more):
  """What there is to pick from, and what else there is that they don't hear of."""
  theirs = [db.club_tags_keys() for db in there]
  everything = summit_shirts.styles_for(theirs, **more)
  styles = summit_shirts.styles_for(theirs, **more, unheard=poker_store.closed_clubs(me))
  return styles, [style for style in everything if style not in styles]


def next_rack():
  """Those of the next summit. None once it is in the list: then they are on its own page."""
  city, start, when, final, voters = ahead()
  if made() or (final and any(map(summit_shirt_store.was_next, all_summits()))):
    return None
  here = (city.lat, city.lon) if city else (None, None)
  return Rack(
    summit_shirt_store.next_ref(next_year()),
    summit_shirts.Trip(
      city.name if city else 'Somewhere', when, str(next_year()), *here, len(voters)
    ),
    *styles_of(auth.current_user_db(), voters, on_map=bool(city)),
    voters,
    summit_shirts.last_day(start) if start else None,
    final,
    flask.url_for('summit_vote'),
  )


def rack_of(summit_db, me):
  """Those of one that is in the list."""
  there = people(ndb.get_multi(summit_db.user_keys))
  here = spot(summit_db)
  with i18n.speaking('en'):
    when, year = when_of(summit_db), summits.years(summit_db, i18n.gettext)
  waits = summits.is_ahead(summit_db, slam_store.today())
  return Rack(
    summit_db.key.id(),
    summit_shirts.Trip(summit_db.name, when, year, *(here or (None, None)), len(there)),
    *styles_of(me, there, on_map=bool(here), founding=summit_db.founding),
    there,
    summit_shirts.last_day(summit_db.starts) if waits and summit_db.starts else None,
    True,
    flask.url_for('summit_view', ref=summit_db.key.id()),
  )


def find(ref):
  """The shirts of a summit, for whoever is signed in."""
  me = auth.current_user_db()
  if ref == summit_shirt_store.next_ref(next_year()):
    rack = next_rack() if can_see(me) else None
  else:
    summit_db = model.Summit.get_by_id(ref) if can_read(me) else None
    # One apart isn't a summit.
    rack = rack_of(summit_db, me) if summit_db and not summit_db.apart else None
  if not rack:
    flask.abort(404)
  return rack


def closed(rack):
  return bool(rack.last_day) and rack.last_day < slam_store.today()


def can_have(rack, user_db):
  return user_db.key in [db.key for db in rack.people]


def can_order(user_db):
  """Whoever has them printed, and so sees what everybody wants and in what size."""
  return summit_crew.runs(user_db)


def mark(style, trip):
  """Another one whenever the shirt has to be another one."""
  told = repr((summit_shirts.VERSION, style, tuple(trip)))
  return hashlib.sha256(told.encode('utf-8')).hexdigest()[:16]


def url(rack, style, kind):
  return flask.url_for(
    'summit_shirt', ref=rack.ref, style=style, kind=kind, v=mark(style, rack.trip)
  )


def wishes_of(rack, wishes=None):
  """What they want from it, of whoever can have one, and also what whoever looks doesn't hear of.
  wishes: those of all the summits, for whoever has them."""
  if wishes is None:
    wishes = summit_shirt_store.wishes(rack.ref)
  styles = *rack.styles, *rack.unheard
  return [
    wish
    for wish in wishes
    if wish.ref == rack.ref and wish.style in styles and can_have(rack, wish.user_db)
  ]


def shelf(rack):
  """The shirts as their page shows them to whoever is signed in."""
  me = auth.current_user_db()
  wishes = wishes_of(rack)
  wants = {style: [w.user_db for w in wishes if w.style == style] for style in rack.styles}
  return {
    'rack': rack,
    'rows': [
      {
        'key': style,
        'name': _(summit_shirts.STYLES[style].name),
        'photo': url(rack, style, 'photo'),
        'close': url(rack, style, 'close'),
        'cloth': 'rgb(%d, %d, %d)' % summit_shirts.cloth_of(style).colour,
        'people': dbs,
        'mine': me.key in [db.key for db in dbs],
      }
      for style, dbs in wants.items()
    ],
    'many': len(wishes),
    'size': summit_shirt_store.size_of(me),
    'sizes': summit_shirts.SIZES,
    'can_take': can_have(rack, me) and not closed(rack),
    'can_order': can_order(me),
    'closed': closed(rack),
  }


@app.template_global()
def next_shirts():
  rack = next_rack()
  return shelf(rack) if rack else None


@app.template_global()
def shirts_of(summit_db):
  return None if summit_db.apart else shelf(rack_of(summit_db, auth.current_user_db()))


@app.route('/summits/<ref>/shirts/', methods=['POST'])
@auth.login_required
def summit_shirt_say(ref):
  """Somebody wants one, with their size the first time, or doesn't any more."""
  rack, me = find(ref), auth.current_user_db()
  said = flask.request.form
  style, size = said.get('style'), said.get('size')
  if (
    not SummitTapForm().validate_on_submit()
    or style not in rack.styles
    or size not in (None, *summit_shirts.SIZES)
  ):
    flask.abort(400)
  if not can_have(rack, me):
    flask.abort(403)
  # It may have closed with the page open: the page says so.
  if not closed(rack):
    summit_shirt_store.say(me.key.id(), ref, style, size, back=bool(said.get('back')))
  return flask.redirect(rack.page + '#shirts')


###############################################################################
# The pictures and the files
###############################################################################
def drawn(rack, style, kind):
  if style not in rack.styles:
    flask.abort(404)
  trip = rack.trip

  def now():
    rows = None
    if style in summit_shirts.ON_MAP:
      rows = terrain.ridges(ground_of(trip.lat, trip.lon))
    with drawing_alone() if kind == 'print' else DRAWING:
      return KINDS[kind](style, trip, rows)

  try:
    if kind == 'print':
      return now()
    return kept('summit:shirt:%s:%s' % (kind, mark(style, trip)), now)
  except requests.RequestException as error:
    # The next one who comes asks again.
    logging.warning('No ground for a T-shirt: %s', type(error).__name__)
    flask.abort(503)


@app.route('/summits/<ref>/shirts/<style>/<any(photo, close):kind>.jpg')
@auth.login_required
def summit_shirt(ref, style, kind):
  rack = find(ref)
  data = drawn(rack, style, kind)
  # Whoever has an old address gets what there is now, and asks again soon.
  fresh = util.param('v') == mark(style, rack.trip)
  return jpg(data, YEAR if fresh else 60, private=True)


@app.route('/summits/<ref>/shirts/<style>/print.png')
@auth.login_required
def summit_shirt_print(ref, style):
  """What a print shop gets, once nothing on it changes any more."""
  rack, me = find(ref), auth.current_user_db()
  if not rack.final or not (can_have(rack, me) or can_order(me)):
    flask.abort(404)
  response = png(drawn(rack, style, 'print'), 60, private=True)
  response.headers['Content-Disposition'] = 'attachment; filename="poures-%s-%s.png"' % (ref, style)
  return response


###############################################################################
# For whoever orders them
###############################################################################
@app.route('/summits/shirts/')
@only_for(can_order)
@word_first
def summit_shirt_orders():
  """How many of each and in what size, whose they are, and what the print shop needs."""
  me = auth.current_user_db()
  wishes = summit_shirt_store.wishes()
  asked = {wish.ref for wish in wishes}
  racks = [next_rack()]
  racks += [rack_of(db, me) for db in reversed(all_summits()) if db.key.id() in asked]
  orders = []
  for rack in filter(None, racks):
    rows, of_rack = [], wishes_of(rack, wishes)
    for style in rack.styles:
      theirs = [wish for wish in of_rack if wish.style == style]
      many = collections.Counter(wish.size for wish in theirs)
      if theirs:
        rows.append(
          {
            'style': summit_shirts.STYLES[style],
            'cloth': summit_shirts.cloth_of(style),
            'photo': url(rack, style, 'photo'),
            'file': flask.url_for('summit_shirt_print', ref=rack.ref, style=style),
            'sizes': [(size, many[size]) for size in (*summit_shirts.SIZES, None) if many[size]],
            'wishes': theirs,
          }
        )
    more = sum(wish.style in rack.unheard for wish in of_rack)
    if rows or more:
      orders.append({'rack': rack, 'rows': rows, 'more': more, 'closed': closed(rack)})
  return flask.render_template(
    'summit_shirts.html',
    html_class='summits-page',
    title='T-shirts',
    og_image=flask.url_for('og_summits'),
    orders=orders,
  )
