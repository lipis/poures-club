"""The numbers of Poures TV (tv_ratings.py) on a page: how much it was watched today, by day and by
hour, and which channel, show and ad had the most in front of them.

A screen that has the TV on tells what was on it, once a minute (/tv/watched/). It has no name and
no cookie in it, and a visitor without either counts as much as one of us.

tv_ratings() is one section with all of it, for the page of whoever makes the programme. The admins
have it too, under everything of ours that somebody is watching right now (/admin/tv/)."""

import flask

import audience
import tv_guide
import tv_ratings

from . import live
from .tv_shows import SHOWS
from .tv_spots import KINDS

from main import app

MOST_TAPS = 50  # of one ad, in one go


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
