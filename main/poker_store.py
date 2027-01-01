"""Poker nights in the datastore: finding them, who may see and do what, and
changing one safely while every phone at the table taps at once. The rules
are in poker.py, the pages in control/poker.py.

The club is a closed one: whatever happens in it is for those who play (Lipis,
2026-12-30). Inside are its members and the admins (is_member()), and nobody else: a
founder who isn't in the club sees what every visitor does, its door
(templates/poker/door.html).

Who is who on a night:
- Poker members (and admins) see the nights that are coming or on, and any
  of them can set one up and host it. Whoever runs the club (its owner, the
  founders who are in it and the admins) acts as host on every night, the demo
  too: they tap for anyone and have all of the host's buttons.
- Until a night closes, all of them can do with it what an admin can (Lipis,
  2026-12-27): give it to another host, link a guest to the account they made,
  delete it with the money in it (in_charge()). The owner can do that after it closes
  too, open again one that closed by itself, and bring a deleted one back from the back
  room (as_admin()).
- Whoever has the table's link (or scanned its QR code) sees that night and
  can sit down: a member of the site, or a guest with no account.
- Once it closes, the link opens nothing any more: the night is for the club, and for
  whoever sat at its table. Its money and its place are for the club only: a guest or
  a player from outside saw them while it was on (Lipis, 2026-12-23).
- An invitation only night (`private`) exists only for its host and the members
  the host invited, until it ends (PokerNight.secret). The captain and the founders
  find nothing either (Lipis, 2026-12-27). Once the captain is asked and says yes, they
  do with it what its host can, and with a no or before they answer they are like
  everybody else. An admin has every night and does with it
  what its host can: "as if I was them" (Lipis, 2026-12-29). One who is on its list
  too gets the invitation like everybody else, next to the night itself
  (control/poker.answers_invitation()). To one who isn't nothing shows it: it is only
  in Admin > Poker (shows_to()). Its link asks who you are, and for whoever
  isn't on the list its address is a 404. Until they answer, all that they have of it
  is the invitation, on the Poker page too (control/poker.letter). After a yes they
  can always read it again. Once the night ends it is a night like any other: for the
  club, on the Poker page, in the tables and in the records.
- Until then its host can give it to somebody else (can_hand_over()), and is on its
  list from there on like everybody else (Lipis, 2026-12-29).
- A special night starts as a rehearsal: until its host switches it to the real
  one, it is there only for them and the admins. When its people hear of it is in
  poker_notify.py. Its seats and its max are no tap on its page: they change behind
  the edit button, with everything else, for its host too (Lipis, 2026-12-27).
- A demo night is for whoever runs the club, one in the whole app: its
  address is its secret link, it tells nobody and never counts. A new one
  takes the old one's place, at the same address."""

from datetime import datetime
from datetime import timedelta
import math
import re
import unicodedata

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import clubs
import i18n
import model
from once import once
import poker
import poker_stats
import poker_tour
import slam_store
import util

LIST = 50  # how many nights the lists look at
KEEP_DAYS = 30  # how long a deleted night can come back
# Nights with a name, back every year. Together they are PSOP, the Poures Series of Poker, like
# the WSOP (Lipis, 2026-12-31: "the big ones", "tied to the year"), with a logo of its own
# (macro/psop.html). The names are the same in every language.
NEW_YEAR = 'new-year'
REMEMBERED = 3  # days that Poures TV talks about one, the one that it ends on too
WHO_CAME, ALL_OF_IT = 'who', 'all'  # what it says of it (hears_after())
SPECIALS = {NEW_YEAR: 'PSOP {year} Main Event'}
NEW_YEAR_OPENS = 20  # December: from then on it can be opened
NEW_YEAR_HOUR = 1  # 1 January, 01:00 Greek time
NEW_YEAR_LAST = 7  # January: the last day it can still be opened
NEW_YEAR_MAX = (50, 100)  # euros: at first, and after poker.LATER hours
NEW_YEAR_DRINKS = 2  # times what they drink: everybody brings their own
# What an invitation says, wherever it is read: the phone's notification,
# WhatsApp, the page. Not a word of what it is about (Lipis, 2026-12-27).
INVITATION = (
  'Μην το πεις σε κανέναν. Αν μπορείς να το διαβάσεις, απάντα αν δέχεσαι ή όχι. '
  'Χωρίς ερωτήσεις. Ούτε κουβέντα γι’ αυτό.'
)
START_HOUR = 20  # when a night starts, unless its host says
SMALL_HOURS = 6  # a start before this is still last night for most of us
PLACE_DAYS = 2  # the place is confirmed by two days before
SAME_EVENING = timedelta(hours=12)  # a new demo keeps the table of one played since
# A demo starts with this many at the table, its host too (Lipis, 2026-12-24).
DEMO_MEMBERS = 4
DEMO_GUESTS = ['Guest 1', 'Guest 2']
SESSION = 'poker'  # flask.session[SESSION]: {night id: {'key': True, 'me': player id}}
ON_KEY = 'poker:on'
# So long without a tap, and a night is no news any more in the header of the club, or of
# whoever is at its table.
QUIET, QUIET_AT_TABLE = timedelta(hours=3), timedelta(hours=poker.REMIND)


def to_local(value):
  return slam_store.to_local(value)


def to_utc(value):
  return slam_store.to_utc(value)


###############################################################################
# Finding nights
###############################################################################
def latest():
  """The newest nights first, demos and rehearsals too."""
  return model.PokerNight.query().order(-model.PokerNight.starts_at).fetch(LIST)


def recent():
  """The newest nights first, demos and rehearsals left out."""
  return [night_db for night_db in latest() if not night_db.demo and not night_db.rehearsal]


def rehearsals(user_db):
  """The special nights that are no real ones yet, for their host and the admins."""
  query = model.PokerNight.query(model.PokerNight.special.IN(list(SPECIALS)))
  return [db for db in query if db.rehearsal and is_host(user_db, db) and shows_to(user_db, db)]


def special_night(now=None):
  """The special night of these days, if somebody has opened it. There is one a
  year and its id is the year it starts in, so no page waits for a query."""
  local = to_local(now or datetime.utcnow())
  if local.month not in (12, 1):
    return None
  return model.PokerNight.get_by_id(local.year + (local.month == 12))


def every_night():
  """All of them for Admin > Poker, demos too: the last one made first."""
  return sorted(model.PokerNight.query(), key=lambda night_db: night_db.created, reverse=True)


def money_in(night_db):
  """All the cents that went in, whatever has come out since."""
  if night_db.tournament:
    return night_db.pot
  return sum(line['in'] for line in poker.ledger(night_db.players, night_db.actions).values())


def upcoming(now=None):
  """Nights coming or on: open or live, the soonest first. What a page shows of
  them is upcoming_for() its visitor."""
  return sorted(
    [night_db for night_db in recent() if night_db.status != 'closed'],
    key=lambda night_db: night_db.starts_at,
  )


def upcoming_for(user_db):
  """Those of them this visitor may know of, and has a place in: an invitation that
  waits for their answer is no place yet."""
  return [
    night_db
    for night_db in upcoming()
    if not night_db.secret
    or (is_host(user_db, night_db) and shows_to(user_db, night_db))
    or invitation_state(user_db, night_db) == 'in'
  ]


def on():
  """The nights with something on the table. Every page of the club asks (the header), so their
  ids stay in memcache until one begins or closes (PokerNight._post_put_hook)."""
  ids = memcache.get(ON_KEY)
  if ids is None:
    query = model.PokerNight.query(model.PokerNight.status == 'live')
    ids = [key.id() for key in query.fetch(keys_only=True)]
    memcache.set(ON_KEY, ids, time=3600)
  night_dbs = ndb.get_multi([ndb.Key(model.PokerNight, night_id) for night_id in ids])
  return [night_db for night_db in night_dbs if night_db and night_db.status == 'live']


def saved(night_id, status=None):
  """A night was saved with this status, or it is gone."""
  ids = memcache.get(ON_KEY)
  if ids is not None and (night_id in ids) != (status == 'live'):
    memcache.delete(ON_KEY)


def is_played(night_db):
  """Somebody still plays, whether it is closed or not."""
  if night_db.tournament:
    return not poker_tour.finished(night_db.actions, night_db.deal)
  return bool(poker.playing(night_db.actions))


def on_for(user_db, now):
  """The nights that are played right now, for the header of whoever may see them: first the
  one with them at its table, then the one that began last. A demo is only for whoever set it
  up, as nobody else has to know that it is on."""

  def sees(night_db):
    quiet = now - (night_db.touched or night_db.starts_at)
    if at_table(user_db, night_db) and not night_db.demo:
      return quiet < QUIET_AT_TABLE
    is_open = is_member(user_db) and not night_db.secret and not night_db.demo
    return quiet < QUIET and (is_open or is_own(user_db, night_db))

  night_dbs = on() if user_db and user_db.active else []
  found = [db for db in night_dbs if not db.rehearsal and is_played(db) and sees(db)]
  return sorted(found, key=lambda db: (at_table(user_db, db), db.starts_at), reverse=True)


def finished():
  return [night_db for night_db in recent() if night_db.status == 'closed']


def demo():
  """The one demo night, if there is one."""
  return model.PokerNight.query(model.PokerNight.demo == True).get()  # noqa: E712


def last_of_kind(kind):
  """A new night starts from the settings of the last night of its kind."""
  for night_db in recent():
    if night_db.kind == kind and not night_db.special:
      return night_db
  return None


def by_ref(ref):
  """A night from its address: the id of a real one or the token of the demo."""
  ref = ref or ''
  if ref.isdigit():
    night_db = None
    if len(ref) == 4:  # a special night's year (PokerNight.year)
      night_db = model.PokerNight.get_by_id(int(ref) + 1)
    # A special night was once at the year it starts in: links to it still work.
    night_db = night_db or model.PokerNight.get_by_id(int(ref))
    return night_db if night_db and not night_db.demo else None
  if ref.startswith('demo-') and len(ref) > 5:
    night_db = model.PokerNight.query(model.PokerNight.token == ref[5:]).get()
    return night_db if night_db and night_db.demo else None
  return None


def by_invitation(token):
  """An invitation only night from its link (control/poker.sealed_invitation)."""
  night_db = model.PokerNight.query(model.PokerNight.token == token).get()
  return night_db if night_db and night_db.private else None


###############################################################################
# Who may see and do what
###############################################################################
def knows(user_db, night_db):
  """Whether this visitor may know that the night exists at all."""
  return not night_db.secret or is_host(user_db, night_db) or on_list(user_db, night_db)


def is_own(user_db, night_db):
  """Whether it is their own night. Others can run it too (is_host())."""
  return bool(user_db and user_db.key and user_db.key == night_db.user_key)


def shows_to(admin_db, night_db):
  """Whether an admin comes across the night: on the Poker page, on the Admin home, on
  their phone. They have every one of them in Admin > Poker, but an invitation only
  night stays quiet for whoever isn't on its list."""
  return not night_db.secret or is_own(admin_db, night_db) or _asked(admin_db, night_db)


def _asked(user_db, night_db):
  return str(user_db.key.id()) in (night_db.invited or {}) or at_table(user_db, night_db)


def listed(user_db, night_db):
  """The host of an invitation only night, and whoever they invited. In a
  rehearsal nobody is yet, whatever its host has clicked."""
  if not user_db or not user_db.key or not user_db.active:
    return False
  if is_own(user_db, night_db):
    return True
  return _asked(user_db, night_db) and not night_db.rehearsal


def on_list(user_db, night_db):
  """Those of the list who can know. A special night waits before it tells them
  (poker_notify.py), so until then it is there only for whoever came with the
  link its host sent."""
  if not listed(user_db, night_db):
    return False
  if not night_db.special or is_own(user_db, night_db):
    return True
  told = (night_db.told or {}).get('people') or {}
  return str(user_db.key.id()) in told or holds_link(night_db)


def invitation_state(user_db, night_db):
  """What their invitation says of this visitor, from the moment they may know of it
  until the night ends: 'asked', then 'in' or 'no'. '' for its host, who has none,
  and for the rest."""
  if not night_db.secret or is_own(user_db, night_db) or not on_list(user_db, night_db):
    return ''
  if at_table(user_db, night_db):
    return 'in'
  return night_db.invited[str(user_db.key.id())]


def opened(user_db, night_db):
  """Somebody who still owes an answer has their invitation in front of them. Only how many of
  them there are is ever said (control/tv_build_up.py). It is kept apart from the night itself,
  so nothing changes for whoever has that open."""
  key, who = ndb.Key(model.PokerShow, night_db.key.id()), str(user_db.key.id())
  if who in who_opened(night_db):
    return

  @ndb.transactional()
  def note():
    show_db = key.get() or model.PokerShow(key=key)
    if who not in show_db.opened:
      show_db.opened = [*show_db.opened, who]
      show_db.put()

  note()


def who_opened(night_db):
  show_db = model.PokerShow.get_by_id(night_db.key.id())
  return show_db.opened if show_db else []


def nobody_opened(night_db):
  """It begins again (poker_notify.go_back()), so the next invitation is a new one."""
  show_db = model.PokerShow.get_by_id(night_db.key.id())
  if show_db and show_db.opened:
    show_db.opened = []
    show_db.put()


def said_no(user_db, night_db):
  """Whoever turned an invitation down. Only the host can ask them again, so for
  them there is nothing more to do or to follow there."""
  if not night_db.private or not user_db or not user_db.key or is_own(user_db, night_db):
    return False
  return (night_db.invited or {}).get(str(user_db.key.id())) == 'no'


@once
def members():
  return [db for db in model.User.query(model.User.clubs == clubs.POKER) if db.active]


def is_member(user_db):
  """An active member of the Poker club, or an admin."""
  return bool(
    user_db
    and user_db.key
    and user_db.active
    and (user_db.admin or clubs.POKER in user_db.club_tags_keys())
  )


def midnight(night_db):
  """The change of the year of a special night, in UTC."""
  return to_utc(datetime(night_db.key.id(), 1, 1))


def is_on_tv(night_db):
  """Whether Poures TV may have it at all. What is by invitation only is for whoever is there, so
  the TV of nobody has it, while it is on or after (2027-01-01). The screens in its own room are
  something else (control/room_screen.py), and so is who was there, on the day after (just_over())."""
  return not night_db.private


def can_watch(user_db, night_db):
  """A special night on Poures TV (control/poker_tv.py), if it is there (is_on_tv()): the Poker
  club and the admins, whoever is at its table, and every founder, in the club or not (Lipis,
  2026-12-30)."""
  if not is_on_tv(night_db) or not user_db or not user_db.key or not user_db.active:
    return False
  return is_member(user_db) or bool(user_db.founder) or at_table(user_db, night_db)


@once
def just_over():
  """The special night that Poures TV still talks about (control/tv_day_after.py), or None: from
  the moment that it closes, for REMEMBERED days. Opened again later to fix a mistake, it is no news
  any more."""
  night_db = special_night()
  if not night_db or night_db.demo or night_db.rehearsal or night_db.tournament:
    return None
  if night_db.status != 'closed' or not poker.live(night_db.actions):
    return None
  return night_db if 0 <= days_over(night_db) < REMEMBERED else None


def days_over(night_db):
  """How many days ago its last one got up. 0: that is today."""
  last = poker.live(night_db.actions)[-1]['at']
  return (slam_store.today() - to_local(poker.parse_time(last)).date()).days


def hears_after(user_db):
  """How much Poures TV tells them of that night, '' for nothing. ALL_OF_IT, with the money and for
  all of these days: its host, whoever had an invitation and whoever sat at the table, as long as
  they are one of us. WHO_CAME: the rest of the Poker club and the admins, on the first day."""
  night_db = just_over() if user_db and user_db.key and user_db.in_crew else None
  if not night_db:
    return ''
  if listed(user_db, night_db):
    return ALL_OF_IT
  return WHO_CAME if is_member(user_db) and not days_over(night_db) else ''


def viewers(night_db):
  """Everybody who can_watch() it from home: all of them but the table."""
  founder_dbs = model.User.query(model.User.founder == True).fetch()  # noqa: E712
  admin_dbs = model.User.query(model.User.admin == True).fetch()  # noqa: E712
  people = {db.key: db for db in members() + founder_dbs + admin_dbs}
  return [db for db in people.values() if can_watch(db, night_db) and not at_table(db, night_db)]


def closed_clubs(user_db):
  """The clubs of which this visitor only knows the door (clubs.CLOSED): who is in, who
  runs it and how they do shows nowhere to them. There is one."""
  return () if is_member(user_db) else clubs.CLOSED


def unheard_clubs(user_db):
  """The clubs that this visitor doesn't even hear of: the closed ones, for whoever isn't one
  of us (User.in_crew)."""
  return () if user_db and user_db.in_crew else clubs.CLOSED


def known_clubs(user_db):
  """clubs.CLUBS, without the ones that this visitor doesn't hear of."""
  unheard = unheard_clubs(user_db)
  return [club for club in clubs.CLUBS if club[0] not in unheard]


def can_host(user_db):
  """Any Poker member can set a night up and host it."""
  return is_member(user_db)


def can_demo(user_db):
  """Whoever runs the club shares the one demo: any of them sets it up, runs
  it and starts it again."""
  return runs_club(user_db)


def runs_club(user_db):
  """The captain, the founders who are in the club, and the admins. A founder from
  outside only has a word on who gets in (control/club.py)."""
  return is_member(user_db) and bool(user_db.admin or clubs.runs(user_db, clubs.POKER))


def is_owner(user_db):
  """The owner of the place, who is the captain of the club, and the admins. The founders of
  the club run it too (runs_club()), but what only an admin could do isn't theirs."""
  return is_member(user_db) and bool(user_db.admin or clubs.POKER in user_db.open_clubs)


def is_host(user_db, night_db):
  """The night's host and whoever runs the club. A demo: whoever may set one up, so
  a founder at the table takes over everything there too (Lipis, 2026-12-24). An
  invitation only night, until it ends: its host, the admins (Lipis, 2026-12-29), and the
  owner of the place once they are in it."""
  if not user_db or not user_db.key or not user_db.active:
    return False
  if night_db.demo:
    return can_demo(user_db)
  if user_db.admin or is_own(user_db, night_db):
    return True
  if night_db.secret:
    return is_owner(user_db) and invitation_state(user_db, night_db) == 'in'
  return runs_club(user_db)


def as_admin(user_db, night_db):
  """Who can do all that an admin can with a night, also once it has closed or is deleted:
  the admins, and the owner of the place with every night that they run."""
  return is_owner(user_db) and is_host(user_db, night_db)


def in_charge(user_db, night_db):
  """Who can do that with a night that is coming or on: whoever runs the club too (Lipis,
  2026-12-27), but for an invitation only one."""
  if night_db.status == 'closed':
    return False
  return as_admin(user_db, night_db) or (runs_club(user_db) and not night_db.private)


def can_hand_over(user_db, night_db):
  """Who can give a night that is coming or on to another host: whoever is in charge
  of it, and an invitation only one its host too."""
  if night_db.secret:
    return night_db.status != 'closed' and is_host(user_db, night_db)
  return in_charge(user_db, night_db)


def remember(night_db):
  """This browser holds the table's link from now on."""
  seen = dict(flask.session.get(SESSION) or {})
  entry = dict(seen.get(str(night_db.key.id())) or {})
  entry['key'] = True
  seen[str(night_db.key.id())] = entry
  # The newest few nights are enough.
  flask.session[SESSION] = dict(list(seen.items())[-10:])


def holds_link(night_db):
  entry = (flask.session.get(SESSION) or {}).get(str(night_db.key.id())) or {}
  return bool(entry.get('key'))


def has_link(night_db):
  """Whoever holds the table's link sees the night. The one of an invitation only
  night opens nothing by itself."""
  if night_db.demo:
    return True  # the demo's address is its link
  return not night_db.private and holds_link(night_db)


def can_view(user_db, night_db):
  """The club, whoever is at the table and, for as long as the night is coming or on,
  whoever holds its link."""
  if night_db.demo:
    return True
  if night_db.secret:
    return knows(user_db, night_db)
  if is_member(user_db) or is_host(user_db, night_db) or at_table(user_db, night_db):
    return True
  if night_db.status == 'closed':
    return guest_me(night_db) is not None
  return has_link(night_db)


def reads_rules(user_db, night_db):
  """Until a night closes, everyone who came to its table reads the poker rules
  too, its guests and the players from other clubs: "you're playing that's our
  rules!" (Lipis, 2026-12-24). Otherwise they are the club's (is_member)."""
  return night_db.status != 'closed' and can_view(user_db, night_db)


def at_table(user_db, night_db):
  """A member of the site who is one of the night's players."""
  return bool(
    user_db and user_db.key and poker.find(night_db.players, poker.member_id(user_db.key.id()))
  )


def sees_money(user_db, night_db):
  """While a night is on, everyone who sees it sees the money: it is on the
  table. A closed night's money shows to nobody outside the Poker club, not
  even to whoever played."""
  return can_view(user_db, night_db) and (night_db.status != 'closed' or is_member(user_db))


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
  """Who can say "I'm in": a member of the site who sees the night, and is on
  its list if it has one."""
  if night_db.private and (not on_list(user_db, night_db) or said_no(user_db, night_db)):
    return False
  return bool(
    user_db and user_db.key and user_db.active and night_db.status != 'closed'
  ) and can_view(user_db, night_db)


###############################################################################
# Changing a night
###############################################################################
@ndb.transactional()
def save_change(night_key, fn):
  night_db = night_key.get(use_cache=False)
  if not night_db:
    return None, 'gone'
  error = fn(night_db)
  if error:
    return night_db, error
  night_db.brings = poker.still_brought(night_db.brings, night_db.players)
  night_db.bags = poker.still_packed(night_db.bags, night_db.players)
  night_db.glasses = poker.still_packed(night_db.glasses, night_db.players)
  night_db.slices = poker.still_packed(night_db.slices, night_db.players)
  night_db.step = (night_db.step or 0) + 1
  night_db.put()
  return night_db, None


def change(night_db, fn):
  """Runs fn(night_db) on the night as it is in the datastore now, saving it
  unless fn returns an error. Returns (night_db, error). The people on the list
  of a special night may have to hear of it."""
  if not night_db.special:
    return save_change(night_db.key, fn)
  import poker_notify

  return poker_notify.change(night_db, fn)


def hosts(night_db, user_db):
  """Who can take a night over, for the one who gives it away: whoever of its table can
  host, as they sat down, then the rest of the Poker club and themselves, by name."""
  club_dbs = sorted([*members(), user_db], key=lambda db: (db.nickname or db.name or '').lower())
  table_dbs = [db for db in user_dbs(night_db).values() if can_host(db)]
  found = dict((db.key, db) for db in table_dbs + club_dbs)
  found.pop(night_db.user_key, None)
  return list(found.values())


def hand_over(night_db, host_db, moves=True):
  """Another host. A night at the last one's own place moves to theirs, unless this
  takes back a change that moved nothing. Returns (night_db, error)."""
  left, home = own_place(night_db.user_key), own_place(host_db.key)

  def give(db):
    if db.status == 'closed':
      return poker.CLOSED
    was_key, db.user_key = db.user_key, host_db.key
    if moves and db.place == left:
      db.place = home
    if db.secret and was_key != host_db.key:
      _change_places(db, was_key.id(), host_db.key.id())
    return None

  return change(night_db, give)


def _change_places(night_db, was_id, host_id):
  """Inside a transaction, on an invitation only night: its new host comes off the list
  and is at the table from the start, like whoever opens one. The last one goes on it
  like everybody else, and is still coming if they were."""
  import poker_notify

  was, now = str(was_id), str(host_id)
  invited = dict(night_db.invited or {}, **{was: 'asked'})
  invited.pop(now, None)
  night_db.invited = invited
  poker.add_member(night_db.players, host_id, datetime.utcnow())
  if night_db.special:
    poker_notify.changed_hands(night_db, was, now)


def own_drinks(night_db):
  """Everybody brings their own drinks to it, this many times over; 0: nobody said
  (Lipis, 2026-12-29: "it's a bring your drinks x2")."""
  return NEW_YEAR_DRINKS if night_db.special == NEW_YEAR else 0


def waits_start(night_db):
  """A special night starts when its host says so (poker_notify.start()), and
  there is no money on the table before that."""
  return bool(night_db.special and night_db.status == 'open')


def packs_bags(night_db):
  """Until it starts they say what they bring to it, with their own drinks (bags.py)."""
  return waits_start(night_db) and own_drinks(night_db) > 0


def has_glasses(night_db):
  """With their own drinks there is a glass in front of everybody, up to the end."""
  return night_db.status != 'closed' and own_drinks(night_db) > 0


def shopping_day(night_db):
  """The day of it in Greece, before the night. A start in the small hours comes after the
  day before."""
  return (to_local(night_db.starts_at) - timedelta(hours=SMALL_HOURS)).date()


def finish(night_db, now):
  """Closes a night that is over, inside a transaction."""
  night_db.status = 'closed'
  night_db.closed = now
  night_db.seconds = poker_stats.seconds(night_db)
  if night_db.tournament and night_db.clock:
    night_db.clock = poker_tour.end(night_db.clock, night_db.setup, poker_stats.ended_at(night_db))


def can_reopen(user_db, night_db):
  """The host, to fix a mistake. A night that closed by itself: only the
  admins (Lipis, 2026-12-25) and the owner of the place."""
  if night_db.forgotten:
    return as_admin(user_db, night_db)
  return is_host(user_db, night_db)


def reopen(night_db):
  """Inside a transaction. What the site worked out goes: the table is as the
  players left it."""
  if night_db.forgotten:
    poker.unsettle(night_db.actions)
    if poker_stats.undecided(night_db):
      night_db.deal = None
    night_db.forgotten = False
  night_db.status = 'live' if night_db.tournament or poker.live(night_db.actions) else 'open'
  night_db.closed = None


def let_out(night_db, out):
  """Whether everybody can read the story of a night from now on (poker_news.py)."""

  def write(db):
    db.leaked = out

  save_change(night_db.key, write)


###############################################################################
# Nights nobody closed (Lipis, 2026-12-25: "if nobody touches the thing, they
# just assume that everything ended")
###############################################################################
def closes_at(night_db):
  """When it closes by itself (UTC): after poker.FORGOTTEN hours without a tap
  or any other change, counted from its start at the earliest. None: it
  doesn't. The demo is for playing with, so it stays. A rehearsal is there
  for as long as its night can be played."""
  if night_db.demo or night_db.status == 'closed':
    return None
  # Nights from before 2026-12-25 don't say when they were touched.
  last = max(night_db.touched or night_db.modified, night_db.starts_at)
  if night_db.special and (night_db.rehearsal or not poker.live(night_db.actions)):
    last = max(last, new_year_closes(night_db.key.id()))  # it can still be played
  return last + timedelta(hours=poker.FORGOTTEN)


def is_forgotten(night_db, now):
  at = closes_at(night_db)
  return bool(at and at <= now)


def is_quiet(night_db, now):
  """Money on the table and nobody has touched it for poker.REMIND hours."""
  if night_db.rehearsal:
    return False
  at = closes_at(night_db)
  before = timedelta(hours=poker.FORGOTTEN - poker.REMIND)
  return bool(at and at - before <= now < at and poker.live(night_db.actions))


def unclosed():
  return model.PokerNight.query(model.PokerNight.status.IN(['open', 'live'])).fetch()


def remind(now):
  """The nights about to close by themselves whose host and admins haven't
  heard yet (push.poker_quiet()). Each comes once, until somebody touches it."""
  return [db for db in unclosed() if is_quiet(db, now) and _remind(db.key, now)]


@ndb.transactional()
def _remind(night_key, now):
  night_db = night_key.get(use_cache=False)
  if not night_db or night_db.reminded or not is_quiet(night_db, now):
    return False
  night_db.reminded = True
  night_db.by_site = True
  night_db.put()
  night_db.by_site = False
  return True


def close_forgotten(now):
  """Every hour. Returns (how many closed, how many were set aside)."""
  done = [_close_forgotten(db.key, now) for db in unclosed() if is_forgotten(db, now)]
  return done.count('closed'), done.count('deleted')


@ndb.transactional(xg=True)
def _close_forgotten(night_key, now):
  """A night with no money in it never happened, and a rehearsal neither: it
  goes with the deleted ones, where an admin can bring it back. Any other
  closes, and whoever is still in shares what is left."""
  night_db = night_key.get(use_cache=False)
  if not night_db or not is_forgotten(night_db, now):
    return None  # somebody just touched it
  if night_db.rehearsal or not poker.live(night_db.actions):
    _set_aside(night_db, None)
    return 'deleted'
  if not night_db.tournament:
    poker.settle(night_db.actions)
  elif not poker_tour.finished(night_db.actions, night_db.deal):
    night_db.deal, night_db.clock = poker_tour.settle(
      night_db.actions, night_db.clock, night_db.payouts
    )
  night_db.forgotten = True
  finish(night_db, now)
  night_db.step = (night_db.step or 0) + 1
  night_db.put()
  return 'closed'


###############################################################################
# Deleting a night, and bringing it back
###############################################################################
def delete(night_db, by_db):
  """Takes a night away from every page and every count, and keeps it aside
  as it is. Returns its model.DeletedNight, None if it was gone already."""
  import poker_notify

  deleted_db = _delete(night_db.key, by_db.key)
  if deleted_db:
    poker_notify.queue_off(deleted_db)
  return deleted_db


@ndb.transactional(xg=True)
def _delete(night_key, by_key):
  night_db = night_key.get(use_cache=False)
  return _set_aside(night_db, by_key) if night_db else None


def _set_aside(night_db, by_key):
  deleted_db = model.DeletedNight(night=night_db, user_key=by_key)
  deleted_db.put()
  night_db.key.delete()
  return deleted_db


def deleted(now):
  """The deleted nights that can still come back, the last one first."""
  created = model.DeletedNight.created
  query = model.DeletedNight.query(created > now - timedelta(days=KEEP_DAYS))
  return query.order(-created).fetch()


def days_left(deleted_db, now):
  left = deleted_db.created + timedelta(days=KEEP_DAYS) - now
  return math.ceil(left / timedelta(days=1))


def restore(deleted_db):
  """Puts a deleted night back as it was, at the same address. Returns whether
  it did: there is only ever one demo and one New Year's night a year, so
  those don't come back while there is a newer one."""
  if deleted_db.night.demo and demo():
    return False
  if not _restore(deleted_db.key):
    return False
  if deleted_db.night.special:
    import poker_notify

    poker_notify.back(deleted_db)
  return True


@ndb.transactional(xg=True)
def _restore(deleted_key):
  deleted_db = deleted_key.get(use_cache=False)
  if not deleted_db:  # a second tap: it's back already
    return True
  if deleted_db.night.key.get(use_cache=False):
    return False
  deleted_db.night.put()
  deleted_key.delete()
  return True


def clear_deleted(now):
  """Lets go of what was deleted more than KEEP_DAYS ago. Returns how many."""
  created = model.DeletedNight.created
  query = model.DeletedNight.query(created <= now - timedelta(days=KEEP_DAYS))
  keys = query.fetch(keys_only=True)
  ndb.delete_multi(keys)
  return len(keys)


###############################################################################
# A new night
###############################################################################
def suggested_start(now):
  """Today at eight; already past it, the next quarter of an hour."""
  local = to_local(now).replace(tzinfo=None)
  if local.hour < START_HOUR:
    return local.replace(hour=START_HOUR, minute=0, second=0, microsecond=0)
  local += timedelta(minutes=15 - local.minute % 15)
  return local.replace(second=0, microsecond=0)


def create(
  user_db,
  starts_at,
  place,
  blinds,
  max_buy_in,
  demo=False,
  kind='cash',
  setup=None,
  special='',
  private=False,
  later_max=0,
  key_id=None,
):
  night_db = model.PokerNight(
    id=key_id,
    kind=kind,
    user_key=user_db.key,
    starts_at=starts_at,
    place=place or '',
    blinds=blinds,
    max_buy_in=max_buy_in,
    demo=demo,
    special=special,
    private=private,
    later_max=later_max,
    token=util.uuid(),
    players=[],
    actions=[],
  )
  if kind != 'cash':
    night_db.setup = dict(setup, kind=kind)
    night_db.clock = poker_tour.new_clock()
  # The host is in from the start.
  poker.add_member(night_db.players, user_db.key.id(), datetime.utcnow())
  if demo:
    return replace_demo(night_db)
  if not key_id:
    night_db.put()
    return night_db

  def first():
    found_db = night_db.key.get()
    if not found_db:
      night_db.put()
    return found_db or night_db

  return ndb.transaction(first)


def replace_demo(new_db):
  """Saves a new demo in the place of the one there was: there is only ever
  one, always at the same address. So the phones still open on the old one
  find the new one there by themselves, and on the same evening everyone is
  already at the table (Lipis, 2026-12-24: the fewer taps the better). The
  seats still empty are filled by fill_demo()."""
  found_db = demo()
  regular_ids = demo_regulars()

  def save():
    now = datetime.utcnow()
    old_db = found_db and found_db.key.get(use_cache=False)
    if old_db:
      new_db.token = old_db.token
      new_db.step = (old_db.step or 0) + 1  # never one that a phone has seen
      if now - old_db.modified < SAME_EVENING:
        new_db.key = old_db.key  # what a guest's phone knows its guest by
        poker.sit_again(new_db.players, old_db.players, now)
      else:
        old_db.key.delete()
    fill_demo(new_db.players, regular_ids, now)
    new_db.put()
    return new_db

  return ndb.transaction(save, xg=True)


def demo_regulars():
  """The ids of the Poker members a demo sits down, in order: whoever played
  the last nights, then the rest as the club lists them."""
  member_ids = [db.key.id() for db in clubs.member_order(members(), clubs.POKER)]
  played_ids = [
    player['user']
    for night_db in finished()
    for player in night_db.players
    if player['user'] in member_ids
  ]
  return list(dict.fromkeys(played_ids + member_ids))


def fill_demo(players, regular_ids, now):
  """Members and guests up to the numbers a demo starts with. Whoever is
  already at the table counts, and nobody leaves it."""
  for user_id in regular_ids:
    if sum(1 for player in players if player['user']) >= DEMO_MEMBERS:
      break
    poker.add_member(players, user_id, now)
  for name in DEMO_GUESTS:
    if sum(1 for player in players if not player['user']) >= len(DEMO_GUESTS):
      break
    poker.add_guest(players, name, now)


###############################################################################
# The Main Event of the PSOP (Lipis, 2026-12-23): a cash game every 1 January at
# 01:00 (Lipis, 2026-12-29), its place confirmed by two days before. It counts
# as the year that is ending, one a year, and can still be opened until the end
# of 7 January (Lipis, 2026-12-25)
###############################################################################
def new_year_start(user_db, now=None):
  """When the coming New Year's night starts (UTC), for whoever may open it:
  the captain, the founders and the admins, from 20 December until one of
  them does, at the latest on 7 January. Opened after its usual hour, it is
  for that same evening; its host can change it."""
  now = now or datetime.utcnow()
  local = to_local(now)
  year = local.year + (local.month == 12)
  start = to_utc(datetime(year, 1, 1, NEW_YEAR_HOUR))
  opens = to_utc(datetime(year - 1, 12, NEW_YEAR_OPENS))
  closes = new_year_closes(year)
  if not runs_club(user_db) or not opens <= now < closes:
    return None
  if model.PokerNight.get_by_id(year):
    return None
  return start if now < start else to_utc(suggested_start(now))


def new_year_closes(year):
  """The end of 7 January of the year it starts in (UTC)."""
  return to_utc(datetime(year, 1, NEW_YEAR_LAST + 1))


def new_year_name(start):
  """What the one that would start then is called."""
  return SPECIALS[NEW_YEAR].format(year=to_local(start).year - 1)


def open_new_year(user_db, start):
  """Whoever opens it is its host; the blinds are the last cash game's. Its id
  is the year it starts in, so there is one a year even if two press together."""
  last_db = last_of_kind('cash')
  first_max, later_max = NEW_YEAR_MAX
  return create(
    user_db,
    start,
    '',
    last_db.blinds if last_db else poker.BLINDS[0],
    first_max,
    key_id=to_local(start).year,
    special=NEW_YEAR,
    private=True,
    later_max=later_max,
  )


def max_now(night_db, now=None):
  return poker.max_now(
    night_db.max_buy_in, night_db.later_max, night_db.actions, now or datetime.utcnow()
  )


def set_max(night_db, euros, now=None):
  """The host's own number. Once the later max is on, it replaces that too."""
  if max_now(night_db, now) != night_db.max_buy_in:
    night_db.later_max = 0
  night_db.max_buy_in = poker.max_buy_in(euros)


def deal_seats(night_db, now):
  """New seats on a cash night, for everybody who hasn't gone home."""
  poker.deal_seats(night_db.players, gone=poker.gone(night_db.actions))
  night_db.seated = now


def offers_seats(night_db, now):
  """Once more than one table has been on the same seats for long (poker.seats_due()), since
  when, as its taps say it back: '' before that. Not on a night that was opened again to fix a
  mistake."""
  if night_db.tournament or night_db.status != 'live' or night_db.seconds is not None:
    return ''
  if not poker.seats_due(night_db.players, night_db.actions, night_db.seated, now):
    return ''
  return poker.stamp(poker.same_seats(night_db.actions, night_db.seated, now))


def year_of(night_db):
  """The year a night counts in."""
  return night_db.year or to_local(night_db.starts_at).year


def table_year(nights):
  """The year that the tables of the club are for, from the closed nights (played()): the one
  of the last of them, so that on New Year's Day they aren't empty."""
  return max(map(year_of, nights), default=slam_store.today().year)


def place_by(night_db):
  """The day a special night's place is confirmed by, while it has none."""
  if not night_db.special or night_db.place or night_db.status != 'open':
    return None
  return to_local(night_db.starts_at).date() - timedelta(days=PLACE_DAYS)


def places_due(today):
  """The special nights whose place has to be confirmed today. Not in a
  rehearsal: nothing leaves then, not even for its host."""
  return [night_db for night_db in upcoming() if place_by(night_db) == today]


def name_text(night_db):
  """The name of a special night, or ''. It carries the year that is ending
  (Lipis, 2026-12-25)."""
  return SPECIALS.get(night_db.special, '').format(year=night_db.year)


def own_place(user_key):
  """Every member has their own place, by the name the crew gives it (Lipis,
  2026-12-24): Geoσπιτο, Beoσπιτο. The last vowel of the name, with its s,
  gives way to the o that ties the two words: Lipoσπιτο, Λυπόσπιτο."""
  host_db = user_key.get() if user_key else None
  if not host_db:
    return ''
  name = unicodedata.normalize('NFD', host_db.nickname or host_db.name)
  name = ''.join(c for c in name if not unicodedata.combining(c))
  stem = re.sub('(?<=.)[aeiouyαεηιουω][sσς]?$', '', name, flags=re.IGNORECASE)
  tie = 'ό' if re.search('[α-ω]$', stem, re.IGNORECASE) else 'o'
  return stem + tie + 'σπιτο'


def sees_place(user_db, night_db):
  """Where it was is somebody's home: once a night closes, only the club sees it."""
  return knows(user_db, night_db) and (night_db.status != 'closed' or is_member(user_db))


def places(user_db, host_key, but=None):
  """The places to tap on the set-up form, in two lists: the host's own and
  then those of the last nights, the newest first (Lipis, 2026-12-24), and the
  other members', by name. `but` leaves a night out: what was typed for it
  goes in its own box, to be corrected."""
  nights = [db for db in recent() if db.key != but and sees_place(user_db, db)]
  last = dict.fromkeys([own_place(host_key)] + [place_name(night_db) for night_db in nights])
  homes = dict.fromkeys(own_place(member_db.key) for member_db in members())
  return (
    [place for place in last if place],
    sorted((place for place in homes if place not in last), key=str.lower),
  )


def place_name(night_db):
  """The host's own place unless they said another, or '' while a special
  night waits for its host to say."""
  return '' if place_by(night_db) else night_db.place or own_place(night_db.user_key)


def place_text(night_db):
  """Where it is, or by when we'll know (special nights)."""
  day = place_by(night_db)
  if not day:
    place = place_name(night_db)
    return i18n.gettext('Γιάφκα: {place}', place=place) if place else ''
  if slam_store.today() > day:
    return i18n.gettext('Η γιάφκα δεν έχει επιβεβαιωθεί ακόμα')
  return i18n.gettext('Η γιάφκα επιβεβαιώνεται ως {day}', day=i18n.format_date(day, 'weekday'))


def invite(night_db, user_id):
  """The host puts this member on the list, or asks again whoever said no. Back
  before they heard that they were off it, they are where they were."""
  key, player_id = str(user_id), poker.member_id(user_id)

  def ask(db):
    if poker.find(db.players, player_id):
      return
    db.invited = dict(db.invited or {}, **{key: 'asked'})
    if ((db.told or {}).get('people') or {}).get(key) == 'in':
      poker.add_member(db.players, user_id, datetime.utcnow())

  return change(night_db, ask)[1]


def answer(night_db, user_id, what, now, by_host=False, own=True):
  """'in', 'no', or 'forget': the host takes them off the list. A no stays:
  after it only the host can ask them again (Lipis, 2026-12-27). own: they said it
  themselves, so the others have to hear it."""
  key, player_id = str(user_id), poker.member_id(user_id)

  def write(db):
    invited = dict(db.invited or {})
    if key not in invited:
      return 'not-yours'
    if invited[key] == 'no' and not by_host:
      return 'said-no'
    if what == 'in':
      if poker.find(db.players, player_id):
        return None  # a second tap
      poker.add_member(db.players, user_id, now)
      invited[key] = 'asked'
    else:
      if poker.find(db.players, player_id):
        if not poker.can_leave(db.players, db.actions, player_id):
          return 'has-money'
        db.players = poker.remove(db.players, player_id)
      if what == 'no':
        invited[key] = 'no'
      else:
        del invited[key]
    db.invited = invited
    if own and what != 'forget':
      answered(db, key, what)

  return change(night_db, write)[1]


def answered(night_db, key, state):
  """They said it themselves, so they know of the night, also whoever came with
  the host's link before their phone told them."""
  if night_db.special and not night_db.rehearsal:
    import poker_notify

    poker_notify.answered(night_db, key, state)


def invited_rows(night_db, off=()):
  """[{'user', 'state', 'told'}] of who was invited, those who haven't answered
  first: 'asked', 'in' or 'no', and 'off' for the ids just taken off the list
  who still don't know it. told: whether their invitation is out, the new one
  for whoever is asked again."""
  ids = [int(key) for key in list(night_db.invited or {}) + list(off)]
  told = (night_db.told or {}).get('people') or {}
  rows = []
  for user_db in ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids]) if ids else []:
    if user_db:
      key = str(user_db.key.id())
      seated = poker.find(night_db.players, poker.member_id(user_db.key.id()))
      state = 'off' if key in off else 'in' if seated else night_db.invited[key]
      rows.append({'user': user_db, 'state': state, 'told': told.get(key, 'no') != 'no'})
  order = ['asked', 'in', 'no', 'off']
  return sorted(
    rows, key=lambda r: (order.index(r['state']), (r['user'].nickname or r['user'].name).lower())
  )


def invitable(night_db):
  """[(User, in the Poker club)]: who the host can still put at the table,
  the Poker club first, by name."""
  taken = set(player['user'] for player in night_db.players or [] if player['user'])
  taken |= set(int(key) for key in night_db.invited or {})
  found = [
    (user_db, clubs.POKER in user_db.club_tags_keys())
    for user_db in model.User.members()
    if user_db.key.id() not in taken
  ]
  return sorted(found, key=lambda f: (not f[1], (f[0].nickname or f[0].name or '').lower()))


def user_dbs(night_db):
  """{user id: User} of the night's members (the deleted are left out)."""
  ids = [player['user'] for player in night_db.players or [] if player['user']]
  found = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids]) if ids else []
  return dict((user_db.key.id(), user_db) for user_db in found if user_db)


def when_text(night_db):
  """A special night says its year too: its name has the year before it."""
  local = to_local(night_db.starts_at)
  if not night_db.special:
    return local_text(local)
  day = i18n.format_date(local.date(), 'weekday')
  return '%s %d, %s' % (day, local.year, clock_text(local))


def day_text(night_db):
  """'26 Δεκεμβρίου 2026', the day it was in Greece when the night started."""
  return i18n.format_date(to_local(night_db.starts_at).date())


def local_text(local):
  """'Σάββατο 26 Δεκ, 21:00', in the reader's language."""
  return '%s, %s' % (i18n.format_date(local.date(), 'weekday'), clock_text(local))


def clock_text(local):
  """'21:00', or '02:00 μετά τα μεσάνυχτα': next to its date a start in the small
  hours reads like the night after it (Lipis, 2026-12-27)."""
  time = local.strftime('%H:%M')
  if local.hour >= SMALL_HOURS:
    return time
  return i18n.gettext('{time} μετά τα μεσάνυχτα', time=time).replace(' ', '\u00a0')


def small_hours(local):
  """The same in full, for where the date and the time stand apart: (which night
  it is, what hour). Empty for any other start."""
  _ = i18n.gettext
  if local.hour >= SMALL_HOURS:
    return '', ''
  new_year = (local.month, local.day) == (1, 1)
  night = _('Μετά τα μεσάνυχτα, αφού αλλάξει ο χρόνος') if new_year else _('Μετά τα μεσάνυχτα')
  hour = local.strftime('%-H:%M').removesuffix(':00')
  return night, _('{hour} το πρωί', hour=hour) if local.hour else ''


def soon(night_db, now=None):
  now = now or datetime.utcnow()
  return night_db.status == 'open' and night_db.starts_at - now < timedelta(hours=12)


###############################################################################
# Poker Elo: every closed tournament, in the order they were played
###############################################################################
def tournament_groups(night_db):
  """[[ids of 1st], [ids of 2nd], ...] of a finished tournament; nothing when
  it closed by itself before anyone went out: there is no result."""
  if poker_stats.undecided(night_db) and not poker_tour.replay(night_db.actions)[2]:
    return []
  return [pids for place, pids in poker_tour.standings(night_db.actions, night_db.deal) if place]


def played():
  """Every closed real night, cash or tournament, oldest first. Demo nights and
  rehearsals never count. An invitation only night counts from the moment it
  ends (Lipis, 2026-12-27)."""
  nights = [
    night_db
    for night_db in model.PokerNight.query(model.PokerNight.status == 'closed')
    if not night_db.demo and not night_db.rehearsal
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
