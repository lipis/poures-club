"""The TV in the header of every page (Lipis, 2026-12-31: "a permanent TV thingy in the
header"). It is always there, and one tap turns Poures TV on. What its screen has:

- A match that is played, for everybody: its score, as the board of the broadcast has it
  (bit/tune_in.html).
- A poker night, for whoever may know of it: its board, or the clock until it begins
  (bit/tune_in_night.html, poker_board.py).
- The last result, the last record or the last thing from a band, for a fan of those
  (bit/tune_in_fan.html, fans.py): theirs is never empty.
- Nothing, most of the time: a small old set. On a wide screen it says what is on now next to
  it, or how long it is until the night that they are invited to (bit/tune_in_idle.html).

The tap leads to the channel that has it, or to the page of what is over. Whoever could be there
themselves is asked first (the same day: "you can decide if you're on the court or you're just
watching"): those are the players of the ranking, who may keep the score of any match, and with a
night that comes whoever is invited to it. Nobody is asked what the site knows already: the two
who play, whoever counts and whoever is at the table go straight to what they have there.

One set shows one thing. Theirs comes first, then a match, then a night, and then what is over.

A page that stays open asks for it again (/tv/header/, site/tune-in.ts), so it turns to a match
by itself."""

from collections import namedtuple
from datetime import date
from datetime import datetime
from datetime import timedelta
from datetime import UTC
import re
import zlib

import flask

import clubs
import i18n
from i18n import gettext as _
import live_store
import poker_board
import poker_store
import poker_tv as night_show
import slam_store
import tv_guide

from . import fan
from . import live
from . import poker_tv
from . import tv_build_up
from . import tv_programme
from .family import family_guest
from .poker import night_timer
from .poker import night_url
from .slam import current_slam
from .tv import on_air

from main import app

# Where a tap leads (macro/tune_in.html): to the score, to what whoever is invited has, to the
# table, to where one only watches, or to what is over.
COURT, LETTER, TABLE, COUCH, LAST = 'court', 'letter', 'table', 'couch', 'last'
DEALT = timedelta(minutes=15)  # that it says that the game has just begun
# What the last result, the last record and the last thing from a band are on.
PAGES = ('match_view', 'studio_band', *('club_%s' % key for key in clubs.GARMIN))

Way = namedtuple('Way', 'key url')


class Watcher:
  """All that tv_build_up.py asks of a viewer. It is no tuple, as once.py has to know one from
  another."""

  def __init__(self, user_db):
    self.user_db = user_db
    self.in_crew = user_db.in_crew


def safely(find, user_db):
  """What there is about a night for this member, or None: also when something is wrong with it, as
  no page breaks because of that."""
  try:
    return find(user_db) if user_db else None
  except Exception:
    app.logger.exception('tv.header %s failed', find.__name__)
    return None


def on_it():
  """What the set shows to whoever is looking. template: of its screen, None for nothing at all.
  ref: another one when something else is on. tag: another one when anything has changed. ways:
  where the tap leads. playing: whoever is on court, for the marks in the ranking."""
  match, night = match_on(), safely(night_on, live.me_db())
  on = first_of(match, night) or idle()
  on['playing'] = (live.live_now() or {}).get('playing', [])
  on['here'] = here()
  told = [on[name] for name in sorted(on) if name not in ('live', 'here')]
  on['tag'] = '%08x' % zlib.crc32(repr(told).encode())
  return on


def first_of(match, night):
  if not match or not night:
    return match or night
  seen = match['live']
  if seen['on'] and seen['mine']:
    return match
  # One that everybody forgot about can wait.
  return night if night['is_there'] or not seen['on'] else match


def here():
  """What the page that is open has on it, so that its header doesn't say it again: a match, the
  night on the channel, a night with a page of its own, or the address of one that a fan has
  the last news from. The page that asks for its header says it itself."""
  if flask.request.endpoint == 'tv_header':
    return flask.request.args.get('here', '')
  if flask.request.endpoint in PAGES:
    return flask.request.path
  night = re.match(r'/poker/([\w-]+)/', flask.request.path)
  return 'poker-' + night[1] if night else live.seen_here()


def is_here(night_db):
  return here() in ('poker-%s' % night_db.ref, 'poker-%d' % night_db.key.id())


###############################################################################
# A match
###############################################################################
def match_on():
  seen = live.live_now()
  if not seen:
    return None
  live_db = seen['live_db']
  chair = Way(COURT, flask.url_for('live_chair', ref=live_db.ref))
  ways = [chair if seen['mine'] else Way(COUCH, couch_of(live_db))]
  if not seen['mine'] and seen['on'] and live_store.can_tap(live.me_db(), live_db):
    ways.insert(0, chair)
  return {
    'template': 'bit/tune_in.html',
    'ref': live_db.ref,
    'score': seen['tag'],
    'live': seen,
    'ways': ways,
  }


def couch_of(live_db):
  """Where they watch it: on the channel, or on its own page while that has something else."""
  now_db = None if poker_tv.on_now() else on_air()
  if now_db and now_db.key == live_db.key:
    return flask.url_for('tv_home')
  return live.live_url(live_db)


###############################################################################
# A poker night
###############################################################################
def night_on(user_db):
  """The night that is on, or None: most people have none, and hear of none."""
  return night_on_channel(user_db) or night_of_club(user_db)


def night_on_channel(user_db):
  """The one that Poures TV has (control/poker_tv.py): the clock from an hour before midnight,
  and from the first hand its board. For a quarter of an hour it has the words that the game
  begins with."""
  show = poker_tv.on_now()
  if not show or show.act == night_show.OVER or here() == poker_tv.HERE:
    return None
  is_on, night_db = show.act == night_show.ROOM, show.night_db
  if is_on and show.events and not is_anybody_in(show):
    return None  # the last one has left, whether somebody closes it or not
  is_there = is_on and poker_tv.is_at_table(show, user_db)
  opens = poker_store.can_view if is_there else is_theirs
  may_open = bool(night_db) and opens(user_db, night_db)
  ways = [] if is_there and may_open else [Way(COUCH, flask.url_for('tv_home'))]
  if may_open and not is_here(night_db):
    ways.insert(0, Way(TABLE if is_on else LETTER, invitation_url(user_db, night_db)))
  if not ways:
    return None  # it is the page that they are on
  until = {
    night_show.SQUARE: show.times.midnight,
    night_show.SPOTS: show.times.starts,
    night_show.COUNT: show.times.starts,
  }.get(show.act)
  is_dealt = bool(show.opened) and show.now - show.opened < DEALT / show.pace
  is_board = is_on and not is_dealt and bool(show.actions)
  return night(
    'night-%s%s' % (show.ref, '-on' if is_on else ''),
    ways,
    demo=show.demo,
    is_there=is_there,
    is_dealt=is_dealt,
    until=until if until and until > show.now else None,
    board=poker_board.of_cash(show.players, show.actions, show.now) if is_board else None,
  )


def is_anybody_in(show):
  return any(seat.state == 'in' for seat in night_show.seats(show.players, show.actions))


def night_of_club(user_db):
  """Any other that is played right now."""
  now = datetime.utcnow()
  for night_db in poker_store.on_for(user_db, now):
    if not is_here(night_db):
      return night(
        'night-%s' % night_db.key.id(),
        [Way(TABLE, night_url(night_db))],
        demo=night_db.demo,
        is_there=poker_store.at_table(user_db, night_db),
        board=poker_board.of(night_db, now),
      )
  return None


def night(ref, ways, **more):
  shown = {'demo': False, 'is_there': False, 'is_dealt': False, 'until': None, 'board': None}
  return {'template': 'bit/tune_in_night.html', 'ref': ref, 'ways': ways, **shown, **more}


def is_theirs(user_db, night_db):
  """They are invited, and haven't said no: its host too."""
  if not night_db.secret or poker_store.said_no(user_db, night_db):
    return False
  return poker_store.on_list(user_db, night_db)


def asks_bag(user_db, night_db):
  """They are coming, and haven't said a word about what they bring."""
  return (
    poker_store.packs_bags(night_db)
    and poker_store.at_table(user_db, night_db)
    and poker_store.me_id(user_db, night_db) not in (night_db.bags or {})
  )


def invitation_url(user_db, night_db):
  """The page of the night, right at what it still asks them."""
  return night_url(night_db) + ('#bag' if asks_bag(user_db, night_db) else '')


def waits_for(user_db):
  """The special night, for its host and whoever is invited, from their invitation until it ends.
  None for everybody else, and after a no."""
  night_db = poker_store.special_night()
  return night_db if user_db and night_db and is_theirs(user_db, night_db) else None


def next_night(user_db):
  """How long until the night of waits_for(). It says no more than that, and nothing of what it is
  (Lipis, 2026-12-27: "very subtle"). None on the night's own pages. asks: there is something for
  them to say about it."""
  night_db = waits_for(user_db)
  if not night_db or is_here(night_db):
    return None
  now, is_on = datetime.utcnow(), night_db.status == 'live'
  timer = night_timer(night_db, now) if is_on else None
  return {
    'url': invitation_url(user_db, night_db),
    'asks': night_db.made if asks_bag(user_db, night_db) else '',
    'is_on': is_on,
    'at': int(night_db.begins_at.replace(tzinfo=UTC).timestamp()),
    'since': timer['since'] if timer and timer['running'] else None,
    'text': time_text(night_db, timer, now),
  }


def time_text(night_db, timer, now):
  """What is left, with the seconds in the last hour, or how long the night has been on.
  site/night-left.ts goes on from there."""
  if night_db.status == 'live':
    return length_text(timer['seconds']) if timer else _('Τώρα')
  left = max(0, int((night_db.begins_at - now).total_seconds()))
  return length_text(left) if left >= 3600 else '%02d:%02d' % divmod(left, 60)


def length_text(seconds):
  days, minutes = seconds // 86400, seconds // 60
  if days:
    return _('{n} μέρες', n=days) if days > 1 else _('1 μέρα')
  hours, minutes = divmod(minutes, 60)
  return _('{h}ω {m}λ', h=hours, m=minutes) if hours else _('{m}λ', m=minutes)


###############################################################################
# For a fan
###############################################################################
def fan_on(user_db):
  """The last thing that happened, for a fan of it. As with a night, no page breaks because of
  that."""
  try:
    last = fan.latest(user_db)
  except Exception:
    app.logger.exception('tv.header fan failed')
    return None
  if not last or here() in (last['url'].partition('#')[0], last.get('live')):
    return None
  return {
    'template': 'bit/tune_in_fan.html',
    'ref': last['ref'],
    'last': last,
    'day': i18n.format_date(date.fromisoformat(last['day']), 'tiny'),
    'ways': [Way(LAST, last['url'])],
  }


###############################################################################
# Nothing
###############################################################################
def idle():
  """The set by itself, but for a fan. hours: what the first channel is called at every hour, and
  the browser picks by the clock of whoever looks. title: the one of now in Greece, until it does.
  Whoever is only in the family has no menu, so no TV either."""
  on = {'template': None, 'ref': '', 'ways': []}
  user_db = live.me_db()
  if not user_db and family_guest():
    return on
  night = safely(next_night, user_db)
  last = None if night else fan_on(user_db)
  if last:
    return last
  channel, is_on, now = tv_guide.CHANNELS[0], tv_programme.needed().__contains__, datetime.utcnow()
  eve = safely(eve_on, user_db)
  if is_now(eve):
    title = tv_guide.BUILD_UP[0]
  else:
    title = tv_guide.zone_at(channel, slam_store.to_local(now), is_on).title
  on.update(
    template='bit/tune_in_idle.html',
    look=slam_store.look_of(current_slam()) or '',
    next=night,
    hours=tv_guide.hours(channel, is_on, _, eve),
    title=_(title),
  )
  return on


def eve_on(user_db):
  """(from when, until when) the programme is about the night that comes, for one of us."""
  return tv_build_up.eve(Watcher(user_db))


def is_now(eve):
  return bool(eve) and eve[0] <= '%sZ' % datetime.utcnow().isoformat(timespec='seconds') < eve[1]


def has_night(user_db):
  """The first channel has a poker night for them, or what leads to it."""
  return bool(poker_tv.on_now()) or is_now(safely(eve_on, user_db))


app.jinja_env.globals['header_tv'] = on_it


@app.route('/tv/header/')
def tv_header():
  """The set again, for a page that stays open: 204 while it shows the same."""
  on = on_it()
  if flask.request.args.get('tag', '') == on['tag']:
    return live.no_store(('', 204))
  return live.no_store(flask.render_template(on['template'], on=on) if on['template'] else '')
