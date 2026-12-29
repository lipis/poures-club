"""Stoixismash: money on the next match of two players, between two others (Lipis,
2026-12-29, who is its godfather too: one puts 10 € on the underdog, the other 20 € on the
favorite, "and after the result the winner takes it all"). The bets that two people play
themselves are in bets.py.

1. Somebody says who wins, puts some euros on it and asks a friend to be on the other side.
   The site works out the rest: with the chances of the match, by the Elo (stakes.py), the
   10 € on somebody with 33% are against 20 €. So whoever is with the underdog always puts
   in less.
2. It's always one against one, and never somebody who plays that match (Lipis: "always
   between two other people that are not part of the match"). The friend says yes or no.
   Until then it waits, up to a week, and it's between the two of them. After a yes nobody
   backs out.
3. The next match of the two players decides it, and the winner takes what both put in. When
   they were with the underdog the slip gets a stamp for it: ΕΚΠΛΗΞΗ.
4. Everybody keeps their own when that match is a draw, when the two were on court already
   at the moment of the yes, and when they don't play for two weeks. While they are on
   court with the score live (live_store.py), nothing goes in.
5. One bet, not many (Lipis): somebody has one slip on a match, and two people have one with
   each other at a time.
6. Nobody puts in more than 100 €. No money goes through the site, and how the two settle it
   is their own business.

Who won isn't saved, as in bets.py: the matches say it, today and after a correction. The
amounts are for signed-in tennis people, like those of the poker nights for their club.

In its first two days the money was on a whole bet, with the 100 € of its dinner always on
the table. What was agreed then ends as it began: _on_bet()."""

import collections
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import bets
import config
import match_cache
import model
import slam_store
import stakes

OFFER_DAYS = bets.OFFER_DAYS  # it waits for an answer this long
DONE_DAYS = 14  # one that is over stays on the page this long
NEWS_DAYS = 2  # and on the homepage of the two this long
MATCHES = 6  # that may be next, on the page


class One(
  collections.namedtuple(
    'One', 'db stage people players percents euros ends match score winner bet'
  )
):
  """One slip as the pages show it. people are whoever started it and whoever they asked,
  players are whom each of these is with, percents the chances that those had, and euros what
  each puts in, all in the same order. ends is the last day that it waits, or that it stays on
  the page. match is the one that ended it, with the sets of the players, and winner is 0 or 1
  once somebody won. bet is the one that decides it instead (bets.One), on the oldest. And
  stage is:
    asked  waits for the yes
    on     waits for the match
    won    winner takes it all
    even   a draw
    void   they were on court already
    late   they never played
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
  def starter(self):
    return self.people[0]

  @property
  def friend(self):
    return self.people[1]


LIVE = ('asked', 'on')


###############################################################################
# Who
###############################################################################
def can_see(user_db):
  """The members who play tennis, and an admin always gets to one. Whoever can see it can be
  in it."""
  return bool(user_db and user_db.active and (user_db.tennis_first or user_db.admin))


def can_be_picked(user_db):
  """On the ranking, and with a match behind them: before that the Elo says nothing."""
  return bool(bets.can_take_part(user_db) and user_db.elo > 0 and user_db.last_match)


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


def _waits(slip_db, go, players):
  """(stage, ends) of one that nobody has said yes to. What it's worth changes with every
  match of the two."""
  if not slip_db.asked_key or not all(can_be_picked(player_db) for player_db in players):
    return 'gone', None
  if any(match_db.created > go.at for match_db in _matches(players)):
    return 'gone', None
  if slip_db.refused:
    return 'no', slam_store.local_date(slip_db.refused) + timedelta(NEWS_DAYS)
  return 'asked', slam_store.local_date(go.at) + timedelta(OFFER_DAYS)


def _on_match(go, players, today):
  """(stage, ends, match, score, winner) of one that the next match decides."""
  match_db = stakes.decider(go.at, _matches(players), slam_store.local_date)
  if not match_db:
    ends = stakes.last_day(go.at, slam_store.local_date)
    if today <= ends:
      return 'on', ends, None, None, None
    return 'late', ends + timedelta(DONE_DAYS), None, None, None
  score = [match_db.player1_sets, match_db.player2_sets]
  if match_db.player1_key != players[0].key:
    score.reverse()
  ends = slam_store.local_date(match_db.created) + timedelta(DONE_DAYS)
  if stakes.is_early(match_db, go.at):
    return 'void', ends, match_db, score, None
  if score[0] == score[1]:
    return 'even', ends, match_db, score, None
  return 'won', ends, match_db, score, 0 if score[0] > score[1] else 1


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


def one(slip_db, user_dbs, all_bets, now=None):
  """A saved slip for the pages, or None without somebody who is on it or without its bet.
  user_dbs: everybody by their key, all_bets: every bet by its ref."""
  today, go = slam_store.local_date(now or datetime.utcnow()), slip_db.goes[-1]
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
  match_db = score = winner = None
  if not slip_db.taker_key:
    stage, ends = _waits(slip_db, go, players)
  elif bet:
    stage, ends, match_db, score, winner = _on_bet(go, bet, players)
  else:
    stage, ends, match_db, score, winner = _on_match(go, players, today)
  euros = [go.starter_euros, go.taker_euros]
  percent = go.percent or round(100 * euros[0] / sum(euros))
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
  )


def _all(slip_dbs):
  keys = {key for slip_db in slip_dbs for key in slip_db.user_keys()}
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  all_bets = {}
  if any(slip_db.goes[-1].bet for slip_db in slip_dbs):
    all_bets = {bets.ref_of(bet.db): bet for bet in bets.everything()}
  return [one(slip_db, user_dbs, all_bets) for slip_db in slip_dbs]


def _saved():
  """All that may still be on a page."""
  return model.Slip.query(model.Slip.over == False).fetch()  # noqa: E712


def _there(shown):
  return bool(shown and shown.stage != 'gone')


def everything():
  """Every slip there is, the last one that somebody said yes to first."""
  slip_dbs = sorted(_saved(), key=lambda slip_db: slip_db.goes[-1].at, reverse=True)
  return [shown for shown in _all(slip_dbs) if _there(shown)]


def by_id(slip_id):
  # Anybody can type a number in an address, and only these are ids.
  slip_db = model.Slip.get_by_id(slip_id) if 0 < slip_id < 2**63 else None
  [shown] = _all([slip_db]) if slip_db else [None]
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
# A new one
###############################################################################
# One of the two of a match, to put money on, with the chance that they have.
Side = collections.namedtuple('Side', 'player other percent')


def sides(players):
  first, second = players
  one, other = stakes.percents(first.elo, second.elo)
  return [Side(first, second, one), Side(second, first, other)]


def is_on(shown, players):
  """Whether it's about the next match of these two."""
  return not shown.bet and {p.key for p in shown.players} == {p.key for p in players}


def _in_the_way(all_slips, user_db, players, with_db=None):
  """What has to end before somebody is in a new slip on this match: the one that they have on
  it already, or on another match with whoever they would be in it with. Or None."""
  for shown in all_slips:
    if shown.stage in LIVE and not shown.bet and is_in(shown, user_db):
      if is_on(shown, players) or with_db and is_in(shown, with_db):
        return shown
  return None


def on_court(players):
  """Whether these two are playing right now, where everybody sees the score."""
  import live_store  # which needs club_notify, which needs this

  return bool(live_store.of_players([player_db.key for player_db in players]))


# Why somebody can't put money on a match.
PLAYS, UNKNOWN, COURT, HAS = 'plays', 'unknown', 'court', 'has'


def problem(all_slips, user_db, players):
  """None if they can put money on the next match of these two. Otherwise they are one of
  them, the Elo doesn't know one of them yet, the two are on court, or they have a slip on
  it already."""
  if user_db.key in [player_db.key for player_db in players]:
    return PLAYS
  if not all(can_be_picked(player_db) for player_db in players):
    return UNKNOWN
  if _in_the_way(all_slips, user_db, players):
    return HAS
  return COURT if on_court(players) else None


def friends(all_slips, me_db, players):
  """Whom they can ask: [(user_db, the slip that has to end first or None)]. The ones that
  they had one with last come first, then the ranking and then the rest, and at the end whoever
  can't yet."""
  not_them = {me_db.key, *(player_db.key for player_db in players)}
  before = {}
  for n, shown in enumerate(all_slips):
    if is_in(shown, me_db):
      for person in shown.people:
        before.setdefault(person.key, n)

  def place(user_db):
    name = user_db.nickname or user_db.name
    last = before.get(user_db.key, len(all_slips))
    return last, user_db.place or config.MAX_PLAYERS, name.lower()

  found = [user_db for user_db in model.User.members() if can_see(user_db)]
  asked = [
    (user_db, _in_the_way(all_slips, user_db, players, me_db))
    for user_db in sorted(found, key=place)
    if user_db.key not in not_them
  ]
  return sorted(asked, key=lambda one: one[1] is not None)


def next_matches(all_slips, me_db):
  """The matches that may be next, for the ones that somebody can put money on: [the two sides
  of each]. First of the two who have a bet on, then of the ones who played last. The favorite
  is always the first of the two."""
  player_dbs = {player_db.key: player_db for player_db in model.User.players()}
  pairs = [
    [player_db.key for player_db in bet.players] for bet in bets.everything() if bet.stage == 'on'
  ]
  pairs += [
    (match_db.player1_key, match_db.player2_key) for match_db in match_cache.matches()[::-1]
  ]
  found, seen = [], set()
  for pair in pairs:
    if frozenset(pair) in seen or not all(key in player_dbs for key in pair):
      continue
    seen.add(frozenset(pair))
    players = sorted((player_dbs[key] for key in pair), key=lambda user_db: -user_db.elo)
    if not problem(all_slips, me_db, players):
      found.append(sides(players))
    if len(found) == MATCHES:
      break
  return found


###############################################################################
# What they do
###############################################################################
def start(me_db, friend_db, side, euros):
  """Puts so many euros on one side of a match, and asks a friend to be on the other."""
  # What is off the pages goes here: a page that is only looked at saves nothing.
  gone = [shown.db for shown in _all(_saved()) if shown and shown.stage == 'gone']
  for slip_db in gone:
    slip_db.over = True
  ndb.put_multi([slip_db for slip_db in gone if slip_db.taker_key])
  ndb.delete_multi([slip_db.key for slip_db in gone if not slip_db.taker_key])
  go = model.SlipGo(
    at=datetime.utcnow(),
    pick_key=side.player.key,
    percent=side.percent,
    starter_euros=euros,
    taker_euros=stakes.against(euros, side.percent),
  )
  slip_db = model.Slip(
    starter_key=me_db.key,
    asked_key=friend_db.key,
    player1_key=side.player.key,
    player2_key=side.other.key,
    goes=[go],
  )
  slip_db.put()
  return slip_db


@ndb.transactional()
def answer(slip_key, me_db, yes):
  """Whoever was asked is in, or not. None when it's too late for that: it was taken back, or
  this is a second tap."""
  slip_db = slip_key.get()
  if not slip_db or slip_db.asked_key != me_db.key or slip_db.taker_key or slip_db.refused:
    return None
  if yes:
    slip_db.taker_key = me_db.key
    slip_db.goes[-1].at = datetime.utcnow()
  else:
    slip_db.refused = datetime.utcnow()
  slip_db.put()
  return slip_db


def can_delete(shown, user_db):
  """Whoever started it, until there is a yes. After that only an admin who isn't on it, for a
  mistake."""
  if shown.stage in ('asked', 'no'):
    return shown.starter.key == user_db.key
  return bool(user_db.admin) and not is_in(shown, user_db)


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
    if shown.stage in ('won', 'even', 'void')
    and (
      bets.ref_of(shown.bet.db) in refs
      if shown.bet
      else match_db and shown.match.key == match_db.key
    )
  ]
