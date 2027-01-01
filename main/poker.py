"""Poker nights: the rules of a cash night (step 1 of the poker plan).

A night keeps two lists: its players and what happened (the actions). The
rest (the pot, who is still playing, who is up or down, whether the night
can close) is worked out here from those two lists. Plain module: no App
Engine imports.

Strict where it touches the money, easy on the rest (Lipis, 2026-12-20:
"things that doesn't actually affect the pot or player out order or
anything be less strict"). So the money rules are checked on every tap, and
the seats are only a suggestion the table can ignore. With more than one table,
after RESEAT hours on the same seats whoever runs the night is offered new ones
(seats_due()), and nothing moves before they say so.

Money is in cents. The pot is real cash: every buy-in and top-up tapped is
money on the table then, and whatever a player takes when they leave comes
out of it. A night closes when everyone is out and the pot is 0.

Players: {'id': 'u<user id>' or 'g<n>' (a guest), 'user': user id or
None, 'name': a guest's name, 'seat': 1.. or None, 'at': ISO time}.
A night nobody has touched for FORGOTTEN hours closes by itself (Lipis,
2026-12-25), the way settle() says; poker_store.close_forgotten() does it.

Actions: {'n': 1.., 'kind': 'in' | 'top' | 'out', 'player': player id,
'cents': amount, 'by': player id of whoever tapped (or 'u<id>' of a host
who isn't playing), 'at': ISO time, 'undone': True once taken back, 'auto': True when the site
did it (settle())}.
"""

from collections import Counter
from datetime import datetime
from datetime import timedelta
import math
import random
import re

KINDS = ['cash', 'freezeout', 'rebuy']  # poker_tour.py has the tournaments
BLINDS = ['0.25/0.50', '0.25/0.25']
RESEAT = 1.5  # hours on the same seats, and new ones are offered (night_cash.html says it in words)
LATER = 3  # hours into a night with a later max (PokerNight.later_max)
MAX_BUY_IN = 20  # euros: the max a new cash game opens with, per buy-in or top-up
MAX_LIMIT = 500  # euros: no max above this (a typo guard)
UNDO_SECONDS = 60  # a player takes back their own last tap within a minute
SEATS = 10  # a table: friends move closer before they leave anybody alone at a second one
FORGOTTEN = 24  # hours without a tap, and a night closes by itself (Lipis, 2026-12-25)
REMIND = 12  # hours without a tap, and its host and the admins hear that it will
BUY_STEP = 10  # euros: buy-ins and top-ups go in tens (Lipis, 2026-12-20)
OUT_STEP = 5  # euros: whoever leaves takes a multiple of five (Lipis, 2026-12-20)
GUEST_NAME = 30  # longest guest name

BUY_IN, TOP_UP, OUT = 'in', 'top', 'out'

TIME_FORMAT = '%Y-%m-%dT%H:%M:%S'


###############################################################################
# Money
###############################################################################
def parse_cents(text):
  """'25', '25.5', '25,50', '€ 25' -> cents; None if it isn't an amount."""
  text = re.sub(r'[\s€]', '', str(text or '')).replace(',', '.')
  match = re.fullmatch(r'(\d{1,6})(?:\.(\d{1,2}))?', text)
  if not match:
    return None
  return int(match.group(1)) * 100 + int((match.group(2) or '0').ljust(2, '0'))


def euros(cents, sign=False):
  """1050 -> '10.50', 1000 -> '10'; sign=True adds + or - (and a real minus)."""
  cents = int(cents or 0)
  text = '%d' % (abs(cents) // 100)
  if abs(cents) % 100:
    text += '.%02d' % (abs(cents) % 100)
  if sign and cents:
    return ('+' if cents > 0 else '\u2212') + text
  return ('-' + text) if cents < 0 else text


def buy_in_choices(max_euros):
  """The amounts a buy-in or top-up can be: tens up to the max. Nothing
  else (Lipis, 2026-12-20: "no need for other amount in cash games")."""
  return list(range(BUY_STEP, max_buy_in(max_euros) + 1, BUY_STEP))


def max_now(max_euros, later_max, actions, now):
  """The max of the moment: a night with a later max goes up to it once it
  has been on for LATER hours."""
  timer_now = timer(actions, now) if later_max else None
  if timer_now and timer_now['seconds'] >= LATER * 3600:
    return max(max_euros, later_max)
  return max_euros


def max_buy_in(euros_typed):
  """A max is a number of tens, at least one ten: 35 -> 30, 5 -> 10."""
  value = int(euros_typed or 0) // BUY_STEP * BUY_STEP
  return min(max(value, BUY_STEP), MAX_LIMIT)


###############################################################################
# Players
###############################################################################
def member_id(user_id):
  return 'u%d' % user_id


def find(players, player_id):
  for player in players or []:
    if player['id'] == player_id:
      return player
  return None


def guest_name(text):
  """A guest's name as the host typed it: trimmed, one space between words."""
  return ' '.join(str(text or '').split())[:GUEST_NAME]


def add_member(players, user_id, now):
  """The member sits down (once). Returns the player."""
  player = find(players, member_id(user_id))
  if player:
    return player
  player = {'id': member_id(user_id), 'user': user_id, 'name': '', 'seat': None, 'at': stamp(now)}
  player['seat'] = free_seat(players)
  players.append(player)
  return player


def add_guest(players, name, now):
  """A guest by name. A name already at the table is that guest. Returns the
  player, or None without a name."""
  name = guest_name(name)
  if not name:
    return None
  for player in players:
    if not player['user'] and player['name'].lower() == name.lower():
      return player
  number = 1 + max([int(p['id'][1:]) for p in players if p['id'].startswith('g')] or [0])
  player = {'id': 'g%d' % number, 'user': None, 'name': name, 'seat': None, 'at': stamp(now)}
  player['seat'] = free_seat(players)
  players.append(player)
  return player


def sit_again(players, others, now):
  """Whoever was at another table joins this one, with no seat yet. Guests
  keep their ids: their phones know them by those."""
  for other in others or []:
    if not find(players, other['id']):
      players.append(dict(other, seat=None, table=None, at=stamp(now)))


def can_leave(players, actions, player_id):
  """Only someone who never put money in can stand up and leave the list."""
  return bool(find(players, player_id)) and not any(
    action['player'] == player_id for action in live(actions)
  )


def remove(players, player_id):
  return [player for player in players if player['id'] != player_id]


def bring(brings, thing, player_id, yes, picked=False):
  """Something for the game that the place hasn't got, {what: player id}: the first who
  says so brings it, or whoever the host `picked`. It is taken back only as theirs."""
  brings = dict(brings or {})
  if yes and picked:
    brings[thing] = player_id
  elif yes:
    brings.setdefault(thing, player_id)
  elif brings.get(thing) == player_id:
    del brings[thing]
  return brings


def still_brought(brings, players):
  """Whoever left the table brings nothing to it."""
  return {thing: by for thing, by in (brings or {}).items() if find(players, by)}


def still_packed(bags, players):
  """And takes their bag with them, and their glass (bags.py)."""
  return {by: bag for by, bag in (bags or {}).items() if find(players, by)}


def link_guest(players, actions, deal, guest_id, user_id, brings=None):
  """A guest who later made an account: their place on the night becomes
  the member's (plan point 10). Returns the new player id, or None when it
  can't be done (not a guest, or the member is already on this night)."""
  guest = find(players, guest_id)
  new_id = member_id(user_id)
  if not guest or guest['user'] or find(players, new_id):
    return None
  guest['id'] = new_id
  guest['user'] = user_id
  guest['name'] = ''
  for action in actions or []:
    for field in ('player', 'by'):
      if action.get(field) == guest_id:
        action[field] = new_id
  if deal and guest_id in deal:
    deal[new_id] = deal.pop(guest_id)
  for thing, by in list((brings or {}).items()):
    if by == guest_id:
      brings[thing] = new_id
  return new_id


###############################################################################
# Seats: a suggestion, nothing more
###############################################################################
def free_seat(players):
  """The next seat once the seats were dealt, at the table with the fewest. None before that,
  and when every table is full: then it is time to deal them again."""
  taken = {player['seat'] for player in players if player.get('seat')}
  if not taken:
    return None
  sizes = Counter(table_of(seat) for seat in taken)
  table = min(sizes, key=lambda table: (sizes[table], table))
  if sizes[table] >= SEATS:
    return None
  seat = (table - 1) * SEATS + 1
  while seat in taken:
    seat += 1
  return seat


def deal_seats(players, rng=None, gone=()):
  """Everyone gets a random seat, except for who has `gone` home. More than a table holds are
  shared out over as many as they need, each as full as the next: nobody sits alone."""
  rng = rng or random.Random()
  here = [player for player in players if player['id'] not in gone]
  tables = max(1, math.ceil(len(here) / SEATS))
  order = [n % tables * SEATS + n // tables + 1 for n in range(len(here))]
  rng.shuffle(order)
  for player in players:
    player['seat'] = None
  for player, seat in zip(here, order, strict=True):
    player['seat'] = seat
  return players


def table_of(seat):
  """More than ten: seat 11 is the first seat of table 2."""
  return (seat - 1) // SEATS + 1 if seat else None


def same_seats(actions, seated, now):
  """Since when they play on the seats that they have: the first buy-in, or when the seats
  were last dealt or left as they were (`seated`). None while nobody plays."""
  clock = timer(actions, now)
  if not clock or not clock['running']:
    return None
  return max(clock['start'], seated) if seated else clock['start']


def around(players, me):
  """The players in the order of their seats, from `me` on: then comes whoever sits next to them,
  and so on, all the way round. Without seats the rest stay as they are, and so do they all for
  somebody who isn't at the table."""
  mine = find(players, me)
  if not mine:
    return players
  if not mine['seat']:
    return [mine, *(player for player in players if player is not mine)]
  at = players.index(mine)
  return players[at:] + players[:at]


def count_tables(players, actions):
  """How many tables they play at: as many as their seats are at, or as they need where not
  everybody has one."""
  here = playing(actions)
  dealt = {table_of(player['seat']) for player in players if player['id'] in here} - {None}
  return max(len(dealt), math.ceil(len(here) / SEATS))


def seats_due(players, actions, seated, now):
  """Whether it is time to offer them new seats. At a single table they would only swap chairs
  with the same people, so it is for two tables or more."""
  since = same_seats(actions, seated, now)
  if not since or now - since < timedelta(hours=RESEAT):
    return False
  return count_tables(players, actions) > 1


###############################################################################
# The ledger
###############################################################################
def stamp(now):
  return now.strftime(TIME_FORMAT)


def parse_time(text):
  return datetime.strptime(text, TIME_FORMAT)


def live(actions):
  """The actions that count (not taken back)."""
  return [action for action in actions or [] if not action.get('undone')]


def replay(actions):
  """Plays the actions in order. Returns (pot, {player id: line}, error):
  error is the first action that breaks a money rule (None when all hold).
  A line is {'in', 'out', 'buys', 'playing', 'net'}."""
  pot = 0
  lines = {}
  for action in live(actions):
    line = lines.setdefault(
      action['player'], {'in': 0, 'out': 0, 'buys': 0, 'playing': False, 'net': 0}
    )
    cents = action['cents']
    if action['kind'] in (BUY_IN, TOP_UP):
      if cents <= 0:
        return pot, lines, action
      pot += cents
      line['in'] += cents
      line['buys'] += 1
      line['playing'] = True
    elif action['kind'] == OUT:
      if not line['playing'] or cents < 0 or cents > pot:
        return pot, lines, action
      pot -= cents
      line['out'] += cents
      line['playing'] = False
    line['net'] = line['out'] - line['in']
  return pot, lines, None


def ledger(players, actions):
  """{player id: line} for every player, money or not."""
  lines = replay(actions)[1]
  empty = {'in': 0, 'out': 0, 'buys': 0, 'playing': False, 'net': 0}
  return dict((player['id'], dict(lines.get(player['id']) or empty)) for player in players or [])


def pot(actions):
  return replay(actions)[0]


def playing(actions):
  """Ids of who is still at the table with money in."""
  return [player_id for player_id, line in replay(actions)[1].items() if line['playing']]


def gone(actions):
  """Ids of who was at the table and has left it."""
  return [player_id for player_id, line in replay(actions)[1].items() if not line['playing']]


def money_kind(actions, player_id):
  """What adding money is for this player now: a buy-in, or a top-up."""
  line = replay(actions)[1].get(player_id)
  return TOP_UP if line and line['playing'] else BUY_IN


def next_number(actions):
  return 1 + max([action['n'] for action in actions or []] or [0])


###############################################################################
# The timer
###############################################################################
def timer(actions, now=None):
  """How long a cash night has been on: {'start': datetime, 'seconds', 'running'},
  or None before the first buy-in. It runs by itself, from the first buy-in
  until the last player is out."""
  counted = live(actions)
  if not counted:
    return None
  start = parse_time(counted[0]['at'])
  running = bool(playing(actions))
  end = now if running and now else parse_time(counted[-1]['at'])
  return {
    'start': start,
    'seconds': max(0, int((end - start).total_seconds())),
    'running': running,
  }


def time_text(seconds, exact=False):
  """12300 -> '3:25' (hours and minutes); exact=True adds the seconds."""
  seconds = int(seconds or 0)
  text = '%d:%02d' % (seconds // 3600, seconds // 60 % 60)
  return text + ':%02d' % (seconds % 60) if exact else text


###############################################################################
# Taps
###############################################################################
# What can go wrong with a tap (the page says it in words).
NO_PLAYER = 'no-player'
NO_AMOUNT = 'no-amount'
OVER_MAX = 'over-max'
NOT_PLAYING = 'not-playing'
OVER_POT = 'over-pot'
CLOSED = 'closed'
NOT_TENS = 'not-tens'
NOT_FIVES = 'not-fives'
TAPPED = 'tapped'  # another tap for this player came first


def mark(actions, player_id):
  """A number that changes with every tap for this player, taken back or not.
  Each button carries the one its screen showed."""
  return sum(
    action['n'] * (2 if action.get('undone') else 1)
    for action in actions or []
    if action['player'] == player_id
  )


def tapped(actions, player_id, seen):
  """Whether something was tapped for this player after the screen a tap came
  from: two phones at once, or a tap sent again because its answer was lost.
  It would put the same money in twice. `seen` is mark() as text; without it
  nothing is checked."""
  return bool(seen) and seen != str(mark(actions, player_id))


def add_money(players, actions, player_id, cents, max_euros, by, now):
  """A buy-in, or a top-up for who is playing. Returns (action, error)."""
  player = find(players, player_id)
  if not player:
    return None, NO_PLAYER
  if not cents or cents <= 0:
    return None, NO_AMOUNT
  if cents % (BUY_STEP * 100):
    return None, NOT_TENS
  if max_euros and cents > max_buy_in(max_euros) * 100:
    return None, OVER_MAX
  action = {
    'n': next_number(actions),
    'kind': money_kind(actions, player_id),
    'player': player_id,
    'cents': cents,
    'by': by,
    'at': stamp(now),
  }
  actions.append(action)
  if not player.get('seat'):
    player['seat'] = free_seat(players)  # back after the seats were dealt without them
  return action, None


def cash_out(players, actions, player_id, cents, by, now):
  """A player leaves the table with what they have (0 when they're out of
  chips): out of the pot, in fives. The last one at the table takes what is
  left, whatever it is. Returns (action, error)."""
  if not find(players, player_id):
    return None, NO_PLAYER
  if cents is None or cents < 0:
    return None, NO_AMOUNT
  the_pot, lines, _ = replay(actions)
  if not (lines.get(player_id) or {}).get('playing'):
    return None, NOT_PLAYING
  if cents > the_pot:
    return None, OVER_POT
  last = [pid for pid, line in lines.items() if line['playing']] == [player_id]
  if cents % (OUT_STEP * 100) and not (last and cents == the_pot):
    return None, NOT_FIVES
  action = {
    'n': next_number(actions),
    'kind': OUT,
    'player': player_id,
    'cents': cents,
    'by': by,
    'at': stamp(now),
  }
  actions.append(action)
  return action, None


def suggested_out(actions, player_id):
  """The last one at the table takes what is left in the pot."""
  the_pot, lines, _ = replay(actions)
  still = [pid for pid, line in lines.items() if line['playing']]
  return the_pot if still == [player_id] else None


###############################################################################
# Taking a tap back
###############################################################################
def last_of(actions, by):
  """The last action that counts, tapped by `by`."""
  mine = [action for action in live(actions) if action['by'] == by]
  return mine[-1] if mine else None


def can_undo(actions, number, by, now, host=False, broken=None):
  """Whoever tapped takes back their own last tap within a minute; the host
  takes back any tap, any time. Never when it would break the money (a
  buy-in someone already cashed out against). broken(actions) says what
  breaks (a tournament has its own rules); a cash night's by default."""
  action = next((a for a in live(actions) if a['n'] == number), None)
  if not action:
    return False
  if not host:
    if action is not last_of(actions, by):
      return False
    if (now - parse_time(action['at'])).total_seconds() > UNDO_SECONDS:
      return False
  rest = [a for a in actions if a is not action]
  return (broken or (lambda acts: replay(acts)[2]))(rest) is None


def undo(actions, number, by, now, host=False, broken=None):
  if not can_undo(actions, number, by, now, host, broken):
    return False
  for action in actions:
    if action['n'] == number:
      action['undone'] = True
      action['undone_by'] = by
  return True


###############################################################################
# The end of the night
###############################################################################
def can_close(actions):
  """Everyone is out and the pot is 0: not a cent unaccounted for."""
  the_pot, lines, error = replay(actions)
  return (
    error is None
    and bool(lines)
    and the_pot == 0
    and not any(line['playing'] for line in lines.values())
  )


def share_out(cents, puts):
  """{player id: cents}: an amount shared by what each one put in
  ({player id: cents}), in fives like every other way out, to the last cent."""
  total, put, given = sum(puts.values()), 0, 0
  shares = {}
  for player_id, their_put in puts.items():
    put += their_put
    step = OUT_STEP * 100
    upto = cents if put == total else min(cents, round(cents * put / total / step) * step)
    shares[player_id] = upto - given
    given = upto
  return shares


def settle(actions):
  """Ends a forgotten night: nobody knows what each player still at the table
  left with, so they share the pot by what they put in since they last sat
  down. If nobody had left yet, everyone gets their own money back. It counts
  as if it happened at the last tap, so the night doesn't look a day long."""
  the_pot = pot(actions)
  stakes = {}
  for action in live(actions):
    if action['kind'] == OUT:
      stakes.pop(action['player'], None)
    else:
      stakes[action['player']] = stakes.get(action['player'], 0) + action['cents']
  last = live(actions)[-1]['at']
  for player_id, cents in share_out(the_pot, stakes).items():
    actions.append(
      {
        'n': next_number(actions),
        'kind': OUT,
        'player': player_id,
        'cents': cents,
        'by': '',
        'at': last,
        'auto': True,
      }
    )


def unsettle(actions):
  """Takes back what settle() did: the table as it was left."""
  for action in live(actions):
    if action.get('auto'):
      action.update(undone=True, undone_by='')


def results(players, actions):
  """[(player, line)] of who put money in, best night first."""
  lines = ledger(players, actions)
  rows = [(player, lines[player['id']]) for player in players if lines[player['id']]['buys']]
  rows.sort(key=lambda row: (-row[1]['net'], row[1]['in'], row[0]['at']))
  return rows
