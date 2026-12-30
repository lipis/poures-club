"""The band of gigs.py on Poures TV: a poster for each of its concerts, its line in chalk and the
show at half-time. They are spots like all the others (tv_spots.py, templates/tv/spot/), with
their looks in gigs.css. Its songs and its flyers are in tracks.py and flyers.py.

They say the name of the band and nothing more about it: neither whose it is nor that it has
a page, unless that is public (secret_pages.py). What they say doesn't depend on who
watches, and somebody without an account sees them too.

A live match has the show at its own half-time and on the whole of its screen: the page asks
for it then (tv_halftime(), site/live-director.ts), and never as one of the other spots."""

from datetime import datetime
import zlib

import flask

import gigs
from i18n import format_date
from i18n import gettext as _
import live_stage
import live_store
import model
import secret_pages
import tracks

from . import live
from . import tv_spots
from .band import saved as band_file
from .secret_page import is_open

from main import app

KEY = 'band'  # of the page of the band, in secret_pages.PAGES


def on_tv():
  """(what the band has on the channel, its file), or (None, None) without either."""
  room_db = model.Backstage.get_by_id(KEY)
  file = band_file() if room_db else None
  return (room_db, file) if file else (None, None)


def about_band(file):
  """Its name, and how they paint it. A flyer alone has that a dozen times and the outline is
  long, so it is a picture of its own (control/flyers.py) and no page has to carry it."""
  painted = file['lettering']
  url = flask.url_for('tv_band_name', version=name_version(file))
  return {
    'band': file['band'],
    'lettering': {'url': url, 'width': painted['width'], 'height': painted['height']},
  }


def name_version(file):
  return '%08x' % zlib.crc32(file['lettering']['path'].encode())


def picture_url(name, file):
  """Where a picture of the band is while it is on the channel (flyers.py), or ''. The page of
  the band has other addresses for them, that nobody may see here."""
  about = file['pictures'].get(name) or {'version': '1'} if name else None
  if not about:
    return ''
  return flask.url_for('tv_band_picture', name=name, version=about['version'][:12])


def poster(gig, file, today):
  """What the poster of a concert asks for (macro/gigs.html)."""
  day = gigs.day_of(gig)
  return dict(
    about_band(file),
    gig=gig,
    stage=gigs.STAGES[gig['stage']],
    day=day,
    left=(day - today).days if day else None,
  )


def about_gig(one, file, viewer):
  """All that the channel needs to know about a concert (tv_spots.Spot)."""
  show = poster(one, file, viewer.today)
  left = show['left']
  if left is None:
    why = _('Το βλέπεις γιατί σε κάποιο σύμπαν κάθεσαι ήδη μπροστά.')
    news = _('Σε άλλο σύμπαν: {band}, {where}', band=file['band'], where=one['where'])
  else:
    whys = {
      0: _('Το βλέπεις γιατί παίζουν απόψε.'),
      1: _('Το βλέπεις γιατί παίζουν αύριο.'),
    }
    why = whys.get(left) or _('Το βλέπεις γιατί σε {n} μέρες παίζουν ζωντανά.', n=left)
    news = '%s: %s, %s' % (file['band'], one['where'], format_date(show['day'], 'weekday'))
  # Where the tickets are, and who is coming (control/band_tour.py). There is no way to the
  # ones of another universe, but the page of the band has them as well.
  page = flask.url_for('band_page') + '#tour' if is_open(KEY) else ''
  url = page if left is None else flask.url_for('band_tour', _anchor='gig-' + one['id'])
  # Tonight's comes before everything else.
  near = tv_spots.ME if left == 0 else tv_spots.REST
  return dict(show, near=near, url=url, why=why, news=news)


@tv_spots.spot('gig', None, 'LIVE MUSIC', 'Συναυλίες')
def gig(viewer):
  """One of the concerts, and in a few minutes the next one."""
  room_db, file = on_tv()
  one = gigs.on_the_wall(room_db.gigs, viewer.today, datetime.utcnow()) if file else None
  return about_gig(one, file, viewer) if one else None


@tv_spots.spot('board', None, 'THE BLACKBOARD', 'Στον πίνακα', seconds=10)
def board(viewer):
  """The line in chalk. It has the name of whoever wrote it only if they did it themselves
  and their page is public."""
  room_db, file = on_tv()
  line = gigs.chalk(room_db.line, datetime.utcnow()) if file else None
  if not line:
    return None
  username = secret_pages.member_of(KEY) if line['own'] and is_open(KEY) else None
  user_db = model.User.get_by('username', username) if username else None
  who = user_db.nickname if user_db else file['band']
  return dict(
    near=tv_spots.REST,
    url='',
    why=_('Το βλέπεις γιατί κάποιος βρήκε κιμωλία.'),
    news='%s: %s' % (who, line['text']),
    text=line['text'],
    who=who,
  )


def part_sound(track):
  """What a button needs to play the part of a song that the channel has (macro/tracks.html)."""
  return {
    'title': track['title'],
    'seconds': tracks.length(track),
    'src': flask.url_for('tv_track_part', id=track['id'], second=track['from']),
    'loud': track['wave'],
  }


def show_sound(song, halftime):
  """The same for the song of the show, which plays all of it: the MP3 that the music director
  has picked for it, or else the video on YouTube. Without one it has the part."""
  whole = tracks.whole_for_show(song, halftime)
  track_db = model.Track.get_by_id(whole['id']) if whole else None
  sound = {'title': song['title'], 'seconds': song['s'], 'video': song['video']}
  if track_db:
    return sound | {'src': flask.url_for('tv_track', id=whole['id']), 'loud': track_db.loud}
  return sound if song['video'] else part_sound(song['track'])


def about_show(file, halftime, all_tracks):
  """The same as about_gig() for the show at half-time."""
  return dict(
    about_band(file),
    near=tv_spots.REST,
    url='',
    why=_('Το βλέπεις γιατί το τένις δεν είχε ημίχρονο. Τώρα έχει.'),
    news=_('Στο ημίχρονο παίζουν: {band}', band=file['band']),
    sound=show_sound(tracks.of_show(file, all_tracks, halftime), halftime),
    court=live_stage.court(),
  )


def the_show(viewer):
  """The show, once it is on. In the demo match whoever could turn it on sees it before that,
  to know what it is."""
  room_db = model.Backstage.get_by_id(KEY)
  rehearses = viewer.all and secret_pages.has_switch(KEY, viewer.user_db)
  halftime = room_db.halftime if room_db else {}
  file = band_file() if halftime.get('on') or rehearses else None
  return about_show(file, halftime, room_db.tracks if room_db else []) if file else None


@tv_spots.spot('halftime', None, 'HALF TIME', 'Ημίχρονο', seconds=24)
def halftime(viewer):
  return None if viewer.live_db else the_show(viewer)


def spot_by(name, build, live_db=None):
  """A spot of one of the kinds of the band that another function makes than on the channel."""
  kind = next(kind for kind in tv_spots.KINDS if kind.name == name)
  return tv_spots.spot_of(kind._replace(build=build), tv_spots.viewer_now(live_db))


@app.route('/tv/halftime/')
def tv_halftime():
  """The show, for a live match that has just finished its first set, or nothing."""
  live_db = live_store.by_ref(flask.request.args.get('live') or '')
  show = spot_by('halftime', the_show, live_db)
  return live.no_store(flask.render_template('tv/spots.html', spots=[show] if show else []))
