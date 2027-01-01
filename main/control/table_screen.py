"""A poker night on a huge screen in its room: the big table (big_table.py), for every cash game
and every tournament.

/big/ (big_screen.py) opens it, once whoever plays there has let that screen in with their phone,
or is signed in on it. Its address has the same secret of the night as the clock of a special one
(room_screen.key_of()), and opens nothing else. A while after the night there is nothing there.

The page (poker/big_table.html) runs on the browser of an old TV, like that clock. It asks what
is new every few seconds and puts everybody in their seat by itself."""

from datetime import datetime
from datetime import timedelta
import hmac

import flask
from google.appengine.api import memcache

import big_table
from i18n import gettext as _
import model
import poker_cast
import poker_store
import poker_tour
import poker_tv as acts  # its own name would hide control/poker_tv.py (control/__init__.py)

from . import live
from . import poker_tv as channel
from . import room_screen

from main import app

FOUND = 'big-table:%s'  # memcache: which night a key opens
SOON = timedelta(hours=12)  # before it starts, and it can go on a screen
DEAL = timedelta(seconds=45)  # that "shuffle up and deal" stays on the clock (poker/room.html)
LOST = timedelta(hours=12)  # after the hour that was said nobody waits for it any more
COLORS = 10  # poker/big_table.html has one for each of them
KINDS = {'cash': 'CASH GAME', 'freezeout': 'FREEZEOUT', 'rebuy': 'REBUY TOURNAMENT'}


###############################################################################
# Which night
###############################################################################
def shows(night_db, now):
  """Whether there is something to see: it is soon, they play, or somebody has just won it."""
  if night_db.rehearsal:
    return False
  if night_db.status == 'closed':
    return bool(night_db.closed and now < night_db.closed + big_table.STAYS)
  return night_db.status == 'live' or -LOST < night_db.begins_at - now < SOON


def is_dealt(night_db, now):
  """Whether they play already, or have played. Until then a special night has its own clock."""
  if night_db.status == 'open' or not shows(night_db, now):
    return False
  return not night_db.began or now >= night_db.began + DEAL


def is_up(night_db, now):
  """Whether a screen in its room has it right now. Until a special one is dealt it has its clock,
  from when its channel begins."""
  if not night_db.special or is_dealt(night_db, now):
    return shows(night_db, now)
  return night_db.status != 'closed' and bool(channel.real(night_db, now))


def night_by(key, now):
  """The night that a key opens, or None."""
  key = str(key or '').lower()
  if len(key) != room_screen.LONG or set(key) - set(room_screen.LETTERS):
    return None
  night_id = memcache.get(FOUND % key)
  nights = [model.PokerNight.get_by_id(night_id)] if night_id else poker_store.latest()
  for night_db in nights:
    if not night_db or not shows(night_db, now):
      continue
    if hmac.compare_digest(key.encode(), room_screen.key_of(night_db).encode()):
      memcache.set(FOUND % key, night_db.key.id())
      return night_db
  return None


def night_for(user_db, now):
  """The night that they can put on a screen with their phone: one that they play in or run. One
  that is on comes first, and a demo last."""
  if not user_db or not user_db.key:
    return None
  theirs = [
    night_db
    for night_db in poker_store.latest()
    if night_db.status != 'closed' and shows(night_db, now) and way_in(user_db, night_db)
  ]

  def order(night_db):
    is_theirs = poker_store.at_table(user_db, night_db)
    return night_db.demo, night_db.status != 'live', not is_theirs, night_db.begins_at

  return min(theirs, key=order, default=None)


def played_by(user_db):
  """The night that they sit at right now: the screen that they are signed in on is in its room.
  Every screen asks again and again, so this is from memcache (poker_store.on())."""
  nights = poker_store.on() if user_db and user_db.key else []
  theirs = [db for db in nights if poker_store.at_table(user_db, db) and not db.demo]
  return max(theirs, key=lambda night_db: night_db.begins_at, default=None)


def way_in(user_db, night_db):
  """For the page of a night: how it gets on a huge screen, for whoever runs it and whoever is
  at its table, until it ends. None for the rest."""
  now, runs_it = datetime.utcnow(), poker_store.is_host(user_db, night_db)
  if night_db.status == 'closed' or not (runs_it or poker_store.at_table(user_db, night_db)):
    return None
  return {
    'key': room_screen.key_of(night_db),
    'form': live.LiveForm(),
    'is_soon': shows(night_db, now),
    'is_up': is_up(night_db, now),
    'runs_it': runs_it,
    'demo': room_screen.demo_url(night_db) if runs_it else None,
  }


###############################################################################
# What is on it
###############################################################################
def seats_of(night_db, now):
  """Everybody in their seat, as the page draws them."""
  places = {}
  if night_db.tournament:
    places = big_table.places(night_db.actions, night_db.clock, night_db.setup, now, night_db.deal)
  cast, order = channel.cast_of(night_db), [player['id'] for player in night_db.players]
  face = flask.get_template_attribute('macro/persona.html', 'face')
  stack = flask.get_template_attribute('macro/chips.html', 'stack')
  found = []
  for n, seat in enumerate(
    big_table.seats(night_db.players, night_db.actions, night_db.tournament, places)
  ):
    if seat.who not in cast:
      continue
    # The name and the face that they know from their own page (poker/persona.html).
    persona = poker_cast.BY_KEY[cast[seat.who][0]]
    found.append({
      'who': persona.key, 'name': persona.hero.name, 'face': str(face(persona)),
      'color': order.index(seat.who) % COLORS, 'table': seat.table, 'card': seat.card, 'state': seat.state, 'place': seat.place,
      'chips': str(stack(seat.chips, n)) if seat.chips else '',
    })  # fmt: skip
  return found


def news_of(night_db, cast):
  return [
    {
      'n': event.n, 'who': poker_cast.BY_KEY[cast[event.who][0]].key, 'what': event.what,
      'boom': big_table.BOOMS[event.what], 'says': big_table.WORDS[event.what],
      'at': channel.epoch(event.at),
    }
    for event in big_table.news(night_db.actions)
    if event.who in cast
  ]  # fmt: skip


def tag_of(night_db, now):
  """What of it changes with a tap, or with the clock of a tournament."""
  tag = '%s-%s' % (night_db.made, night_db.step or 0)
  if night_db.tournament:
    clock = poker_tour.normalize(night_db.clock, night_db.setup, now)
    tag += '-%d%s' % (clock['level'], 'b' if clock['break'] else '')
  return tag


def state_of(night_db, now):
  """All that the page goes by. Every time is in milliseconds, as a browser counts."""
  is_tour, cast = night_db.tournament, channel.cast_of(night_db)
  events = acts.events(night_db.actions)
  winner = None
  if night_db.status != 'open':
    winner = big_table.winner(night_db.players, night_db.actions, is_tour, night_db.deal)
  level = None
  if is_tour:
    level = big_table.level(
      night_db.clock, night_db.setup, night_db.actions, now, night_db.payouts, night_db.deal
    )
  return {
    'tag': tag_of(night_db, now),
    'now': channel.epoch(now),
    'zone': int(poker_store.to_local(now).utcoffset().total_seconds() * 1000),
    'status': night_db.status,
    'title': poker_store.name_text(night_db).upper() or ('' if events else KINDS[night_db.kind]),
    'starts': channel.epoch(night_db.begins_at),
    'began': channel.epoch(events[0].at) if events else None,
    'seats': seats_of(night_db, now),
    'news': news_of(night_db, cast),
    'again': sum(event.what in (acts.MORE, acts.AGAIN) for event in events),
    'level': level,
    'winner': poker_cast.BY_KEY[cast[winner][0]].key if winner in cast else None,
    'over': night_db.status == 'closed' or bool(is_tour and winner),
  }


@app.route('/room/<key>/table/')
def big_table_page(key):
  now = datetime.utcnow()
  night_db = night_by(key, now) or flask.abort(404)
  return room_screen.sealed(
    flask.render_template(
      'poker/big_table.html',
      key=room_screen.key_of(night_db),
      state=state_of(night_db, now),
      is_demo=night_db.demo,
    )
  )


@app.route('/room/<key>/table/now/')
def big_table_now(key):
  """?tag: what the page has already. Without anything new there is no answer to read."""
  now = datetime.utcnow()
  night_db = night_by(key, now) or flask.abort(404)
  if flask.request.args.get('tag') == tag_of(night_db, now):
    return room_screen.sealed(flask.Response(status=204))
  return room_screen.sealed(flask.jsonify(state_of(night_db, now)))


def called(night_db):
  """What the remote calls it."""
  return poker_store.name_text(night_db) or _('Βραδιά πόκερ')
