"""The free chips of Stoixismash (Lipis, 2026-12-30: "any user, as a free entry ... to test the
waters", and its owner "has the upper hand"). The euros between two members are in slips.py.

1. Anybody can play with chips on a live match, without an account too. It's against the
   house, so nobody has to say yes, with the same chances and the same till as the euros.
2. Chips are free. They are never bought or sold and never turn into money or anything else.
   That is what keeps this a game: in Greece a bet with money needs a licence.
3. A visitor starts with 100, and a fan of the tennis (fans.py) with 400. Whoever makes an
   account and signs the contract waits for the owner, and with a yes they are on the roster: they
   start with 1000, and their name is on the table. The members of the clubs are on it already.
   Nobody gets to the euros this way: those stay between members.
4. They are the chips of the club's poker, with the same colours: red 25, white and blue 100,
   green 500, black 1000. So whoever has fewer than 25 left gets 100 from the house.
5. The owner of Stoixismash, whoever that is, runs the roster from the control room
   (/stoixismash/office/), and so do the admins. Whoever the owner takes off it plays as a
   visitor does, and a member can't put euros on anything either.

A bet on a demo (live_store.py) is a model.DemoChipBet, and only the page of whoever runs Tennis
asks for those: of(names, demo=True). They count from the start of the roster, so nobody's own
chips change.

How many chips somebody has isn't saved: purse() counts them from their bets, and the matches
say how those went. What a visitor has is in their browser's name until they sign the
contract: then it's theirs, adopt()."""

import collections
from datetime import datetime
from datetime import timedelta

from google.appengine.ext import ndb

import fans
import model
import poker_tour
import slam_store
import slips
import stakes
import util

GUEST = 100  # what a visitor starts with, and what the house gives to whoever runs out
FAN = 400  # what a fan of the tennis starts with, as it is gate 40
ROSTER = 1000  # what somebody on the roster starts with
LEAST = poker_tour.CHIPS[0]  # with fewer than the smallest chip they have run out
SHOWN = 3  # of the last ones of somebody, on the page
TABLE = 10  # places of the table
RECENT_DAYS = 30  # who the control room counts as somebody that plays

# What the owner has said about somebody: User.smash. Nothing on most members, who are in.
ASKED, IN, OUT = 'asked', 'in', 'out'


class Chip(collections.namedtuple('Chip', 'db stage ends match score players live')):
  """One bet as the pages show it, whoever they are with first. stage is one of on, won, lost,
  even and void."""

  __slots__ = ()

  @property
  def pot(self):
    return self.db.chips + self.db.house

  @property
  def is_demo(self):
    return isinstance(self.db, model.DemoChipBet)


###############################################################################
# The numbers
###############################################################################
def pieces(amount):
  """The chips of an amount, the biggest first. What is left under the smallest one is one more
  of those, so nothing goes missing. The same as in smash.ts."""
  found = []
  for value in reversed(poker_tour.CHIPS):
    found += [value] * (amount // value)
    amount %= value
  return found + [poker_tour.CHIPS[0]] * bool(amount)


def purse(start, rows):
  """How many chips somebody has. rows: (chips, what the house put in, stage) of all their bets,
  oldest first."""
  have = start
  for put, house, stage in rows:
    have = _filled(have)
    put = min(put, have)
    have -= put
    if stage == 'won':
      have += put + house
    elif stage in ('even', 'void'):
      have += put
  return _filled(have)


def _filled(have):
  return GUEST if have < LEAST else have


###############################################################################
# Who
###############################################################################
def is_on_roster(user_db):
  """Every member, but for whoever the owner took off it, and whoever the owner said yes to."""
  if not user_db or not user_db.active or user_db.outsider:
    return False
  if slips.can_see(user_db):
    return not slips.is_out(user_db)
  return user_db.smash == IN


def runs_it(user_db):
  return bool(user_db and user_db.active and user_db.runs_smash)


def who_is(user_db, guest):
  """The names that the bets of whoever is looking are under: their account, and what the
  browser remembers from before that."""
  names = ['u%d' % user_db.key.id()] if user_db else []
  return names + (['g' + guest] if guest else [])


def new_guest():
  return util.uuid()


###############################################################################
# The bets there are
###############################################################################
def shown(bet_dbs):
  """These as the pages show them, without the ones on a player that is gone."""
  keys = {key for bet_db in bet_dbs for key in (bet_db.pick_key, bet_db.other_key)}
  live_keys = {bet_db.live_key for bet_db in bet_dbs}
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  live_dbs = dict(zip(live_keys, ndb.get_multi(live_keys)))
  ndb.get_multi(
    [live_db.match_key for live_db in live_dbs.values() if live_db and live_db.match_key]
  )
  found = []
  for bet_db in bet_dbs:
    players = [user_dbs.get(bet_db.pick_key), user_dbs.get(bet_db.other_key)]
    if not all(players):
      continue
    live_db = live_dbs.get(bet_db.live_key)
    if live_db and live_db.created > bet_db.at:
      live_db = None  # theirs was dropped, and the next one got its number
    stage, ends, match_db, score, winner = slips.on_live(bet_db, live_db, players)
    if stage == 'won' and winner:
      stage = 'lost'
    found.append(Chip(bet_db, stage, ends, match_db, score, players, live_db))
  return found


def of(names, demo=False):
  """The bets of somebody, oldest first. demo: the ones on a demo instead."""
  if not names:
    return []
  kind = model.DemoChipBet if demo else model.ChipBet
  bet_dbs = kind.query(kind.who.IN(names)).fetch()
  return shown(sorted(bet_dbs, key=lambda bet_db: bet_db.at))


def gift(user_db, fan_db):
  """What somebody starts with before they are on the roster. fan_db: what they are in the fan
  club, or None."""
  is_fan = fans.section_of(fans.TENNIS) in fans.sections_of(user_db, fan_db)
  return FAN if is_fan else GUEST


def count(user_db, fan_db, all_of_them):
  """How many chips somebody has, from all their bets."""
  start = ROSTER if is_on_roster(user_db) else gift(user_db, fan_db)
  return purse(start, [(one.db.chips, one.db.house, one.stage) for one in all_of_them])


def on_page(all_of_them):
  """The last ones, for as long as they are news."""
  today = slam_store.today()
  fresh = [one for one in all_of_them if not one.ends or one.ends >= today]
  return sorted(fresh, key=lambda one: one.db.at, reverse=True)[:SHOWN]


def is_on(all_of_them, live_db):
  """Whether they have one on this match."""
  return any(one.live and one.live.key == live_db.key for one in all_of_them)


def problem(all_of_them, user_db, players, live_db):
  """None if they can put chips on the match of these two, or why not, as in slips.py."""
  if not live_db:
    return slips.OFF
  if user_db and user_db.key in live_db.player_keys:
    return slips.PLAYS
  if not all(slips.can_be_picked(player_db) for player_db in players):
    return slips.UNKNOWN
  if is_on(all_of_them, live_db):
    return slips.HAS
  return None if slips.sides(live_db, players) else slips.SHUT


###############################################################################
# What they do
###############################################################################
def _key(who, live_db):
  # With the moment too: a match that is dropped gives its number to the next one.
  opened = int(live_db.created.timestamp())
  kind = model.DemoChipBet if live_db.demo else model.ChipBet
  return ndb.Key(kind, '%s-%d-%d' % (who, live_db.key.id(), opened))


@ndb.transactional()
def put(who, side, chips, live_db):
  """Their chips on one side of a match. A second tap changes nothing."""
  key = _key(who, live_db)
  bet_db = key.get()
  if not bet_db:
    kind = model.DemoChipBet if live_db.demo else model.ChipBet
    bet_db = kind(
      key=key,
      who=who,
      live_key=live_db.key,
      pick_key=side.player.key,
      other_key=side.other.key,
      percent=side.percent,
      chips=chips,
      house=stakes.against(chips, side.percent),
      at=datetime.utcnow(),
    )
    bet_db.put()
  return bet_db


def adopt(user_db, guest):
  """What they had as a visitor is theirs from now on, but for a match that they have chips on
  with their account too."""
  mine = 'u%d' % user_db.key.id()
  for bet_db in model.ChipBet.query(model.ChipBet.who == 'g' + guest).fetch():
    values = bet_db.to_dict(exclude=['who', 'created', 'modified'])
    key = ndb.Key(model.ChipBet, mine + bet_db.key.id()[len(bet_db.who) :])
    if not key.get():
      model.ChipBet(key=key, who=mine, **values).put()
    bet_db.key.delete()


def sign(user_db):
  """The contract, from their side. The owner's is next. False when there is nothing to sign: they
  are on the roster, they have signed, or the owner has said no."""
  if user_db.smash or slips.can_see(user_db):
    return False
  user_db.smash, user_db.smash_signed = ASKED, datetime.utcnow()
  user_db.put()
  return True


def can_change(user_db, by_db):
  """Nobody takes the owner or an admin off the roster, nor puts themselves on it."""
  return bool(
    runs_it(by_db)
    and user_db
    and user_db.active
    and not user_db.outsider
    and not runs_it(user_db)
    and user_db.key != by_db.key
    and (user_db.smash or slips.can_see(user_db))
  )


def decide(user_db, said):
  """The word of the owner: IN or OUT. False when it was that already."""
  now = IN if is_on_roster(user_db) else user_db.smash
  if now == said:
    return False
  user_db.smash = said
  if said == IN:
    user_db.smash_agreed = datetime.utcnow()
  user_db.put()
  return True


###############################################################################
# The table, and the control room
###############################################################################
# Somebody, with how many of their bets they won out of the ones that are over, and what is on.
Row = collections.namedtuple('Row', 'user chips won over last')


def _row(user_db, all_of_them):
  over = [one for one in all_of_them if one.stage in ('won', 'lost')]
  return Row(
    user_db,
    count(user_db, fans.of_account(user_db), all_of_them),
    len([one for one in over if one.stage == 'won']),
    len(over),
    all_of_them[-1].db.at if all_of_them else None,
  )


def _by_who(query):
  found = collections.defaultdict(list)
  bet_dbs = query.fetch()
  for one in shown(sorted(bet_dbs, key=lambda bet_db: bet_db.at)):
    found[one.db.who].append(one)
  return found


def table():
  """Whoever has the most chips, of the ones on the roster that have played."""
  # The accounts, without the visitors.
  by_who = _by_who(model.ChipBet.query(model.ChipBet.who >= 'u', model.ChipBet.who < 'v'))
  ids = [int(who[1:]) for who in by_who]
  user_dbs = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in ids])
  rows = [_row(db, by_who['u%d' % db.key.id()]) for db in user_dbs if is_on_roster(db)]
  return sorted(rows, key=lambda row: (-row.chips, -row.won, row.user.nickname.lower()))[:TABLE]


Office = collections.namedtuple('Office', 'asked roster out visitors on')


def office():
  """All that the control room has about the people: who waits for a yes, who is on the roster,
  the ones from outside first, who is off it, how many visitors played lately, and the bets
  that are on now."""
  by_who = _by_who(model.ChipBet.query())
  asked, roster, out = [], [], []
  for user_db in model.User.members():
    row = _row(user_db, by_who.get('u%d' % user_db.key.id(), []))
    if is_on_roster(user_db):
      roster.append(row)
    elif user_db.smash == ASKED:
      asked.append(row)
    elif user_db.smash == OUT:
      out.append(row)
  asked.sort(key=lambda row: row.user.smash_signed)
  for rows in (roster, out):
    rows.sort(key=lambda row: (slips.can_see(row.user), -row.over, row.user.nickname.lower()))
  since = datetime.utcnow() - timedelta(RECENT_DAYS)
  visitors = [who for who, some in by_who.items() if who[0] == 'g' and some[-1].db.at > since]
  on = [one for some in by_who.values() for one in some if one.stage == 'on']
  return Office(asked, roster, out, len(visitors), on)
