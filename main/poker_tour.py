"""Poker nights: the rules of a tournament (step 2 of the poker plan), a
freezeout or a rebuy tournament. Plain module: no App Engine imports.

A tournament keeps the same two lists as a cash night (poker.py): players
and actions. Its actions are buy-ins and rebuys (single or double), one
add-on each, and going out ('bust'). Money is in cents like a cash night;
chips are counted apart and never mix with the money.

Strict: the pot and the order of going out (the places, then the payouts
and the Elo). Easy: the clock, which anyone at the table can pause or
change, and the seats, which are only a suggestion.

The clock is one source of truth on the site: {'level': 0.., 'left':
seconds left at 'since', 'since': ISO time it was last set while running
(None: paused), 'started': the tournament is on, 'break': the break after
that level}. normalize() brings it to now, moving through the levels and
the breaks that ran out on their own.
"""

import math

import poker

KINDS = ['freezeout', 'rebuy']
# Four boxes of four on the page, none of them half empty.
LEVELS = [
  [25, 50],
  [50, 100],
  [75, 150],
  [100, 200],
  [150, 300],
  [200, 400],
  [300, 600],
  [400, 800],
  [500, 1000],
  [600, 1200],
  [800, 1600],
  [1000, 2000],
  [1500, 3000],
  [2000, 4000],
  [3000, 6000],
  [4000, 8000],
]
# A few taps instead of typing: "in real life we won't have many choices".
MINUTE_PICKS = [15, 20, 25]
BUY_IN_PICKS = [10, 20, 30, 50]
# The defaults of each kind (the plan's table). `late` is how many levels late
# registration (and rebuys) stay open: a rule of the club (rules_poker.html),
# not a choice on the set-up form (Lipis, 2026-12-24).
DEFAULTS = {
  'rebuy': {'buy_in': 10, 'stack': 1500, 'late': 4, 'minutes': 15},
  'freezeout': {'buy_in': 20, 'stack': 3000, 'late': 2, 'minutes': 20},
}
ADDON_CHIPS = {1500: 2500, 2000: 3000, 3000: 5000}  # stack -> add-on chips
# The starting stacks to pick from; no other is typed (Lipis, 2026-12-24).
STACKS = [1500, 2000, 2500, 3000]
DEEPSTACK = 3000  # what a freezeout calls it
BREAK_EVERY = 4  # levels between breaks (Lipis, 2026-12-21)
BREAK = 10  # minutes: then the next level starts by itself
MORE = '+5'  # the clock's "five minutes more" button
WARNING = 60  # seconds: the warning with a Pause button before a level ends
TABLE = 9  # players a table
K = 32  # the Elo of a whole tournament moves like one chess game
START = 1500  # everyone's first poker Elo, and every guest's
BEFORE_START = 2  # buy-ins each until the clock starts, a double is two (Lipis, 2026-12-24)
ROUND = 500  # payouts are rounded to 5 euros, first place takes the rest

IN, REBUY, ADDON, BUST = 'in', 'rebuy', 'addon', 'bust'

# What can go wrong (the page says it in words).
LATE = 'late'  # late registration / rebuys are closed
NO_REBUYS = 'no-rebuys'  # a freezeout
NOT_YET = 'not-yet'  # BEFORE_START buy-ins in, and the clock hasn't started
NO_ADDON = 'no-addon'
NOT_IN = 'not-in'  # never bought in
IS_OUT = 'is-out'
STILL_IN = 'still-in'
LAST_ONE = 'last-one'
NOT_DONE = 'not-done'
BAD_DEAL = 'bad-deal'


###############################################################################
# Setting up
###############################################################################
def default_setup(kind):
  setup = dict(DEFAULTS[kind])
  setup['levels'] = [list(level) for level in LEVELS]
  setup['addon'] = ADDON_CHIPS.get(setup['stack'], setup['stack']) if kind == 'rebuy' else 0
  setup['tables'] = 0  # as many as the players need, once the seats are dealt
  return setup


def addon_for(stack):
  """The add-on's chips for a stack: the plan's numbers, else 5 to 3, in 500s
  so it's few chips to hand out. The host doesn't set it (Lipis, 2026-12-24)."""
  return ADDON_CHIPS.get(stack) or max(1, int(stack / 300.0 + 0.5)) * 500


def parse_levels(text):
  """'25/50, 50/100 75/150' -> [[25, 50], [50, 100], [75, 150]]; None if
  anything in it isn't a small/big pair that goes up."""
  pairs = []
  for part in str(text or '').replace(',', ' ').replace(';', ' ').split():
    small, _, big = part.partition('/')
    if not (small.isdigit() and big.isdigit()):
      return None
    pairs.append([int(small), int(big)])
  if not pairs:
    return None
  for small, big in pairs:
    if small <= 0 or big < small:
      return None
  return pairs


def levels_text(levels):
  return ', '.join('%d/%d' % (small, big) for small, big in levels)


def breaks(setup):
  """The levels with a break after them: every fourth, and the last rebuy
  level, for the add-ons. Never after the last level."""
  count = len(setup.get('levels') or LEVELS)
  found = set(range(BREAK_EVERY, count, BREAK_EVERY))
  if setup.get('kind') == 'rebuy' and 0 < (setup.get('late') or 0) < count:
    found.add(setup['late'])
  return sorted(found)


def tables_for(count):
  """How many tables a field needs: nine a table."""
  return max(1, int(math.ceil(count / float(TABLE))))


def deal_tables(players, tables, rng):
  """Random seats spread over the tables: everyone gets a table and a seat,
  the tables as even as they can be."""
  order = list(players)
  rng.shuffle(order)
  tables = max(1, min(tables, len(order) or 1))
  for index, player in enumerate(order):
    player['table'] = index % tables + 1 if tables > 1 else None
    player['seat'] = index // tables + 1
  return players


def length(setup, players):
  """About how long a tournament runs, in minutes: (soon, late, past the
  levels). By the rule of thumb it ends when the big blind is 5 to 10
  percent of all the chips. A rebuy night counts on half the field
  rebuying once and everyone taking the add-on. None with under 2 players."""
  if players < 2:
    return None
  chips = players * setup['stack']
  if setup.get('kind') == 'rebuy':
    chips += (players // 2) * setup['stack'] + players * (setup.get('addon') or 0)
  levels = setup.get('levels') or LEVELS
  minutes = setup['minutes']
  stops = breaks(setup)

  def until(share):
    for index, (_small, big) in enumerate(levels):
      if big >= chips * share:
        return index * minutes + BREAK * len([n for n in stops if n <= index]), False
    return len(levels) * minutes + BREAK * len(stops), True

  soon, _ = until(0.05)
  late, past = until(0.10)
  return soon, late, past


def ends_in(actions, clock, setup):
  """About how many seconds a tournament that is on has left (of a
  normalized clock), or None. The same rule of thumb as length(), its middle,
  but on the chips really in play: it moves as people rebuy or don't. While
  the field is open it counts on at least length()'s rebuys and add-ons.
  Past its own guess it says the end of this level."""
  if not (clock or {}).get('started'):
    return None
  lines = [line for line in replay(actions)[1].values() if line['entries']]
  if len(lines) < 2:
    return None
  chips = sum(line['chips'] for line in lines)
  if setup.get('kind') == 'rebuy' and late_open(clock, setup):
    if not addon_open(clock, setup):
      bought = sum(line['entries'] for line in lines)
      chips += max(0, len(lines) + len(lines) // 2 - bought) * setup['stack']
    waiting = len([1 for line in lines if line['playing'] and not line['addon']])
    chips += waiting * (setup.get('addon') or 0)
  levels = setup['levels']
  seconds = setup['minutes'] * 60
  stops = breaks(setup)
  level = clock['level']

  def until(share):
    """Seconds until the level whose big blind is that share of the chips."""
    goal = next((i for i, (_s, big) in enumerate(levels) if big >= chips * share), len(levels))
    if goal <= level:
      return 0
    pauses = len([n for n in stops if level < n <= goal])
    if clock['break']:  # its own break is what `left` counts
      pauses -= 1
    return clock['left'] + (goal - level - 1) * seconds + pauses * BREAK * 60

  middle = (until(0.05) + until(0.10)) / 2.0
  return int(max(middle, clock['left']))


# Chips on the table: what a stack (or a cash buy-in, in cents) is in each.
CHIPS = [25, 100, 500, 1000]


def chips_for(amount, cash=False):
  """[(chip, count)] for a stack, or for a cash buy-in, the way the club hands
  them out (Lipis, 2026-12-21): 8 red 25s and 8 blue 100s in every game. In a
  tournament one black 1000 comes next, and the rest in green 500s. On a cash
  night it's 4 green ones and the rest in black, so 50 euros are 8, 8, 4 and 2
  (2027-01-01). What's under 500 goes in 100s and 25s. Leaves out the chips it
  doesn't use."""
  amount = max(0, int(amount or 0) // 25 * 25)
  if not amount:
    return []
  count = dict((chip, 0) for chip in CHIPS)
  count[25] = min(8, amount // 25)
  rest = amount - 25 * count[25]
  count[100] = min(8, rest // 100)
  rest -= 100 * count[100]
  if cash:
    count[1000] = max(0, rest - 4 * 500) // 1000
  else:
    count[1000] = min(1, rest // 1000)
  rest -= 1000 * count[1000]
  count[500] = rest // 500
  rest -= 500 * count[500]
  count[100] += rest // 100
  rest -= 100 * (rest // 100)
  count[25] += rest // 25
  return [(chip, count[chip]) for chip in CHIPS if count[chip]]


###############################################################################
# The clock
###############################################################################
def new_clock():
  return {'level': 0, 'left': 0, 'since': None, 'started': False, 'break': False}


def running(clock):
  return bool(clock and clock.get('since'))


def normalize(clock, setup, now):
  """The clock as it stands at `now`: levels and breaks that ran out
  moved on by themselves."""
  clock = dict(clock or new_clock())
  if not running(clock):
    return clock
  levels = setup['levels']
  seconds = setup['minutes'] * 60
  elapsed = (now - poker.parse_time(clock['since'])).total_seconds()
  left = clock['left']
  stops = breaks(setup)
  while elapsed >= left:
    elapsed -= left
    if clock['level'] + 1 in stops and not clock['break']:
      clock['break'] = True
      left = BREAK * 60
      continue
    clock['break'] = False
    if clock['level'] + 1 < len(levels):
      clock['level'] += 1
    left = seconds
  clock['left'] = left - elapsed
  clock['since'] = poker.stamp(now)
  return clock


def start(clock, setup, now):
  """The tournament starts: level 1, the full time."""
  clock = new_clock()
  clock.update({'started': True, 'left': setup['minutes'] * 60, 'since': poker.stamp(now)})
  clock['began'] = poker.stamp(now)
  return clock


def timer(actions, clock, deal=None, now=None):
  """How long a tournament has been on, breaks and pauses included, like
  poker.timer(): from the start of the clock to the last one out, or to the
  deal that ended it. None before the start. Nights from before 'began' was
  kept count from their first buy-in."""
  clock = clock or {}
  counted = poker.live(actions)
  began = clock.get('began') or (counted[0]['at'] if counted else None)
  if not clock.get('started') or not began:
    return None
  start = poker.parse_time(began)
  running = not finished(actions, deal)
  if running and now:
    end = now
  else:
    end = poker.parse_time(
      (deal and clock.get('dealt')) or (counted[-1]['at'] if counted else began)
    )
  return {
    'start': start,
    'seconds': max(0, int((end - start).total_seconds())),
    'running': running,
  }


def shows_timer(clock, setup):
  """The total time shows once the add-on break is over (Lipis, 2026-12-22);
  a freezeout has no add-ons, so after its first break."""
  stops = breaks(setup)
  if not stops:
    return False
  after = setup['late'] if setup.get('kind') == 'rebuy' and setup['late'] in stops else stops[0]
  return clock['level'] >= after


def pause(clock, setup, now):
  clock = normalize(clock, setup, now)
  clock['since'] = None
  return clock


def end(clock, setup, at):
  """Stops the clock where it was when the tournament ended, however later
  the night is closed: the level it ended on stays."""
  return dict(pause(clock, setup, at), ended=poker.stamp(at))


def resume(clock, setup, now):
  clock = normalize(clock, setup, now)
  if clock['started']:
    clock['since'] = poker.stamp(now)
  return clock


def set_left(clock, setup, now, minutes):
  """Anyone at the table changes the minutes left in the level or the break."""
  clock = normalize(clock, setup, now)
  clock['left'] = max(0, min(int(minutes * 60), 6 * 60 * 60))
  if running(clock):
    clock['since'] = poker.stamp(now)
  return clock


def add_minutes(clock, setup, now, minutes):
  """More time, never past the whole level (or break)."""
  clock = normalize(clock, setup, now)
  full = BREAK if clock['break'] else setup['minutes']
  left = clock['left'] / 60.0
  return set_left(clock, setup, now, max(left, min(left + minutes, full)))


def minute_choices(clock, setup):
  """What a tap on the time offers, one for each thing that happens at a
  table (Lipis, 2026-12-22: "not all the minutes, think smarter"): 1 minute
  to wrap the level up, MORE when the clock ran while nobody played (not
  when the level is under ten minutes), and the level from its start."""
  full = BREAK if clock['break'] else setup['minutes']
  return [1] + ([MORE] if full >= 10 else []) + ([full] if full > 1 else [])


def set_level(clock, setup, now, level):
  """A level by hand (the page asks first): its full time. Moving past the
  break ends it."""
  clock = normalize(clock, setup, now)
  level = max(0, min(level, len(setup['levels']) - 1))
  was_running = running(clock) or clock['break']
  clock['level'] = level
  clock['left'] = setup['minutes'] * 60
  clock['break'] = False
  clock['since'] = poker.stamp(now) if was_running else None
  return clock


def next_level(clock, setup, now):
  """The next level, now: also how the break ends."""
  clock = normalize(clock, setup, now)
  level = min(clock['level'] + 1, len(setup['levels']) - 1)
  clock.update({'level': level, 'left': setup['minutes'] * 60, 'break': False})
  clock['since'] = poker.stamp(now)
  return clock


def break_in(clock, setup):
  """Seconds of play until the next break (of a normalized clock), or None:
  not started, in a break already or none left."""
  if not clock.get('started') or clock['break']:
    return None
  for after in breaks(setup):
    if after > clock['level']:
      return clock['left'] + (after - clock['level'] - 1) * setup['minutes'] * 60
  return None


def left_now(clock, setup, now):
  """Seconds left in the level at `now`."""
  return int(math.ceil(normalize(clock, setup, now)['left']))


###############################################################################
# What is open when
###############################################################################
def late_open(clock, setup):
  """Late registration (and rebuys) stay open for the first `late` levels;
  through the break after them too, until the next level starts."""
  clock = clock or new_clock()
  if not clock.get('started'):
    return True
  return clock['level'] < setup['late']


def addon_open(clock, setup):
  """The add-on: in the last rebuy level and the break after it."""
  if setup.get('kind') != 'rebuy' or not setup.get('addon'):
    return False
  clock = clock or new_clock()
  return bool(clock.get('started')) and clock['level'] == setup['late'] - 1


###############################################################################
# The ledger
###############################################################################
def replay(actions):
  """Plays the actions in order. Returns (pot, {player id: line}, out order,
  error). A line: {'in': cents, 'entries': buy-ins counted single,
  'rebuys', 'addon', 'chips', 'playing'}. The out order is who went out,
  first out first; a rebuy after going out takes a player back in."""
  pot = 0
  lines = {}
  out = []
  for action in poker.live(actions):
    line = lines.setdefault(
      action['player'],
      {'in': 0, 'entries': 0, 'rebuys': 0, 'addon': False, 'chips': 0, 'playing': False},
    )
    kind = action['kind']
    if kind in (IN, REBUY, ADDON):
      if action['cents'] <= 0:
        return pot, lines, out, action
      if kind == IN and line['entries']:
        return pot, lines, out, action
      if kind in (REBUY, ADDON) and not line['entries']:
        return pot, lines, out, action
      if kind == ADDON and (line['addon'] or not line['playing']):
        return pot, lines, out, action
      pot += action['cents']
      line['in'] += action['cents']
      line['chips'] += action.get('chips', 0)
      if kind == ADDON:
        line['addon'] = True
      else:
        times = action.get('times', 1)
        line['entries'] += times
        if kind == REBUY:
          line['rebuys'] += times
        if not line['playing'] and action['player'] in out:
          out.remove(action['player'])
        line['playing'] = True
    elif kind == BUST:
      if not line['playing']:
        return pot, lines, out, action
      line['playing'] = False
      out.append(action['player'])
  return pot, lines, out, None


def still_in(actions):
  return [pid for pid, line in replay(actions)[1].items() if line['playing']]


def entrants(actions):
  """Who bought in (the field the payouts are counted on)."""
  return len([1 for line in replay(actions)[1].values() if line['entries']])


def _new(actions, kind, player_id, by, now, **more):
  action = {
    'n': poker.next_number(actions),
    'kind': kind,
    'player': player_id,
    'by': by,
    'at': poker.stamp(now),
  }
  action.update(more)
  actions.append(action)
  return action


def room(line, clock, setup):
  """How many more buy-ins (0, 1 or 2) a player can take in one go now: no
  more than BEFORE_START in all until the clock starts, as nobody has lost a
  chip yet. `line` is the player's from replay(), or None."""
  if not late_open(clock, setup):
    return 0
  entries = line['entries'] if line else 0
  if setup.get('kind') != 'rebuy':
    return 0 if entries else 1
  if (clock or {}).get('started'):
    return 2
  return max(0, BEFORE_START - entries)


def buy_in(players, actions, setup, clock, player_id, times, by, now):
  """A buy-in (or a rebuy for who has one already). Returns (action, error)."""
  if not poker.find(players, player_id):
    return None, poker.NO_PLAYER
  if not late_open(clock, setup):
    return None, LATE
  times = 2 if times == 2 and setup.get('kind') == 'rebuy' else 1
  line = replay(actions)[1].get(player_id)
  kind = IN
  if line and line['entries']:
    if setup.get('kind') != 'rebuy':
      return None, NO_REBUYS
    kind = REBUY
  if times > room(line, clock, setup):
    return None, NOT_YET
  cents = setup['buy_in'] * 100 * times
  chips = setup['stack'] * times
  return _new(actions, kind, player_id, by, now, cents=cents, chips=chips, times=times), None


def add_on(players, actions, setup, clock, player_id, by, now):
  if not poker.find(players, player_id):
    return None, poker.NO_PLAYER
  if not addon_open(clock, setup):
    return None, NO_ADDON
  line = replay(actions)[1].get(player_id)
  if not line or not line['playing']:
    return None, NOT_IN
  if line['addon']:
    return None, NO_ADDON
  return (
    _new(actions, ADDON, player_id, by, now, cents=setup['buy_in'] * 100, chips=setup['addon']),
    None,
  )


def max_cost(setup):
  """What the most in one go is: a double rebuy and the add-on. (cents, chips)."""
  return setup['buy_in'] * 100 * 3, setup['stack'] * 2 + setup['addon']


def max_out(players, actions, setup, clock, player_id, by, now):
  """A double rebuy and the add-on in one tap (Lipis, 2026-12-22): both or
  nothing. It takes someone who went out back in. Two actions, so each can
  be taken back like any other."""
  if not poker.find(players, player_id):
    return None, poker.NO_PLAYER
  if not addon_open(clock, setup):
    return None, NO_ADDON
  line = replay(actions)[1].get(player_id)
  if not line or not line['entries']:
    return None, NOT_IN
  if line['addon']:
    return None, NO_ADDON
  action, error = buy_in(players, actions, setup, clock, player_id, 2, by, now)
  if error:
    return None, error
  return add_on(players, actions, setup, clock, player_id, by, now)


def can_leave(players, actions, clock, player_id, own):
  """Until the clock starts, whoever hasn't paid can still say they aren't
  coming. Once it has, nobody gets up from a game that isn't over: the only
  way out is to lose (Lipis, 2026-12-25). The host can still take someone else
  off the list who never showed up. `own`: the player taps for themselves."""
  if own and (clock or {}).get('started'):
    return False
  return poker.can_leave(players, actions, player_id)


def bust(players, actions, player_id, by, now):
  """Out. The last one still in can't go out: they won."""
  if not poker.find(players, player_id):
    return None, poker.NO_PLAYER
  lines = replay(actions)[1]
  line = lines.get(player_id)
  if not line or not line['entries']:
    return None, NOT_IN
  if not line['playing']:
    return None, IS_OUT
  if len([1 for other in lines.values() if other['playing']]) <= 1:
    return None, LAST_ONE
  return _new(actions, BUST, player_id, by, now, cents=0), None


def swap_out(actions, player_id):
  """The host fixes the order: this player went out one place later (swaps
  with whoever went out right after them). True if it moved."""
  out = replay(actions)[2]
  if player_id not in out or out.index(player_id) == len(out) - 1:
    return False
  other = out[out.index(player_id) + 1]
  last = {}
  for action in poker.live(actions):
    if action['kind'] == BUST:
      last[action['player']] = action
  mine, theirs = last[player_id], last[other]
  mine['player'], theirs['player'] = other, player_id
  if replay(actions)[3] is not None:
    mine['player'], theirs['player'] = player_id, other
    return False
  return True


###############################################################################
# Places and payouts
###############################################################################
def split(count):
  """The payout split in percent by the number of entrants (the plan's
  table): winner takes all at four or fewer."""
  if count <= 4:
    return [100]
  if count <= 6:
    return [65, 35]
  if count <= 9:
    return [50, 30, 20]
  return [40, 25, 20, 15]


def amounts(pot, percents):
  """Cents per paid place: rounded to 5 euros, first place takes the rest."""
  paid = [int(round(pot * percent / 100.0 / ROUND)) * ROUND for percent in percents[1:]]
  return [pot - sum(paid)] + paid


def payouts(night_pot, actions, override=None):
  """What each place takes: the host's numbers when they set some (they add
  up to the pot), else the split of the field."""
  if override and sum(override) == night_pot:
    return list(override)
  return amounts(night_pot, split(entrants(actions)))


def standings(actions, deal=None):
  """[(place, [player ids])], first place first. Whoever is still in shares
  the top when a deal ended it; places count down from the field."""
  _pot, lines, out, _ = replay(actions)
  standing = []
  playing = [pid for pid, line in lines.items() if line['playing']]
  if deal:
    standing.append((1, sorted(playing, key=lambda pid: -(deal.get(pid) or 0))))
  elif len(playing) == 1:
    standing.append((1, playing))
  elif playing:
    standing.append((None, playing))  # still at it
  place = len(playing) + 1
  for pid in reversed(out):
    standing.append((place, [pid]))
    place += 1
  return standing


def finished(actions, deal=None):
  """One player left (or a deal), and the field is closed."""
  return bool(deal) or len(still_in(actions)) == 1 and entrants(actions) >= 2


def prizes(night_pot, actions, override=None, deal=None):
  """{player id: cents} of the paid places (with a deal, the deal's
  numbers for who was still in)."""
  table = payouts(night_pot, actions, override)
  out = {}
  for place, pids in standings(actions, deal):
    if place is None:
      continue
    for pid in pids:
      if deal and pid in deal:
        out[pid] = deal[pid]
      elif not deal or place > len(deal):
        out[pid] = table[place - 1] if place <= len(table) else 0
  return out


def deal_total(night_pot, actions, override=None):
  """What the players still in share in a deal: the pot less what the paid
  places already out take."""
  table = payouts(night_pot, actions, override)
  _pot, lines, out, _ = replay(actions)
  place = len([1 for line in lines.values() if line['playing']]) + 1
  paid_out = 0
  for _pid in reversed(out):
    paid_out += table[place - 1] if place <= len(table) else 0
    place += 1
  return night_pot - paid_out


def settle(actions, clock, override=None):
  """Ends a forgotten tournament nobody won: (deal, clock). Whoever is still
  in shares what is left for them by the money they put in, which is also how
  the chips were bought. It counts as if it happened at the last tap, on the
  players or on the clock."""
  the_pot, lines, _out, _ = replay(actions)
  puts = dict((pid, line['in']) for pid, line in lines.items() if line['playing'])
  deal = poker.share_out(deal_total(the_pot, actions, override), puts)
  clock = dict(clock or new_clock())
  clock['dealt'] = max(poker.live(actions)[-1]['at'], clock.get('since') or '')
  return deal, clock


def check_deal(night_pot, actions, deal, override=None):
  """A deal: the players still in agree how to share what is left for
  them (deal_total). Returns an error code or None."""
  playing = set(still_in(actions))
  if len(playing) < 2 or set(deal) != playing or any(v < 0 for v in deal.values()):
    return BAD_DEAL
  return None if sum(deal.values()) == deal_total(night_pot, actions, override) else BAD_DEAL


###############################################################################
# Poker Elo
###############################################################################
def expected(rating, other):
  return 1 / (1 + 10 ** ((other - rating) / 400.0))


def elo_changes(groups, ratings):
  """groups: [[ids of 1st], [ids of 2nd], ...] (ties share a group);
  ratings: {id: rating}. One game against the whole table: a player beats
  everyone below and loses to everyone above. Returns {id: change}."""
  order = []
  for rank, ids in enumerate(groups):
    for pid in ids:
      order.append((pid, rank))
  if len(order) < 2:
    return dict((pid, 0) for pid, _ in order)
  changes = {}
  for pid, rank in order:
    rating = ratings.get(pid, START)
    score = guess = 0.0
    for other, other_rank in order:
      if other == pid:
        continue
      score += 1 if rank < other_rank else 0.5 if rank == other_rank else 0
      guess += expected(rating, ratings.get(other, START))
    games = len(order) - 1
    changes[pid] = int(round(K * (score - guess) / games))
  return changes


def run_elo(nights):
  """nights: [(night key, [[ids of 1st], ...], {id: is a guest})] in the
  order they were played. Returns (ratings {member id: rating}, {night
  key: {id: change}}). Guests play as 1500 and keep nothing."""
  ratings = {}
  per_night = {}
  for key, groups, guests in nights:
    view = dict(
      (pid, START if guests.get(pid) else ratings.get(pid, START)) for g in groups for pid in g
    )
    changes = elo_changes(groups, view)
    for pid, change in changes.items():
      if not guests.get(pid):
        ratings[pid] = ratings.get(pid, START) + change
    per_night[key] = changes
  return ratings, per_night
