"""Poures TV on a huge screen: poures.club/big, short enough to type with the remote of a TV.

Nobody can touch such a screen (Lipis, 2026-12-31: "hide everything else, and one button just
for the full screen"), so there is nothing on it but the picture, and one button that goes away
with its first press. The page (tv/big.html) only holds a frame, and so the screen stays full
whatever comes in it. Every few seconds it asks what that is (/big/now/), the first of these:

- the channel with nothing but ads, when a phone has picked it: it is for a second screen, next to
  the one with the night. One that a phone has let in to the night stays there, until somebody who
  could do that takes it out,
- the special night that this screen is in the room of, while something of it is on: its clock and
  its channel as they are on every tablet there (room_screen.py). Either whoever is signed in on
  it is at the table, or a phone has let it in,
- that night for whoever is signed in on it and may watch it from home, which nobody may when it
  is by invitation only (poker_store.is_on_tv()),
- Poures TV, with nothing to press. It turns to a match by itself, as it does everywhere.

Anybody can type a short address, so to everybody else there is no night, neither here nor on
their phone.

The remote is a phone. Next to the button is a code: whoever scans it has the channels, and
whoever may open the screens of the night has that too. The screen keeps a secret in its own
session, and the code comes from it (code_of()), so a picture of the code isn't enough to be the
screen. What a phone says waits in memcache until the screen asks. Nothing of it is saved."""

from datetime import datetime
from datetime import timedelta
import hashlib
import hmac
import secrets

import flask
from google.appengine.api import memcache
import markupsafe
import segno

import announcer
import assets
import config
from i18n import gettext as _
import poker_store
import poker_tv as acts  # its own name would hide control/poker_tv.py (control/__init__.py)
import tv_guide

from . import live
from . import poker_tv as channel
from . import room_screen
from . import tv

from main import app

MINE = 'big'  # flask.session: the secret of this screen, and the night that it was let in to
SAID = 'big:%s'  # memcache: what a phone said, for the screen with this code
WAITS = 12 * 60 * 60  # seconds
ZAPPING = 'zapping'  # what they press for it to turn by itself, as it does until somebody picks
ROOM = 'room'  # and for the night
SOON = timedelta(hours=12)  # before the channel of the night begins, and a phone can let it in


###############################################################################
# Which screen
###############################################################################
def code_of(secret):
  """What the phones know of a screen."""
  told = hmac.new(config.SECRET_KEY + b'big', secret.encode(), hashlib.sha256).digest()
  letters = room_screen.LETTERS
  return ''.join(letters[byte % len(letters)] for byte in told[: room_screen.LONG])


def said_to(code):
  """{'on': the channel that a phone has picked, 'room': the key of the night, '' to leave it}"""
  return memcache.get(SAID % code) or {}


def qr_of(code):
  url = flask.url_for('big_remote', code=code, _external=True)
  picture = segno.make(url, error='m').svg_inline(
    scale=8, border=2, dark='#212529', light='#ffffff', omitsize=True
  )
  return markupsafe.Markup(picture)


###############################################################################
# What is on it
###############################################################################
def room_on(mine):
  """The key of the night that this screen is in the room of, while there is something on. It is
  there also for a night that Poures TV never has (poker_store.is_on_tv())."""
  now = datetime.utcnow()
  show, night_db = channel.on_now(), poker_store.special_night(now)
  if not night_db or night_db.tournament:
    return None
  key = room_screen.key_of(night_db)
  is_let_in = hmac.compare_digest(mine.get(ROOM, '').encode(), key.encode())
  # Whoever plays the demo sees that one, at the table too.
  is_there = not (show and show.demo) and poker_store.at_table(live.me_db(), night_db)
  return key if (is_let_in or is_there) and channel.real(night_db, now) else None


def channel_url(picked):
  """The channel that a phone has picked, or the TV that turns by itself. Whoever wants the music
  on such a screen wants to hear it."""
  one = tv_guide.BY_KEY.get(picked)
  if not one or one.is_closed:
    return flask.url_for(tv.BIG, c=tv_guide.CHANNELS[0].key)
  loud = 1 if one.key == tv_guide.MTV else None
  return flask.url_for(tv.BIG, c=one.key, zap=0, loud=loud)


def picture(mine, picked):
  """(what kind of a page it is, its address)."""
  if picked == tv_guide.TRAILERS and not mine.get(ROOM):
    # It is for the screen next to the one with the night, and stays there whatever is on.
    return 'tv', channel_url(picked)
  try:
    key = room_on(mine)
    if key:
      return ROOM, flask.url_for('room_clock', key=key)
    if channel.on_now():
      return 'night', flask.url_for('big_night')
  except Exception:
    # Whatever is wrong with it, the channel is always on.
    app.logger.exception('big_screen.picture failed')
  return 'tv', channel_url(picked)


def big_address():
  """As somebody types it."""
  return flask.url_for('big_page', _external=True).split('://')[1].rstrip('/')


app.jinja_env.globals['big_address'] = big_address


@app.route('/big/')
def big_page():
  mine = flask.session.get(MINE) or {}
  # Another code each time: the phones that had it before have nothing to do with what is on now.
  mine = {**mine, 'id': secrets.token_urlsafe(9)}
  flask.session[MINE] = mine
  return room_screen.sealed(
    flask.render_template('tv/big.html', now=state_of(mine, ''), qr=qr_of(code_of(mine['id'])))
  )


def state_of(mine, picked):
  kind, url = picture(mine, picked)
  return {
    'kind': kind,
    'url': url,
    # A page of the TV that is on for hours takes these between two shows.
    'version': assets.asset('main.ts') + assets.asset('style.css'),
    'isIn': bool(mine.get(ROOM)),
  }


@app.route('/big/now/')
def big_now():
  """What the screen has to show. It asks again and again."""
  mine = flask.session.get(MINE) or {}
  said = said_to(code_of(mine['id'])) if mine.get('id') else {}
  if ROOM in said and said[ROOM] != mine.get(ROOM, ''):
    mine = {**mine, ROOM: said[ROOM]}
    flask.session[MINE] = mine
    flask.session.permanent = True  # somebody may turn the TV off and on again
  return room_screen.sealed(flask.jsonify(state_of(mine, said.get('on'))))


@app.route('/big/night/')
def big_night():
  """The night for whoever is signed in on the screen and watches from home (poker_tv.page()),
  without its buttons. All black when nothing is on: the screen is about to turn."""
  show, user_db, more = channel.on_now(), live.me_db(), {}
  if show:
    seen, values = channel.note(show, user_db)
    view = channel.scene(show, user_db, seen, values)
    more = {
      'tag': channel.tag_of(show, seen, values, view['cookie']),
      'settings': channel.settings_of(show, channel.captions(show, user_db), announcer.settings()),
      'rows': channel.rows(show),
      'wishes': channel.wishes(view),
    }
  return room_screen.sealed(
    flask.render_template(
      'tv/night/big.html',
      show=view if show else None,
      announcer=announcer,
      form=live.LiveForm(),
      **more,
    )
  )


###############################################################################
# The remote
###############################################################################
def night_for(user_db):
  """The night that they can put on it, from the day that it is on, or None."""
  now = datetime.utcnow()
  night_db = poker_store.special_night(now)
  if not night_db or not night_db.official or not room_screen.way_in(user_db, night_db):
    return None
  return night_db if now >= channel.times_of(night_db).midnight - acts.EVE - SOON else None


@app.route('/big/<code>/', methods=['GET', 'POST'])
def big_remote(code):
  """The phone that scanned the code: one tap, and the screen turns."""
  if len(code) != room_screen.LONG or set(code) - set(room_screen.LETTERS):
    flask.abort(404)
  night_db, said = night_for(live.me_db()), said_to(code)
  channels = tv_guide.channels_for(in_crew=False)  # nobody is signed in on it, as a rule
  if flask.request.method == 'POST':
    on = flask.request.form.get('on')
    if not live.LiveForm().validate_on_submit():
      flask.abort(400)
    if on == ROOM and night_db:
      said = {ROOM: room_screen.key_of(night_db)}
    elif on in (ZAPPING, *(one.key for one in channels)):
      # The night comes before the channels. Only whoever could put it on takes it off.
      said = {**said, 'on': on, **({ROOM: ''} if night_db else {})}
    else:
      flask.abort(400)
    memcache.set(SAID % code, said, time=WAITS)
    return flask.redirect(flask.url_for('big_remote', code=code), code=303)
  airs = channel.times_of(night_db).midnight - acts.EVE if night_db else None
  return room_screen.sealed(
    flask.render_template(
      'tv/big_remote.html',
      title=_('Τηλεκοντρόλ'),
      html_class='big-remote-page',
      code=code,
      channels=[(tv_guide.number_of(one), one) for one in channels],
      on=ROOM if night_db and said.get(ROOM) else said.get('on') or ZAPPING,
      night_name=poker_store.name_text(night_db) if night_db else None,
      # Until then the screen goes on with the channels.
      airs=poker_store.to_local(airs) if airs and datetime.utcnow() < airs else None,
      form=live.LiveForm(),
    )
  )


big_remote.takes_outsiders = True  # see auth.outsiders_only_watch()
