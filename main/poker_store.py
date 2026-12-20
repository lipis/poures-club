"""Poker nights in the datastore: finding them, who may see and do what, and
changing one safely while every phone at the table taps at once. The rules
are in poker.py, the pages in control/poker.py.

Who is who on a night:
- Poker members (and admins) see the nights that are coming or on, and any
  of them can set one up and host it. The club's owner and the admins act
  as host on every night.
- Whoever has the table's link (or scanned its QR code) sees that night and
  can sit down: a member of the site, or a guest with no account.
- Everyone sees a closed night (who played); the money of a closed night
  only its players, the people with its link and the Poker members who are
  no longer Prospects (plan, point 12).
- A demo night is the admins' alone: its address is its secret link, it
  tells nobody and never counts."""

import logging
from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import clubs
import config
import i18n
import model
import poker
import poker_tour
import push
import slam_store
import util

LIST = 50  # how many nights the lists look at
KIND_NAMES = {'cash': 'cash game', 'freezeout': 'freezeout', 'rebuy': 'rebuy tournament'}
SESSION = 'poker'  # flask.session[SESSION]: {night id: {'key': True, 'me': player id}}


def to_local(value):
  return slam_store.to_local(value)


def to_utc(value):
  return slam_store.to_utc(value)


###############################################################################
# Finding nights
###############################################################################
def recent():
  """The newest nights first, demos left out."""
  query = model.PokerNight.query().order(-model.PokerNight.starts_at)
  return [night_db for night_db in query.fetch(LIST) if not night_db.demo]


def upcoming(now=None):
  """Nights coming or on: open or live, the soonest first."""
  return sorted(
    [night_db for night_db in recent() if night_db.status != 'closed'],
    key=lambda night_db: night_db.starts_at,
  )


def finished():
  return [night_db for night_db in recent() if night_db.status == 'closed']


def demo():
  """The one demo night, if there is one."""
  return model.PokerNight.query(model.PokerNight.demo == True).get()  # noqa: E712


def last_of_kind(kind):
  """A new night starts from the settings of the last night of its kind."""
  for night_db in recent():
    if night_db.kind == kind:
      return night_db
  return None


def by_ref(ref):
  """A night from its address: the id of a real one or the token of the demo."""
  ref = ref or ''
  if ref.isdigit():
    night_db = model.PokerNight.get_by_id(int(ref))
    return night_db if night_db and not night_db.demo else None
  if ref.startswith('demo-') and len(ref) > 5:
    night_db = model.PokerNight.query(model.PokerNight.token == ref[5:]).get()
    return night_db if night_db and night_db.demo else None
  return None


###############################################################################
# Who may see and do what
###############################################################################
def is_member(user_db):
  """An active member of the Poker club, or an admin."""
  return bool(
    user_db
    and user_db.key
    and user_db.active
    and (user_db.admin or clubs.POKER in user_db.club_tags_keys())
  )


def sees_money_page(user_db):
  """The money tables of the Poker page: Poker members who are no longer
  Prospects, and admins (plan, point 12)."""
  return is_member(user_db) and (user_db.admin or not user_db.prospect)


def can_host(user_db):
  """Any Poker member can set a night up and host it."""
  return is_member(user_db)


def is_host(user_db, night_db):
  """The night's host, the club's owner and the admins."""
  if not user_db or not user_db.key or not user_db.active:
    return False
  if night_db.demo:
    return bool(user_db.admin)
  return bool(
    user_db.admin or night_db.user_key == user_db.key or clubs.POKER in (user_db.owns or [])
  )


def remember(night_db):
  """This browser holds the table's link from now on."""
  seen = dict(flask.session.get(SESSION) or {})
  entry = dict(seen.get(str(night_db.key.id())) or {})
  entry['key'] = True
  seen[str(night_db.key.id())] = entry
  # The newest few nights are enough.
  flask.session[SESSION] = dict(list(seen.items())[-10:])


def has_link(night_db):
  if night_db.demo:
    return True  # the demo's address is its link
  entry = (flask.session.get(SESSION) or {}).get(str(night_db.key.id())) or {}
  return bool(entry.get('key'))


def can_view(user_db, night_db):
  if night_db.demo:
    return True
  if night_db.status == 'closed':
    return True
  return is_member(user_db) or has_link(night_db)


def at_table(user_db, night_db):
  """A member of the site who is one of the night's players."""
  return bool(
    user_db and user_db.key and poker.find(night_db.players, poker.member_id(user_db.key.id()))
  )


def sees_money(user_db, night_db):
  """While a night is on, everyone who sees it sees the money: it is on the
  table. A closed night's money shows to its players, the people with its
  link, admins and the Poker members who are no longer Prospects."""
  if night_db.status != 'closed' or night_db.demo:
    return can_view(user_db, night_db)
  if has_link(night_db) or at_table(user_db, night_db):
    return True
  return sees_money_page(user_db)


def guest_me(night_db):
  """The guest this browser said it is, on this night."""
  entry = (flask.session.get(SESSION) or {}).get(str(night_db.key.id())) or {}
  player = poker.find(night_db.players, entry.get('me'))
  return player if player and not player['user'] else None


def set_guest_me(night_db, player_id):
  seen = dict(flask.session.get(SESSION) or {})
  entry = dict(seen.get(str(night_db.key.id())) or {})
  if player_id:
    entry['me'] = player_id
  else:
    entry.pop('me', None)
  seen[str(night_db.key.id())] = entry
  flask.session[SESSION] = seen


def me_id(user_db, night_db):
  """Who is tapping, as a player id: the member (playing or not), or the
  guest this browser is. None: someone just looking."""
  if user_db and user_db.key:
    return poker.member_id(user_db.key.id())
  player = guest_me(night_db)
  return player['id'] if player else None


def can_act_for(user_db, night_db, player):
  """The player themselves; the host for anyone; any member playing for a
  guest (Lipis, 2026-12-21: host and players for themselves, guests as
  before: "keep the old guest to all")."""
  if not player:
    return False
  if is_host(user_db, night_db):
    return True
  me = me_id(user_db, night_db)
  if me and me == player['id']:
    return True
  return bool(not player['user'] and at_table(user_db, night_db))


def can_sit(user_db, night_db):
  """Who can say "I'm in": a member of the site who sees the night."""
  return bool(
    user_db and user_db.key and user_db.active and night_db.status != 'closed'
  ) and can_view(user_db, night_db)


###############################################################################
# Changing a night
###############################################################################
@ndb.transactional()
def _change(night_key, fn):
  night_db = night_key.get(use_cache=False)
  if not night_db:
    return None, 'gone'
  error = fn(night_db)
  if error:
    return night_db, error
  night_db.step = (night_db.step or 0) + 1
  night_db.put()
  return night_db, None


def change(night_db, fn):
  """Runs fn(night_db) on the night as it is in the datastore now, saving it
  unless fn returns an error. Returns (night_db, error)."""
  return _change(night_db.key, fn)


def create(user_db, starts_at, place, blinds, max_buy_in, demo=False, kind='cash', setup=None):
  night_db = model.PokerNight(
    kind=kind,
    user_key=user_db.key,
    starts_at=starts_at,
    place=place or '',
    blinds=blinds,
    max_buy_in=max_buy_in,
    demo=demo,
    token=util.uuid(),
    players=[],
    actions=[],
  )
  if kind != 'cash':
    night_db.setup = dict(setup, kind=kind)
    night_db.clock = poker_tour.new_clock()
  # The host is in from the start.
  poker.add_member(night_db.players, user_db.key.id(), datetime.utcnow())
  night_db.put()
  if not demo:
    queue_new(night_db)
  return night_db


def user_dbs(night_db):
  """{user id: User} of the night's members (the deleted are left out)."""
  ids = [player['user'] for player in night_db.players or [] if player['user']]
  found = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids]) if ids else []
  return dict((user_db.key.id(), user_db) for user_db in found if user_db)


###############################################################################
# Telling the Poker club
###############################################################################
def queue_new(night_db):
  if night_db.demo:
    return
  deferred.defer(send_new, night_db.key, _countdown=0)


def send_new(night_key):
  import club_mail

  club_mail.ensure_config()
  night_db = night_key.get()
  if not night_db or night_db.demo or night_db.status == 'closed':
    return
  members = model.User.query(model.User.active == True)  # noqa: E712
  for user_db in members:
    if user_db.key == night_db.user_key or not is_member(user_db):
      continue
    if clubs.POKER not in user_db.club_tags_keys():
      continue  # admins outside the club aren't asked to play
    deferred.defer(send_new_one, night_key, user_db.key.id())


def send_new_one(night_key, user_id):
  import club_mail

  club_mail.ensure_config()
  night_db = night_key.get()
  user_db = model.User.get_by_id(user_id)
  if not night_db or night_db.demo or night_db.status == 'closed' or not user_db:
    return
  host_db = night_db.user_key.get() if night_db.user_key else None
  _ = i18n.gettext
  with push.in_lang(user_db):
    title = _('Βραδιά πόκερ: {when}', when=when_text(night_db))
    body = _(
      '{host} στήνει cash game, blinds {blinds}. Είσαι μέσα;',
      host=(host_db.nickname or host_db.name) if host_db else config.CONFIG_DB.brand_name,
      blinds=night_db.blinds,
    )
    if night_db.place:
      body += ' ' + night_db.place
    url = flask.url_for('poker_night', ref=night_db.ref)
  if push.send(user_db, title, body, url, tag='poker-%s' % night_key.id()):
    logging.info('push.sent kind=poker-new night=%s user=%s', night_key.id(), user_id)


def when_text(night_db):
  """'Σάββατο 26 Δεκ, 21:00', in the reader's language."""
  local = to_local(night_db.starts_at)
  return '%s, %s' % (i18n.format_date(local.date(), 'weekday'), local.strftime('%H:%M'))


def soon(night_db, now=None):
  now = now or datetime.utcnow()
  return night_db.status == 'open' and night_db.starts_at - now < timedelta(hours=12)


###############################################################################
# Poker Elo: every closed tournament, in the order they were played
###############################################################################
def tournament_groups(night_db):
  """[[ids of 1st], [ids of 2nd], ...] of a finished tournament."""
  return [pids for place, pids in poker_tour.standings(night_db.actions, night_db.deal) if place]


def played():
  """Every closed real night, cash or tournament, oldest first. Demo nights
  never count."""
  nights = [
    night_db
    for night_db in model.PokerNight.query(model.PokerNight.status == 'closed')
    if not night_db.demo
  ]
  nights.sort(key=lambda night_db: (night_db.starts_at, night_db.key.id()))
  return nights


def elo(nights=None):
  """(ratings {member id: Elo}, {night id: {player id: change}}) from every
  closed real tournament (played(), or the nights given)."""
  nights = played() if nights is None else nights
  return poker_tour.run_elo(
    [
      (
        night_db.key.id(),
        tournament_groups(night_db),
        dict((p['id'], not p['user']) for p in night_db.players),
      )
      for night_db in nights
      if night_db.tournament
    ]
  )


def elo_of(night_db):
  """{player id: change} of one closed tournament: a demo's as if it
  counted, against the ratings as they stand."""
  if night_db.status != 'closed' or not night_db.tournament:
    return {}
  ratings, per_night = elo()
  if not night_db.demo:
    return per_night.get(night_db.key.id(), {})
  guests = dict((p['id'], not p['user']) for p in night_db.players)
  view = dict(
    (pid, poker_tour.START if guests.get(pid) else ratings.get(pid, poker_tour.START))
    for group in tournament_groups(night_db)
    for pid in group
  )
  return poker_tour.elo_changes(tournament_groups(night_db), view)
