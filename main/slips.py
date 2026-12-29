"""Money on a bet (Lipis, 2026-12-27: "actually put money depending on the percentage, who's
the favorite", "make it fair and fun", "to pay for the dinner", and that evening "you can
make bets only on bets"). The bets, the ones that two people play, are in bets.py.

1. While a bet is on, whoever is on the ranking says who wins it, with a tap under it. The
   first one waits for somebody who is with the other player, and can send it to a friend.
   So a slip is always between two people, each with a different one of the two who play,
   and never one of those (Lipis, 2026-12-29: "always between two other people that are not
   part of the match").
2. There are always 100 € on the table, a dinner for two. Each puts in as many as the
   chance that their player has to win the whole bet from where it is: with a favorite of
   68%, 68 € against 32 (bet.py, stakes.py). Nobody picks an amount, and it stays as it was
   when the first one said it. Every match of the two moves the chances, so what nobody
   has taken before their next one goes away.
3. The bet decides, whenever it is over. If the two were on court already when somebody got
   in, that somebody may have known more than the site, and the slip doesn't count. While
   they are on court with the score live (live_store.py), nobody can.
4. No money goes through the site. Whoever lost treats the other to that much of their
   next dinner, and the other says when they have had it.
5. Whoever is behind can always have a comeback, on any bet that is on, and the other can't
   say no. It is at the same prices, but nobody ever owes more than the one dinner. That
   limit helps whoever is behind, and it's there for them. Once they owe all of it, it's
   time for the dinner.
6. Everybody else is with whoever is behind (Lipis: "everybody should support the losing
   part"), with one tap.

Two people have one bet at a time with each other, of these or of their own (bets.py):
first the dinner, then the next one. Nobody backs out of one that is on.
Who won isn't saved, as in bets.py: the matches say it, today and after a correction. The
amounts are for signed-in tennis people, like those of the poker nights for their club.

On its first day the money was on the next match of two players. What they agreed on then
ends as it began: a go without a bet waits for that match (_match())."""

import collections
from datetime import datetime
from datetime import time
from datetime import timedelta

from google.appengine.ext import ndb

import bets
import match_cache
import model
import slam_store
import stakes

OFFER_DAYS = bets.OFFER_DAYS  # it waits for somebody on the other side this long
DONE_DAYS = 14  # one that is over stays on the page this long
HOME_ROWS = 2  # of the others' slips, on the homepage

# What the money of one go of a slip is on: a bet (bets.One), or a match when bet is None.
# players are its two. winner is 0 or 1 of them, and score and day are how it ended, all
# None until it does. match is the one that ended it when it was on a match. early is a
# match that they had started before the yes: with one, this go doesn't count.
On = collections.namedtuple('On', 'bet match players winner score day early')

# One slip as the pages show it. people are the starter and the taker (None while it waits),
# and on is what the money is on now, or was. picks and euros say with whom each of the
# people is there and what they put in. owed is what people[behind] owes, or 0 and None.
# ends is the moment that it stops waiting or being shown, or None. early is as above, for
# the last go. not_for has the keys of whoever can't take one that waits: they have a bet to
# finish first with whoever started it (everything()). And stage is:
#   open   waits for somebody on the other side
#   on     waits for the end of the bet, which is a comeback when that is True
#   owed   it's over, and the dinner is still to come
#   even   the comeback went well
#   void   it didn't count
#   eaten  they had the dinner
#   gone   off the pages for good
One = collections.namedtuple(
  'One', 'db stage people on picks euros owed behind ends comeback early not_for', defaults=((),)
)
LIVE = ('open', 'owed', 'on')
STAGES = (*LIVE, 'even', 'void', 'eaten')


###############################################################################
# Who
###############################################################################
def can_see(user_db):
  """The members who play tennis, and an admin always gets to one."""
  return bool(user_db and user_db.active and (user_db.tennis_first or user_db.admin))


def can_be_picked(user_db):
  """On the ranking, and with a match behind them: before that the Elo says nothing."""
  return bool(bets.can_take_part(user_db) and user_db.elo > 0 and user_db.last_match)


###############################################################################
# The slips there are
###############################################################################
def _matches(first_db, second_db):
  """Of the two, oldest first."""
  return [
    match_db
    for match_db in reversed(match_cache.player_matches(first_db.key))
    if second_db.key in (match_db.player1_key, match_db.player2_key)
  ]


def _on(slip_db, go, user_dbs, all_bets):
  """What this go is on, or None when that isn't there any more. all_bets: by their ref."""
  if not go.bet:
    return _match(slip_db, go, user_dbs)
  bet = all_bets.get(go.bet)
  if not bet:
    return None
  early = (
    match_db
    for match_db in _matches(*bet.players)
    if stakes.had_started(match_db, go.at, slam_store.local_date)
  )
  now = bet.now
  score = now['sets'] if bet.stage == 'over' else None
  return On(bet, None, bet.players, now['winner'], score, now['day'], next(early, None))


def _match(slip_db, go, user_dbs):
  """The same for what was on the next match of two players."""
  players = [user_dbs.get(slip_db.player1_key), user_dbs.get(slip_db.player2_key)]
  if not all(players):
    return None
  won = [
    match_db for match_db in _matches(*players) if match_db.player1_sets != match_db.player2_sets
  ]
  match_db = stakes.next_match(go.at, won, slam_store.local_date)
  if not match_db:
    return On(None, None, players, None, None, None, None)
  score = [match_db.player1_sets, match_db.player2_sets]
  if match_db.player1_key != players[0].key:
    score.reverse()
  winner = 0 if score[0] > score[1] else 1
  return On(None, match_db, players, winner, score, match_db.date, None)


def one(slip_db, user_dbs, all_bets, now=None):
  """A saved slip for the pages, or None without somebody who is on it or without its bet.
  user_dbs: everybody by their key, all_bets: every bet by its ref."""
  now, waits = now or datetime.utcnow(), not slip_db.taker_key
  people = [user_dbs.get(slip_db.starter_key), user_dbs.get(slip_db.taker_key)]
  if not all(person and person.active for person in people[: 1 if waits else 2]):
    return None
  found = [(go, _on(slip_db, go, user_dbs, all_bets)) for go in slip_db.goes]
  goes = [(go, on) for go, on in found if on]
  if not goes:
    return None
  decided = [(go, on) for go, on in goes if on.winner is not None and not on.early]
  playing = [
    (go, on)
    for go, on in goes
    if on.winner is None and not on.early and (on.bet or now <= go.at + timedelta(stakes.WAIT_DAYS))
  ]
  # The one that is on now, or the last one. There is one that is on, unless somebody deleted
  # the match that ended a bet before the comeback: then that bet goes on, and the comeback
  # comes after it.
  go, on = [*playing[:1], *decided[::-1], *goes][0]
  # What the starter is up by, or down by when it's under zero.
  up = sum(
    go.taker_euros if on.players[on.winner].key == go.pick_key else -go.starter_euros
    for go, on in decided
  )
  early = goes[-1][1].early
  if waits:
    stage, ends = 'open', go.at + timedelta(OFFER_DAYS)
    if not on.bet or on.bet.stage != 'on' or _matches_since(on, go.at):
      stage = 'gone'  # it isn't worth the same any more
    elif bets.is_in(on.bet, people[0]):
      stage = 'gone'  # until 2026-12-29 whoever played could be with themselves
  elif slip_db.eaten:
    stage, ends = 'eaten', slip_db.eaten + timedelta(DONE_DAYS)
  elif playing:
    stage, ends = 'on', None
  elif up:
    stage, ends = 'owed', None
  elif decided:
    stage, ends = 'even', datetime.combine(on.day, time.max) + timedelta(DONE_DAYS)
  elif early:
    stage, ends = 'void', early.created + timedelta(DONE_DAYS)
  else:
    stage, ends = 'gone', None  # they never played
  return One(
    db=slip_db,
    stage='gone' if ends and now > ends else stage,
    people=people,
    on=on,
    picks=on.players if go.pick_key == on.players[0].key else on.players[::-1],
    euros=[go.starter_euros, go.taker_euros],
    owed=abs(up),
    behind=(0 if up < 0 else 1) if up else None,
    ends=ends,
    comeback=bool(stage == 'on' and up),
    early=early,
  )


def _matches_since(on, at):
  return any(match_db.created > at for match_db in _matches(*on.players))


def _all(slip_dbs, all_bets):
  keys = {key for slip_db in slip_dbs for key in slip_db.user_keys()}
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  by_ref = {bets.ref_of(bet.db): bet for bet in all_bets}
  return [one(slip_db, user_dbs, by_ref) for slip_db in slip_dbs]


def _there(shown):
  return bool(shown and shown.stage != 'gone')


def _saved():
  """All that may still be on a page."""
  return model.Slip.query(model.Slip.over == False).fetch()  # noqa: E712


def everything(all_bets=None):
  """Every slip there is to see, what somebody put money on last first. all_bets: what
  bets.everything() said, when it's known already."""
  slip_dbs = sorted(_saved(), key=lambda slip_db: slip_db.goes[-1].at, reverse=True)
  if not slip_dbs:
    return []
  all_bets = bets.everything() if all_bets is None else all_bets
  found = [shown for shown in _all(slip_dbs, all_bets) if _there(shown)]

  def not_for(starter_db):
    return {*busy(found, starter_db), *bets.busy(all_bets, starter_db)}

  return [
    shown._replace(not_for=not_for(shown.people[0])) if shown.stage == 'open' else shown
    for shown in found
  ]


def by_id(slip_id):
  # Anybody can type a number in an address, and only these are ids.
  slip_db = model.Slip.get_by_id(slip_id) if 0 < slip_id < 2**63 else None
  [shown] = _all([slip_db], bets.everything()) if slip_db else [None]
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


def is_on(shown, bet):
  """Whether the money is on this bet."""
  return bool(shown.on.bet and bets.ref_of(shown.on.bet.db) == bets.ref_of(bet.db))


def busy(all_slips, user_db):
  """{the key of somebody: the slip that the two of them have to finish first}."""
  found = {}
  for shown in all_slips:
    if shown.stage in ('on', 'owed') and is_in(shown, user_db):
      found.update({person.key: shown for person in shown.people})
  found.pop(user_db.key, None)
  return found


###############################################################################
# The two sides of a bet
###############################################################################
# One side: with player, for so many euros. against is the slip that waits for somebody on
# this side, or None and then this one will wait.
Side = collections.namedtuple('Side', 'bet player other euros against')


def on_court(player_dbs):
  """Whether these two are playing right now, where everybody sees the score."""
  import live_store  # which needs club_notify, which needs this

  return bool(live_store.of_players([player_db.key for player_db in player_dbs]))


def takes_money(bet):
  """Whether it's on, between two that the Elo knows something about, and they aren't on
  court right now."""
  return (
    bet.stage == 'on'
    and all(can_be_picked(player_db) for player_db in bet.players)
    and not on_court(bet.players)
  )


def _side(all_slips, me_db, bet, n, cost):
  pick_db, other_db, against = bet.players[n], bet.players[1 - n], None
  for shown in all_slips:  # the one that waits the longest is the last
    if shown.stage == 'open' and is_on(shown, bet) and shown.picks[1].key == pick_db.key:
      if me_db.key != shown.people[0].key and me_db.key not in shown.not_for:
        against = shown
  euros = against.euros[1] if against else cost
  return Side(bet, pick_db, other_db, euros, against)


def row(all_slips, me_db, bet):
  """The two sides of a bet, or None when they can't put money on it, because they play it
  themselves for one, or have already."""
  if not bets.can_take_part(me_db) or bets.is_in(bet, me_db) or not takes_money(bet):
    return None
  for shown in all_slips:
    if shown.stage in ('open', 'on') and is_in(shown, me_db) and is_on(shown, bet):
      return None
  costs = stakes.prices(bets.chance(bet))
  return [_side(all_slips, me_db, bet, n, costs[n]) for n in (0, 1)]


def rows(all_slips, me_db, all_bets):
  """{the ref of a bet: its two sides} for all that they can put money on."""
  found = {bets.ref_of(bet.db): row(all_slips, me_db, bet) for bet in all_bets}
  return {ref: sides for ref, sides in found.items() if sides}


def free_side(all_slips, shown, user_db):
  """The other side of one that waits, or None when they can't take it."""
  sides = row(all_slips, user_db, shown.on.bet) if shown.stage == 'open' else None
  return next((side for side in sides or () if side.against is shown), None)


def in_order(all_slips, user_db):
  """For the page: their own first, starting with a dinner that is owed, then what needs
  somebody, and what is over last."""

  def place(shown):
    mine = is_in(shown, user_db)
    order = ('owed', 'on', 'open') if mine else STAGES
    return shown.stage not in LIVE, not mine, (*order, *STAGES).index(shown.stage)

  return sorted(all_slips, key=place)


def for_home(all_slips, user_db):
  """What the homepage has for them: their own, what they can take, and whoever is behind and
  could use them."""
  live = [shown for shown in in_order(all_slips, user_db) if shown.stage in LIVE]
  own = [shown for shown in live if is_in(shown, user_db)]
  waiting = [shown for shown in live if free_side(all_slips, shown, user_db)]
  behind = [
    shown for shown in live if can_be_fan(shown, user_db) and user_db.key not in shown.db.fan_keys
  ]
  return own + waiting[:HOME_ROWS] + behind[:HOME_ROWS]


###############################################################################
# What they do
###############################################################################
def start(me_db, side):
  """Says who wins, and waits for somebody who is with the other."""
  # What is off the pages goes here: a page that is only looked at saves nothing.
  gone = [
    shown.db for shown in _all(_saved(), bets.everything()) if shown and shown.stage == 'gone'
  ]
  for slip_db in gone:
    slip_db.over = True
  ndb.put_multi([slip_db for slip_db in gone if slip_db.taker_key])
  ndb.delete_multi([slip_db.key for slip_db in gone if not slip_db.taker_key])
  go = model.SlipGo(
    at=datetime.utcnow(),
    bet=bets.ref_of(side.bet.db),
    pick_key=side.player.key,
    starter_euros=side.euros,
    taker_euros=stakes.POT - side.euros,
  )
  slip_db = model.Slip(
    starter_key=me_db.key, player1_key=side.player.key, player2_key=side.other.key, goes=[go]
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
Comeback = collections.namedtuple('Comeback', 'bet player other less more win lose')


def comebacks(shown, user_db, all_bets):
  """What whoever is behind can pick from, [Comeback] for each bet that is on and that
  neither of them plays: either of its two. The closest first: a favorite of 97% wins back
  3 €. Nothing when they owe the whole dinner."""
  if shown.stage != 'owed' or not is_behind(shown, user_db):
    return []
  found = []
  for bet in filter(takes_money, all_bets):
    if any(bets.is_in(bet, person) for person in shown.people):
      continue
    costs, options = stakes.prices(bets.chance(bet)), []
    for cost, pick_db, other_db in zip(costs, bet.players, bet.players[::-1]):
      euros = stakes.comeback(shown.owed, cost)
      if euros:
        less, more = euros
        win, lose = shown.owed - less, shown.owed + more
        options.append(Comeback(bet, pick_db, other_db, less, more, win, lose))
    if options:
      found.append((abs(costs[0] - costs[1]), options))
  return [options for _gap, options in sorted(found, key=lambda one: one[0])]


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
      bet=bets.ref_of(comeback.bet.db),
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


def settled_by(ended, match_db=None):
  """For the notifications: the slips on these bets, which are over now. With the match that
  was just logged also what was on it, and what doesn't count because of it."""
  refs, found = {bets.ref_of(bet.db) for bet in ended}, []
  for shown in everything():
    if shown.early or not shown.on.bet:
      match = shown.early or shown.on.match
      ends_it = bool(match_db and match and match.key == match_db.key)
    else:
      ends_it = bets.ref_of(shown.on.bet.db) in refs
    if ends_it and shown.stage in ('owed', 'even', 'void'):
      found.append(shown)
  return found
