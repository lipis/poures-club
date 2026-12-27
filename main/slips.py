"""Money on the next match of two players (Lipis, 2026-12-27: "actually put money depending
on the percentage, who's the favorite", "make it fair and fun", "to pay for the dinner").

1. Whoever is on the ranking says who wins, with a tap on the coupon in /bets/ or on a
   head-to-head. The first one waits for somebody who is with the other player. So a slip
   is always between two people, each with a different one of the two who play. Whoever
   plays can only be with themselves.
2. There are always 100 € on the table, a dinner for two. Each puts in as many as the
   chance that their player has: with a favorite of 68%, 68 € against 32 (stakes.py).
   Nobody picks an amount, and it stays as it was when the first one said it.
3. Their next match decides, and only who wins it. After a draw it is the one after. One
   that had started before the yes doesn't count, and while they are on court with the
   score live (live_store.py) nobody puts money on them.
4. No money goes through the site. Whoever lost treats the other to that much of their
   next dinner, and the other says when they have had it.
5. Whoever is behind can always have a comeback, on the next match of the same two, and
   the other can't say no. It is at the same prices, but nobody ever owes more than the
   one dinner. That limit helps whoever is behind, and it's there for them. Once they owe
   all of it, it's time for the dinner.
6. Everybody else is with whoever is behind (Lipis: "everybody should support the losing
   part"), with one tap.

Two people have one bet at a time with each other, of these or of the others (bets.py):
first the dinner, then the next one. Nobody backs out of one that is on.
Who won isn't saved, as in bets.py: the matches say it, today and after a correction. The
amounts are for signed-in tennis people, like those of the poker nights for their club."""

import collections
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import bets
import match_cache
import model
import slam_store
import stakes

OFFER_DAYS = bets.OFFER_DAYS  # it waits for somebody on the other side this long
DONE_DAYS = 14  # one that is over stays on the page this long
OWN_ROWS, OTHER_ROWS = 3, 6  # of the coupon, at most
HOME_ROWS = 2  # of the others' slips, on the homepage

# One slip as the pages show it. people are the starter and the taker (None while it waits),
# and players the two of the match, the starter's first. picks and euros say with whom each
# of the people is now and what they put in. owed is what people[behind] owes, or 0 and
# None. match is the last one that decided something, ends the moment that it stops waiting
# or being shown, or None. not_for has the keys of whoever can't take one that waits: they
# have a bet to finish first with whoever started it (everything()). And stage is:
#   open   waits for somebody on the other side
#   on     waits for the match, which is a comeback when that is True
#   owed   it was played, and the dinner is still to come
#   even   the comeback went well
#   eaten  they had the dinner
#   gone   off the pages for good
One = collections.namedtuple(
  'One',
  'db stage people players picks euros owed behind match ends comeback not_for',
  defaults=((),),
)
LIVE = ('open', 'owed', 'on')
STAGES = (*LIVE, 'even', 'eaten')


###############################################################################
# Who
###############################################################################
def can_see(user_db):
  """Signed-in tennis people, and an admin always gets to one."""
  return bool(user_db and user_db.active and bets.can_see(user_db))


def can_be_picked(user_db):
  """On the ranking, and with a match behind them: before that the Elo says nothing."""
  return bool(bets.can_take_part(user_db) and user_db.elo > 0 and user_db.last_match)


###############################################################################
# The slips there are
###############################################################################
def _won(first_key, second_key):
  """The matches of the two that somebody won, oldest first."""
  return [
    match_db
    for match_db in reversed(match_cache.player_matches(first_key))
    if second_key in (match_db.player1_key, match_db.player2_key)
    and match_db.player1_sets != match_db.player2_sets
  ]


def winner_key(match_db):
  first = match_db.player1_sets > match_db.player2_sets
  return match_db.player1_key if first else match_db.player2_key


def one(slip_db, user_dbs, now=None):
  """A saved slip for the pages, or None without somebody who is on it. user_dbs: everybody
  by their key."""
  now = now or datetime.utcnow()
  goes, waits = slip_db.goes, not slip_db.taker_key
  people = [user_dbs.get(slip_db.starter_key), user_dbs.get(slip_db.taker_key)]
  players = [user_dbs.get(slip_db.player1_key), user_dbs.get(slip_db.player2_key)]
  if not all(players) or not all(p and p.active for p in people[: 1 if waits else 2]):
    return None
  matches = _won(slip_db.player1_key, slip_db.player2_key)
  found = stakes.deciders([go.at for go in goes], matches, slam_store.local_date)
  match = next((match_db for match_db in reversed(found) if match_db), None)
  # What the starter is up by, or down by when it's under zero.
  up = sum(
    go.taker_euros if winner_key(match_db) == go.pick_key else -go.starter_euros
    for go, match_db in zip(goes, found)
    if match_db
  )
  # The ones that a match can still decide. There is one, the last, unless somebody deleted
  # the match before a comeback: then the first one waits again, and the comeback after it.
  waiting = [go for go, match_db in zip(goes, found) if not match_db and now <= stakes.ends(go.at)]
  current = waiting[0] if waiting else goes[-1]
  if waits:
    stage, ends = 'open', current.at + timedelta(OFFER_DAYS)
    if match or not all(can_be_picked(player_db) for player_db in players):
      stage = 'gone'  # they played before anybody took it
  elif slip_db.eaten:
    stage, ends = 'eaten', slip_db.eaten + timedelta(DONE_DAYS)
  elif waiting:
    stage, ends = 'on', stakes.ends(current.at)
  elif up:
    stage, ends = 'owed', None
  elif match:
    stage, ends = 'even', match.created + timedelta(DONE_DAYS)
  else:
    stage, ends = 'gone', None  # they never played
  return One(
    db=slip_db,
    stage='gone' if ends and now > ends else stage,
    people=people,
    players=players,
    picks=players if current.pick_key == slip_db.player1_key else players[::-1],
    euros=[current.starter_euros, current.taker_euros],
    owed=abs(up),
    behind=(0 if up < 0 else 1) if up else None,
    match=match,
    ends=ends,
    comeback=bool(stage == 'on' and up),
  )


def _all(slip_dbs):
  keys = {key for slip_db in slip_dbs for key in slip_db.user_keys()}
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  return [one(slip_db, user_dbs) for slip_db in slip_dbs]


def _there(shown):
  return bool(shown and shown.stage != 'gone')


def everything():
  """Every slip there is to see, what somebody put money on last first."""
  slip_dbs = model.Slip.query(model.Slip.over == False).fetch()  # noqa: E712
  slip_dbs.sort(key=lambda slip_db: slip_db.goes[-1].at, reverse=True)
  found = [shown for shown in _all(slip_dbs) if _there(shown)]
  waits = any(shown.stage == 'open' for shown in found)
  all_bets = bets.everything() if waits else []

  def not_for(starter_db):
    return {*busy(found, starter_db), *bets.busy(all_bets, starter_db)}

  return [
    shown._replace(not_for=not_for(shown.people[0])) if shown.stage == 'open' else shown
    for shown in found
  ]


def by_id(slip_id):
  # Anybody can type a number in an address, and only these are ids.
  slip_db = model.Slip.get_by_id(slip_id) if 0 < slip_id < 2**63 else None
  [shown] = _all([slip_db]) if slip_db else [None]
  return shown if _there(shown) else None


def is_in(shown, user_db):
  return any(person and person.key == user_db.key for person in shown.people)


def is_behind(shown, user_db):
  return bool(shown.behind is not None and shown.people[shown.behind].key == user_db.key)


def stake(shown, user_db):
  """What they put in, or everything on the table for the rest."""
  mine = [n for n, person in enumerate(shown.people) if person and person.key == user_db.key]
  return shown.euros[mine[0]] if mine else stakes.POT


def last_day(shown):
  """Until when it waits, as a day here."""
  return slam_store.local_date(shown.ends)


def is_on(shown, first_db, second_db):
  """Whether it's about the match of these two."""
  return {first_db.key, second_db.key} == {player_db.key for player_db in shown.players}


def busy(all_slips, user_db):
  """{the key of somebody: the slip that the two of them have to finish first}."""
  found = {}
  for shown in all_slips:
    if shown.stage in ('on', 'owed') and is_in(shown, user_db):
      found.update({person.key: shown for person in shown.people})
  found.pop(user_db.key, None)
  return found


###############################################################################
# The coupon
###############################################################################
# One side of a match: with player, for so many euros. against is the slip that waits for
# somebody on this side, or None and then this one will wait. can is False on the side of
# the opponent of whoever is looking.
Side = collections.namedtuple('Side', 'player other euros against can')


def on_court(player_dbs):
  """Whether these two are playing right now, where everybody sees the score."""
  import live_store  # which needs club_notify, which needs this

  return bool(live_store.of_players([player_db.key for player_db in player_dbs]))


def side(all_slips, me_db, pick_db, other_db):
  against = None
  for shown in all_slips:  # the one that waits the longest is the last
    if shown.stage == 'open' and [p.key for p in shown.players] == [other_db.key, pick_db.key]:
      if me_db.key != shown.people[0].key and me_db.key not in shown.not_for:
        against = shown
  euros = against.euros[1] if against else stakes.price(pick_db.elo, other_db.elo)
  return Side(pick_db, other_db, euros, against, me_db.key != other_db.key)


def row(all_slips, me_db, first_db, second_db):
  """The two sides of the next match of the two: first whoever is looking, or the favorite.
  None when they can't bet on it, or have already, or it has started."""
  if not bets.can_take_part(me_db) or first_db.key == second_db.key:
    return None
  if not can_be_picked(first_db) or not can_be_picked(second_db):
    return None
  for shown in all_slips:
    if shown.stage in ('open', 'on') and is_in(shown, me_db) and is_on(shown, first_db, second_db):
      return None
  if on_court((first_db, second_db)):
    return None
  if me_db.key == second_db.key or (me_db.key != first_db.key and second_db.elo > first_db.elo):
    first_db, second_db = second_db, first_db
  return [side(all_slips, me_db, *pair) for pair in ((first_db, second_db), (second_db, first_db))]


def coupon(all_slips, me_db):
  """The matches that may be next: the pairs who played last, their own first."""
  if not bets.can_take_part(me_db):
    return []
  player_dbs = {player_db.key: player_db for player_db in model.User.players()}
  own, others, seen = [], [], set()
  for match_db in reversed(match_cache.matches()):
    pair = frozenset((match_db.player1_key, match_db.player2_key))
    if pair in seen:
      continue
    seen.add(pair)
    rows, most = (own, OWN_ROWS) if me_db.key in pair else (others, OTHER_ROWS)
    if len(rows) < most and all(key in player_dbs for key in pair):
      found = row(all_slips, me_db, *(player_dbs[key] for key in pair))
      if found:
        rows.append(found)
  return own + others


def free_side(all_slips, shown, user_db):
  """The other side of one that waits, or None when they can't take it."""
  sides = row(all_slips, user_db, *shown.players) if shown.stage == 'open' else None
  return next((found for found in sides or () if found.can and found.against is shown), None)


def in_order(all_slips, user_db):
  """For the page: their own first, starting with a dinner that is owed, then what needs
  somebody, and what is over last."""

  def place(shown):
    mine = is_in(shown, user_db)
    order = ('owed', 'on', 'open') if mine else STAGES
    return shown.stage not in LIVE, not mine, (*order, *STAGES).index(shown.stage)

  return sorted(all_slips, key=place)


def for_home(all_slips, user_db):
  """What the homepage has for them: their own, what they can take, starting with whoever
  says that they will lose, and whoever is behind and could use them."""
  live = [shown for shown in in_order(all_slips, user_db) if shown.stage in LIVE]
  own = [shown for shown in live if is_in(shown, user_db)]
  waiting = [shown for shown in live if free_side(all_slips, shown, user_db)]
  waiting.sort(key=lambda shown: shown.players[1].key != user_db.key)
  behind = [
    shown for shown in live if can_be_fan(shown, user_db) and user_db.key not in shown.db.fan_keys
  ]
  return own + waiting[:HOME_ROWS] + behind[:HOME_ROWS]


###############################################################################
# What they do
###############################################################################
def start(me_db, pick_db, other_db, euros):
  """Says who wins, and waits for somebody who is with the other."""
  # What is off the pages goes here: a page that is only looked at saves nothing.
  slip_dbs = model.Slip.query(model.Slip.over == False).fetch()  # noqa: E712
  gone = [shown.db for shown in _all(slip_dbs) if shown and shown.stage == 'gone']
  for slip_db in gone:
    slip_db.over = True
  ndb.put_multi([slip_db for slip_db in gone if slip_db.taker_key])
  ndb.delete_multi([slip_db.key for slip_db in gone if not slip_db.taker_key])
  go = model.SlipGo(
    at=datetime.utcnow(),
    pick_key=pick_db.key,
    starter_euros=euros,
    taker_euros=stakes.POT - euros,
  )
  slip_db = model.Slip(
    starter_key=me_db.key, player1_key=pick_db.key, player2_key=other_db.key, goes=[go]
  )
  slip_db.put()
  return slip_db


@ndb.transactional()
def take(slip_key, me_db):
  """The other side, from now on. None when somebody was faster."""
  slip_db = slip_key.get()
  if not slip_db or slip_db.taker_key:
    return None
  slip_db.taker_key = me_db.key
  slip_db.goes[0].at = datetime.utcnow()
  slip_db.put()
  return slip_db


# With player this time, for less or more than what they owe now: win and lose say how much
# it will be.
Comeback = collections.namedtuple('Comeback', 'player other less more win lose')


def comebacks(shown, user_db):
  """What whoever is behind can pick from: either of the two, or only themselves when they
  play. Nothing when they owe the whole dinner, and it waits while the two are on court."""
  if shown.stage != 'owed' or not is_behind(shown, user_db):
    return []
  if not all(can_be_picked(player_db) for player_db in shown.players) or on_court(shown.players):
    return []
  found = []
  for pick_db, other_db in (shown.players, shown.players[::-1]):
    euros = stakes.comeback(shown.owed, stakes.price(pick_db.elo, other_db.elo))
    if euros and user_db.key != other_db.key:
      less, more = euros
      found.append(Comeback(pick_db, other_db, less, more, shown.owed - less, shown.owed + more))
  return found


@ndb.transactional()
def come_back(shown, comeback):
  """On at once. None when it was already: the button was tapped twice."""
  slip_db = shown.db.key.get()
  if not slip_db or slip_db.eaten or len(slip_db.goes) != len(shown.db.goes):
    return None
  starts = shown.behind == 0
  slip_db.goes.append(
    model.SlipGo(
      at=datetime.utcnow(),
      pick_key=(comeback.player if starts else comeback.other).key,
      starter_euros=comeback.more if starts else comeback.less,
      taker_euros=comeback.less if starts else comeback.more,
    )
  )
  slip_db.put()
  return slip_db


def can_be_fan(shown, user_db):
  """Everybody but the two, while there is somebody behind."""
  return shown.stage in ('on', 'owed') and shown.behind is not None and not is_in(shown, user_db)


def fans(shown):
  """Who is with whoever is behind, in the order they said it."""
  return [user_db for user_db in ndb.get_multi(shown.db.fan_keys) if user_db and user_db.active]


@ndb.transactional()
def be_fan(slip_key, user_db):
  """With whoever is behind, or not any more. Whether they are now."""
  slip_db = slip_key.get()
  if not slip_db:
    return False
  if user_db.key in slip_db.fan_keys:
    slip_db.fan_keys.remove(user_db.key)
  else:
    slip_db.fan_keys.append(user_db.key)
  slip_db.put()
  return user_db.key in slip_db.fan_keys


def can_say_eaten(shown, user_db):
  """Whoever is treated, not whoever owes it. They can take it back too."""
  return (
    shown.stage in ('owed', 'eaten')
    and shown.behind is not None
    and shown.people[1 - shown.behind].key == user_db.key
  )


@ndb.transactional()
def say_eaten(slip_key, eaten):
  slip_db = slip_key.get()
  if slip_db:
    slip_db.eaten = datetime.utcnow() if eaten else None
    slip_db.put()


def can_delete(shown, user_db):
  """Theirs while nobody has taken it. After that only an admin who isn't on it, for a
  mistake."""
  return shown.stage == 'open' if is_in(shown, user_db) else bool(user_db.admin)


@ndb.transactional()
def delete(shown, user_db):
  """False when somebody took it at the same moment: then it's too late for whoever started
  it."""
  slip_db = shown.db.key.get()
  if slip_db and slip_db.taker_key and is_in(shown, user_db):
    return False
  shown.db.key.delete()
  return True


def settled_by(match_db):
  """The slips that this match decided, for the notifications."""
  return [
    shown
    for shown in everything()
    if shown.match and shown.match.key == match_db.key and shown.stage in ('owed', 'even')
  ]
