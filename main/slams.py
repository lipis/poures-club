# coding: utf-8
"""Slam: the club's real tournaments. The rules, in plain Python.

A Slam runs for weeks: players sign up, a live draw makes a seeded knockout
bracket, and the players arrange and log their matches like any other match.
The winner of a Slam match needs two sets at least and more sets than the
other player; a 1-0 or 1-1 is left "suspended" and the pair's next match
carries it on. Whoever drops out gives a walkover. At the end the entry fees
are settled between the players in as few payments as possible.

No App Engine in here: everything works on plain player ids, lists and
dicts, so tests/slams_test.py checks it without a datastore. slam_store.py
keeps the Slams and feeds this module.
"""

from datetime import timedelta
import random

FEES = [0, 10, 20, 30, 50]  # euros, 0 is a free Slam
PRIZES = ['winner', 'split']  # winner takes all, or winner 70% / runner-up 30%
RUNNER_UP_SHARE = 30  # percent of the pot, rounded to the nearest 10 euros
MIN_PLAYERS = 3
DEFAULT_PLACES = 2  # the top of the ranking is entered by default

# The draw night, in seconds from the draw time.
REMINDER = 60 * 60  # the reminder goes out this long before
START_WINDOW = 10 * 60  # this long to press the Draw button, then it starts alone
DRAW_WINDOW = 15 * 60  # everything is drawn by then
STALL = 60  # no tap for this long and the site draws the next name itself
AUTO_GAP = 8  # between names when the site draws on its own
FINISH_GAP = 3  # between the last names when time is running out

WIN_SETS = 2  # a Slam match is best of three at least

# States of a place in the bracket (a "slot": one match of one round).
WAITING = 'waiting'  # a player isn't known yet
PENDING = 'pending'  # both known, nothing played
SUSPENDED = 'suspended'  # sets played, no winner yet
DONE = 'done'  # won on sets
WALKOVER = 'walkover'  # the other player dropped out (or nobody came through)
BYE = 'bye'  # first round, nobody on the other line
EMPTY = 'empty'  # nobody comes through: everyone on this side dropped out
OPEN_STATES = (PENDING, SUSPENDED)
FINAL_STATES = (DONE, WALKOVER, BYE, EMPTY)


###############################################################################
# Signing up
###############################################################################
def default_places(ranking, declined, places=DEFAULT_PLACES):
  """The players entered by default: the best of the ranking, skipping
  whoever said no (their place passes to the next one down)."""
  return [player for player in ranking if player not in declined][:places]


def waiting_defaults(ranking, signed, declined, places=DEFAULT_PLACES):
  """Players with a default place who haven't confirmed it yet."""
  return [player for player in default_places(ranking, declined, places) if player not in signed]


###############################################################################
# The draw
###############################################################################
def bracket_size(count):
  size = 2
  while size < count:
    size *= 2
  return size


def seed_count(count):
  """A quarter of the bracket is seeded, two players at least."""
  return min(max(2, bracket_size(count) // 4), count)


def line_ranks(size):
  """Which place of a full seeding sits on each line, top to bottom: for 8
  lines [1, 8, 5, 4, 3, 6, 7, 2]. Number 1 is on the top line, number 2 on
  the bottom one, and the best two can only meet in the final."""
  ranks = [1]
  while len(ranks) < size:
    total = len(ranks) * 2 + 1
    pairs = []
    for index, rank in enumerate(ranks):
      pairs += [rank, total - rank] if index % 2 == 0 else [total - rank, rank]
    ranks = pairs
  return ranks


def make_draw(seed_order, rng=None):
  """Draws the bracket for the players in seed_order (best first).

  Seeds 1 and 2 go on the top and bottom lines, seeds 3-4 are drawn into the
  other two quarters, 5-8 into the eighths. If the bracket isn't full, the
  free lines are byes for the best seeds first. Everyone else is drawn onto
  the open lines from the top.

  Returns dict(size, seeds, lines, steps): lines has a player or None (a bye)
  per line; steps is the show, a list of [[line, player], ...]: first all the
  seeds at once, then one name at a time."""
  rng = rng or random.SystemRandom()
  players = list(seed_order)
  count = len(players)
  size = bracket_size(count)
  seeds = seed_count(count)
  ranks = line_ranks(size)
  line_of = dict((rank, line) for line, rank in enumerate(ranks))
  lines = [None] * size

  first = []
  start = 0
  while start < seeds:
    # Groups of seeds that share a draw: [1], [2], [3, 4], [5..8], ...
    end = start + 1 if start < 2 else min(start * 2, seeds)
    group = players[start:end]
    places = [line_of[rank + 1] for rank in range(start, end)]
    if len(places) > 1:
      rng.shuffle(places)
    for player, line in zip(group, places):
      lines[line] = player
      first.append([line, player])
    start = end
  first.sort()

  rest = players[seeds:]
  rng.shuffle(rest)
  open_lines = sorted(line_of[rank] for rank in range(seeds + 1, count + 1))
  steps = [first]
  for line, player in zip(open_lines, rest):
    lines[line] = player
    steps.append([[line, player]])
  return dict(size=size, seeds=players[:seeds], lines=lines, steps=steps)


def revealed_lines(draw, revealed):
  """The lines as the show has them after `revealed` steps: players not
  drawn yet are None, like the byes."""
  lines = [None] * draw['size']
  for step in draw['steps'][:revealed]:
    for line, player in step:
      lines[line] = player
  return lines


def bye_lines(draw):
  """Lines that stay empty: the byes."""
  return [line for line, player in enumerate(draw['lines']) if player is None]


def next_reveal_at(draw_at, step_at, revealed, total, auto):
  """When the site draws the next step by itself: after a pause since the
  last one (short when the site is already drawing alone, long when a
  player holds the button), and in any case in time to be done DRAW_WINDOW
  after the draw time."""
  pause = AUTO_GAP if auto else STALL
  last_call = draw_at + timedelta(seconds=DRAW_WINDOW - (total - 1 - revealed) * FINISH_GAP)
  return min(step_at + timedelta(seconds=pause), last_call)


def honour_order(last_champion, seed_order, streaks):
  """Who gets the Draw button, best first: the last Slam's champion, the top
  seed, then the player on the longest winning streak right now."""
  order = []
  if last_champion:
    order.append(last_champion)
  if seed_order:
    order.append(seed_order[0])
  best = None
  for place, player in enumerate(seed_order):
    streak = streaks.get(player) or 0
    if streak > 0 and (best is None or streak > best[0]):
      best = (streak, place, player)
  if best:
    order.append(best[2])
  unique = []
  for player in order:
    if player not in unique:
      unique.append(player)
  return unique


def button_holder(order, present):
  """The first of the honour order who has the page open, or None."""
  for player in order:
    if player in present:
      return player
  return None


###############################################################################
# The bracket
###############################################################################
def slot_key(round_index, index):
  return '%d-%d' % (round_index, index)


def round_count(size):
  rounds = 0
  while size > 1:
    size //= 2
    rounds += 1
  return rounds


def pair_sets(a, b, played):
  """Sets of a and b over their matches for this place in the bracket, in
  the order played: ((sets_a, sets_b), [which of `played` counted]). Matches
  between other players don't count, and nothing counts after the match is
  won."""
  sets_a = sets_b = 0
  counted = []
  for index, (p1, p2, s1, s2) in enumerate(played or []):
    if is_won(sets_a, sets_b):
      break
    if (p1, p2) == (a, b):
      sets_a, sets_b = sets_a + (s1 or 0), sets_b + (s2 or 0)
    elif (p1, p2) == (b, a):
      sets_a, sets_b = sets_a + (s2 or 0), sets_b + (s1 or 0)
    else:
      continue
    counted.append(index)
  return (sets_a, sets_b), counted


def is_won(sets_a, sets_b):
  """Two sets at least, and more than the other player: 2-0, 2-1, 3-1, 3-2."""
  return max(sets_a, sets_b) >= WIN_SETS and sets_a != sets_b


def build(lines, played=None, dropped=None):
  """The whole bracket from the draw and what happened since.

  lines: the draw, a player or None (a bye) per line.
  played: {slot key: [(player1, player2, sets1, sets2), ...]}, the matches
    that count for each place, oldest first.
  dropped: players who dropped out.

  Returns the rounds, first round first; each is a list of slots:
  dict(key, round, index, a, b, sets_a, sets_b, state, winner, loser,
  counted). a and b are None while not known (or for a bye); counted says
  which of the slot's `played` matches made the score."""
  played = played or {}
  dropped = set(dropped or [])
  rounds = []
  count = len(lines) // 2
  round_index = 0
  while count >= 1:
    slots = []
    for index in range(count):
      if round_index == 0:
        known_a, a = True, lines[2 * index]
        known_b, b = True, lines[2 * index + 1]
      else:
        feed_a, feed_b = rounds[-1][2 * index], rounds[-1][2 * index + 1]
        known_a, a = feed_a['state'] in FINAL_STATES, feed_a['winner']
        known_b, b = feed_b['state'] in FINAL_STATES, feed_b['winner']
      key = slot_key(round_index, index)
      slot = dict(key=key, round=round_index, index=index, a=a, b=b, sets_a=0, sets_b=0,
                  state=WAITING, winner=None, loser=None, counted=[])
      if known_a and known_b:
        if a is None or b is None:
          alone = a if b is None else b
          if alone is None or alone in dropped:
            slot['state'] = EMPTY
            slot['loser'] = alone
          else:
            slot['state'] = BYE if round_index == 0 else WALKOVER
            slot['winner'] = alone
        else:
          (sets_a, sets_b), counted = pair_sets(a, b, played.get(key))
          slot.update(sets_a=sets_a, sets_b=sets_b, counted=counted)
          if is_won(sets_a, sets_b):
            slot['state'] = DONE
            slot['winner'], slot['loser'] = (a, b) if sets_a > sets_b else (b, a)
          elif a in dropped and b in dropped:
            slot['state'] = EMPTY
          elif a in dropped or b in dropped:
            slot['state'] = WALKOVER
            slot['winner'], slot['loser'] = (b, a) if a in dropped else (a, b)
          else:
            slot['state'] = SUSPENDED if sets_a or sets_b else PENDING
      slots.append(slot)
    rounds.append(slots)
    count //= 2
    round_index += 1
  return rounds


def final(rounds):
  return rounds[-1][0]


def is_over(rounds):
  return final(rounds)['state'] in FINAL_STATES


def champion(rounds):
  slot = final(rounds)
  return slot['winner'] if slot['state'] in FINAL_STATES else None


def runner_up(rounds):
  """The finalist who didn't win; None if the champion had nobody across."""
  slot = final(rounds)
  if slot['state'] not in FINAL_STATES or slot['winner'] is None:
    return None
  return slot['b'] if slot['winner'] == slot['a'] else slot['a']


def all_slots(rounds):
  return [slot for slots in rounds for slot in slots]


def open_slots(rounds):
  """Matches that can be played now: both players known, no winner yet."""
  return [slot for slot in all_slots(rounds) if slot['state'] in OPEN_STATES]


def find_slot(rounds, player1, player2):
  """Where the two are due to meet right now, or None."""
  pair = {player1, player2}
  for slot in open_slots(rounds):
    if {slot['a'], slot['b']} == pair:
      return slot
  return None


def alive(rounds, dropped=None):
  """Players still in: they have a match to play or to wait for."""
  dropped = set(dropped or [])
  players = []
  for slot in all_slots(rounds):
    if slot['state'] in OPEN_STATES or slot['state'] == WAITING:
      for player in (slot['a'], slot['b']):
        if player is not None and player not in dropped and player not in players:
          players.append(player)
  return players


def first_stop(rounds, player):
  """The first place where the player has (or will have) someone across:
  their first-round match, or the next round after a bye. None if there's
  no such place."""
  for slot in all_slots(rounds):
    if player in (slot['a'], slot['b']) and slot['state'] != BYE:
      return slot
  return None


def feeder(rounds, slot, player):
  """The earlier match whose winner will face `player` in `slot`, when the
  other side isn't known yet. None in the first round."""
  if slot['round'] == 0:
    return None
  feed_a = rounds[slot['round'] - 1][2 * slot['index']]
  feed_b = rounds[slot['round'] - 1][2 * slot['index'] + 1]
  return feed_b if feed_a['winner'] == player and feed_a['state'] in FINAL_STATES else feed_a


def exit_round(rounds, player):
  """The round a player went out in (the last one they were part of)."""
  last = None
  for slot in all_slots(rounds):
    if player in (slot['a'], slot['b']):
      last = slot['round']
  return last


# Greek source text, like everywhere on the site (English is in i18n.EN):
# a match of a round, and the round as a heading.
ROUND_NAMES = {1: u'Τελικός', 2: u'Ημιτελικός', 4: u'Προημιτελικός'}
ROUND_TITLES = {1: u'Τελικός', 2: u'Ημιτελικά', 4: u'Προημιτελικά'}
ROUND_OF = {8: u'Φάση των 16', 16: u'Φάση των 32', 32: u'Φάση των 64', 64: u'Φάση των 128'}


def round_matches(round_index, rounds_count):
  """How many matches a round has: 1 for the final, 2 for the semis..."""
  return 2 ** (rounds_count - 1 - round_index)


def round_name(round_index, rounds_count, heading=False):
  """Greek name of a round: 'Ημιτελικός' for one of its matches, or
  'Ημιτελικά' as a heading."""
  matches = round_matches(round_index, rounds_count)
  names = ROUND_TITLES if heading else ROUND_NAMES
  return names.get(matches) or ROUND_OF.get(matches) or u'R%d' % (round_index + 1)


###############################################################################
# What changed: for the notifications
###############################################################################
def snapshot(rounds, before=None, now=None):
  """A small picture of the bracket to keep: {slot key: [a, b, state,
  winner, since]}. `since` is when the two players of an open match became
  known (kept from `before` while the pair is the same)."""
  before = before or {}
  now_text = now.isoformat() if now else None
  picture = {}
  for slot in all_slots(rounds):
    old = before.get(slot['key'])
    since = None
    if slot['a'] is not None and slot['b'] is not None:
      since = old[4] if old and old[0] == slot['a'] and old[1] == slot['b'] and old[4] else now_text
    picture[slot['key']] = [slot['a'], slot['b'], slot['state'], slot['winner'], since]
  return picture


def events(before, after, dropped=None):
  """What happened between two snapshots:
  dict(kind='pair', slot, a, b): two players now know they meet,
  dict(kind='walkover', slot, winner, out): winner goes through, out dropped,
  dict(kind='champion', champion, runner_up): it's over,
  dict(kind='reopened'): the final isn't decided any more."""
  before = before or {}
  dropped = set(dropped or [])
  found = []
  keys = sorted(after, key=lambda key: [int(part) for part in key.split('-')])
  for key in keys:
    a, b, state, winner, _ = after[key]
    old = before.get(key) or [None, None, WAITING, None, None]
    if state in OPEN_STATES and {old[0], old[1]} != {a, b}:
      found.append(dict(kind='pair', slot=key, a=a, b=b))
    if state == WALKOVER and (old[2] != WALKOVER or old[3] != winner):
      out = b if winner == a else a
      if out is not None and out in dropped:
        found.append(dict(kind='walkover', slot=key, winner=winner, out=out))
  if keys:
    a, b, state, winner, _ = after[keys[-1]]
    old = before.get(keys[-1]) or [None, None, WAITING, None, None]
    was_over = old[2] in FINAL_STATES
    if state in FINAL_STATES and (not was_over or old[3] != winner):
      found.append(dict(kind='champion', champion=winner, runner_up=(b if winner == a else a) if winner is not None else None))
    elif was_over and state not in FINAL_STATES:
      found.append(dict(kind='reopened'))
  return found


###############################################################################
# Settling up
###############################################################################
def round_to_ten(amount):
  """To the nearest 10 euros, halves up."""
  return int(amount + 5) // 10 * 10


def prizes(count, fee, prize, has_runner_up=True):
  """(champion's prize, runner-up's prize) out of the pot of `count` fees.
  A shared pot gives the runner-up 30%, rounded to the nearest 10 euros and
  never less than their own fee back."""
  pot = count * fee
  second = 0
  if prize == 'split' and has_runner_up and pot:
    second = min(max(round_to_ten(pot * RUNNER_UP_SHARE / 100.0), fee), pot - fee)
  return pot - second, second


def settlement(entrants, champion_id, runner_up_id, fee, prize):
  """Who pays whom so that everyone has paid their fee and the prizes are
  out, in the fewest payments: [(payer, receiver, euros), ...].

  Nobody pays up front, so the champion (and the runner-up of a shared pot)
  simply keep their own fee and collect the rest: everyone else pays their
  fee once, and one player at most splits it between the two finalists."""
  if not fee or champion_id is None or champion_id not in entrants:
    return []
  shared = prize == 'split' and runner_up_id is not None and runner_up_id in entrants
  _, second = prizes(len(entrants), fee, prize, shared)
  owed = [[runner_up_id, second - fee]] if shared and second > fee else []
  receivers = {champion_id} | ({runner_up_id} if shared else set())
  payments = []
  for payer in entrants:
    if payer in receivers:
      continue
    left = fee
    while left and owed:
      amount = min(left, owed[0][1])
      payments.append((payer, owed[0][0], amount))
      left -= amount
      owed[0][1] -= amount
      if not owed[0][1]:
        owed.pop(0)
    if left:
      payments.append((payer, champion_id, left))
  return payments


def payment_key(payer, receiver):
  return '%s-%s' % (payer, receiver)


def payment_state(marks):
  """due -> paid (the payer says so) -> settled (the receiver got it)."""
  marks = marks or {}
  if marks.get('got'):
    return 'settled'
  return 'paid' if marks.get('paid') else 'due'
