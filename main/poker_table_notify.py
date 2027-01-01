"""What the phones at a poker table say while it is played: somebody has bought in again,
topped up, taken the add-on or left. In a cash game and in a tournament, on any night with
money on the table, a special one too.

- It is for whoever still has money in the game. Who has left it, and who only looks, hears
  nothing, and neither does the one it is about, or whoever tapped it for them.
- The first buy-in of each is no news: that is how every night starts.
- A tap can be taken back for poker.UNDO_SECONDS, so nobody hears of it before that, and a
  slip is never said. Who is still in is asked then too.
- It says the amount, as their page does (poker_store.sees_money()), and never which night it
  is, as a phone on the table is there for everybody to read.
- A rehearsal and the demo tell nobody, and neither does a night that was opened again to
  put a mistake right.

Nothing is kept: the news is in the actions of the night. Phone notifications only (push.py),
in deferred tasks."""

from datetime import datetime

import flask
from google.appengine.ext import deferred

import club_notify
import i18n
import poker
import poker_notify
import poker_store
import poker_tour
import push

WAIT = poker.UNDO_SECONDS + 5  # seconds after the tap, as no two clocks agree
TTL = 15 * 60  # seconds: for a phone that was off, the page of the night says it better
# What money in is called, the same in every language. Whoever has been in before and buys in
# again does a rebuy, also in a cash game.
MONEY_IN = {
  poker.BUY_IN: 'rebuy',
  poker.TOP_UP: 'top up',
  poker_tour.REBUY: 'rebuy',
  poker_tour.ADDON: 'add-on',
}


def queue(night_db, numbers):
  """Call after a tap with money in it. numbers: of the actions that it made."""
  if numbers and tells(night_db):
    deferred.defer(send, night_db.key, numbers, _countdown=WAIT)


def tells(night_db):
  """Whether its table hears anything."""
  quiet = night_db.demo or night_db.rehearsal or night_db.seconds is not None
  return night_db.status == 'live' and not quiet


def still_in(night_db):
  """The ids of the players with money in the game, none once it is over."""
  if not poker_store.is_played(night_db):
    return []
  who = poker_tour.still_in if night_db.tournament else poker.playing
  return who(night_db.actions)


def news(night_db, numbers):
  """The actions of one tap that still count, if they are any news."""
  live = poker.live(night_db.actions)
  found = [action for action in live if action['n'] in numbers]
  before = {action['player'] for action in live if action['n'] < min(numbers)}
  return [action for action in found if action['player'] in before]


def takes(night_db, action, now):
  """The cents that somebody has left with. In a tournament that is the prize of their place,
  once nobody can come in any more: None while that can still change."""
  if not night_db.tournament:
    return action['cents']
  clock = poker_tour.normalize(night_db.clock, night_db.setup, now)
  if poker_tour.late_open(clock, night_db.setup):
    return None
  return poker_tour.prizes(night_db.pot, night_db.actions, night_db.payouts).get(action['player'])


def text(night_db, actions, name, now):
  """(title, body), in the language of the moment."""
  _ = i18n.gettext
  last = actions[-1]
  if last['kind'] in MONEY_IN:
    what = ' + '.join(
      MONEY_IN[action['kind']] + (' ×2' if action.get('times') == 2 else '') for action in actions
    )
    cents = sum(action['cents'] for action in actions)
    title = '%s: %s %s' % (name, what, i18n.format_euros(cents))
  else:
    cents = takes(night_db, last, now)
    if cents or not night_db.tournament:
      title = _('{name} φεύγει με {money}', name=name, money=i18n.format_euros(cents))
    else:
      title = _('{name} βγήκε', name=name)
  left = _('Παίζουν: {n}', n=len(still_in(night_db)))
  return title, 'Pot: %s · %s' % (i18n.format_euros(night_db.pot), left)


def send(night_key, numbers, now=None):
  """Returns how many heard."""
  club_notify.ensure_config()
  now = now or datetime.utcnow()
  night_db = night_key.get(use_cache=False)
  actions = news(night_db, numbers) if night_db and tells(night_db) else []
  if not actions:
    return 0
  who, by = actions[-1]['player'], actions[-1]['by']
  player = poker.find(night_db.players, who)
  people = poker_store.user_dbs(night_db)
  their_db = people.get(player['user'])
  name = (their_db.nickname or their_db.name) if their_db else player['name']
  # A newer one about the same player takes the place of the last one.
  tag = 'poker-table-%s-%s' % (night_db.ref, who)
  heard = 0
  for player_id in still_in(night_db):
    user_db = people.get(poker.find(night_db.players, player_id)['user'])
    if not user_db or player_id in (who, by):
      continue
    with push.in_lang(user_db):
      title, body = text(night_db, actions, name, now)
      if night_db.secret:
        url = poker_notify.link(night_db, night=1)
      else:
        url = flask.url_for('poker_night', ref=night_db.ref)
    heard += bool(push.send(user_db, title, body, url, tag=tag, ttl=TTL, again=True))
  return heard
