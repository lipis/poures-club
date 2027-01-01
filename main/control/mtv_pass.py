"""The pass of a band for Poures MTV: a link with which it brings its music by itself (Lipis,
2026-12-31: "you own a band, sing your music here if you're up to share it for free", "how the
bands want to advertise or being played and shown").

1. Whoever runs the channel writes what the band is called and sends it the pass on WhatsApp. It
   is a pass as at a concert, with the name of the band on it by hand. The chat shows it too.
2. Behind it is the page that the band has in the studio (mtv_studio.py), as its own: there it
   drops its MP3s, says its yes, and picks how it is on the channel. It needs no account, and the
   site doesn't ask who holds the pass.
3. It opens that page and nothing else. Which songs are on, how often the band plays, a premiere
   and whether the band is on the channel at all are for whoever runs that.
4. Whoever has the link is the band. When it got lost they send another pass, and the one before
   it opens nothing any more.
5. Whoever runs the channel hears on their phone when the band is on the air (mtv_notify.py)."""

from datetime import datetime
import urllib.parse

import flask

from i18n import gettext as _
import mtv_bands
import og_cards
from once import asking_once
import slam_store
import util

from . import mtv_acts
from .og import drawn
from .og import jpg
from .secret_page import TapForm

from main import app


###############################################################################
# At the door of the studio
###############################################################################
def runner_only(view, takes_bands=False, runs=None):
  """Anybody else hears that there is no such page. The view gets the ref of a band without the
  pass that may be behind it in the address. runs(ref): who that is, if not whoever runs the
  channel."""
  runs = runs or (lambda _ref: mtv_acts.runs_it())

  @asking_once()
  def look(*args, **kwargs):
    return view(*args, **kwargs)

  def wrapper(*args, **kwargs):
    at = kwargs.get('ref', '')
    if mtv_bands.is_with_pass(at):
      if not takes_bands or not mtv_acts.has_pass(at):
        flask.abort(404)
      flask.g.mtv_way, kwargs['ref'] = at, mtv_bands.ref_of(at)
    elif not runs(at):
      flask.abort(404)
    if flask.request.method != 'POST':
      return look(*args, **kwargs)
    if not TapForm().validate_on_submit():
      flask.abort(400)
    return view(*args, **kwargs)

  wrapper.__name__, wrapper.__doc__ = view.__name__, view.__doc__
  # Somebody of a player's team can have a band too (auth.outsiders_only_watch).
  wrapper.takes_outsiders = takes_bands
  return wrapper


def for_it(ref):
  """Whether whoever is looking does something for this band: they run the channel, or the Studio
  that the band is in. That one has a page of its own (studio.py), and only what its buttons do is
  here."""
  return mtv_acts.runs_it() or (flask.request.method == 'POST' and mtv_acts.produces(ref))


def band_too(view):
  """What the band itself may do as well, with its pass, and the Studio for it."""
  return runner_only(view, takes_bands=True, runs=for_it)


def studio_too(view):
  """What the Studio may do as well, but not the band."""
  return runner_only(view, runs=for_it)


def is_band():
  """Whether it is the band itself that is here, with its pass."""
  return bool(flask.g.get('mtv_way'))


def is_from_outside():
  """Whether whoever runs the channel has to be told: it is the band, or the Studio for it."""
  return is_band() or not mtv_acts.runs_it()


def way(ref):
  """The band in an address of its page: with the pass, for whoever came with that."""
  return flask.g.get('mtv_way') or ref


###############################################################################
# The pass
###############################################################################
def link_of(row):
  return util.site_root() + flask.url_for('mtv_studio_band', ref=mtv_acts.way_of(row))


def chat_of(row):
  """Opens WhatsApp to pick whom to send it to, with the message written in it."""
  text = _(
    'Το Poures MTV σας θέλει στον αέρα! Αυτό είναι το πάσο σας: ρίχνετε τα MP3 σας, λέτε το ναι '
    'και παίζετε. Χωρίς λογαριασμό και χωρίς λεφτά.'
  )
  return 'https://wa.me/?text=' + urllib.parse.quote('%s\n\n%s' % (text, link_of(row)), safe='')


def card_of(row):
  """What is written on it (macro/mtv_pass.html). rows, size: the name, as big as it goes."""
  rows, size = og_cards.by_hand(row.name)
  return {'name': row.name, 'rows': rows, 'size': size, 'number': row.key.id()}


def stage_of(row):
  """How far a band is: 'songs' before there is anything to hear, 'yes' while its MP3s wait for it,
  'on' the air, or 'off' while whoever runs the channel has taken the band off."""
  songs = mtv_bands.songs_out(row.records, row.songs)
  if all(map(mtv_bands.is_empty, songs)):
    return 'songs'
  if not row.is_on:
    return 'off'
  waits = not row.yes and any(one['mp3'] for one in songs)
  return 'yes' if waits else 'on' if mtv_bands.on_air(row) else 'off'


def about(row):
  """What the page of a band needs of its pass (tv/studio_band.html): the first one has none."""
  if row.key.id() == mtv_bands.FIRST:
    return {}
  found = {'its_pass': card_of(row), 'stage': stage_of(row)}
  if not is_band():
    is_theirs = row.yes and row.yes['by'] == mtv_bands.BAND
    day = is_theirs and slam_store.local_date(datetime.fromisoformat(row.yes['at']))
    return found | {'chat': chat_of(row), 'said_on': day}
  return found | {
    'og_image': flask.url_for('mtv_pass_picture', ref=mtv_acts.way_of(row)),
    'description': _(
      'Το πάσο σας για το κανάλι με τη μουσική. Ρίξτε τα MP3 σας και βγείτε στον αέρα.'
    ),
  }


@app.route('/tv/mtv/studio/<ref>/pass.jpg')
@band_too
def mtv_pass_picture(ref):
  """What a chat shows of the link."""
  row = mtv_acts.row_of(ref)
  if not is_band() or not row:
    flask.abort(404)
  return jpg(drawn(og_cards.band_pass_card, row.name), 3600, private=True)
