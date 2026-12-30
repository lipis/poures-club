"""Poures TV, the channel of the crew: poures.club/tv is always on. When somebody plays it
shows their match, as live.py draws it, and the rest of the time its own programme: the
news of all the clubs, dressed up as ads. Which ads, for whom and why is in tv_spots.py.

The same ads run in a small window next to every live match, and with nobody in the
umpire's chair, when the score takes its time, they share the screen with it. A page asks
for a handful of them (/tv/spots/) and site/tv.ts puts them on, one after the other. The
page of the channel also asks which match is on (/tv/now/), and turns to it by itself.

Under the screen is what used to be the page of the live matches: opening one, the others
that are on, the fans and the matches before.
"""

from datetime import datetime

import flask
from google.appengine.ext import ndb
import markupsafe

from i18n import gettext as _
import live_stage
import live_store

from . import live
from . import poker_tv
from . import tv_spots

from main import app


def on_air():
  """The match on the channel: the one with the most people in the stand, or the demo that
  this browser has started. When nobody plays the last one stays on for a little longer,
  with its winner and the confetti, and then it is None."""
  live_dbs = live_store.on()
  if not live_dbs:
    return live.my_demo(encore=True) or live_store.just_ended(datetime.utcnow())
  return max(live_dbs, key=lambda live_db: len(live_store.here(live_db)))


@app.route('/tv/')
def tv_home():
  user_db, now = live.me_db(), datetime.utcnow()
  night = poker_tv.on_now()
  if night:
    try:
      return poker_tv.page(night, user_db)
    except Exception:
      # Whatever is wrong with it, the channel is always on.
      app.logger.exception('poker_tv.page failed')
  live_db = on_air()
  # The header has no need to say what the page shows already (live.seen_here).
  flask.g.on_air = live_db.ref if live_db else ''
  viewer = tv_spots.viewer_now(live_db)
  spots = tv_spots.spots(viewer)
  runs = live_store.runs_club(user_db)
  fan_dbs = live_store.fans() if runs else []
  keys = [fan_db.user_key for fan_db in fan_dbs if fan_db.user_key]
  others = [db for db in live_store.on() if not live_db or db.key != live_db.key]
  return flask.render_template(
    'tv/home.html',
    html_class='tv-page live-page' if live_db else 'tv-page',
    title='Poures TV',
    og_image=flask.url_for('og_tv'),
    description=_(
      'Το κανάλι της παρέας. Αγώνες ζωντανά, και στα διαλείμματα τα νέα όλων των clubs.'
    ),
    live_db=live_db,
    part=markupsafe.Markup(live.part(live_db, user_db, now, place='tv')) if live_db else None,
    is_keeping=live_db and live.keeps_from_the_start(user_db, live_db),
    stage=live_stage,
    spots=spots,
    headlines=tv_spots.headlines(spots),
    shows=[dict(live.show(db, now), viewers=len(live_store.here(db))) for db in others],
    older=[
      dict(live.show(db, now), crowd=live_store.crowd(db))
      for db in live_store.finished()
      if not live_db or db.key != live_db.key
    ],
    can_open=live_store.is_member(user_db),
    demo_db=live_store.demo() if runs else None,
    runs=runs,
    fans=fan_dbs,
    fan_users={db.key: db for db in ndb.get_multi(keys) if db},
    fan_count=len(fan_dbs) if runs else live_store.fan_count(),
    my_fan=live.ticket_of(user_db),
    me_db=user_db,
    form=live.LiveForm(),
  )


@app.route('/tv/now/')
def tv_now():
  """What is on the channel, for a page that stays open: the ref of a match, a poker night
  for whoever may see it, or nothing."""
  live_db = None if poker_tv.on_now() else on_air()
  response = live.no_store(poker_tv.HERE if poker_tv.on_now() else live_db.ref if live_db else '')
  response.headers['Content-Type'] = 'text/plain; charset=utf-8'
  return response


@app.route('/tv/spots/')
def tv_more():
  """A handful of ads for whoever is watching. live: the match on their screen."""
  live_db = live_store.by_ref(flask.request.args.get('live') or '')
  spots = tv_spots.spots(tv_spots.viewer_now(live_db))
  return live.no_store(flask.render_template('tv/spots.html', spots=spots))
