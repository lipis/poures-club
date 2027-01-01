"""Poures TV, the channels of the crew: poures.club/tv is always on. When somebody plays, the
first channel shows their match, as live.py draws it, and the rest of the time its own
programme: shows with the news of the club, and between them its ads. What is on at every
hour is in tv_guide.py, what is in the shows in tv_shows.py, and which ads, for whom and why
in tv_spots.py. A page asks for all of it once (/tv/programme/) and plays it by itself, by the
clock of whoever watches (site/tv-programme.ts).

The set is on top of the homepage of whoever visits too, and of the lobby. Every few seconds
it asks who is watching what and whether a match has begun (/tv/room/), and turns to the match
by itself. The page of a live match asks only the last one (/tv/now/).

The same ads run in a small window next to every live match, and with nobody in the
umpire's chair, when the score takes its time, they share the screen with it. A page asks
for a handful of them (/tv/spots/) and site/tv.ts puts them on, one after the other.

Under the screen is what used to be the page of the live matches: opening one, the others
that are on, the fans and the matches before.

On a computer the TV also goes out of the browser, into a small window that stays on top of
everything else (Lipis, 2026-12-30: "like in a Google Hangouts", "always on while you're
working"). What is in there is a page of its own (/tv/window/, site/tv-window.ts), with nothing
but the screen.
"""

from datetime import datetime

import flask
import markupsafe

import assets
import audience
import auth
import fans
from i18n import gettext as _
import live_stage
import live_store
from once import asking_once
import slam_store
import tv_desk
import tv_guide

from . import live
from . import poker_tv
from . import score_replay
from . import tv_programme
from . import tv_replay
from . import tv_shows
from . import tv_spots

from main import app

ROOM = audience.CHANNEL  # who watches a channel, by its key
NIGHT = 'New York'  # what a poker night is called in the list of the channels
BIG = 'big_tv'  # the TV alone, as a huge screen has it
# What goes by at the bottom of the kids' channel, where the others have their news.
PARADE = (
  'balloon-fill',
  'bicycle',
  'star-fill',
  'cake2-fill',
  'train-front-fill',
  'sun-fill',
  'flower1',
  'rocket-takeoff-fill',
  'umbrella-fill',
  'cloud-snow-fill',
  'tree-fill',
  'puzzle-fill',
  'music-note-beamed',
  'moon-stars-fill',
  'heart-fill',
  'gift-fill',
)


VIRTUAL = 'virtual'  # in the place of the ref of an old match


def on_air():
  """The match on the channel: the one with the most people in the stand, or the demo. When nobody
  plays the last one stays on for a little longer, with its winner and the confetti, and then it
  is None."""
  return (
    live_store.on_channel()
    or live.demo_now(encore=True)
    or live_store.just_ended(datetime.utcnow())
  )


def state_of(live_db):
  """What a set that stays open compares, to know that something has happened: which match is
  on, and if it is over, or a poker night for whoever may see it."""
  night = poker_tv.on_now()
  if night:
    return poker_tv.NOW if poker_tv.is_theirs(night, live.me_db()) else poker_tv.HERE
  if not live_db:
    return ''
  return live_db.ref if live_db.is_open else '%s over' % live_db.ref


def score_on_set(live_db):
  """The match that is on, for a set that isn't on its page: the score, and the way in."""
  found = live.live_now()
  if found and found['live_db'].key == live_db.key:
    return found
  return dict(live.show(live_db, datetime.utcnow()), url=live.live_url(live_db), mine=False)


def dressed_for():
  """How the first channel looks, and the name on its court: the Slam that is on, or the
  Finals, unless somebody wants it otherwise (tv_desk.py)."""
  slam_db = tv_shows.event_on()
  own = slam_store.look_of(slam_db)
  look = tv_desk.look(own)
  return look or '', slam_db.name if look and look == own else ''


def tv_set(channel=None, spots=(), is_page=False, again_db=None, in_window=False, is_virtual=False):
  """What the set asks for (tv/set.html), wherever it stands: the channel that it opens on,
  what one can turn it to, the match that is on, and the first ads if the page has them
  already. is_page: it has a page of its own, which shows that match itself. again_db: a live
  match that they came to see again, before the channel. in_window: it is in the small window,
  and stays there on every channel. is_virtual: they came for the match under construction
  (tv_virtual.py)."""
  user_db, night, (look, event) = live.me_db(), poker_tv.on_now(), dressed_for()
  live_db, channel = None if night else on_air(), channel or tv_guide.CHANNELS[0]
  in_crew = bool(user_db and user_db.in_crew)
  away = tv_guide.away_from_tennis(in_crew)
  url_of = window_url if in_window else tv_programme.channel_url
  return {
    'channel': channel,
    'bells': tv_guide.bells_of(channel),
    'channels': [
      (tv_guide.number_of(one), one, url_of(one)) for one in tv_guide.channels_for(in_crew)
    ],
    # Where one tap takes whoever has had enough tennis.
    'away': (away, url_of(away)),
    'spots': spots,
    'headlines': tv_spots.headlines(spots),
    'parade': PARADE,
    'is_page': is_page,
    # It changes by itself, but whoever comes to the address of another channel has picked it.
    'is_zapping': channel == tv_guide.CHANNELS[0],
    # After it, whatever is on by then is news.
    'on': '' if again_db or is_virtual else state_of(live_db),
    'is_on': bool(night or (live_db and live_db.is_open)),
    'asked': tv_programme.Ready(tv_shows.SHOWS['replay'], [*tv_shows.whole(again_db)])
    if again_db
    else virtual()
    if is_virtual
    else None,
    # The same thing, alone in a small window. None: this is the one.
    'window': None
    if in_window
    else flask.url_for(
      'tv_window', again=again_db.ref if again_db else VIRTUAL if is_virtual else None
    ),
    'live': score_on_set(live_db) if live_db and not is_page else None,
    'points': [] if channel.key == tv_guide.KIDS else tv_programme.pulse().points,
    'look': look,
    'event': event,
    # The year that begins at midnight, on the last evening of one.
    'eve': eve(slam_store.today()),
    # The members see their name in front of it (audience.py).
    'is_seen': bool(user_db) and not live_store.is_member(user_db),
  }


def virtual():
  """The match under construction, as the programme has it."""
  viewer = tv_programme.viewer_of(False, False)
  return tv_programme.ready_of(tv_shows.SHOWS[VIRTUAL], viewer)


def eve(today):
  return today.year + 1 if (today.month, today.day) == (12, 31) else None


app.jinja_env.globals['tv_set'] = tv_set


@app.route('/tv/')
def tv_home():
  """The first channel. A poker night comes before everything on it, for whoever may see it,
  and leaves the other channels alone."""
  night = poker_tv.on_now()
  if night:
    try:
      return poker_tv.page(night, live.me_db())
    except Exception:
      # Whatever is wrong with it, the channel is always on.
      app.logger.exception('poker_tv.page failed')
  return channel_page(tv_guide.CHANNELS[0])


@app.route('/tv/<address>/')
def tv_channel(address):
  """Any other channel. The one that is only for us asks a visitor to sign in, as every page
  of its club does."""
  if address in tv_guide.MOVED:
    moved = tv_guide.BY_KEY[tv_guide.MOVED[address]]
    return flask.redirect(tv_programme.channel_url(moved), code=301)
  channel = tv_guide.BY_ADDRESS.get(address)
  if not channel:
    flask.abort(404)
  return (auth.crew_required(channel_page) if channel.is_closed else channel_page)(channel)


@app.route('/tv/replay/<ref>/')
def tv_again(ref):
  """A match that is played again (tv_replay.py), and after it the first channel goes on."""
  live_db = live.get_live(ref)
  if not tv_replay.can_see(live_db):
    flask.abort(404)
  return channel_page(tv_guide.CHANNELS[0], live_db)


@app.route('/tv/virtual/')
def tv_virtual():
  """The match under construction (tv_virtual.py), and after it the first channel goes on."""
  return channel_page(tv_guide.CHANNELS[0], is_virtual=True)


def screen_of(channel, live_db=None, again_db=None, in_window=False, is_virtual=False):
  """What a page needs for its screen: that of a match (tv/match.html), or of a channel
  (tv/set.html)."""
  user_db, now = live.me_db(), datetime.utcnow()
  place = 'window' if in_window else 'tv'
  # Not one ad where the kids are or where the music is, not even waiting in the page.
  has_none = channel.key in (tv_guide.KIDS, tv_guide.MTV)
  spots = [] if has_none else tv_spots.spots(tv_spots.viewer_now(live_db))
  return {
    'live_db': live_db,
    'place': place,
    'part': markupsafe.Markup(live.part(live_db, user_db, now, place=place)) if live_db else None,
    'is_keeping': live_db and not in_window and live.keeps_from_the_start(user_db, live_db),
    'stage': live_stage,
    'tv': tv_set(
      channel, spots, is_page=True, again_db=again_db, in_window=in_window, is_virtual=is_virtual
    ),
    'again_db': again_db,
    'form': live.LiveForm(),
  }


def window_url(channel):
  """On a huge screen (BIG) the other channels are there too."""
  return flask.url_for(flask.request.endpoint, c=channel.key)


def match_in_window():
  """The match that they had on its own page when the TV went out of it, while it is on."""
  live_db = live_store.by_ref(flask.request.args.get('live') or '')
  return live_db if live_db and live_db.status == 'on' else None


@app.route('/tv/window/')
@app.route('/big/tv/', endpoint=BIG)
@asking_once()
def tv_window():
  """The TV alone, for a small window that stays on top of everything (site/tv-window.ts). c: the
  channel that it is on. live: the match that they were watching, when it wasn't the one of the
  channel. again: an old one that they came to see. A poker night never goes out of its page.

  And for a huge screen (big_screen.py), where there is nothing to press at all."""
  user_db, args = live.me_db(), flask.request.args
  mine = tv_guide.channels_for(bool(user_db and user_db.in_crew))
  channel = next((one for one in mine if one.key == args.get('c')), tv_guide.CHANNELS[0])
  is_virtual = args.get('again') == VIRTUAL
  again_db = None if is_virtual else live_store.by_ref(args.get('again') or '')
  again_db = again_db if again_db and tv_replay.can_see(again_db) else None
  is_first = channel == tv_guide.CHANNELS[0]
  is_free = is_first and not again_db and not is_virtual and not poker_tv.on_now()
  live_db = (match_in_window() or on_air()) if is_free else None
  return flask.render_template(
    'tv/window.html',
    title=title_of(channel, again_db),
    is_big=flask.request.endpoint == BIG,
    **screen_of(channel, live_db, again_db, in_window=True, is_virtual=is_virtual),
  )


@asking_once()
def channel_page(channel, again_db=None, is_virtual=False):
  """A channel, and under it what is played and what was. A match goes on the first one."""
  user_db, now = live.me_db(), datetime.utcnow()
  is_first = channel == tv_guide.CHANNELS[0]
  live_db = on_air() if is_first and not again_db and not is_virtual else None
  # The header has no need to say what the page shows already (live.seen_here).
  flask.g.on_air = live_db.ref if live_db else ''
  runs = live_store.runs_club(user_db)
  others = [db for db in live_store.on() if not live_db or db.key != live_db.key]
  again = tv_replay.shelf()
  told = {show['one'].ref for show in again} | {live_db.ref if live_db else ''}
  demo_db = live_store.demo() if runs else None
  return flask.render_template(
    'tv/home.html',
    html_class='tv-page live-page' if live_db else 'tv-page',
    title=title_of(channel, again_db),
    again=again,
    shows=[dict(live.show(db, now), viewers=len(audience.of_match(db))) for db in others],
    # With their score, so not one of those that somebody can still see to the end.
    older=[
      dict(live.show(db, now), crowd=live_store.crowd(db))
      for db in live_store.finished()
      if db.ref not in told
    ],
    can_open=live_store.is_member(user_db),
    demo_db=demo_db,
    demo_replay=score_replay.address(demo_db),
    runs=runs,
    fan_count=fans.count(),
    my_fan=live.ticket_of(user_db),
    me_db=user_db,
    **shared(channel),
    **screen_of(channel, live_db, again_db, is_virtual=is_virtual),
  )


def shared(channel):
  """What a chat says about the link of a channel, and its picture."""
  if channel.key == tv_guide.MTV:
    return {
      'description': _(
        'Μουσική μέρα νύχτα, χωρίς διαφημίσεις και χωρίς διάλειμμα: ένα κομμάτι από ένα τραγούδι, και αμέσως το επόμενο.'
      ),
      'og_image': '/p/img/tv/mtv.jpg?v=1',  # main/og/README.md
      'og_image_alt': _('Ένα M από τηγανητές πατάτες, και πάνω του TV με κέτσαπ.'),
    }
  return {
    'description': _(
      'Τα κανάλια της παρέας. Αγώνες ζωντανά, εκπομπές όλο το 24ωρο και διαφημίσεις που δεν πουλάνε τίποτα.'
    ),
    'og_image': flask.url_for('og_tv'),
  }


def title_of(channel, again_db):
  if again_db:
    return '%s · Poures TV' % ' – '.join(live.player_names(again_db))
  return 'Poures TV' if channel == tv_guide.CHANNELS[0] else '%s · Poures TV' % _(channel.name)


@app.route('/tv/now/')
def tv_now():
  """What is on the channel, for a page that stays open: the ref of a match, a poker night
  for whoever may see it, or nothing. live: the match in the small window, while it is on."""
  live_db = None if poker_tv.on_now() else match_in_window() or on_air()
  response = live.no_store(poker_tv.HERE if poker_tv.on_now() else live_db.ref if live_db else '')
  response.headers['Content-Type'] = 'text/plain; charset=utf-8'
  return response


@app.route('/tv/spots/')
@asking_once()
def tv_more():
  """A handful of ads for whoever is watching. live: the match on their screen."""
  live_db = live_store.by_ref(flask.request.args.get('live') or '')
  spots = tv_spots.spots(tv_spots.viewer_now(live_db))
  return live.no_store(flask.render_template('tv/spots.html', spots=spots))


@app.route('/tv/programme/')
def tv_programme_page():
  """Every show and what each channel has at every hour, for whoever turns it on. music: the page
  can play Poures MTV. A TV stays on for hours with the script that it came with, and one from
  before that channel would turn to it by itself and have nothing to play."""
  return live.no_store(tv_programme.programme(plays_music='music' in flask.request.args))


@app.route('/tv/room/')
@asking_once()
def tv_room():
  """How many watch each channel, which match is on, what the red light in the corner is on for,
  and which styles the site has now. c: the channel on this screen, which counts whoever asks.
  was: the one that they have just left. Only a member gets the names (audience.py), and nobody
  gets the ones of the kids' channel, where there are no bets either."""
  user_db, night = live.me_db(), poker_tv.on_now()
  live_db = None if night else on_air()
  args = flask.request.args
  # The ones that whoever asks has. About any other they hear nothing.
  mine = {one.key: one for one in tv_guide.channels_for(bool(user_db and user_db.in_crew))}
  channel, before = (mine.get(args.get(name) or '') for name in ('c', 'was'))
  viewer = audience.who_asks(user_db)
  if before and viewer:
    audience.leave(ROOM % before.key, viewer)
  here = audience.here(ROOM % channel.key, viewer) if channel else set()
  counts = audience.counts([ROOM % key for key in mine])
  counts = {key: counts[ROOM % key] for key in mine}
  if live_db:
    # Most of them watch it on the page of the match, which counts its own stand.
    first = audience.here(ROOM % tv_guide.TENNIS) | audience.of_match(live_db)
    counts[tv_guide.TENNIS] = len(first)
    here = first if channel and channel.key == tv_guide.TENNIS else here
  if night:
    # To them that is the first channel. Nobody else hears that it is on, nor how many watch.
    counts[tv_guide.TENNIS] = len(poker_tv.here(night))
  crowd = audience.crowd(here, user_db)
  is_kids = bool(channel) and channel.key == tv_guide.KIDS
  has_names, pulse = channel and not is_kids, tv_programme.pulse()
  look, event = dressed_for()
  return live.no_store(
    flask.jsonify(
      tag=pulse.tag,
      # A set that is on puts them on by itself (site/tv-dress.ts).
      styles=assets.asset('style.css'),
      look=look,
      event=event,
      points=[] if is_kids else pulse.points,
      on=state_of(live_db),
      live=bool(night or (live_db and live_db.is_open)),
      match=NIGHT if night else ' – '.join(live.show(live_db)['names']) if live_db else '',
      counts=counts,
      names=crowd.names if has_names else None,
      more=crowd.more if has_names else 0,
    )
  )
