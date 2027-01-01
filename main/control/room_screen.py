"""The screens in the room of a special night. With one scan any tablet is its clock, that
everybody sees without taking out a phone, and with one more tap it is Poures TV.

Nobody signs in on a tablet that goes around a house. What opens it is its address, a secret
of that one night (key_of()): the host and whoever is at the table have it as a QR code, and
short enough to type on a tablet that can't scan (poker/room_box.html), and every screen that
is on hands it to the next one. It opens nothing else, and a while after the night there is
nothing there any more. A screen is for the whole house, so there is no name on it, no
place and no money.

The clock (poker/room.html) is a page on its own with nothing of the rest of the site, so
that it also runs on the oldest tablet that somebody has in a drawer. It goes by the time
of the server, all of them turn to the new year at the same second, and it follows the
night by itself. The channel (tv/night/in_room.html) shows inside that page, so that the
screen stays full and awake from the one to the other. For what it leaves out see
poker_tv.scene().

None of the functions here begins with poker_, or an address that says nothing would wear
the lights of the poker pages (seasons.py)."""

from datetime import datetime
import hashlib
import hmac
import io

import flask
import segno

import announcer
import config
import poker_store
import poker_tv as acts  # its own name would hide control/poker_tv.py (control/__init__.py)

from . import live
from . import poker_tv as channel

from main import app

LETTERS = '23456789abcdefghjknpqrstuvxyz'  # none that looks like another one, or is wide
LONG = 8  # of them


###############################################################################
# Which night
###############################################################################
def key_of(night_db, what=b'room_screen'):
  """What the address of its screens ends in. Nobody can work it out from anything else.
  what: the lobby of the night has another one (control/lounge.py)."""
  secret = config.SECRET_KEY + what
  told = '%s %s' % (night_db.key.id(), night_db.token)
  number = int.from_bytes(hmac.new(secret, told.encode(), hashlib.sha256).digest())
  letters = ''
  for _n in range(LONG):
    number, at = divmod(number, len(LETTERS))
    letters += LETTERS[at]
  return letters


def night_of(key):
  """The night of a screen, until everybody has woken up from it."""
  now = datetime.utcnow()
  night_db = poker_store.special_night(now)
  if not night_db or night_db.tournament:
    flask.abort(404)
  if not hmac.compare_digest(key.lower().encode(), key_of(night_db).encode()):
    flask.abort(404)
  if night_db.closed and now >= night_db.closed + acts.AFTER:
    flask.abort(404)
  return night_db


def way_in(user_db, night_db):
  """For the pages of the night: how a tablet becomes one of its screens, for whoever runs it
  and whoever is at its table, until it ends. None for the rest."""
  if not night_db.special or night_db.tournament or night_db.status == 'closed':
    return None
  runs_it = poker_store.is_host(user_db, night_db)
  if not runs_it and not poker_store.at_table(user_db, night_db):
    return None
  key = key_of(night_db)
  return {
    'url': flask.url_for('room_clock', key=key),
    'qr': flask.url_for('room_qr', key=key),
    'text': address(key),
    'demo': flask.url_for('room_clock', key=key, demo=1) if runs_it else None,
  }


def address(key):
  """As somebody types it."""
  return flask.url_for('room_clock', key=key, _external=True).split('://')[1].rstrip('/')


###############################################################################
# The clock
###############################################################################
def state_of(night_db, now):
  """What a screen goes by, that it asks for every few seconds. Every time is in
  milliseconds, as a browser counts."""
  times, zero = channel.times_of(night_db), night_db.showtime
  is_real = bool(night_db.official)
  act = acts.act_at(now, times, night_db.status, night_db.closed, bool(zero)) if is_real else None
  # He comes on at zero, whatever the screen of the host does.
  curtain = night_db.curtain or (zero if zero and zero <= now else None)
  return {
    'now': channel.epoch(now),
    'midnight': channel.epoch(times.midnight),
    'starts': channel.epoch(times.starts),
    'zone': int(poker_store.to_local(now).utcoffset().total_seconds() * 1000),
    'status': night_db.status,
    # The end of the countdown after the big button, the announcer on the screen of the host
    # (announcer.py), and the game itself.
    'zero': channel.epoch(zero) if zero else None,
    'curtain': channel.epoch(curtain) if curtain else None,
    'began': channel.epoch(night_db.began) if night_db.began else None,
    # Whether there is something on the channel right now, and from when on there is.
    'tv': bool(act),
    'airs': channel.epoch(times.midnight - acts.EVE) if is_real else None,
  }


def sealed(response):
  response = live.no_store(response)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/room/<key>/')
def room_clock(key):
  """?demo: the whole night in less than two minutes, only on this screen."""
  night_db = night_of(key)
  key = key_of(night_db)
  return sealed(
    flask.render_template(
      'poker/room.html',
      key=key,
      address=address(key),
      state=state_of(night_db, datetime.utcnow()),
      deal=announcer.settings(),
      year=night_db.key.id(),
      name=poker_store.name_text(night_db),
      is_demo='demo' in flask.request.args,
    )
  )


@app.route('/room/<key>/now/')
def room_now(key):
  return sealed(flask.jsonify(state_of(night_of(key), datetime.utcnow())))


@app.route('/room/<key>/qr.svg')
def room_qr(key):
  key = key_of(night_of(key))
  out = io.BytesIO()
  segno.make(flask.url_for('room_clock', key=key, _external=True), error='m').save(
    out, kind='svg', scale=8, border=2, dark='#212529', light='#ffffff', xmldecl=False
  )
  response = sealed(out.getvalue())
  response.headers['Content-Type'] = 'image/svg+xml'
  return response


###############################################################################
# Poures TV
###############################################################################
def show_on(key):
  return channel.real(night_of(key), datetime.utcnow())


def tag_of(show):
  return channel.tag_of(show, (), {'hats': {}}, None)


@app.route('/room/<key>/tv/')
def room_tv(key):
  """The channel, as wide as the screen. All black while there is nothing on: then the clock
  is what shows."""
  show = show_on(key)
  view = channel.scene(show) if show else None
  return sealed(
    flask.render_template(
      'tv/night/in_room.html',
      key=key,
      show=view,
      tag=tag_of(show) if show else '',
      settings=channel.settings_of(show, whys={}) if show else None,
      wishes=channel.wishes(view) if show else None,
    )
  )


@app.route('/room/<key>/tv/now/')
def room_tv_now(key):
  show = show_on(key)
  if not show:
    return sealed('')
  return sealed(channel.news(show, channel.scene(show), tag_of(show)))


@app.route('/room/<key>/tv/spots/')
def room_tv_spots(key):
  show = show_on(key)
  return sealed(channel.spots(show, links=None) if show else '')
