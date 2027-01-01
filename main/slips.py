"""Stoixismash: money on a match that is live, between two others (Lipis, 2026-12-29, who is
its godfather too: one puts 10 € on the underdog, the other 20 € on the favorite, "and after
the result the winner takes it all"). The bets that two people play themselves are in bets.py,
and control/slip.py has both on one page.

1. The till is open only while a match is on with the score live, live_store.py (Lipis: "only
   for live matches ... when there is a match, only then the bets open"). It shuts early
   in the match (Lipis, 2026-12-30: "only allowed in a reasonable time ... give that control to
   the owner"): with the end of the first set, unless the owner has picked something else in
   the control room, until(). And always when the match is as good as over.
2. Somebody says who wins, puts some euros on it and asks a friend to be on the other side.
   The site works out the rest from the chances of the match, by the Elo and by the score so
   far, the ones that the broadcast shows too: the 10 € on somebody with 33% are against 20 €.
   So whoever is with the underdog always puts in less.
3. It's always one against one, and never somebody who plays that match (Lipis: "always
   between two other people that are not part of the match"). The friend says yes or no.
   Until then it's between the two of them, and what the friend puts in follows the score. A
   yes is for the amounts that they saw, and after it nobody backs out and nothing changes.
4. The match decides it, and the winner takes what both put in. When they were with the
   underdog the slip gets a stamp for it: ΕΚΠΛΗΞΗ.
5. Everybody keeps their own after a draw, and when the match is never saved. An offer that
   nobody has answered goes away with the end of the match.
6. One bet, not many (Lipis): somebody has one slip on a match, and two people have one with
   each other at a time.
7. It has an owner, one member that an admin picks: their name is on the page, and like
   an admin they can delete a coupon that was a mistake.
   What the owner does with everybody else, and the free chips, are in chips.py.
8. Nobody puts in more than 100 €. No money goes through the site, and how the two settle it
   is their own business.

Who won isn't saved, as in bets.py: the matches say it, today and after a correction. The euros
are for the Tennis club (Lipis, 2026-12-31: "real bets only for tennis members"), can_see(), and
everybody else has the free chips.

In its first days the money was on a whole bet, and then on the next match of the two,
whenever that was. What was agreed then ends as it began: _on_bet(), _on_match().

A match off the tour (off_tour.py) is as good as any for a bet, and the euros on it are as real:
only the match doesn't count. It is never saved, so how it went is what it says itself, and
whoever the Elo doesn't know starts at 50%: has_chances(). Its slips say where they belong, sign_of(),
and the pages of the tour have only their own. On a training that isn't a match there are no bets.

The slips on a demo (live_store.py) are a model.DemoSlip, and follow the same rules among
themselves: everything(demo=True). The real ones never hear of them. As nobody owes anything they
are for every member, whatever their club is, and a friend who doesn't answer is in by themselves
after a moment (club_notify.say_yes()): so somebody can try all of it alone."""

import collections
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import bets
import config
import former
import live_score
import match_cache
import model
import slam_store
import stakes

DONE_DAYS = 14  # one that is over stays on the page this long
NEWS_DAYS = 2  # and on the homepage of the two this long
MOVED = 3  # percent that a chance may move between what somebody sees and their tap


class One(
  collections.namedtuple(
    'One', 'db stage people players percents euros ends match score winner bet live is_shut'
  )
):
  """One slip as the pages show it. people are whoever started it and whoever they asked,
  players are whom each of these is with, percents the chances that those had, and euros what
  each puts in, all in the same order. ends is the last day that it stays on the page. match is
  the one that ended it, with the sets of the players, and winner is 0 or 1 once somebody won.
  live is the live match that it's on, and is_shut says that nobody can say yes right now. bet
  is the one that decides it instead (bets.One), on the oldest. And stage is:
    asked  waits for the yes
    on     waits for the end of the match
    won    winner takes it all
    even   a draw
    void   the match doesn't count
    late   they never played, on one from before the live ones
    no     whoever was asked said no
    gone   off the pages for good"""

  __slots__ = ()

  @property
  def pot(self):
    return sum(self.euros)

  @property
  def is_surprise(self):
    return self.stage == 'won' and stakes.is_underdog(self.percents[self.winner])

  @property
  def is_demo(self):
    return isinstance(self.db, model.DemoSlip)

  @property
  def sign(self):
    return sign_of(self.live)

  @property
  def starter(self):
    return self.people[0]

  @property
  def friend(self):
    return self.people[1]


LIVE = ('asked', 'on')
DECIDED = ('won', 'even', 'void')


###############################################################################
# Who
###############################################################################
def is_member(user_db):
  """Every member, whatever their club is. Not a new user, who is in none, nor somebody from
  outside for a team."""
  if not user_db or not user_db.active or user_db.outsider:
    return False
  return bool(user_db.owns_smash or not user_db.in_lobby)


def can_see(user_db, demo=False):
  """The Tennis club, the admins and the owner of the shop, and every member the slips on a demo.
  Whoever can see it can be in it."""
  if not is_member(user_db):
    return False
  return bool(demo or user_db.is_player or user_db.admin or user_db.owns_smash)


def is_out(user_db):
  """Whether the owner took them off the roster (chips.py): no more euros. What they have on
  plays to its end."""
  return user_db.smash == 'out' and not (user_db.owns_smash or user_db.admin)


def owner():
  """Whose the shop is, or None. Not before they have signed for it (training.py)."""
  for user_db in model.User.query(model.User.owns_smash == True):  # noqa: E712
    if user_db.active and user_db.runs_smash:
      return user_db
  return None


def can_be_picked(user_db):
  """On the ranking, and with a match behind them: before that the Elo says nothing."""
  return bool(bets.can_take_part(user_db) and user_db.elo > 0 and user_db.last_match)


def name_of(player_db):
  """Whoever plays, in an address and in a form. A guest off the tour has no username."""
  return player_db.username or player_db.key.id()


###############################################################################
# The match
###############################################################################
def sign_of(live_db):
  """What stands next to a bet on a match that doesn't count, so that nobody takes it for one of
  the tour: 'OFF TOUR' or 'VIRTUAL'. Otherwise ''."""
  return live_db.sign if live_db and not live_db.counts else ''


def has_chances(live_db, player_dbs):
  """Whether anybody can say who is the favorite. On the tour the Elo has to know the two. Off it
  they play with anybody, and whoever it doesn't know starts at 50% (live_store.set_chance())."""
  return live_db.off_tour or all(can_be_picked(player_db) for player_db in player_dbs)


###############################################################################
# The slips there are
###############################################################################
def _matches(players):
  """Of the two, oldest first."""
  first, second = (player_db.key for player_db in players)
  return [
    match_db
    for match_db in reversed(match_cache.player_matches(first))
    if second in (match_db.player1_key, match_db.player2_key)
  ]


def _waits(slip_db, live_db):
  """The stage of one that nobody has said yes to."""
  if not slip_db.asked_key or not live_db or not live_db.is_open:
    return 'gone'
  return 'no' if slip_db.refused else 'asked'


def match_of(go, live_db):
  """The live match that one is on, or None when it has no page any more: somebody has dropped it,
  and the next one may have its number, or nobody ever started it (live_store.cancel())."""
  is_there = live_db and live_db.created <= go.at and live_db.status != 'cancelled'
  return live_db if is_there else None


def on_live(go, live_db, players):
  """(stage, ends, match, score, winner) of one on a live match, which is a normal one too as
  soon as it's over, but for those that don't count."""
  if live_db and live_db.demo:
    return _on_demo(live_db, players)
  if live_db and live_db.is_open:
    return 'on', None, None, None, None
  if live_db and live_db.off_tour:
    return _by_itself(live_db, _sets_of(live_db), players, slam_store.local_date(live_db.ended))
  match_db = live_db.match_key.get() if live_db and live_db.match_key else None
  keys = [player_db.key for player_db in players]
  if not match_db or {match_db.player1_key, match_db.player2_key} != set(keys):
    return 'void', slam_store.local_date(go.at) + timedelta(DONE_DAYS), None, None, None
  return _by_match(match_db, players)


def _by_match(match_db, players):
  """The same, once the match has been played."""
  score = [match_db.player1_sets, match_db.player2_sets]
  if match_db.player1_key != players[0].key:
    score.reverse()
  return _by_sets(score, slam_store.local_date(match_db.created), match_db)


def _by_sets(score, day, match_db=None):
  ends = day + timedelta(DONE_DAYS)
  if score[0] == score[1]:
    return 'even', ends, match_db, score, None
  return 'won', ends, match_db, score, 0 if score[0] > score[1] else 1


def _by_itself(live_db, sets, players, day):
  """The same of one that never becomes a match: what it says itself counts."""
  if not any(sets):
    return 'void', day + timedelta(DONE_DAYS), None, None, None
  return _by_sets(sets if players[0].key == live_db.player1_key else sets[::-1], day)


def _sets_of(live_db):
  """The sets of each in one that is over. Every bet on it asks, so they are counted once, until
  somebody puts it right."""
  return match_cache.cached(
    'sets:' + live_db.ref,
    lambda: live_score.replay(live_db.actions).sets_won,
    extra=(live_db.created, live_db.step),
  )


def _on_demo(live_db, players):
  """The same of one on a demo, which is over with its last point."""
  score = live_score.replay(live_db.actions, datetime.utcnow())
  if live_db.is_open and score.winner is None:
    return 'on', None, None, None, None
  return _by_itself(live_db, score.sets_won, players, slam_store.today())


def _on_match(go, players, today):
  """The same of one that the next match decides."""
  match_db = stakes.decider(go.at, _matches(players), slam_store.local_date)
  if not match_db:
    ends = stakes.last_day(go.at, slam_store.local_date)
    if today <= ends:
      return 'on', ends, None, None, None
    return 'late', ends + timedelta(DONE_DAYS), None, None, None
  found = _by_match(match_db, players)
  return ('void', *found[1:4], None) if stakes.is_early(match_db, go.at) else found


def _on_bet(go, bet, players):
  """The same of one that a whole bet decides."""
  if any(m.created > go.at and stakes.is_early(m, go.at) for m in _matches(players)):
    return 'gone', None, None, None, None  # they knew by then that it doesn't count
  if bet.stage != 'over':
    return 'on', None, None, None, None
  score, winner = bet.now['sets'], bet.now['winner']
  if bet.players[0].key != players[0].key:
    score, winner = score[::-1], 1 - winner
  return 'won', bet.now['day'] + timedelta(DONE_DAYS), None, score, winner


def one(slip_db, user_dbs, all_bets, live_dbs):
  """A saved slip for the pages, or None without somebody who is on it or without its bet.
  user_dbs: everybody by their key, all_bets: every bet by its ref, live_dbs: the live
  matches by their key."""
  today, go = slam_store.today(), slip_db.goes[-1]
  other_key = slip_db.taker_key or slip_db.asked_key
  people = [user_dbs.get(key) for key in (slip_db.starter_key, other_key)]
  players = [user_dbs.get(key) for key in (slip_db.player1_key, slip_db.player2_key)]
  if go.pick_key != slip_db.player1_key:
    players.reverse()
  bet = all_bets.get(go.bet)
  if not all(players) or not all(person and person.active for person in people):
    return None
  if go.bet and not bet:
    return None
  live_db = match_of(go, live_dbs.get(go.live_key))
  ends = match_db = score = winner = None
  if not slip_db.taker_key:
    stage = _waits(slip_db, live_db)
  elif go.live_key:
    stage, ends, match_db, score, winner = on_live(go, live_db, players)
  elif bet:
    stage, ends, match_db, score, winner = _on_bet(go, bet, players)
  else:
    stage, ends, match_db, score, winner = _on_match(go, players, today)
  euros = [go.starter_euros, go.taker_euros]
  percent = go.percent or round(100 * euros[0] / sum(euros))
  now_open = sides(live_db, players) if stage == 'asked' else None
  if now_open:
    percent = now_open[0].percent
    euros = list(stakes.both(go.starter_euros, percent))
  return One(
    db=slip_db,
    stage='gone' if ends and today > ends else stage,
    people=people,
    players=players,
    percents=[percent, 100 - percent],
    euros=euros,
    ends=ends,
    match=match_db,
    score=score,
    winner=winner,
    bet=bet,
    live=live_db,
    is_shut=stage == 'asked' and not now_open,
  )


def _all(slip_dbs):
  keys = {key for slip_db in slip_dbs for key in slip_db.user_keys()}
  user_dbs = dict(zip(keys, former.there(keys)))
  all_bets = {}
  if any(slip_db.goes[-1].bet for slip_db in slip_dbs):
    all_bets = {bets.ref_of(bet.db): bet for bet in bets.everything()}
  keys = list({slip_db.goes[-1].live_key for slip_db in slip_dbs} - {None})
  live_dbs = dict(zip(keys, ndb.get_multi(keys)))
  return [one(slip_db, user_dbs, all_bets, live_dbs) for slip_db in slip_dbs]


def _saved(demo=False):
  """All that may still be on a page."""
  kind = model.DemoSlip if demo else model.Slip
  return kind.query(kind.over == False).fetch()  # noqa: E712


def _there(shown):
  return bool(shown and shown.stage != 'gone')


def everything(demo=False):
  """Every slip there is, the last one that somebody said yes to first. demo: the ones on a demo
  instead."""
  slip_dbs = sorted(_saved(demo), key=lambda slip_db: slip_db.goes[-1].at, reverse=True)
  return [shown for shown in _all(slip_dbs) if _there(shown)]


def known_to(user_db, demo=False):
  """The same for one member: all of them for whoever can be in one, and for the rest only what they
  have agreed on, from before that was so."""
  if can_see(user_db, demo):
    return everything(demo)
  if not is_member(user_db):
    return []
  return [
    shown
    for shown in everything(demo)
    if is_in(shown, user_db) and shown.stage not in ('asked', 'no')
  ]


def by_id(slip_id):
  # Anybody can type a number in an address, and only these are ids. No two are the same, also
  # when one of them is on a demo: start().
  keys = [ndb.Key(kind, slip_id) for kind in (model.Slip, model.DemoSlip) if 0 < slip_id < 2**63]
  slip_dbs = [slip_db for slip_db in ndb.get_multi(keys) if slip_db]
  [shown] = _all(slip_dbs) or [None]
  return shown if _there(shown) else None


def is_in(shown, user_db):
  return any(person.key == user_db.key for person in shown.people)


def waits_for(shown, user_db):
  """Whether they have to say yes or no."""
  return shown.stage == 'asked' and shown.friend.key == user_db.key


def seen_by(all_slips, user_db):
  """What somebody gets to see, in the order of the page: what waits for them, their own, what
  the others have on, and then what is over. Before the yes it's between the two."""

  def place(shown):
    return (not waits_for(shown, user_db), shown.stage not in LIVE, not is_in(shown, user_db))

  return sorted(
    (
      shown
      for shown in all_slips
      if shown.stage not in ('asked', 'no')
      or is_in(shown, user_db)
      and (shown.stage == 'asked' or shown.starter.key == user_db.key)
    ),
    key=place,
  )


def for_home(all_slips, user_db):
  """What the homepage has for them: their own, and how it went for as long as that is
  news."""
  today = slam_store.today()
  return [
    shown
    for shown in seen_by(all_slips, user_db)
    if is_in(shown, user_db)
    and (shown.stage in (*LIVE, 'no') or shown.ends >= today + timedelta(DONE_DAYS - NEWS_DAYS))
  ]


###############################################################################
# The till
###############################################################################
# One of the two of a match, to put money on, with the chance that they have. sign: sign_of() it.
Side = collections.namedtuple('Side', 'player other percent sign')


def until():
  """Until when in a match the till is open, one of stakes.UNTIL."""
  said = model.Config.get_master_db().smash_until
  return said if said in stakes.UNTIL else stakes.SET


def sides(live_db, players=None):
  """The two of a live match with their chances as it stands, or None while the till is shut:
  it's too late in it, it's over, or as good as, or nobody counts any more. players: the two, in
  the order that they are wanted."""
  if not live_db or live_db.status != 'on':
    return None
  players = players or former.there(live_db.player_keys)
  if not all(players) or not has_chances(live_db, players):
    return None
  # Only a demo knows what comes next.
  score = live_score.replay(live_db.actions, datetime.utcnow() if live_db.demo else None)
  if score.winner is not None:
    return None
  if not stakes.is_in_time(until(), len(score.sets), sum(score.games)):
    return None
  chance = live_score.win_chance(score, live_score.point_chance(live_db.chance))
  percent = round(100 * (chance if players[0].key == live_db.player1_key else 1 - chance))
  if not stakes.is_open(percent):
    return None
  (first, second), sign = players, sign_of(live_db)
  return [Side(first, second, percent, sign), Side(second, first, 100 - percent, sign)]


def live_matches():
  """The ones that are on now: those of the tour, then those off it, and the demo at the end."""
  import live_store  # which needs club_notify, which needs this

  demo_db = live_store.demo_open()
  on_dbs = sorted(live_store.on(), key=lambda live_db: live_db.off_tour)
  return on_dbs + ([demo_db] if demo_db and demo_db.status == 'on' else [])


def live_of(players, demo=False):
  """The match that these two have on now, or None. Nobody plays two at once, so of one on the tour
  and one off it, it's where the last tap was. demo: that one too, after a real one."""
  import live_store

  keys = {player_db.key for player_db in players}
  theirs = [live_db for live_db in live_store.open_ones() if set(live_db.player_keys) == keys]
  if theirs:
    return max(theirs, key=lambda live_db: live_db.touched or live_db.created)
  demo_db = live_store.demo_open() if demo else None
  return demo_db if demo_db and set(demo_db.player_keys) == keys else None


###############################################################################
# A new one
###############################################################################
def is_on(shown, live_db):
  """Whether it's about this match. One from before the live ones is about the next one that its
  two play on the tour."""
  if shown.live or not live_db.counts:
    return bool(shown.live) and shown.live.key == live_db.key
  return not shown.bet and {p.key for p in shown.players} == set(live_db.player_keys)


def _in_the_way(all_slips, user_db, live_db, with_db=None):
  """What has to end before somebody is in a new slip on this match: the one that they have on
  it already, or on another match with whoever they would be in it with. Or None."""
  for shown in all_slips:
    if shown.stage in LIVE and not shown.bet and is_in(shown, user_db):
      if is_on(shown, live_db) or with_db and is_in(shown, with_db):
        return shown
  return None


# Why somebody can't put money on the match of two players.
PLAYS, UNKNOWN, HAS, SHUT, OFF, OUT = 'plays', 'unknown', 'has', 'shut', 'off', 'out'


def problem(all_slips, user_db, players, live_db):
  """None if they can put money on it. Otherwise the two don't play now, or they are one of
  them, the Elo doesn't know one of the two yet, they have a slip on it already, it's as good as
  over, or the owner has taken them off the roster. live_db: what the two have on, or None."""
  if not live_db:
    return OFF
  if user_db.key in live_db.player_keys:
    return PLAYS
  if not has_chances(live_db, players):
    return UNKNOWN
  if _in_the_way(all_slips, user_db, live_db):
    return HAS
  if is_out(user_db):
    return OUT
  return None if sides(live_db, players) else SHUT


def friends(all_slips, me_db, live_db):
  """Whom they can ask to be on this match: [(user_db, the slip that has to end first or None)].
  The ones that they had one with last come first, then the ranking and then the rest, and at the
  end whoever can't yet."""
  not_them = {me_db.key, *live_db.player_keys}
  before = {}
  for n, shown in enumerate(all_slips):
    if is_in(shown, me_db):
      for person in shown.people:
        before.setdefault(person.key, n)

  def place(user_db):
    name = user_db.nickname or user_db.name
    last = before.get(user_db.key, len(all_slips))
    return last, user_db.place or config.MAX_PLAYERS, name.lower()

  found = [db for db in model.User.members() if can_see(db, live_db.demo) and not is_out(db)]
  asked = [
    (user_db, _in_the_way(all_slips, user_db, live_db, me_db))
    for user_db in sorted(found, key=place)
    if user_db.key not in not_them
  ]
  return sorted(asked, key=lambda one: one[1] is not None)


###############################################################################
# What they do
###############################################################################
def start(me_db, friend_db, side, euros, live_db):
  """Puts so many euros on one side of a match, and asks a friend to be on the other."""
  # What is off the pages goes here: a page that is only looked at saves nothing.
  gone = [shown.db for shown in _all(_saved(live_db.demo)) if shown and shown.stage == 'gone']
  for slip_db in gone:
    slip_db.over = True
  ndb.put_multi([slip_db for slip_db in gone if slip_db.taker_key])
  ndb.delete_multi([slip_db.key for slip_db in gone if not slip_db.taker_key])
  mine, theirs = stakes.both(euros, side.percent)
  go = model.SlipGo(
    at=datetime.utcnow(),
    live_key=live_db.key,
    pick_key=side.player.key,
    percent=side.percent,
    starter_euros=mine,
    taker_euros=theirs,
  )
  kind = model.DemoSlip if live_db.demo else model.Slip
  slip_db = kind(
    id=model.Slip.allocate_ids(size=1)[0],
    starter_key=me_db.key,
    asked_key=friend_db.key,
    player1_key=side.player.key,
    player2_key=side.other.key,
    goes=[go],
  )
  slip_db.put()
  return slip_db


@ndb.transactional()
def answer(slip_key, me_db, percent):
  """Whoever was asked is in, with the chance that they saw for whoever the starter is with, or
  not: None. The answer is None when it's too late for that: it was taken back, or this is a
  second tap."""
  slip_db = slip_key.get()
  if not slip_db or slip_db.asked_key != me_db.key or slip_db.taker_key or slip_db.refused:
    return None
  if percent:
    go = slip_db.goes[-1]
    slip_db.taker_key = me_db.key
    go.at, go.percent = datetime.utcnow(), percent
    go.starter_euros, go.taker_euros = stakes.both(go.starter_euros, percent)
  else:
    slip_db.refused = datetime.utcnow()
  slip_db.put()
  return slip_db


def is_same(seen, percent):
  """Whether the chance that somebody saw still holds: a point or two may have been played
  since."""
  return bool(seen) and stakes.is_open(seen) and abs(seen - percent) <= MOVED


def can_delete(shown, user_db):
  """Whoever started it, until there is a yes. After that only the owner or an admin, for a
  mistake, and never one that they are on."""
  if shown.stage in ('asked', 'no'):
    return shown.starter.key == user_db.key
  return user_db.runs_smash and not is_in(shown, user_db)


def has_bets(live_db):
  """Whether somebody has put something on this match, euros that two agreed on or free chips.
  What is older is about one that was dropped, and had its number."""
  chip_dbs = model.ChipBet.query(model.ChipBet.live_key == live_db.key).fetch()
  goes = [slip_db.goes[-1] for slip_db in _saved() if slip_db.taker_key]
  return any(one.live_key == live_db.key and one.at >= live_db.created for one in chip_dbs + goes)


@ndb.transactional()
def delete(shown, user_db):
  """False when the yes came at the same moment: then it's too late for whoever started it."""
  slip_db = shown.db.key.get()
  if slip_db and slip_db.taker_key and is_in(shown, user_db):
    return False
  shown.db.key.delete()
  return True


def settled_by(ended, match_db=None):
  """For the notifications: the slips that the match that was just logged decides, and the ones
  on these bets, which are over now."""
  refs = {bets.ref_of(bet.db) for bet in ended}
  return [
    shown
    for shown in everything()
    if shown.stage in DECIDED
    and (
      bets.ref_of(shown.bet.db) in refs
      if shown.bet
      else match_db and shown.match and shown.match.key == match_db.key
    )
  ]


def settled_on(live_db):
  """The same for a match that never becomes a saved one."""
  return [
    shown for shown in everything(live_db.demo) if shown.stage in DECIDED and is_on(shown, live_db)
  ]
