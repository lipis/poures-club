"""The bells of Poures TV: the tap that turns one on or off (/tv/follow/, site/tv-bells.ts), what
each show says when it rings, and the job that rings them every hour. Who follows what, and for
whom it rings, is in tv_follows.py, and what a live match says in push.py.

A show rings with its news: the match that the eight o'clock news begin with, the old one that is
on at four. Each of them says here all that it has, the most important first, and a device hears
the first thing that it hasn't heard yet. The rest is on the screen, so it is old news as well
from then on. With nothing new it stays silent, however often it is on.

What it says is what the TV says to everybody (tv_programme.viewer_of()), and the one who won an
old match stays a secret here too.

The fans of the watches and of the bands (fans.py) have a bell as well, on their page. It rings in the
morning, for all that is new since the last time."""

import collections
from datetime import datetime
import logging
import zlib

import flask
import requests

import audience
import auth
import bets
import chess_club
import i18n
from i18n import gettext as _
import live_store
import match_cache
import match_point
import model
import push
import replays
import tv_desk
import tv_follows
import tv_guide

from . import fan
from . import live
from . import poker_tv
from . import tv_programme
from . import tv_shows
from . import tv_spots

from main import app

FRESH = 3  # days that a match is news for somebody who wasn't there
GAMES = 14  # and a game of chess: they come once a week
AT_ONCE = 20  # names that a page can ask for
MORNING = 10  # o'clock, when the fans hear of what is new

# line: all that they hear. mark: what tells it from every other piece of news, in any language.
# Without one that is the line itself, as it is in Greek.
News = collections.namedtuple('News', 'line mark', defaults=(None,))


###############################################################################
# What each show says
###############################################################################
def news(viewer):
  """The last match."""
  match_db = next(iter(match_cache.matches()[-1:]), None)
  if match_db and tv_spots.days_ago(viewer, match_db.date) < FRESH:
    yield News(tv_shows.story(match_db).line, match_db.key.id())


def decider(viewer):
  """What the red light is on for."""
  for point in match_point.points(viewer.sees_bets):
    names = tv_programme.names_of(point)
    line = _('{names}: ο επόμενος αγώνας μπορεί να το κρίνει', names=names)
    yield News(line, tv_programme.point_url(point))


def again(viewer, is_final=False):
  """The match that is played again today, and nothing about how it went."""
  one = replays.of_the_day(viewer.today, is_final)
  live_db = live_store.by_ref(one.ref) if one else None
  if live_db:
    names = ' – '.join(live.player_names(live_db))
    line = _('Από τον πρώτο πόντο ως τον τελευταίο. Ποιος κέρδισε, δεν το λέμε.')
    yield News('%s. %s' % (', '.join(filter(None, (names, one.cup))), line), one.ref)


def finals(viewer):
  yield from again(viewer, is_final=True)


def week(viewer):
  """How much they played, on every Sunday that they did."""
  if tv_shows.since(viewer, tv_shows.WEEK):
    shown = next(iter(tv_shows.SHOWS['week'].build(viewer))).show
    yield News('%s. %s' % (shown['head'], shown['text']), '%d-%d' % viewer.today.isocalendar()[:2])


def music(viewer):
  """The next concert, and whatever else is new on the wall of the band."""
  for one in tv_shows.on_the_wall(viewer):
    yield News(one.news)


def riding(viewer):
  for one in tv_shows.from_spot('ride', viewer):
    yield News(one.line)


def chess(viewer):
  """The match for the title, the last games and whoever has it."""
  for one in tv_shows.from_spot('title_match', viewer):
    yield News(one.line)
  known = tv_shows.players_of_chess()
  for game in chess_club.recent(list(known), 3):
    if game['date'] and tv_spots.days_ago(viewer, game['date']) < GAMES:
      names = ' – '.join(tv_shows.name_of(known[game[side]]) for side in ('white', 'black'))
      result = game['result'].replace('1/2-1/2', '½-½').replace('-', '–')
      yield News('%s %s' % (names, result), '%s %s' % (game['url'], game['date']))
  for one in tv_shows.from_spot('champion', viewer):
    yield News(one.line)


def event(viewer):
  """The trailer of the next cup: when it takes names, and when they play."""
  slam_db = tv_shows.event_on()
  for one in [*tv_shows.SHOWS['event'].build(viewer)][-1:]:
    line = '%s. %s' % (one.show['title'], one.show['soon'])
    yield News(line, '%s %s' % (slam_db.ref, slam_db.status))


# By the bells of tv_guide.py.
NEWS = {
  'news': news,
  'decider': decider,
  'replay': again,
  'classics': finals,
  'week': week,
  'music': music,
  'riding': riding,
  'chess': chess,
  'event': event,
}


def news_of(name, viewer):
  """All that a show has to say now, each with a short mark. One that somebody took out
  (tv_desk.py) isn't on."""
  if not tv_desk.is_on(tv_desk.SHOW, name):
    return []
  found = [*NEWS[name](viewer)]
  with i18n.speaking(i18n.DEFAULT):
    in_greek = [*NEWS[name](viewer)]
  marks = [str(one.mark or one.line).encode() for one in in_greek]
  return [News(one.line, '%08x' % zlib.crc32(mark)) for one, mark in zip(found, marks)]


###############################################################################
# The tap
###############################################################################
def names_in(value):
  found = value if isinstance(value, list) else []
  return [name for name in found[:AT_ONCE] if isinstance(name, str)]


@app.route('/tv/follow/', methods=['POST'])
def tv_follow():
  """{"subscription": {...}, "zone": "Europe/Athens", "on": [...], "off": [...]}: this device
  follows these, and those no more. With neither it only asks. Answers with all that it follows
  now, whether it hears of the live matches from the club, and whether it rings for anything."""
  data = flask.request.get_json(silent=True)
  device = tv_follows.read(data.get('subscription')) if isinstance(data, dict) else None
  if not device:
    flask.abort(400)
  on = [name for name in names_in(data.get('on')) if tv_follows.can_follow(name)]
  is_new = not model.TvFollower.get_by_id(device['id'])
  if on and is_new and tv_follows.is_full():
    flask.abort(503)
  user_db = live.me_db()
  follower_db = tv_follows.change(
    device,
    on,
    names_in(data.get('off')),
    lang=i18n.get_lang(),
    zone=str(data.get('zone') or '')[:60],
    seat=audience.who_asks(user_db) or '',
    user_key=user_db.key if user_db else None,
  )
  for name in FOR_FANS:
    if follower_db and name in on:
      note_news(follower_db, name)  # what is there already is no news
  rings = push.rings_for(device['endpoint'])
  if follower_db and is_new and rings == {'tv'}:
    tv_follows.ring(follower_db, hello, 'tv-hello')
  return live.no_store(
    flask.jsonify(
      follows=follower_db.follows if follower_db else [],
      club=tv_follows.hears_the_club(device['id']),
      keeps=bool(rings),
    )
  )


tv_follow.takes_outsiders = True  # see auth.outsiders_only_watch()


def hello():
  """Right after the first tap on a device that rang for nothing, so that they see that it
  works."""
  return '🔔 Poures TV', _('Έτσι θα χτυπάω.'), flask.url_for('tv_home')


def tv_bell_key():
  """For the bells: the key that a browser needs to turn one on. Never breaks a page."""
  try:
    return push.public_key()
  except Exception:
    app.logger.exception('tv.bell_key failed')
    return ''


app.jinja_env.globals['tv_bell_key'] = tv_bell_key


###############################################################################
# And every hour
###############################################################################
def is_taken(channel, user_db, now):
  """Whether they would find something else on it: a match, or the night that is on for them."""
  if channel.key != tv_guide.TENNIS:
    return False
  demo_db = live_store.demo_open()
  is_played = live_store.on_channel() or demo_db and demo_db.status == 'on'
  return bool(is_played or poker_tv.show_of(user_db, now))


def ring_for(follower_db, name, now, said, session=None):
  """A show that begins now, for a device that follows it. said: what the shows have said so far
  in this hour, so that each of them is made once. Returns whether it rang."""
  channel, zone = tv_guide.bells()[name]
  user_db = follower_db.user_key.get() if follower_db.user_key else None
  if is_taken(channel, user_db, now):
    return False
  key = name, follower_db.lang, bets.can_see(user_db)
  if key not in said:
    with push.in_lang(follower_db):
      said[key] = news_of(name, tv_programme.viewer_of(key[2], in_crew=False))
  heard = follower_db.told.get(name, [])
  fresh = next((one for one in said[key] if one.mark not in heard), None)
  if not fresh:
    return False

  def says():
    url = tv_programme.channel_url(channel)
    # A set that opens at the address of the first channel goes to the last one that was on.
    url += '?c=%s' % channel.key if not channel.address else ''
    return '📺 %s' % _(zone.title), fresh.line, url

  is_there = follower_db.seat in audience.here(audience.CHANNEL % channel.key)
  rang = not is_there and tv_follows.ring(follower_db, says, 'tv-%s' % name, session=session)
  if is_there or rang:
    tv_follows.has_heard(follower_db.key, name, [one.mark for one in said[key]])
  return rang


# What the fans hear in the morning. tag: of the notification. new(their model.Fan): all that is new.
# title(how many), lines(those): how it says it.
Bell = collections.namedtuple('Bell', 'tag new title lines')

FOR_FANS = {
  tv_follows.RECORDS: Bell(
    'fan-records',
    fan.new_records,
    lambda n: '🏅 %s' % i18n.plural(n, 'Νέο ρεκόρ', 'Νέα ρεκόρ'),
    fan.lines_of,
  ),
  tv_follows.MUSIC: Bell(
    'fan-music',
    fan.new_music,
    lambda _n: '🎸 %s' % _('Νέα από τις μπάντες'),
    fan.music_lines,
  ),
}


def mark_of(one):
  return '%08x' % zlib.crc32(one['ref'].encode())


def news_for(follower_db, name):
  """All that is new for the fan who has this device."""
  _user_db, fan_db = tv_follows.fan_of(follower_db)
  return FOR_FANS[name].new(fan_db) if fan_db else []


def note_news(follower_db, name):
  marks = [mark_of(one) for one in news_for(follower_db, name)]
  tv_follows.has_heard(follower_db.key, name, marks)


def ring_fan(follower_db, name, session=None):
  """All that is new, at once, and it leads to the first thing. Returns whether it rang."""
  if not tv_follows.rings_for(follower_db, name):
    return False
  bell, heard = FOR_FANS[name], follower_db.told.get(name, [])
  with push.in_lang(follower_db):
    fresh = [one for one in news_for(follower_db, name) if mark_of(one) not in heard]
  if not fresh:
    return False

  def says():
    return bell.title(len(fresh)), ' · '.join(bell.lines(fresh)), fresh[0]['url']

  rang = tv_follows.ring(follower_db, says, bell.tag, push.TTL, session)
  if rang:
    tv_follows.has_heard(follower_db.key, name, [mark_of(one) for one in fresh])
  return rang


def ring_all(now):
  """Everybody who follows a show that begins in this hour, by their own clock. Returns how many
  times it rang."""
  follower_dbs, rung, said = model.TvFollower.query().fetch(), 0, {}
  with requests.Session() as session:
    for follower_db in follower_dbs:
      clock = tv_follows.clock_of(follower_db, now)
      begins = tv_guide.ringing(clock) + [*FOR_FANS] * (clock.hour == MORNING)
      for name in {*begins} & {*follower_db.follows}:
        # One show that something is wrong with doesn't leave the others without theirs.
        try:
          if name in FOR_FANS:
            rung += ring_fan(follower_db, name, session)
          else:
            rung += ring_for(follower_db, name, now, said, session)
        except Exception:
          logging.exception('tv.bell failed name=%s', name)
  tv_follows.sweep(follower_dbs, now)
  return rung


@app.route('/admin/cron/tv/')
@auth.cron_required
def tv_bells_cron():
  """Every hour as it strikes (cron.yaml)."""
  logging.info('cron.tv rang=%d', ring_all(datetime.utcnow()))
  return 'cron.tv'
