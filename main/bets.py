"""Bets between the players of the tennis ranking (Lipis, 2026-12-27: "Put your money
where your mouth is. We talk on the court"). They took the place of the challenges.

1. A player offers one: how many more sets each has to win against the other, and the
   dinner for two that the loser pays for (bet_places.py).
2. The other says yes, or makes an offer of their own and the first one answers, or says
   Κότα (chicken), which everybody sees for a week. An offer nobody answers goes away.
3. The captain of the Tennis club or an admin sets it. When one of the two is that
   already, the yes is enough.
4. From then on the sets count, with no deadline and no way out: "You play until you die
   or you retire as a player." The matches say who won (bet.py), and whoever leaves the
   ranking before that has lost.
5. Whoever lost pays for the two of them, never more than bet_places.LIMIT. The two say
   when it is, and that is an open invitation: any member asks to come, and one of the two
   says yes or no. Every guest adds a dinner for one and pays for it.
6. What the table orders, for the waiter with no prices, and who pays what of the bill, with
   the tip of whoever won, is in bet_order.py.
7. The last thing is one picture of the dinner. Until it is there, everybody sees who
   owes it, and after LATE_DAYS in red.

Two people have one bet at a time: they finish it, dinner and all, before the next one, and
the money that they have on somebody else's (slips.py) counts as one too. The last one that
isn't finished is on top of the tennis homepage until it is, and for a day more with the
picture. After that it is one of the old ones.

What each has to win is saved as "more sets" until the bet is on, and then as the sets
against each other in all, so every page shows the same score as their head-to-head."""

import collections
from datetime import date
from datetime import datetime
from datetime import timedelta
import uuid

from google.appengine.ext import ndb

import bet
import bet_order
import bet_places
import clubs
import i18n
import match_cache
import model
import rating
import slam_store

OFFER_DAYS = 7  # an offer waits for an answer this long
CHICKEN_DAYS = 7  # a Κότα stays for everybody to see this long
MAX_OFFERS = 2  # of one player, waiting for an answer
MOST_SETS = 100  # more, for one of the two
IDLE_DAYS = 21  # the homepage suggests a bet after this long without a match
NEWS_DAYS = 1  # a bet stays on the homepage this long with the picture of its dinner
LATE_DAYS = 7  # after more than these without its dinner, a bet gets impatient
MOST_GUESTS = 8  # at the dinner of the two

# One bet as the pages show it: db is None for the first one (bet.py), players are the
# challenger and the challenged, turn is the one of them who has to answer or who said
# Κότα, goals and now are as in bet.standing(), and stage is open, agreed, chicken, on or
# over. started is the day it was set and days is bet.days(), None before that. dinner is
# the picture that ends it (model.BetDinner), or None. at is when it is and guests who else
# wants to come to it. table is all that is saved of it, once the bet is over.
One = collections.namedtuple(
  'One',
  'db players turn goals now place stage legends started days dinner at guests table',
  defaults=(None, None, None, (), None),
)

# user is None for somebody who is not on the site, answer is what the two said to them.
Guest = collections.namedtuple('Guest', 'id user answer')
ASKED, YES, NO = 'asked', 'yes', 'no'

# What a match did for the bet of its two players: their keys in the order of the bet, its
# place, and now as in bet.standing(), right after the match.
Played = collections.namedtuple('Played', 'keys place now')


###############################################################################
# Who
###############################################################################
def can_take_part(user_db):
  """Only players of the ranking: members wait until they are put on it."""
  return bool(user_db and user_db.active and user_db.is_player)


def can_see(user_db):
  """Bets are for tennis people (Lipis, 2026-12-23): a member whose clubs are not tennis
  gets no sign of them. Visitors and new users see tennis as it is, and an admin always
  gets to one."""
  return bool(not user_db or user_db.in_lobby or user_db.tennis_first or user_db.admin)


def can_set(user_db):
  """Who sets a bet that the two agreed on: the captain of the Tennis club, whoever that
  is, and the admins (Lipis, 2026-12-27)."""
  return bool(user_db and user_db.active and (user_db.admin or slam_store.is_captain(user_db)))


def setters():
  """Everybody who can."""
  admin_dbs = model.User.query(model.User.admin == True).fetch()  # noqa: E712
  captain_dbs = model.User.query(model.User.owns == clubs.TENNIS).fetch()
  everybody = {user_db.key: user_db for user_db in admin_dbs + captain_dbs}
  return [user_db for user_db in everybody.values() if can_set(user_db)]


###############################################################################
# The bets there are
###############################################################################
def rows_between(first_key, second_key, but=None, until=None):
  """The matches of the two as bet.py takes them, oldest first. but: the key of one that
  doesn't count. until: the last one that does."""
  rows = []
  for match_db in reversed(match_cache.player_matches(first_key)):
    if second_key not in (match_db.player1_key, match_db.player2_key) or match_db.key == but:
      continue
    if until and match_cache.match_order(match_db) > match_cache.match_order(until):
      break
    sets = [match_db.player1_sets or 0, match_db.player2_sets or 0]
    rows.append((match_db.date, *(sets if match_db.player1_key == first_key else sets[::-1])))
  return rows


def is_gone(bet_db, now=None):
  """An offer that nobody answered, or a Κότα that everybody has seen."""
  now = now or datetime.utcnow()
  if bet_db.status == 'open':
    return bet_db.offered < now - timedelta(OFFER_DAYS)
  if bet_db.status == 'chicken':
    return bet_db.answered < now - timedelta(CHICKEN_DAYS)
  return False


def _complete(shown, dinner_dbs):
  """With its days, and once it is over with its dinner. dinner_dbs: every one there is by
  its ref, where many bets are shown."""
  over, days = shown.stage == 'over', None
  if shown.started:
    days = bet.days(shown.started, shown.now['day'] if over else slam_store.today())
  if not over:
    return shown._replace(days=days)
  ref = ref_of(shown.db)
  dinner_db = model.BetDinner.get_by_id(ref) if dinner_dbs is None else dinner_dbs.get(ref)
  dinner_db = dinner_db or model.BetDinner(id=ref)
  return shown._replace(
    days=days,
    dinner=dinner_db if dinner_db.version else None,
    at=dinner_db.at,
    guests=_guests(dinner_db),
    table=dinner_db,
  )


def _guests(dinner_db):
  """In the order that they asked."""
  keys = {
    guest_id: ndb.Key(model.User, int(guest_id))
    for guest_id in dinner_db.guests
    if guest_id.isdecimal()
  }
  user_dbs = dict(zip(keys, ndb.get_multi(keys.values())))
  return [
    Guest(guest_id, user_dbs.get(guest_id), answer)
    for guest_id, answer in dinner_db.guests.items()
    if guest_id not in keys or (user_dbs[guest_id] and user_dbs[guest_id].active)
  ]


def first(dinner_dbs=None):
  """The first bet of all, or None without one of its two."""
  usernames = [side.username for side in bet.SIDES]
  found = model.User.query(model.User.username.IN(usernames)).fetch()
  player_dbs = sorted(
    (player_db for player_db in found if player_db.active),
    key=lambda player_db: usernames.index(player_db.username),
  )
  if len(player_dbs) < len(usernames):
    return None
  goals = [side.goal for side in bet.SIDES]
  now = bet.standing(rows_between(*(player_db.key for player_db in player_dbs)), goals)
  stage = 'on' if now['winner'] is None else 'over'
  legends = [side.legend for side in bet.SIDES]
  shown = One(None, player_dbs, None, goals, now, bet.PLACE, stage, legends, bet.STARTED)
  return _complete(shown, dinner_dbs)


def one(bet_db, player_dbs=None, dinner_dbs=None):
  """A saved bet for the pages, or None when it's gone or one of its two left. Off the
  ranking they have nothing to answer or to set any more (for one that is on: retire())."""
  player_dbs = player_dbs or ndb.get_multi([bet_db.challenger_key, bet_db.challenged_key])
  waits = bet_db.status in ('open', 'agreed')
  if is_gone(bet_db) or not all(
    can_take_part(player_db) if waits else player_db and player_db.active
    for player_db in player_dbs
  ):
    return None
  rows = rows_between(bet_db.challenger_key, bet_db.challenged_key)
  goals = bet_db.goals or [sum(row[n + 1] for row in rows) + bet_db.sets[n] for n in (0, 1)]
  turn, retired = 0 if bet_db.turn_key == bet_db.challenger_key else 1, None
  if bet_db.status == 'retired':
    retired = turn, slam_store.local_date(bet_db.answered)
  now = bet.standing(rows, goals, retired)
  stage = 'over' if now['winner'] is not None else bet_db.status
  legends = bet.legends([player_db.username for player_db in player_dbs])
  started = slam_store.local_date(bet_db.put_on)
  shown = One(
    bet_db, player_dbs, player_dbs[turn], goals, now, bet_db.place, stage, legends, started
  )
  return _complete(shown, dinner_dbs)


def by_id(bet_id):
  # Anybody can type a number in an address, and only these are ids.
  bet_db = model.Bet.get_by_id(bet_id) if 0 < bet_id < 2**63 else None
  return one(bet_db) if bet_db else None


FIRST = 'first'


def ref_of(bet_db):
  """What the picture of its dinner goes by: its id, and FIRST for the first one."""
  return str(bet_db.key.id()) if bet_db else FIRST


def by_ref(ref):
  if ref == FIRST:
    return first()
  shown = by_id(int(ref)) if ref.isdecimal() else None
  return shown if shown and ref_of(shown.db) == ref else None


def everything():
  """Every bet there is, the newest first, with the first of all at the end."""
  bet_dbs = sorted(model.Bet.query().fetch(), key=lambda bet_db: bet_db.offered, reverse=True)
  keys = list({key for bet_db in bet_dbs for key in (bet_db.challenger_key, bet_db.challenged_key)})
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  dinner_dbs = {dinner_db.key.id(): dinner_db for dinner_db in model.BetDinner.query().fetch()}
  found = [
    one(bet_db, [user_dbs[bet_db.challenger_key], user_dbs[bet_db.challenged_key]], dinner_dbs)
    for bet_db in bet_dbs
  ]
  return [shown for shown in [*found, first(dinner_dbs)] if shown]


def is_in(shown, user_db):
  return any(player_db.key == user_db.key for player_db in shown.players)


def to_do(shown, user_db):
  """What this bet waits for from them: 'answer', 'set', 'guests' (somebody wants to come
  to the dinner) or None."""
  if not user_db:
    return None
  if shown.stage == 'open' and shown.turn.key == user_db.key:
    return 'answer'
  if asking(shown, user_db):
    return 'guests'
  return 'set' if shown.stage == 'agreed' and can_set(user_db) else None


def asking(shown, user_db):
  """The guests that wait for a yes or a no from them."""
  if not runs_dinner(shown, user_db):
    return []
  return [guest for guest in shown.guests if guest.answer == ASKED]


def mine(all_bets, user_db):
  """What the homepage has for them: (whatever waits for them, the others of their own
  that are not old yet)."""
  waiting = [shown for shown in all_bets if to_do(shown, user_db)]
  own = [shown for shown in all_bets if is_in(shown, user_db) and is_news(shown.dinner)]
  return waiting, [shown for shown in own if shown not in waiting]


def is_unfinished(shown):
  """It is on, or over with the dinner still to come."""
  return shown.stage == 'on' or bool(owes(shown))


def on_top(all_bets):
  """The one on top of the tennis homepage (Lipis, 2026-12-27: "the unpaid unfinished bet,
  have it there until it's gonna be done"), or None. First a dinner that they just had, for
  as long as it is news, then the one that is owed the longest, and then the last bet that
  was set."""
  had = [shown for shown in all_bets if shown.dinner and is_news(shown.dinner)]
  owed = [shown for shown in all_bets if owes(shown)]
  on = [shown for shown in all_bets if shown.stage == 'on']
  if had:
    return max(had, key=lambda shown: shown.dinner.created)
  if owed:
    return min(owed, key=lambda shown: shown.now['day'])
  return max(on, key=lambda shown: shown.started, default=None)


def busy(all_bets, user_db):
  """{the key of a player: the bet that the two of them have to finish first}."""
  found = {}
  for shown in all_bets:
    if (shown.stage != 'over' or owes(shown)) and is_in(shown, user_db):
      found.update({player_db.key: shown for player_db in shown.players})
  found.pop(user_db.key, None)
  return found


def offers_of(all_bets, user_key):
  """How many of theirs wait for an answer."""
  return len(
    [shown for shown in all_bets if shown.stage == 'open' and shown.db.challenger_key == user_key]
  )


def problem(challenger_db, challenged_db, all_bets):
  """None if the first may offer the second a bet, otherwise why not. Whether they have one
  to finish first is another question (control/bet.py, busy_with)."""
  if not can_take_part(challenger_db) or not can_take_part(challenged_db):
    return 'not_player'
  if challenger_db.key == challenged_db.key:
    return 'not_player'
  return 'max' if offers_of(all_bets, challenger_db.key) >= MAX_OFFERS else None


def one_set(first_db, second_db):
  """How likely the first is to win a set against the second."""
  elo_chance = rating.probability(second_db.elo, first_db.elo)
  return bet.one_set(rows_between(first_db.key, second_db.key), elo_chance)


def even(first_db, second_db):
  """The sets that the site suggests to the two."""
  return bet.even(one_set(first_db, second_db))


def chance(shown):
  """How likely the first of the two is to win a bet that is on, from where it is now."""
  return bet.chance(shown.now['left'], one_set(*shown.players))


###############################################################################
# What the players, the captain and the admins do
###############################################################################
def are_fine(sets, place):
  """Whether that is a bet: enough sets for both, and a place that is on the list."""
  return place in bet_places.PLACES and all(1 <= more <= MOST_SETS for more in sets)


def offer(challenger_db, challenged_db, sets, place):
  # Whatever nobody sees anymore goes here: a page that is only looked at saves nothing.
  ndb.delete_multi([bet_db.key for bet_db in model.Bet.query().fetch() if is_gone(bet_db)])
  bet_db = model.Bet(
    challenger_key=challenger_db.key,
    challenged_key=challenged_db.key,
    turn_key=challenged_db.key,
    sets=list(sets),
    place=place,
    offered=datetime.utcnow(),
  )
  bet_db.put()
  return bet_db


def counter(bet_db, sets, place):
  """An offer in the place of the one that they had to answer: now the other does."""
  bet_db.sets, bet_db.place = list(sets), place
  bet_db.turn_key = bet_db.other(bet_db.turn_key)
  bet_db.offered = datetime.utcnow()
  bet_db.put()


def accept(shown):
  """Yes. It is on at once when one of the two could set it anyway."""
  shown.db.status, shown.db.answered = 'agreed', datetime.utcnow()
  if any(can_set(player_db) for player_db in shown.players):
    put_on(shown.db, shown.db.answered)
  shown.db.put()


def put_on(bet_db, now=None):
  """From now on the sets count. The caller saves it."""
  rows = rows_between(bet_db.challenger_key, bet_db.challenged_key)
  bet_db.goals = [sum(row[n + 1] for row in rows) + bet_db.sets[n] for n in (0, 1)]
  bet_db.status, bet_db.put_on = 'on', now or datetime.utcnow()


def chicken(bet_db):
  bet_db.status, bet_db.answered = 'chicken', datetime.utcnow()
  bet_db.put()


def retire():
  """Whoever isn't on the ranking any more has lost the bets of theirs that were on. Somebody
  who is back on it the same day was off by mistake, and theirs go on. The bets that this
  ended."""
  now, ended, back = datetime.utcnow(), [], []
  for bet_db in model.Bet.query(model.Bet.status.IN(['on', 'retired'])).fetch():
    shown = one(bet_db)
    if not shown:
      continue
    off = [player_db.key for player_db in shown.players if not player_db.is_player]
    if off and shown.stage == 'on':
      bet_db.populate(status='retired', turn_key=off[0], answered=now)
      ended.append(bet_db)
    elif bet_db.status == 'retired' and bet_db.turn_key not in off:
      if slam_store.local_date(bet_db.answered) == slam_store.local_date(now):
        bet_db.status = 'on'
        back.append(bet_db)
  ndb.put_multi(ended + back)
  return [one(bet_db) for bet_db in ended]


def settled_by(match_db):
  """The bets that this match settled, for the notification."""
  keys = [match_db.player1_key, match_db.player2_key]
  found = []
  for shown in everything():
    player_keys = [player_db.key for player_db in shown.players]
    if shown.stage != 'over' or shown.now['retired'] is not None:
      continue
    if set(player_keys) == set(keys):
      if bet.settled(rows_between(*player_keys, but=match_db.key), shown.goals)[0] is None:
        found.append(shown)
  return found


def _on(keys, at, day):
  """The bets that these two had put on before that moment, and that day for the first one of
  all, also when they are over: [(the two in the order of the bet, their goals, its place)]."""
  had = [
    ([bet_db.challenger_key, bet_db.challenged_key], bet_db.goals, bet_db.place)
    for bet_db in model.Bet.query().fetch()
    if {bet_db.challenger_key, bet_db.challenged_key} == set(keys)
    and bet_db.put_on
    and bet_db.put_on < at
    and (bet_db.status != 'retired' or at < bet_db.answered)
  ]
  found = {db.username: db.key for db in ndb.get_multi(keys) if db and db.active}
  if day >= bet.STARTED and set(found) == {side.username for side in bet.SIDES}:
    sides = [found[side.username] for side in bet.SIDES]
    had.append((sides, [side.goal for side in bet.SIDES], bet.PLACE))
  return had


def played_for(match_db):
  """The bet that a match counted for: a Played, or None. It did when it was logged after the
  two had put the bet on, up to the one that settled it. now is how the bet stood right after
  it, so an old match always says the same."""
  keys, logged = [match_db.player1_key, match_db.player2_key], match_db.created or datetime.min
  for player_keys, goals, place in _on(keys, logged, match_db.date):
    rows = rows_between(*player_keys, until=match_db)
    if bet.settled(rows[:-1], goals)[0] is None:
      return Played(player_keys, place, bet.standing(rows, goals))
  return None


def playing_for(live_db):
  """The place (bet_places.py) of the bet that a live match is for, or None. While they play
  that is the one they have on, and then the one that it counted for."""
  if live_db.status == 'over':
    match_db = live_db.match_key.get() if live_db.match_key else None
    played = played_for(match_db) if match_db else None
    return played.place if played else None
  for player_keys, goals, place in _on(live_db.player_keys, datetime.utcnow(), slam_store.today()):
    if bet.settled(rows_between(*player_keys), goals)[0] is None:
      return place
  return None


###############################################################################
# The dinner
###############################################################################
SIZES = ('full', 'thumb')


def owes(shown):
  """Who still owes the dinner: whoever lost, until there is a picture of it."""
  return loser(shown) if shown.stage == 'over' and not shown.dinner else None


def owed_days(shown):
  """For how many days, 0 on the day the bet was over."""
  return max((slam_store.today() - shown.now['day']).days, 0)


def is_planned(shown):
  """Whether it has a time, and still a day after it, for the picture."""
  return bool(owes(shown) and shown.at and datetime.utcnow() < shown.at + timedelta(NEWS_DAYS))


def is_late(shown):
  """Whether it's time to get it done already (Lipis, 2026-12-27)."""
  if not owes(shown) or shown.table.bill:  # they had it, and only the picture is missing
    return False
  return owed_days(shown) > LATE_DAYS and not is_planned(shown)


def is_news(dinner_db):
  """Whether a bet is still for the homepage: until there is a picture of its dinner, and
  for a day with it."""
  if not dinner_db or not dinner_db.version:
    return True
  return datetime.utcnow() - dinner_db.created < timedelta(NEWS_DAYS)


@ndb.transactional()
def _change_dinner(ref, change):
  """change() gets the dinner as it is now, or a new one, and it is saved as that leaves
  it: a guest may answer while the picture comes in."""
  dinner_db = model.BetDinner.get_by_id(ref, use_cache=False) or model.BetDinner(id=ref)
  change(dinner_db)
  dinner_db.put()


def may_add_dinner(shown, user_db):
  """The picture is for the two of them to add, or for whoever sets the bets."""
  return bool(
    shown and user_db and shown.stage == 'over' and (is_in(shown, user_db) or can_set(user_db))
  )


def dinner_keys(ref):
  return [ndb.Key(model.BetImage, '%s-%s' % (ref, size)) for size in SIZES] + [
    ndb.Key(model.BetDinner, ref)
  ]


def save_dinner(ref, user_db, images, size):
  """Its picture, in the place of the one before. images: the JPEGs of SIZES."""

  def change(dinner_db):
    dinner_db.populate(
      user_key=user_db.key,
      version=uuid.uuid4().hex,
      width=size[0],
      height=size[1],
      created=dinner_db.created or datetime.utcnow(),
    )

  # The images first: a dinner that is there can always be shown.
  *image_keys, _dinner_key = dinner_keys(ref)
  ndb.put_multi([model.BetImage(key=key, data=data) for key, data in zip(image_keys, images)])
  _change_dinner(ref, change)


def delete_picture(ref):
  """The dinner is owed again, to the same guests."""

  def change(dinner_db):
    dinner_db.populate(user_key=None, version=None, width=None, height=None, created=None)

  _change_dinner(ref, change)
  *image_keys, _dinner_key = dinner_keys(ref)
  ndb.delete_multi(image_keys)


###############################################################################
# The table: when, and who else comes
###############################################################################
def runs_dinner(shown, user_db):
  """The two say when it is and who else comes, for as long as it is owed."""
  return bool(shown and user_db and owes(shown) and is_in(shown, user_db))


def is_member(user_db):
  """Of any club: anybody can sign in."""
  return bool(user_db and user_db.active and (user_db.admin or user_db.club_tags_keys()))


def coming(shown):
  """How many guests to count on."""
  return len([guest for guest in shown.guests if guest.answer == YES])


def is_open(shown, now=None):
  """Whether any member may ask to come: once it has a time, until then."""
  if not owes(shown) or not shown.at or (now or datetime.utcnow()) >= shown.at:
    return False
  return coming(shown) < MOST_GUESTS


def guest_of(shown, user_db):
  """Their place at the table of this bet, or None."""
  if not shown or not user_db:
    return None
  return next((guest for guest in shown.guests if guest.id == str(user_db.key.id())), None)


def when_text(shown):
  """When the dinner is, 'today at 17:30', in Greek time and in the language of the moment."""
  local = slam_store.to_local(shown.at)
  days, time = (local.date() - slam_store.today()).days, local.strftime('%H:%M')
  if days == 0:
    return i18n.gettext('Σήμερα στις {time}', time=time)
  if days == 1:
    return i18n.gettext('Αύριο στις {time}', time=time)
  return '%s, %s' % (i18n.format_date(local.date(), 'weekday'), time)


def set_time(ref, at):
  """at: UTC, as everything that is saved."""

  def change(dinner_db):
    dinner_db.at = at

  _change_dinner(ref, change)


def ask(shown, user_db):
  """They want to come. Whether they hadn't asked before: a no is for good."""
  if not is_open(shown) or not is_member(user_db):
    return False
  if is_in(shown, user_db) or guest_of(shown, user_db):
    return False
  _seat(ref_of(shown.db), str(user_db.key.id()), ASKED)
  return True


def answer(shown, guest_id, said):
  """What one of the two says to a guest. Whether it changed anything."""
  guest = next((guest for guest in shown.guests if guest.id == guest_id), None)
  full = said == YES and coming(shown) >= MOST_GUESTS
  if not guest or not guest.user or guest.answer == said or full:
    return False
  _seat(ref_of(shown.db), guest_id, said)
  return True


def next_other(shown):
  """The id of one more guest who is not on the site, None with no place left. It is on
  the button that adds them, so that a second tap by a slip doesn't add two."""
  taken = [guest.id for guest in shown.guests]
  free = ['x%d' % n for n in range(1, MOST_GUESTS + 1) if 'x%d' % n not in taken]
  return free[0] if free and coming(shown) < MOST_GUESTS else None


def add_other(shown, guest_id):
  if guest_id == next_other(shown):
    _seat(ref_of(shown.db), guest_id, YES)


def _seat(ref, guest_id, said):
  def change(dinner_db):
    dinner_db.guests = {**dinner_db.guests, guest_id: said}

  _change_dinner(ref, change)


def take_off(ref, *guest_ids):
  """With what they drink."""

  def change(dinner_db):
    dinner_db.guests = {
      guest_id: said for guest_id, said in dinner_db.guests.items() if guest_id not in guest_ids
    }
    dinner_db.changes = [one for one in dinner_db.changes if one['who'] not in guest_ids]

  _change_dinner(ref, change)


def forget_guests(user_ids):
  """These members are gone, and so are their places at the dinners."""
  guest_ids = {str(user_id) for user_id in user_ids}
  for dinner_db in model.BetDinner.query().fetch():
    if guest_ids & set(dinner_db.guests):
      take_off(dinner_db.key.id(), *guest_ids)


def table_news(ref, at):
  """Who hears when the dinner is, if that is still the time: (the bet, everybody), once,
  and after that only the ones at the table, or None."""
  shown = by_ref(ref)
  if not shown or not owes(shown) or shown.at != at or at < datetime.utcnow():
    return None
  first_time = []

  def change(dinner_db):
    first_time[:] = [not dinner_db.told]
    dinner_db.told = True

  _change_dinner(ref, change)
  return shown, first_time[0]


###############################################################################
# The order and the bill
###############################################################################
BILLS = range(10, 10_000)  # euros: anything else is a typo

# What somebody puts on the table: user is None for a guest who is not on the site, and why
# is 'two' (whoever lost pays for both), 'guest', 'over' (what whoever won pays when the two
# had more than LIMIT) or 'tip'.
Share = collections.namedtuple('Share', 'user cents why')


def winner(shown):
  return shown.players[shown.now['winner']]


def loser(shown):
  return shown.players[1 - shown.now['winner']]


def order(shown):
  """What is on the table of a bet that is over (bet_order.py)."""
  guests = [guest.id for guest in shown.guests if guest.answer == YES]
  return bet_order.Order(bet_places.PLACES[shown.place], guests, shown.table.changes)


def is_going(shown):
  """Whether the order can still change and the bill come. The picture doesn't end that: it
  is often there before the food is gone."""
  return shown.stage == 'over' and is_news(shown.dinner)


def has_begun(shown, now=None):
  """Whether the bill may come: from the time of the dinner on, or when they never said one."""
  return not shown.at or (now or datetime.utcnow()) >= shown.at


def seat_of(shown, user_db):
  """Who they are at the table: TWO for the two of the bet, their own id for a guest who
  comes, and None for everybody else."""
  if not shown or not user_db or shown.stage != 'over':
    return None
  if is_in(shown, user_db):
    return bet_order.TWO
  guest = guest_of(shown, user_db)
  return guest.id if guest and guest.answer == YES else None


def orders_for(shown, user_db):
  """Whose part of the order they can change: their own, and the two also see to the guests
  who are not on the site."""
  seat = seat_of(shown, user_db)
  if not seat or not is_going(shown):
    return []
  others = [guest_id for guest_id in order(shown).guests if guest_id.startswith('x')]
  return [seat, *others] if seat == bet_order.TWO else [seat]


def change_order(shown, change):
  """change() gets the order as it is now, and says what the changes of it are from here on,
  or None to leave it."""

  def save(dinner_db):
    changes = change(order(shown)._replace(changes=dinner_db.changes))
    if changes is not None:
      dinner_db.changes = changes

  _change_dinner(ref_of(shown.db), save)


def set_bill(ref, cents):
  def change(dinner_db):
    dinner_db.bill = cents

  _change_dinner(ref, change)


def set_tip(ref, percent):
  def change(dinner_db):
    dinner_db.tip = percent

  _change_dinner(ref, change)


def tip_of(shown):
  """In %: the smallest, until whoever won picks another."""
  return shown.table.tip or bet_order.TIPS[0]


def shares(shown):
  """[Share] of everybody at the table, whoever lost first: of the bill and with the tip
  once it's in, and about that much before."""
  bill, table = shown.table.bill, order(shown)
  users = {guest.id: guest.user for guest in shown.guests}
  lost, theirs, over = bet_order.pays(table, bill or bet_order.total(table) * 100)
  found = [Share(loser(shown), lost, 'two')]
  found += [Share(users[guest_id], cents, 'guest') for guest_id, cents in theirs.items()]
  if over:
    found.append(Share(winner(shown), over, 'over'))
  if bill:
    tip = bet_order.with_tip(bill, tip_of(shown)) - bill
    found.append(Share(winner(shown), tip, 'tip'))
  return found


def puts(shown, user_db):
  """How much of it is theirs, in cents."""
  return sum(share.cents for share in shares(shown) if share.user and share.user.key == user_db.key)


###############################################################################
# Whom to bet with
###############################################################################
def opponents(user_db):
  """Every other player of the ranking, the ones you've played least (or never) first:
  [(user_db, matches together, last played date or None)]."""
  counts, last = {}, {}
  for match_db in match_cache.player_matches(user_db.key):
    is_first = match_db.player1_key == user_db.key
    other = match_db.player2_key if is_first else match_db.player1_key
    counts[other] = counts.get(other, 0) + 1
    if other not in last or match_db.date > last[other]:
      last[other] = match_db.date
  rows = [
    (player_db, counts.get(player_db.key, 0), last.get(player_db.key))
    for player_db in model.User.players()
    if player_db.key != user_db.key and can_take_part(player_db)
  ]
  rows.sort(key=lambda r: (r[1], r[2] or date.min, (r[0].nickname or r[0].name).lower()))
  return rows


def should_nudge(user_db, all_bets, today=None):
  """The homepage's "bet with somebody": players who haven't played for IDLE_DAYS (or
  ever) and can still make an offer."""
  if not can_take_part(user_db):
    return False
  if user_db.seen and ((today or slam_store.today()) - user_db.seen).days < IDLE_DAYS:
    return False
  return offers_of(all_bets, user_db.key) < MAX_OFFERS
