"""The numbers of Poures TV (tv_ratings.py) on a page: who watches right now, and how much it was
watched by day, by hour, by channel, by show and by ad.

A screen that has the TV on tells what was on it, once a minute (/tv/watched/): which channels,
shows and ads, for how many seconds, and nothing about whoever watches. A visitor counts as much
as one of us.

tv_ratings() is one section with all of it, for the page of whoever makes the programme. The admins
have the same one (/admin/tv/), and who watches right now is on their first page too. They see any
sort of TV there, so the championship of chess as well, for as long as it is on. What is only for
some of us is in none of these numbers, so there is not even a gap where it was: an admin who may
watch it has it in a line of its own."""

from collections import namedtuple

import flask
import markupsafe

import audience
import auth
import i18n
from i18n import format_date
from i18n import gettext as _
from i18n import plural
import live_store
import slam_store
import tv_guide
import tv_ratings

from . import live
from . import poker_tv
from . import tv_programme
from .chess_tour import championship_now
from .tv_shows import SHOWS
from .tv_spots import KINDS

from main import app

MOST_TAPS = 50  # of one ad, in one go
DAYS = 2 * tv_ratings.WEEK  # one next to the other, and the last seven against the ones before
TOP = 6  # of the shows and of the ads: as many as the channels, next to them

# Who watches one thing now. key: of its channel, for its colours. sign: its number, or an icon of
# Bootstrap Icons. note: who plays on it.
Line = namedtuple('Line', 'key sign name note url count')
# part: how long it is, of 1. label: under it, or nothing. words: of its tooltip, the first one is
# what it is about. value: over it, for the ones that matter.
Bar = namedtuple('Bar', 'part label words value is_now', defaults=('', False))
# sign: as in Line. note: small, after the name.
Rank = namedtuple('Rank', 'key sign name note part value row')


###############################################################################
# What a screen tells
###############################################################################
def known(in_crew):
  """The names of all that can be on the screen of somebody (site/tv-tally.ts)."""
  shows = [name for name, show in SHOWS.items() if in_crew or not show.is_closed]
  return {
    tv_ratings.ALL,
    *(tv_ratings.CHANNEL + ':' + channel.key for channel in tv_guide.channels_for(in_crew)),
    *(tv_ratings.SHOW + ':' + name for name in (*shows, tv_ratings.LIVE)),
    *(tv_ratings.SPOT + ':' + kind.name for kind in KINDS),
  }


def is_count(value, most):
  return type(value) is int and 0 <= value <= most


def is_tapped(value):
  return (
    isinstance(value, list) and len(value) == 2 and all(is_count(one, MOST_TAPS) for one in value)
  )


@app.route('/tv/watched/', methods=['POST'])
def tv_watched():
  """What was on a screen since it last said so: {'watched': {name: seconds}, 'new': [the names
  that it had on for the first time today], 'taps': {ad: [opened, skipped]}}. It is no form, so
  no other site can send one, and whatever can't be is left out."""
  told, user_db = flask.request.get_json(silent=True), live.me_db()
  try:
    watched, new, taps = (told[name].copy() for name in ('watched', 'new', 'taps'))
    names = known(bool(user_db and user_db.in_crew))
    seconds = {
      name: count
      for name, count in watched.items()
      if name in names and is_count(count, tv_ratings.LONGEST)
    }
    fresh = {name for name in new if name in seconds}
    taps = {
      kind: tuple(counts)
      for kind, counts in taps.items()
      if tv_ratings.SPOT + ':' + kind in names and is_tapped(counts)
    }
  except AttributeError, KeyError, TypeError:
    flask.abort(400)
  if not audience.is_robot() and (seconds or taps):
    viewer = audience.who_asks(user_db) if user_db else None
    tv_ratings.add(seconds, fresh, taps, viewer, len(audience.everybody()))
  return live.no_store(('', 204))


tv_watched.takes_outsiders = True  # see auth.outsiders_only_watch()


def tally_of(live_db=None):
  """Where a screen tells it. live_db: the match that is on it. A demo counts for nothing, and
  the two who play are on the court and not in front of a TV."""
  user_db = live.me_db()
  if live_db and (live_db.demo or (user_db and user_db.key in live_db.player_keys)):
    return ''
  return flask.url_for('tv_watched')


app.jinja_env.globals['tally_of'] = tally_of


###############################################################################
# Who watches now
###############################################################################
def in_crew():
  user_db = live.me_db()
  return bool(user_db and user_db.in_crew)


def names_of(live_db):
  return ' – '.join(live.player_names(live_db))


def lines_now(channels):
  """[Line]: these channels, with the match that is on the first one, and every other match."""
  shown_db = live_store.on_channel()
  counts = audience.counts([audience.CHANNEL % channel.key for channel in channels])
  lines = []
  for channel in channels:
    count, note = counts[audience.CHANNEL % channel.key], ''
    if shown_db and channel.key == tv_guide.TENNIS:
      count, note = len(audience.of_match(shown_db)), names_of(shown_db)
    number, url = tv_guide.number_of(channel), tv_programme.channel_url(channel)
    lines.append(Line(channel.key, number, _(channel.name), note, url, count))
  for live_db in live_store.on():
    if live_db.key != shown_db.key:
      count = len(audience.of_match(live_db))
      lines.append(Line('', 'broadcast', names_of(live_db), '', live.live_url(live_db), count))
  return lines


def elsewhere_now():
  """[(Line, who watches it)]: what else is live, and is on no channel of its own."""
  found, chess, night = [], championship_now(), poker_tv.on_now()
  if chess:
    (url, seen), icon = chess, SHOWS['champion'].icon
    found.append((Line('', icon, 'World Championship', 'chess', url, len(seen)), seen))
  if night and not night.demo:
    seen, url = {'u%s' % user_id for user_id in poker_tv.here(night)}, flask.url_for('tv_home')
    found.append((Line('', 'suit-spade-fill', 'Poker night', '', url, len(seen)), seen))
  return found


def now_part(is_admin=False):
  """Who watches right now, as HTML (tv/watching.html): how many in all, and what for the admins.
  A channel that somebody can't see is not in their number either."""
  channels = tv_guide.channels_for(in_crew())
  lines, here = lines_now(channels) if is_admin else [], audience.everybody(channels)
  for line, seen in elsewhere_now() if is_admin else ():
    lines.append(line)
    here |= seen
  most = max([1, *(line.count for line in lines)])
  return markupsafe.Markup(
    flask.render_template('tv/watching.html', lines=lines, most=most, total=len(here))
  )


@app.route('/tv/watching/')
def tv_watching():
  """That again, for a page that stays open (site/tv-watching.ts)."""
  return live.no_store(now_part())


@app.route('/admin/tv/watching/')
@auth.admin_required
def admin_tv_watching():
  with i18n.speaking('en'):
    return live.no_store(now_part(is_admin=True))


###############################################################################
# How much it was watched
###############################################################################
def length_text(seconds):
  """To the minute, and to the hour when there are many."""
  minutes = round(seconds / 60) or int(seconds > 0)
  hours, rest = divmod(minutes, 60)
  if hours >= 10:
    return _('{h}ω', h=i18n.format_number(round(minutes / 60)))
  return _('{h}ω {m}λ', h=hours, m=rest) if hours else _('{m}λ', m=rest)


def people_text(count):
  return '%s %s' % (i18n.format_number(count), plural(count, 'θεατής', 'θεατές'))


def time_text(when):
  return slam_store.to_local(when).strftime('%H:%M')


def by_day(days):
  """[Bar], today the last one. The best day has its number on it, and so does today."""
  most = max(day_db.people for _date, day_db in days)
  best = next(date for date, day_db in days if day_db.people == most)
  today, bars = days[-1][0], []
  for date, day_db in days:
    words = [format_date(date, 'weekday'), people_text(day_db.people)]
    if day_db.people:
      words += [length_text(day_db.seconds), _('έως {n} μαζί', n=day_db.peak)]
    value = i18n.format_number(day_db.people) if date in (best, today) else ''
    bars.append(Bar(day_db.people / most, str(date.day), words, value, date == today))
  return bars


def by_hour(seconds):
  """[Bar], from midnight to midnight."""
  most = max(seconds)
  return [
    Bar(
      count / most,
      str(hour) if hour % 6 == 0 else '',
      ['%02d:00' % hour, length_text(count) if count else '–'],
    )
    for hour, count in enumerate(seconds)
  ]


def by_channel(day_dbs):
  """[Rank]: what part of all the time each channel had."""
  known = {channel.key: channel for channel in tv_guide.channels_for(in_crew())}
  rows = [row for row in tv_ratings.rows(day_dbs, tv_ratings.CHANNEL) if row.name in known]
  total = sum(row.seconds for row in rows)
  found = []
  for row in sorted(rows, key=lambda row: -row.seconds):
    channel, part = known[row.name], row.seconds / total if total else 0
    note, value = length_text(row.seconds), '%.0f%%' % (100 * part)
    number = tv_guide.number_of(channel)
    found.append(Rank(row.name, number, _(channel.name), note, part, value, row))
  return found


def best_shows(day_dbs):
  """[Rank]: the ones with the most viewers. A live match is one of them."""
  named = {
    name: (show.icon, _(show.title), '')
    for name, show in SHOWS.items()
    if in_crew() or not show.is_closed
  }
  named[tv_ratings.LIVE] = ('broadcast', _('Ζωντανός αγώνας'), '')
  return best(tv_ratings.rows(day_dbs, tv_ratings.SHOW), named)


def best_spots(day_dbs):
  """The same for the ads. What somebody knows one by is the name on it."""
  named = {kind.name: ('', kind.sign, _(kind.title)) for kind in KINDS}
  return best(tv_ratings.rows(day_dbs, tv_ratings.SPOT), named)


def best(rows, named):
  rows = [row for row in rows if row.name in named and row.people][:TOP]
  return [
    Rank('', *named[row.name], row.people / rows[0].people, i18n.format_number(row.people), row)
    for row in rows
  ]


def watched():
  """What the section says of how much it was watched, or nothing before the first viewer."""
  days = tv_ratings.days(DAYS)
  day_dbs = [day_db for _date, day_db in days]
  week, before = day_dbs[-tv_ratings.WEEK :], day_dbs[: -tv_ratings.WEEK]
  seconds, record_db = tv_ratings.hours(week), tv_ratings.record()
  if not record_db or not any(seconds):
    return {}
  return dict(
    today=day_dbs[-1],
    yesterday=day_dbs[-2],
    week=sum(day_db.people for day_db in week),
    before=sum(day_db.people for day_db in before),
    seconds=sum(seconds),
    record_db=record_db,
    record_day=slam_store.local_date(record_db.peak_at),
    # A day next to nothing is no picture.
    days=by_day(days) if sum(1 for day_db in day_dbs if day_db.people) > 1 else [],
    hours=by_hour(seconds),
    prime='%02d:00' % seconds.index(max(seconds)),
    channels=by_channel(week),
    shows=best_shows(week),
    spots=best_spots(week),
    length=length_text,
    clock=time_text,
  )


def ratings(is_admin=False):
  """The section with all of it, as HTML. Who watches now is on top, and asks again by itself."""
  return markupsafe.Markup(
    flask.render_template(
      'tv/ratings.html',
      is_admin=is_admin,
      now=now_part(is_admin),
      again=flask.url_for('admin_tv_watching' if is_admin else 'tv_watching'),
      **watched(),
    )
  )


app.jinja_env.globals['tv_ratings'] = ratings


@app.route('/admin/tv/')
@auth.admin_required
def admin_tv():
  with i18n.speaking('en'):
    numbers = ratings(is_admin=True)
  return flask.render_template(
    'admin/admin_tv.html',
    title='Poures TV',
    html_class='admin-tv',
    back_url_for='admin',
    numbers=numbers,
  )


@app.template_global()
def admin_watching():
  """Who watches right now, for the first page of the admins."""
  with i18n.speaking('en'):
    return now_part(is_admin=True)
