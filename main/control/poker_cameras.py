"""The screens in the back room of the Poker club (control/poker_office.py), for whoever has the
place and the admins: the wall of a unit that fights tilt, as 24 would have filmed it (Lipis,
2026-12-30). Several pictures at once, a clock that never stops, and all of it is real:

- over the table, whoever comes to the next night, or sits there now
- at the door, how many are in and how many haven't said
- at the till, what went through the tables this year
- on the street, whoever hasn't sat with us for the longest
- and one by one, how close each of them is to mash (tilt.py), from whatever they lost lately

Everybody else gets "not found", as if there were no such room. It shows no more than its
visitor could find on the other pages: a night by invitation only is there only for whoever has
a place in it (poker_store.upcoming_for())."""

from collections import namedtuple
from datetime import datetime
from urllib.parse import quote

import flask

import chess_club
import clubs
import i18n
import match_cache
import poker
import poker_persona
import poker_stats
import poker_store
import poker_tour
import tilt

from main import app
from .history import player_name
from .history import viewer
from .poker_office import can_hang
from .poker_office import owner_or_404

TABLE = 8  # how many the camera over the table can see
AWAY = 30  # days before anybody is missed
# What the owner writes to whoever should come. Somebody may be listening.
CODE = 'Ήρθαν φρέσκες πατάτες. Περνάς;'

# One of them on the wall. inside: whether they come to the next night. call: a chat with them
# that starts with the CODE in their language, '' for whoever watches and for no number. away:
# how many days since their last night, None when they had none.
File = namedtuple('File', 'player report inside call away')


@app.route('/clubs/poker/office/cameras/')
def poker_cameras():
  owner_db, me = owner_or_404(), viewer()
  if not can_hang(me, owner_db):
    flask.abort(404)
  nights = poker_store.played()
  among = poker_persona.players(nights)
  night_db = next(iter(poker_store.upcoming_for(me)), None)
  coming = {p['user'] for p in night_db.players or [] if p['user']} if night_db else set()
  files = files_of([one for one in among if is_in(one)], nights, coming, me)
  gone = [one for one in files if one.away and one.away >= AWAY and not one.inside]
  return flask.render_template(
    'poker/cameras.html',
    html_class='clubs-page',
    title='Οι κάμερες',
    night=night_db,
    table=sorted(among, key=lambda one: one.user.key.id() not in coming)[:TABLE],
    coming=[one for one in among if one.user.key.id() in coming],
    guests=len([p for p in night_db.players or [] if not p['user']]) if night_db else 0,
    silent=silent(night_db, files),
    live=live(night_db) if night_db and night_db.status == 'live' else None,
    till=till(nights),
    missing=max(gone, key=lambda one: one.away, default=None),
    files=files,
    tip=tip(files),
    before=before(nights, among),
    poker_when=poker_store.when_text,
    poker_name=poker_store.name_text,
    poker_day=poker_store.day_text,
    hour=hour_of(night_db),
    clubs_of={key: (icon, name) for key, icon, name in clubs.CLUBS},
  )


def hour_of(night_db):
  """When the next night starts, as they say it at the top of every episode. The hour of the
  first night of the year while there is none."""
  local = poker_store.to_local(night_db.starts_at) if night_db else None
  hour, minute = (local.hour, local.minute) if local else (poker_store.NEW_YEAR_HOUR, 0)
  if i18n.get_lang() == 'en':
    return '%d:%02d %s' % (hour % 12 or 12, minute, 'A.M.' if hour < 12 else 'P.M.')
  return '%d:%02d' % (hour, minute)


def is_in(player):
  return player.user.active and clubs.POKER in player.user.club_tags_keys()


###############################################################################
# One by one
###############################################################################
def files_of(among, nights, coming, me):
  """The Files of these players, whoever is closest to mash first."""
  today = poker_store.to_local(datetime.utcnow()).date()
  played = results(among, nights)
  sat = {}  # {member id: the day of their last night}
  for night_db in nights:
    for player in poker_stats.summary(night_db)['players']:
      sat[player['user']] = day_of(night_db)
  files = []
  for one in among:
    user_id = one.user.key.id()
    away = (today - sat[user_id]).days if user_id in sat else None
    call = '' if one.user.key == me.key else call_of(one.user, me)
    report = tilt.report(played[user_id], today)
    files.append(File(one, report, user_id in coming, call, away))
  return sorted(files, key=lambda one: tilt.order(one.report))


def day_of(night_db):
  return poker_store.to_local(night_db.starts_at).date()


def results(among, nights):
  """{member id: [tilt.Played]}: their matches, their chess games with each other and the
  nights they had money on the table."""
  played = {one.user.key.id(): [] for one in among}
  for day, winner, loser, sets, lost, *_elo in match_cache.rows():
    for key, won in ((winner, True), (loser, False)):
      if key.id() in played:
        result = won if sets != lost else None
        played[key.id()].append(tilt.Played(day, clubs.TENNIS, result))
  names = {handle.lower(): db for handle, _name, db in chess_club.handles([p.user for p in among])}
  for name, games in chess_club.results(names).items():
    played[names[name].key.id()] += [tilt.Played(day, clubs.CHESS, won) for day, won in games]
  for night_db in nights:
    buys = buys_of(night_db)
    money = poker_stats.money_of(night_db)
    for player in night_db.players or []:
      if player['user'] in played and player['id'] in money:
        put, took = money[player['id']]
        won = None if put == took else took > put
        one = tilt.Played(day_of(night_db), clubs.POKER, won, buys[player['id']])
        played[player['user']].append(one)
  return played


def buys_of(night_db):
  """{player id: how many times they paid to sit down}."""
  if night_db.tournament:
    lines = poker_tour.replay(night_db.actions)[1]
    return {player_id: line['entries'] for player_id, line in lines.items()}
  lines = poker.ledger(night_db.players, night_db.actions)
  return {player_id: line['buys'] for player_id, line in lines.items()}


def call_of(user_db, me):
  if not me.sees_phone_of(user_db) or not user_db.whatsapp_url():
    return ''
  with i18n.speaking(user_db.lang):
    return '%s?text=%s' % (user_db.whatsapp_url(), quote(i18n.gettext(CODE)))


def tip(files):
  """The File that the analyst talks about: whoever is boiling and hasn't said that they come,
  or else whoever wins everything. None on a quiet day."""
  angry = [f for f in files if f.report.state in (tilt.MASH, tilt.BOILING) and not f.inside]
  hot = [f for f in files if f.report.state == tilt.HOT]
  return next(iter(angry + hot), None)


###############################################################################
# All together
###############################################################################
def silent(night_db, files):
  """Whoever may still say that they come. A night by invitation only has its own list."""
  if not night_db or night_db.private or night_db.status != 'open':
    return []
  return [one for one in files if not one.inside]


def live(night_db):
  """What is on the table right now: {'in': how many play, 'pot': cents}."""
  if night_db.tournament:
    lines = poker_tour.replay(night_db.actions)[1].values()
    playing = len([1 for line in lines if line['playing']])
  else:
    playing = len(poker.playing(night_db.actions))
  return {'in': playing, 'pot': night_db.pot}


def till(nights):
  """The year of the tables in numbers, None before the first night."""
  if not nights:
    return None
  year = poker_store.table_year(nights)
  these = [night_db for night_db in nights if poker_store.year_of(night_db) == year]
  pots = [poker_stats.summary(night_db)['pot'] for night_db in these]
  return {
    'year': year,
    'nights': len(these),
    'seconds': sum(poker_stats.seconds(night_db) for night_db in these),
    'money': sum(pots),
    'biggest': max(pots),
  }


def before(nights, among):
  """What happened in the last episode: the last night, with whoever took the most from it and
  whoever left the most there, as (their Player or None for a guest, name, cents)."""
  if not nights:
    return None
  night_db = nights[-1]
  players = {one.user.key.id(): one for one in among}
  users = {user_id: one.user for user_id, one in players.items()}
  money = poker_stats.money_of(night_db)
  rows = [
    (players.get(p['user']), player_name(p, users), money[p['id']][1] - money[p['id']][0])
    for p in night_db.players or []
    if p['id'] in money
  ]
  rows.sort(key=lambda row: -row[2])
  return {
    'night': night_db,
    'best': rows[0] if rows and rows[0][2] > 0 else None,
    'worst': rows[-1] if rows and rows[-1][2] < 0 else None,
    'pot': poker_stats.summary(night_db)['pot'],
    'players': len(rows),
    'seconds': poker_stats.seconds(night_db),
  }
