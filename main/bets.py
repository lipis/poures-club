"""Bets between the players of the tennis ranking (Lipis, 2026-12-27: "Put your money
where your mouth is. We talk on the court"). They took the place of the challenges.

1. A player offers one: how many more sets each has to win against the other, and the
   dinner for two that the winner pays for (bet_places.py).
2. The other says yes, or makes an offer of their own and the first one answers, or says
   Κότα (chicken), which everybody sees for a week. An offer nobody answers goes away.
3. The captain of the Tennis club or an admin sets it. When one of the two is that
   already, the yes is enough.
4. From then on the sets count, with no deadline and no way out: "You play until you die
   or you retire as a player." The matches say who won (bet.py), and whoever leaves the
   ranking before that has lost.
5. Whoever won pays for the two of them, never more than bet_places.LIMIT, and whoever lost
   leaves the tip (Lipis, 2026-12-29: "winner pays..loser the tip"). From here the club is
   the one who takes care of it (Lipis, 2026-12-28: "Should be happening seamlessly with our
   agents"). Everybody says what they drink and nothing else. The two also say when it is and
   whom they invite, any other member may ask to come, and every guest pays for themselves
   (bet_guests.py).
6. What the table orders, for the waiter with no prices, and who pays what of the bill is
   worked out in bet_order.py. Somebody at the table may take all of the bill. The waiter
   gets one payment for everybody (Lipis, 2026-12-31: "it will be one transaction with the
   waiter"): the names, with what each of them puts, are for the table.
7. The two also say if they want paparazzi (Lipis, 2026-12-30), and Poures TV is for
   everybody. With a yes of both it says where the dinner is and who is said to come. With
   one no it has nothing but a blurry photo and "no comment" (control/dinner_news.py).
8. The last thing is one picture of the dinner. Until it is there, everybody sees who
   owes it, and after LATE_DAYS in red.

Two people have one bet at a time: they finish it, dinner and all, before the next one. The
last one that isn't finished is on top of the tennis homepage until it is, and for a day more
with the picture. After that it is one of the old ones.

What each has to win is saved as "more sets" until the bet is on, and then as the sets
against each other in all, so every page shows the same score as their head-to-head."""

import collections
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
import secrets
import uuid

from google.appengine.ext import ndb

import bet
import bet_guests
import bet_order
import bet_places
import clubs
import i18n
import match_cache
import model
from once import once
import rating
import slam_store

OFFER_DAYS = 7  # an offer waits for an answer this long
CHICKEN_DAYS = 7  # a Κότα stays for everybody to see this long
MAX_OFFERS = 2  # of one player, waiting for an answer
MOST_SETS = 100  # more, for one of the two
IDLE_DAYS = 21  # the homepage suggests a bet after this long without a match
NEWS_DAYS = 1  # a bet stays on the homepage this long with the picture of its dinner
LATE_DAYS = 7  # after more than these without its dinner, a bet gets impatient

# One bet as the pages show it: db is None for the first one (bet.py), players are the
# challenger and the challenged, turn is the one of them who has to answer or who said
# Κότα, goals and now are as in bet.standing(), and stage is open, agreed, chicken, on or
# over. started is the day it was set and days is bet.days(), None before that. dinner is
# the picture that ends it (model.BetDinner), or None. at is when it is, and guests are the
# ones with a place at it, or without (bet_guests.Guest, with their user). table is all that
# is saved of it, once the bet is over.
One = collections.namedtuple(
  'One',
  'db players turn goals now place stage legends started days dinner at guests table',
  defaults=(None, None, None, (), None),
)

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
  """In the order that they came."""
  found = bet_guests.load(dinner_db.guests)
  keys = {
    guest_id: ndb.Key(model.User, int(guest_id))
    for guest_id, guest in found.items()
    if not bet_guests.is_outside(guest)
  }
  user_dbs = dict(zip(keys, ndb.get_multi(keys.values())))
  return [
    guest._replace(user=user_dbs.get(guest.id))
    for guest in found.values()
    if guest.id not in keys or (user_dbs[guest.id] and user_dbs[guest.id].active)
  ]


def _no_phones(dinner_db):
  return bet_guests.save(bet_guests.forget_phones(bet_guests.load(dinner_db.guests)))


def first(dinner_dbs=None):
  """The first bet of all, or None without one of its two."""
  player_dbs = [model.User.known(side.username) for side in bet.SIDES]
  if not all(player_db and player_db.active for player_db in player_dbs):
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
  legends = bet.legends([player_db.known_as for player_db in player_dbs])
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


def is_first(shown):
  """The first of them all, No. 1 of Stoixismash (Lipis, 2026-12-31)."""
  return shown.db is None


def by_ref(ref):
  if ref == FIRST:
    return first()
  shown = by_id(int(ref)) if ref.isdecimal() else None
  return shown if shown and ref_of(shown.db) == ref else None


@once
def _saved():
  return model.Bet.query().fetch()


@once
def dinners():
  return model.BetDinner.query().fetch()


@once
def everything():
  """Every bet there is, the newest first, with the first of all at the end."""
  bet_dbs = sorted(_saved(), key=lambda bet_db: bet_db.offered, reverse=True)
  keys = list({key for bet_db in bet_dbs for key in (bet_db.challenger_key, bet_db.challenged_key)})
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  dinner_dbs = {dinner_db.key.id(): dinner_db for dinner_db in dinners()}
  found = [
    one(bet_db, [user_dbs[bet_db.challenger_key], user_dbs[bet_db.challenged_key]], dinner_dbs)
    for bet_db in bet_dbs
  ]
  return [shown for shown in [*found, first(dinner_dbs)] if shown]


def is_in(shown, user_db):
  return any(player_db.key == user_db.key for player_db in shown.players)


def to_do(shown, user_db):
  """What this bet waits for from them: 'answer', 'set', 'guests' (somebody wants to come
  to the dinner), 'come' (they are invited to it) or None."""
  if not user_db:
    return None
  if shown.stage == 'open' and shown.turn.key == user_db.key:
    return 'answer'
  if asking(shown, user_db):
    return 'guests'
  if owes(shown) and stand(shown, id_of(user_db)) == bet_guests.INVITED:
    return 'come'
  return 'set' if shown.stage == 'agreed' and can_set(user_db) else None


def asking(shown, user_db):
  """The guests that wait for a yes or a no from them."""
  if not runs_dinner(shown, user_db):
    return []
  return [guest for guest in shown.guests if guest.said == bet_guests.ASKED]


def mine(all_bets, user_db):
  """What the homepage has for them: (whatever waits for them, the others of their own
  that are not old yet)."""
  waiting = [shown for shown in all_bets if to_do(shown, user_db)]
  own = [shown for shown in all_bets if is_in(shown, user_db) and is_news(shown.dinner)]
  return waiting, [shown for shown in own if shown not in waiting]


def dinners_of(user_db):
  """The bets whose dinner they are invited to or go to. Every member may, and for the ones
  whose clubs are not tennis this is all there is of a bet on their homepage (can_see)."""
  who = id_of(user_db)
  found = [
    by_ref(dinner_db.key.id())
    for dinner_db in model.BetDinner.query().fetch()
    if who in dinner_db.guests and not dinner_db.version
  ]
  return [
    shown for shown in found if shown and owes(shown) and stand(shown, who) in bet_guests.KEEPS
  ]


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
  to finish first is another question (busy())."""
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
  """How likely the first of the two is to win a bet that isn't over, from where it is now."""
  return bet.chance(shown.now['left'], one_set(*shown.players))


def percents(shown):
  """The same for both of them, in whole numbers. Nobody has it in their pocket before the end."""
  first = min(max(round(100 * chance(shown)), 1), 99)
  return [first, 100 - first]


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
    for bet_db in _saved()
    if {bet_db.challenger_key, bet_db.challenged_key} == set(keys)
    and bet_db.put_on
    and bet_db.put_on < at
    and (bet_db.status != 'retired' or at < bet_db.answered)
  ]
  found = {db.known_as: db.key for db in ndb.get_multi(keys) if db and db.active}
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
  that is the one they have on, and then the one that it counted for. Nothing is for one off the
  tour."""
  if live_db.off_tour:
    return None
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
  """Who still owes the dinner: whoever won, until there is a picture of it."""
  return winner(shown) if shown.stage == 'over' and not shown.dinner else None


def owed_days(shown):
  """For how many days, 0 on the day the bet was over."""
  return max((slam_store.today() - shown.now['day']).days, 0)


PLAN, SET, ON, PAID = 'plan', 'set', 'on', 'paid'


def phase(shown, now=None):
  """How far the dinner of a bet that is over has come: PLAN without a day, or when that went
  by and they had none, SET with a day, ON from the start of it, and PAID with the bill."""
  if shown.stage != 'over':
    return None
  if shown.table.bill:
    return PAID
  now = now or datetime.utcnow()
  if shown.at and now < shown.at:
    return SET
  if shown.dinner or (shown.at and now < shown.at + timedelta(NEWS_DAYS)):
    return ON
  return PLAN


def is_planned(shown):
  """Whether it has a time, and still a day after it, for the picture."""
  return bool(owes(shown) and phase(shown) in (SET, ON))


def is_late(shown):
  """Whether it's time to get it done already (Lipis, 2026-12-27)."""
  if not owes(shown) or phase(shown) != PLAN:  # with the bill in, only the picture is missing
    return False
  return owed_days(shown) > LATE_DAYS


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
      guests=_no_phones(dinner_db),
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
# The table: who comes, and when
###############################################################################
def id_of(user_db):
  """How a member is called in what is saved of a dinner."""
  return str(user_db.key.id())


def runs_dinner(shown, user_db):
  """The two say when it is and who else comes, for as long as it is owed."""
  return bool(shown and user_db and owes(shown) and is_in(shown, user_db))


def is_member(user_db):
  """Of any club: anybody can sign in."""
  return bool(user_db and user_db.active and (user_db.admin or user_db.club_tags_keys()))


def _start(shown):
  """What the order and the news of the guests go by. None without a day, and when that went
  by without a dinner."""
  return shown.at if phase(shown) != PLAN else None


def as_two(shown, guest):
  """Where a guest is for the two, and for everybody else at the table."""
  return bet_guests.by_two(guest, datetime.utcnow(), _start(shown))


def comes(shown, guest):
  return as_two(shown, guest) == bet_guests.YES


def coming(shown):
  """How many guests to count on."""
  return len([guest for guest in shown.guests if comes(shown, guest)])


def guest_of(shown, who):
  """Their place at the table of this bet, or None."""
  return next((guest for guest in shown.guests if guest.id == who), None) if shown else None


def stand(shown, who):
  """Where somebody is as far as they know: TWO, one of the states of bet_guests.py, or None
  for whoever has nothing to do with this dinner."""
  if any(id_of(player_db) == who for player_db in shown.players):
    return bet_order.TWO
  guest = guest_of(shown, who)
  return guest and bet_guests.by_guest(guest, datetime.utcnow(), _start(shown))


def is_out(shown, guest):
  """Whether the others know where a guest is by now."""
  return bet_guests.is_out(guest, datetime.utcnow(), _start(shown))


def has_place(shown):
  return bet_guests.taken({guest.id: guest for guest in shown.guests}) < bet_guests.MOST


def is_open(shown):
  """Whether any member may ask to come: from the end of the bet until the dinner starts."""
  return bool(owes(shown) and phase(shown) in (PLAN, SET) and has_place(shown))


def company(shown):
  """[(a member, where they are for the two)] of everybody that the two may invite, whoever
  plays with them the most first. Whoever asked to come waits for an answer somewhere else."""
  games = collections.Counter()
  for player_db in shown.players:
    for match_db in match_cache.player_matches(player_db.key):
      games.update((match_db.player1_key, match_db.player2_key))
  said = {guest.id: as_two(shown, guest) for guest in shown.guests}
  rows = [
    (user_db, said.get(id_of(user_db)))
    for user_db in model.User.members()
    if is_member(user_db) and not is_in(shown, user_db)
  ]
  return sorted(
    (row for row in rows if row[1] != bet_guests.ASKED),
    key=lambda row: (
      -games[row[0].key],
      not row[0].founder,
      (row[0].nickname or row[0].name).lower(),
    ),
  )


# A chair at the table. comes: somebody sits on it, and isn't only invited or asking.
Seat = collections.namedtuple('Seat', 'who name user comes')


def sides(shown, who, asks_db=None):
  """The table from above: [Seat] of its two sides, with the two of the bet in the middle of
  them, across from each other. The two also see whom they wait for, and everybody else only
  who comes and their own chair. asks_db: a member who has none and may ask for one."""
  mine = stand(shown, who)

  def waits(guest):
    if mine == bet_order.TWO:
      return as_two(shown, guest) == bet_guests.INVITED
    return guest.id == who and mine in (bet_guests.INVITED, bet_guests.ASKED)

  guests = [
    Seat(guest.id, name_of(shown, guest.id), guest.user, comes(shown, guest))
    for guest in shown.guests
    if comes(shown, guest) or waits(guest)
  ]
  if asks_db:
    guests.append(Seat(who, asks_db.nickname or asks_db.name, asks_db, False))
  found = []
  for n, player_db in enumerate(shown.players):
    side = guests[n::2]
    middle = Seat(id_of(player_db), player_db.nickname or player_db.name, player_db, True)
    side.insert(len(side) // 2, middle)
    found.append(side)
  return found


def when_text(shown):
  """When the dinner is, 'today at 17:30', in Greek time and in the language of the moment."""
  local = slam_store.to_local(shown.at)
  days, clock = (local.date() - slam_store.today()).days, local.strftime('%H:%M')
  if days == 0:
    return i18n.gettext('Σήμερα στις {time}', time=clock)
  if days == 1:
    return i18n.gettext('Αύριο στις {time}', time=clock)
  return '%s, %s' % (i18n.format_date(local.date(), 'weekday'), clock)


def day_text(day):
  """The same for one of evenings(), without the time."""
  days = (day - slam_store.today()).days
  if days < 2:
    return i18n.gettext('Αύριο') if days else i18n.gettext('Σήμερα')
  return i18n.format_date(day, 'weekday')


EVENING = time(20, 30)
EVENINGS = 4  # to pick from with one tap
LATEST = timedelta(hours=1)  # before it, this evening is still one of them
WEEKEND = (4, 5)  # Friday and Saturday
SHUT = ((12, 24), (12, 25), (12, 31), (1, 1))  # they cook at home, or everything is full


def evenings(now=None):
  """The ones that the site suggests, in Greek time: today, tomorrow and the next weekends."""
  local = slam_store.to_local(now or datetime.utcnow()).replace(tzinfo=None)
  found, day = [], local.date()
  while len(found) < EVENINGS:
    at = datetime.combine(day, EVENING)
    near = (day - local.date()).days < 2
    if (near or day.weekday() in WEEKEND) and (day.month, day.day) not in SHUT:
      if at - LATEST >= local:
        found.append(at)
    day += timedelta(1)
  return found


def set_time(ref, at):
  """at: UTC, as everything that is saved, or None when they don't know after all."""

  def change(dinner_db):
    dinner_db.at = at
    if at and at > datetime.utcnow():
      dinner_db.changes = bet_order.one_each(dinner_db.changes)

  _change_dinner(ref, change)


def table_news(ref, at):
  """Who hears when the dinner is, if that is still the time and they haven't yet: (the bet,
  whether it's everybody), once, and after that only the ones at the table, or None."""
  shown, news = by_ref(ref), []
  if not shown or not owes(shown) or shown.at != at or at < datetime.utcnow():
    return None

  def change(dinner_db):
    news[:] = [dinner_db.heard != at, not dinner_db.told]
    dinner_db.told, dinner_db.heard = True, at

  _change_dinner(ref, change)
  return (shown, news[1]) if news[0] else None


def booking(shown):
  """For how many the table at the restaurant is booked, None when it isn't for that time."""
  booked = shown.table.booked
  return booked[0] if booked and shown.at and booked[1] == shown.at.isoformat() else None


def book(shown, off=False):
  """One of the two called the restaurant, for as many as come now."""
  booked = None if off else [2 + coming(shown), shown.at.isoformat()]

  def change(dinner_db):
    dinner_db.booked = booked

  _change_dinner(ref_of(shown.db), change)


DRINK, GUESTS, TIME, TABLE, PRESS = 'drink', 'guests', 'time', 'table', 'press'
WAITER = 'waiter'
STEPS = DRINK, GUESTS, TIME, TABLE, PRESS, WAITER


def steps(shown, who):
  """{one of STEPS: whether it's done} of all that one of the two does for the dinner. The
  last one is at the restaurant."""
  is_set = phase(shown) == SET
  return {
    DRINK: bool(bet_order.glass(order(shown), who)),
    GUESTS: is_set or any(as_two(shown, guest) in bet_guests.KEEPS for guest in shown.guests),
    TIME: is_set,
    TABLE: is_set and booking(shown) == 2 + coming(shown),
    PRESS: said_to_press(shown, who) is not None,
    WAITER: False,
  }


def next_step(shown, who):
  """The one that the club asks them for: another day when theirs went by without a dinner,
  or the first that isn't done."""
  if shown.at and phase(shown) == PLAN:
    return TIME
  return next(step for step, done in steps(shown, who).items() if not done)


###############################################################################
# The paparazzi: whether it's on Poures TV (control/dinner_news.py)
###############################################################################
NOW, SOON, PAST = 'now', 'soon', 'past'
LASTS = timedelta(hours=3)  # they are still at the table, unless the bill came before that


def news_of(dinner_db):
  """What a dinner is for the TV: SOON from the day before, NOW from its start, and PAST from
  the bill on until a day after the start. None when it has nothing to say about it."""
  at, now = dinner_db.at, datetime.utcnow()
  if not at or now >= at + timedelta(NEWS_DAYS):
    return None
  if now < at:
    return SOON if (slam_store.local_date(at) - slam_store.today()).days <= 1 else None
  return PAST if dinner_db.bill or now >= at + LASTS else NOW


def said_to_press(shown, who):
  """What somebody at the table told the paparazzi, True or False, and None until they do."""
  return shown.table.press.get(who)


def comment(shown):
  """What the two say about their dinner together: True once both want it on TV, False as soon
  as one of them doesn't, and None until then."""
  said = [said_to_press(shown, id_of(player_db)) for player_db in shown.players]
  return False if False in said else True if all(said) else None


def is_on_tv(shown):
  """Whether the TV may say where the dinner is. They change their mind whenever they like,
  so this is only true for now: ask again, and don't keep it."""
  return bool(shown.table and comment(shown))


def is_picture_on_tv(shown):
  """Whether it may show the picture of the dinner: when nobody who came said no, because they
  may be in it."""
  if not is_on_tv(shown) or not shown.dinner:
    return False
  came = [guest.id for guest in shown.guests if comes(shown, guest)]
  return not any(said_to_press(shown, who) is False for who in came)


def guest_list(shown):
  """What the TV knows of the guests who come: (the members who said that it may name them,
  whether there is anybody else). The rest look all the same: whoever said no, whoever hasn't
  answered and whoever isn't on the site."""
  come = [guest for guest in shown.guests if comes(shown, guest)]
  named = [guest.user for guest in come if guest.user and said_to_press(shown, guest.id)]
  return named, len(named) < len(come)


def has_press(shown):
  """Whether there is anything for the paparazzi: until it's old news."""
  return phase(shown) in (PLAN, SET) or bool(phase(shown) and news_of(shown.table))


def meets_press(shown, who):
  """Whether they ask somebody: the two about the dinner, and once both have said yes every
  member at the table about themselves."""
  seat = seat_of(shown, who)
  if not seat or not has_press(shown):
    return False
  return seat == bet_order.TWO or (seat.isdecimal() and is_on_tv(shown))


def press_waits(shown, who):
  """Whether they still have to answer."""
  return meets_press(shown, who) and said_to_press(shown, who) is None


def press_asks(shown, who):
  """What they want to know from whoever still has to answer."""
  if seat_of(shown, who) != bet_order.TWO:
    return i18n.gettext('Έρχονται και παπαράτσι. Να πουν και το δικό σου όνομα;')
  # They are out there a little before the start, and the notification of it may be too.
  if phase(shown, datetime.utcnow() + timedelta(minutes=5)) == ON:
    return i18n.gettext('Έξω μαζεύτηκαν παπαράτσι: να μπουν;')
  return i18n.gettext('Μαθεύτηκε! Θα μαζευτούν παπαράτσι έξω από το εστιατόριο. Να μπουν;')


def tell_press(ref, who, said):
  """said: whether they want to be on TV."""

  def change(dinner_db):
    dinner_db.press = {**dinner_db.press, who: said}

  _change_dinner(ref, change)


###############################################################################
# The guests, one step at a time (bet_guests.py)
###############################################################################
def _guest_step(shown, step, guest_id, drink=None):
  """With what they drink, when they said it. The guest as it leaves them, None when it
  changes nothing or they are gone."""
  now, start, moved = datetime.utcnow(), _start(shown), []

  def change(dinner_db):
    moved.clear()
    guests = step(bet_guests.load(dinner_db.guests), guest_id, now, start)
    if guests is not None:
      dinner_db.guests = bet_guests.save(guests)
      moved.append(guests.get(guest_id))
      if guest_id not in guests:
        dinner_db.changes = [one for one in dinner_db.changes if one['who'] != guest_id]
    if drink:
      changes = bet_order.pick(dinner_db.changes, guest_id, drink, now)
      dinner_db.changes = dinner_db.changes if changes is None else changes

  _change_dinner(ref_of(shown.db), change)
  return moved[0] if moved else None


def _nothing(guests, guest_id, now, start):
  """For the two: they are there anyway."""
  return None


def say(shown, who, drink):
  """What somebody drinks: one of the two, a guest, or a member who wants to be one. For a
  guest that is the yes too. Returns the guest when that is news for somebody."""
  stands = stand(shown, who)
  if drink not in bet_places.DRINKS or not owes(shown) or stands == bet_guests.NO:
    return None
  if seat_of(shown, who) and phase(shown) in (ON, PAID):  # they add to what they have by now
    return None
  if stands == bet_order.TWO:
    return _guest_step(shown, _nothing, who, drink)
  if not stands and not is_open(shown):
    return None
  return _guest_step(shown, bet_guests.come, who, drink)


def cant(shown, who):
  """They can't come."""
  return _guest_step(shown, bet_guests.cant, who) if owes(shown) else None


def invite(shown, guest_id):
  return _guest_step(shown, bet_guests.invite, guest_id)


def refuse(shown, guest_id):
  return _guest_step(shown, bet_guests.refuse, guest_id)


def next_other(shown):
  """The id of one more guest who is not on the site, None with no place left."""
  return bet_guests.next_id({guest.id: guest for guest in shown.guests})


NAME = 40  # letters, of a guest who is not on the site


def add_other(shown, guest_id, name, phone):
  """Somebody who is not on the site, as the two call them. phone: where to send the link, if
  they know it."""
  name, key = ' '.join(name.split())[:NAME].strip(), secrets.token_urlsafe(9)
  if not name:
    return None

  def step(guests, guest_id, now, start):
    return bet_guests.add(guests, guest_id, name, key, phone, now)

  return _guest_step(shown, step, guest_id)


def guest_news(ref, guest_id, said, at):
  """(the bet, the guest) once, if that is still where they are and nobody has heard it."""
  shown, found = by_ref(ref), []
  if not shown or not owes(shown):
    return None
  start = _start(shown)

  def change(dinner_db):
    guests = bet_guests.load(dinner_db.guests)
    after = bet_guests.heard(guests, guest_id, said, at, datetime.utcnow(), start)
    found[:] = [after is not None]
    if after is not None:
      dinner_db.guests = bet_guests.save(after)

  _change_dinner(ref, change)
  guest = guest_of(shown, guest_id)
  return (shown, guest) if found[0] and guest else None


def forget_guests(user_ids):
  """These members are gone, and so are their places at the dinners."""
  guest_ids = {str(user_id) for user_id in user_ids}

  def change(dinner_db):
    dinner_db.guests = {
      guest_id: one for guest_id, one in dinner_db.guests.items() if guest_id not in guest_ids
    }
    dinner_db.changes = [one for one in dinner_db.changes if one['who'] not in guest_ids]
    dinner_db.press = {who: yes for who, yes in dinner_db.press.items() if who not in guest_ids}

  for dinner_db in model.BetDinner.query().fetch():
    if guest_ids & {*dinner_db.guests, *dinner_db.press}:
      _change_dinner(dinner_db.key.id(), change)


###############################################################################
# The order and the bill
###############################################################################
BILLS = range(10, 10_000)  # euros: anything else is a typo

# All that somebody puts on the table. who: their id. why has each reason for it: 'two'
# (whoever won pays for both), 'guest', 'over' (what whoever lost pays when the two had more
# than LIMIT), 'treat' (all of it) and 'tip'.
Share = collections.namedtuple('Share', 'who name cents why')


def winner(shown):
  return shown.players[shown.now['winner']]


def loser(shown):
  return shown.players[1 - shown.now['winner']]


def order(shown):
  """What is on the table of a bet that is over (bet_order.py)."""
  people = {id_of(player_db): None for player_db in shown.players}
  for guest in shown.guests:
    if comes(shown, guest):
      people[guest.id] = guest.at if guest.said == bet_guests.YES else None
  place = bet_places.PLACES[shown.place]
  return bet_order.Order(place, people, shown.table.changes, _start(shown))


def is_going(shown):
  """Whether the order can still change and the bill come. The picture doesn't end that: it
  is often there before the food is gone."""
  return shown.stage == 'over' and is_news(shown.dinner)


def seat_of(shown, who):
  """TWO for the two of the bet, their own id for a guest who comes, and None for everybody
  else."""
  if shown.stage != 'over':
    return None
  stands = stand(shown, who)
  return who if stands == bet_guests.YES else stands if stands == bet_order.TWO else None


def orders_for(shown, who):
  """Whose part of the order they can change: their own, and the two also see to the dishes
  and to the guests who are not on the site."""
  seat = seat_of(shown, who)
  if not seat or not is_going(shown):
    return []
  if seat != bet_order.TWO:
    return [who]
  others = [guest for guest in shown.guests if bet_guests.is_outside(guest)]
  return [who, seat, *(guest.id for guest in others if comes(shown, guest))]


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
    dinner_db.guests = _no_phones(dinner_db)

  _change_dinner(ref, change)


def set_tip(ref, percent):
  def change(dinner_db):
    dinner_db.tip = percent

  _change_dinner(ref, change)


def set_treat(ref, who, off=False):
  """Somebody at the table takes the whole bill (Lipis, 2026-12-28: "it's up to them, of
  course"), or didn't mean it. The first one to say so does."""

  def change(dinner_db):
    if off and dinner_db.treat == who:
      dinner_db.treat = None
    elif not off and not dinner_db.treat:
      dinner_db.treat = who

  _change_dinner(ref, change)


def name_of(shown, who):
  """Somebody at the table. Before 28 December 2026 a guest from outside had no name."""
  user_dbs = [*shown.players, *(guest.user for guest in shown.guests if guest.user)]
  names = {id_of(user_db): user_db.nickname or user_db.name for user_db in user_dbs}
  guest = guest_of(shown, who)
  return names.get(who) or (guest and guest.name) or '+1'


def treat_of(shown):
  """The id of whoever took the whole bill, while they are at the table."""
  who = shown.table.treat
  return who if who in order(shown).people else None


def tip_of(shown):
  """In %: the smallest, until whoever lost picks another."""
  return shown.table.tip or bet_order.TIPS[0]


def shares(shown):
  """[Share] of everybody who puts something, once each, whoever won first and whoever leaves
  the tip last: of the bill once it's in, and about that much before."""
  table, won, lost = order(shown), id_of(winner(shown)), id_of(loser(shown))
  bill = shown.table.bill or bet_order.total(table) * 100
  if shown.table.bill and treat_of(shown):
    rows = [(treat_of(shown), bill, 'treat')]
  else:
    for_two, theirs, over = bet_order.pays(table, bill)
    rows = [(won, for_two, 'two'), *((who, cents, 'guest') for who, cents in theirs.items())]
    if over:
      rows.append((lost, over, 'over'))
  rows.append((lost, bet_order.with_tip(bill, tip_of(shown)) - bill, 'tip'))
  found = {}
  for who, cents, why in rows:
    had = found.get(who) or Share(who, name_of(shown, who), 0, ())
    found[who] = had._replace(cents=had.cents + cents, why=(*had.why, why))
  return list(found.values())


def puts(shown, who):
  """How much of it is theirs, in cents."""
  return sum(share.cents for share in shares(shown) if share.who == who)


def total(shown):
  """What the waiter gets in the end, the bill and its tip together, in cents."""
  return sum(share.cents for share in shares(shown))


def payer(shown):
  """The id of the one who gives the waiter all of it, and gets from the others what is
  theirs: whoever took the whole bill, or else whoever won, who puts the most anyway."""
  return treat_of(shown) or id_of(winner(shown))


def settles(shown, who):
  """Where the money of somebody goes, in words, or '' when they have nothing to give to
  anybody else at the table or to get from them."""
  mine, pays = puts(shown, who), payer(shown)
  if who == pays and mine < total(shown):
    return i18n.gettext('Μαζεύεις τα λεφτά και πληρώνεις τον σερβιτόρο, όλα μαζί.')
  if who == pays or not mine:
    return ''
  return i18n.gettext(
    'Μαζεύει τα λεφτά και πληρώνει τον σερβιτόρο: {name}.', name=name_of(shown, pays)
  )


def costs(shown, who):
  """{one of DRINKS: about how much the dinner is for them with a glass of it, in euros}."""
  table = order(shown)
  table = table._replace(people={**table.people, who: table.people.get(who)})
  plate = bet_order.plate(table)
  drinks = bet_places.drinks(table.place)
  return {kind: round(plate + price) for kind, (_what, price) in drinks.items()}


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
