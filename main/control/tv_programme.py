"""The programme of Poures TV, for the browser to play (site/tv-programme.ts): every show that
is on today with its scenes, what the channels have at every hour (tv_guide.py) and the news
that run along the bottom of each.

It is made as for somebody without an account, whoever asks first, and kept for a few
minutes. So there is nothing in it that a stranger may not see. Three things differ: the bets,
which some of us have no sign of on the site either (bets.can_see()), everything about poker,
with the channel that has it, which is for nobody but us (tv_guide.Channel.is_closed), and who was
at its table last night, and the money, which is for the
Poker club and for its guests (poker_store.hears_after()).

Some things can't wait for these minutes: a match that was just played, a bet that is on, or
somebody who has changed their mind about the paparazzi at their dinner. The set hears of them
with the red light in its corner (pulse()), and then it asks for the programme again."""

import collections
import logging
import threading
import zlib

import flask
from google.appengine.api import memcache
import markupsafe

import auth
import bets
import clubs
import config
import i18n
from i18n import format_number
from i18n import gettext as _
import match_cache
import match_point
import mtv_desk
from once import asking_once
from once import once
import poker_store
import slam_store
import tv_desk
import tv_guide

from . import tv_build_up
from . import tv_day_after
from . import tv_gallery
from . import tv_kids
from . import tv_mtv
from . import tv_new_york
from . import tv_old_city
from . import tv_real
from . import tv_reunion
from . import tv_segments
from . import tv_spots
from .bet import bet_url
from .secret_page import open_keys
from .secret_page import words_of
from .tv_shop import THINGS
from .tv_shows import CLUB_NAMES
from .tv_shows import name_of
from .tv_shows import on_the_wall
from .tv_shows import SHOWS
from .tv_shows import the_gang
from .tv_spots import ranked

KEPT = 300  # seconds
NEEDED = 'tv:needed'  # in memcache, for a week
MOMENT = 20  # seconds, for what can't wait
# Ads that come and go by the hour, or because somebody said so.
MOVING = (
  'dinner_news',
  'board',
  'halftime',
  'champion',
  'title_match',
  'reunion',
  'bottles',
  *tv_build_up.NAMES,
  *tv_day_after.NAMES,
  'after_top',
)
DINNER = 'dinner_news'
# Ads that are no news: they are about whoever watches, or about nothing at all, or somebody else
# is in them every time. The real news run along the bottom with a mark of their own, and so do
# those of the old city.
NO_NEWS = (
  'agents',
  'pub',
  'winner',
  'poures',
  'crazy',
  'figure',
  'company',
  # Of a night of poker the ticker says when, where and what they post, and that is enough.
  'felt',
  'hours',
  'knock',
  'contender',
  'gratin',
  'liberty',
  'towers',
  'yavka',
  'ruin',
  tv_gallery.NAME,
  tv_real.NAME,
  *tv_old_city.NAMES,
  *THINGS,
  *tv_segments.JOKES,
)
# Shows that say on the first of their posters who they are about today.
WHO = ('crazy', 'figures')
# Ads that are on between the shows as well, though a show has them: they can't be on enough.
AGAIN = (
  DINNER,
  'bet',
  'company',
  'gig',
  'track',
  'flyer',
  'crazy',
  'figure',
  *tv_reunion.NAMES,
  *tv_new_york.NAMES,
  *tv_build_up.NAMES,
  *tv_day_after.NAMES,
  *tv_day_after.MONEY,
  *tv_old_city.NAMES,
  *THINGS,
  *tv_segments.JOKES,
)
# Things of the shop that run along the bottom of the channel that has it.
SHOPPING = (*THINGS, 'shoes', 'perfume', 'car', 'gift', 'closet', 'watch', 'bet', 'pub', 'wanted')

# When something happens, every set that is on asks for the next programme in the same seconds.
# One of them writes it and the rest wait for that one.
WRITING = threading.Lock()

# show: a tv_shows.Show. scenes: what it has today.
Ready = collections.namedtuple('Ready', 'show scenes')
# tag: another one as soon as the programme is out of date. points: what the next match can end
# (match_point.py), [(who plays it, where it is on the site)].
Pulse = collections.namedtuple('Pulse', 'tag points')


def seat():
  """All that the programme knows of whoever asks for it: (if they see the bets, if they are
  one of us, how much they hear of last night's table)."""
  user_db = auth.current_user_db()
  in_crew = bool(user_db and user_db.in_crew)
  return bool(bets.can_see(user_db)), in_crew, poker_store.hears_after(user_db)


@once
def viewer_of(sees_bets, in_crew, hears_after=''):
  """Nobody in particular: whoever asks first has no part in what the others see."""
  viewer = tv_spots.Viewer()
  viewer.sees_bets, viewer.in_crew, viewer.hears_after = sees_bets, in_crew, hears_after
  return viewer


def point_url(point):
  return bet_url(point.bet) if point.bet else flask.url_for('slam_view', ref=point.slam.ref)


def names_of(point):
  return ' – '.join(map(name_of, point.players))


@asking_once()
def pulse():
  """What a set that is on hears every few seconds (/tv/room/): its Pulse."""
  sees_bets, in_crew, hears_after = seat()
  turned = '%d.%d' % (tv_desk.step(), mtv_desk.step())
  key = 'tv:pulse:%s:%s:%s:%s:%s:%s:%s:%s' % (
    config.CURRENT_VERSION_ID,
    match_cache.generation(),
    turned,
    slam_store.today().isoformat(),
    i18n.get_lang(),
    sees_bets,
    in_crew,
    hears_after,
  )
  found = memcache.get(key)
  if found is None:
    viewer = viewer_of(sees_bets, in_crew, hears_after)
    moving = [tv_spots.spot_of(kind, viewer) for kind in tv_spots.KINDS if kind.name in MOVING]
    told = [
      (one.kind, one.url, one.news, one.show.get('sound'))
      for one in [*moving, *on_the_wall(viewer)]
      if one
    ]
    # Of a dinner there is a picture too, for as long as nobody at the table minds.
    told += [str(one.show.get('picture')) for one in moving if one and one.kind == DINNER]
    told += [(slam_db.ref, slam_db.status, slam_db.draw_at) for slam_db in slam_store.real_slams()]
    # Whoever makes their page private again is off the air, and so is an address that moved.
    told += [(key, words_of(key)) for key in open_keys()]
    if sees_bets:
      told += [
        (bets.ref_of(one.db), one.stage, one.now['left'], bool(one.dinner), *on_air(one))
        for one in bets.everything()
      ]
    points = [(names_of(one), point_url(one)) for one in match_point.points(sees_bets)]
    # What is in the key already makes another tag as well.
    news = '%08x' % zlib.crc32(repr(told).encode())
    tag = '-'.join(map(str, (match_cache.generation(), turned, news)))
    found = Pulse(tag, points)
    memcache.set(key, tuple(found), time=MOMENT)
  return Pulse(*found)


def on_air(shown):
  """What the ones at the dinner of a bet let the TV say of it."""
  if shown.stage != 'over':
    return ()
  return bets.comment(shown), bets.is_on_tv(shown), bets.is_picture_on_tv(shown)


def shows(viewer):
  """Every show that is in and has something to tell now."""
  names = [name for name in SHOWS if tv_desk.is_on(tv_desk.SHOW, name)]
  return [ready for ready in (ready_of(SHOWS[name], viewer) for name in names) if ready]


def ready_of(one, viewer):
  """A show with its scenes, or None."""
  if one.is_closed and not viewer.in_crew:
    return None
  try:
    scenes = list(one.build(viewer))
  except Exception:
    logging.exception('tv.show failed name=%s', one.name)
    return None
  return Ready(one, scenes) if scenes else None


def piece(about, line):
  """One piece of news, with what it is about in front, unless it begins with that itself."""
  return '' if line.startswith(about) else about, line


def ticker(viewer, ready):
  """What runs along the bottom of each channel: {its key: [(what it is about, the line)]}."""
  found = {channel.key: [] for channel in tv_guide.channels_for(viewer.in_crew)}
  # What everybody talks about today: every channel but the kids' begins with it, and in the last
  # hours it begins with the numbers. Only the boy with the papers is louder (tv_old_city.py).
  loud, numbers = [], []
  for point in match_point.points(viewer.sees_bets):
    line = _('{names}: ο επόμενος αγώνας μπορεί να το κρίνει', names=names_of(point))
    found[tv_guide.TENNIS].append(('MATCH POINT', line))
  if (viewer.today.month, viewer.today.day) == (12, 31):
    line = _('Ο χρόνος αλλάζει σε όλα τα clubs μαζί, εδώ')
    found[tv_guide.TENNIS].append(('23:58', line))
  for kind in tv_spots.KINDS:
    if kind.name in NO_NEWS or kind.name in tv_segments.SEGMENTS:
      continue
    one = tv_spots.spot_of(kind, viewer)
    if one and one.news:
      where = tv_guide.TENNIS if one.club in (None, clubs.TENNIS) else tv_guide.CLUBS
      is_loud = tv_spots.NIGHT in one.show or one.near == tv_spots.SOON
      lines = loud if is_loud else found[where]
      if kind.name in tv_build_up.NAMES:
        lines = numbers
      lines.append(piece(_(CLUB_NAMES[one.club]) if one.club else '', one.news))
  for one in ready:
    if one.show.name in WHO:
      first = next(scene for scene in one.scenes if scene.kind == 'spot')
      found[tv_guide.TENNIS].append((one.show.tag, first.line))
  top = ' · '.join('%d. %s' % (db.place, name_of(db)) for db in ranked()[:3])
  if top:
    found[tv_guide.TENNIS].append(('No. 1', top))
  # The last scene of a trailer has the name of the film.
  films = [
    (
      one.scenes[-1].show.get('when') or _('Σύντομα'),
      one.scenes[-1].show.get('title') or _(one.show.title),
    )
    for one in ready
    if one.show.is_film and one.scenes[-1].kind not in tv_mtv.KINDS
  ]
  shopping = [tv_spots.spot_of(kind, viewer) for kind in tv_spots.KINDS if kind.name in SHOPPING]
  sales = [piece(one.sign, one.news) for one in shopping if one and one.news]
  loud = tv_old_city.along_the_bottom(viewer) + numbers + loud
  # The two channels of the clubs have each other's news as well, their own first, and what isn't
  # about us after all of it.
  mine, theirs = found[tv_guide.TENNIS], found[tv_guide.CLUBS]
  real = tv_real.along_the_bottom(viewer)
  found[tv_guide.TENNIS] = loud + mine + theirs + real
  found[tv_guide.CLUBS] = loud + theirs + films + sales + mine + real
  found[tv_guide.MTV] = loud + tv_mtv.along_the_bottom()
  found[tv_guide.TRAILERS] = loud + films + sales
  if tv_guide.NEW_YORK in found:
    found[tv_guide.NEW_YORK] = (
      loud
      + [
        ('Elo', '%s %s' % (player.persona.hero.name, format_number(player.elo)))
        for player in the_gang()
        if player.place
      ][:8]
    )
  return found


@asking_once()
def programme(plays_music=True):
  """All of it as HTML, for site/tv-programme.ts: the shows with their scenes, and the
  channels with what they have at every hour. It is written again when the pulse changes, on
  another day and after a few minutes. plays_music: a page without the player for it hears nothing
  of the channel that has only that."""
  sees_bets, in_crew, hears_after = seat()
  today, tag = slam_store.today(), pulse().tag
  key = 'tv:programme:%s:%s:%s:%s:%s:%s:%s:%s' % (
    config.CURRENT_VERSION_ID,
    tag,
    today.isoformat(),
    i18n.get_lang(),
    sees_bets,
    in_crew,
    hears_after,
    plays_music,
  )
  text = kept(key)
  if not text:
    with WRITING:
      viewer = viewer_of(sees_bets, in_crew, hears_after)
      text = kept(key) or keep(key, written(viewer, tag, plays_music))
  return markupsafe.Markup(text)


def kept(key):
  found = memcache.get(key)
  return zlib.decompress(found).decode('utf-8') if found else ''


def keep(key, text):
  """It grows with everything that we do, and memcache takes a megabyte and no more."""
  try:
    memcache.set(key, zlib.compress(text.encode('utf-8')), time=KEPT)
  except ValueError:  # then it is written every time, but nobody's screen goes dark
    logging.warning('tv.programme_not_kept bytes=%d', len(text))
  return text


def needed():
  """The shows that a zone is there for (tv_guide.Zone.needs) and that were on the last time that
  the programme was written: the header of every page says what is on (tv_header.py), and it can't
  wait for the shows to be looked up."""
  return memcache.get(NEEDED) or ()


def printed(template, name, **what):
  """A part of the programme as HTML. One that breaks is only one that isn't on, and nobody's screen
  goes dark."""
  try:
    return markupsafe.Markup(flask.render_template(template, **what))
  except Exception:
    logging.exception('tv.not_printed name=%s', name)
    return ''


def written(viewer, tag, plays_music=True):
  found, channels = shows(viewer), tv_guide.channels_for(viewer.in_crew)
  if not plays_music:
    found = [one for one in found if one.show.name not in tv_mtv.KINDS]
    channels = [one for one in channels if one.key != tv_guide.MTV]
  pages = [(one, printed('tv/ready.html', one.show.name, item=one)) for one in found]
  ready = [one for one, page in pages if page]
  segments = tv_segments.for_breaks(viewer)
  on = {one.show.name for one in ready}
  zones = [zone for channel in tv_guide.CHANNELS for zone in channel.zones]
  memcache.set(NEEDED, [zone.needs for zone in zones if zone.needs in on], time=7 * 24 * 3600)
  special = tv_desk.special()
  return flask.render_template(
    'tv/shows.html',
    shows=[page for _one, page in pages],
    tag=tag,
    channels=tv_guide.for_page(channels, on.__contains__, _, channel_url, tv_build_up.eve(viewer)),
    tickers=ticker(viewer, ready),
    midnights=tv_kids.midnights(viewer.today),
    # No ad of these between the shows: they have it already.
    repeats=sorted(
      {scene.show['spot'] for one in ready for scene in one.scenes if scene.kind == 'spot'}
      - {*AGAIN}
    ),
    pictures=(tv_gallery.pictures(viewer) if tv_desk.is_on(tv_desk.SPOT, tv_gallery.NAME) else []),
    segments=[printed('tv/spots.html', one.kind, spots=[one]) for one in segments],
    special=special and {name: special[name] for name in ('show', 'channel', 'start')},
  )


def channel_url(channel):
  if not channel.address:
    return flask.url_for('tv_home')
  return flask.url_for('tv_channel', address=channel.address)
