"""Slam: the club's real tournaments. The rules, in plain Python.

A Slam runs for weeks: players sign up, a live draw makes a seeded knockout
bracket (or groups, or a bracket with a second chance: see Formats), and the
players arrange and log their matches like any other match.
The winner of a Slam match needs two sets at least and more sets than the
other player; a 1-0 or 1-1 is left "suspended" and the pair's next match
carries it on. Whoever drops out gives a walkover. At the end the entry fees
are settled between the players in as few payments as possible.

No App Engine in here: everything works on plain player ids, lists and
dicts, so tests/slams_test.py checks it without a datastore. slam_store.py
keeps the Slams and feeds this module.
"""

from datetime import timedelta
from fractions import Fraction
import random

FEES = [0, 10, 20, 30, 50]  # euros, 0 is a free Slam
PRIZES = ['winner', 'split']  # winner takes all, or winner 70% / runner-up 30%
RUNNER_UP_SHARE = 30  # percent of the pot, rounded to the nearest 10 euros
MIN_PLAYERS = 3
DEFAULT_PLACES = 2  # the top of the ranking is entered by default

# The draw night, in seconds. The whole draw has DRAW_WINDOW from the draw
# time. Whoever holds the button has all of it: the site steps in only when
# what is left is just enough to draw the names that are left on its own.
REMINDER = 60 * 60  # the reminder goes out this long before
DRAW_WINDOW = 10 * 60  # everything is drawn by then, whatever happens
AUTO_GAP = 8  # between names when the site draws on its own
FINALE = 10  # the last name has one place to go to: it comes by itself after this long
COUNTDOWN = 30  # the room counts down this long before the site steps in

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


###############################################################################
# Formats
###############################################################################
KNOCKOUT = 'knockout'  # lose once and you're out
DOUBLE = 'double'  # lose once and you drop to a second bracket; twice and you're out
GROUPS = 'groups'  # everyone plays everyone in their group, the top 2 go on
FORMATS = ['auto', KNOCKOUT, DOUBLE, GROUPS]  # 'auto': what the site suggests
GROUP_MAX = 5  # one group up to this many players, two groups above
GROUP_PLACES = 2  # how many of a group go through
DOUBLE_MIN = 4  # a second bracket needs four players at least


def suggested_format(count):
  """What the site suggests for `count` players: groups up to 7 (one group
  then a final up to 5, two groups then semi-finals for 6 or 7) and a
  knockout from 8 on."""
  return GROUPS if count < 8 else KNOCKOUT


def resolve_format(choice, count):
  """The format a draw of `count` players gets: the one that was chosen, or
  the site's suggestion when it was left to the site. Three players can't
  fill a second bracket: they get a plain knockout instead."""
  if choice == DOUBLE and count < DOUBLE_MIN:
    return KNOCKOUT
  return choice if choice in (KNOCKOUT, DOUBLE, GROUPS) else suggested_format(count)


def format_of(draw):
  """The format of a draw; the ones made before there was a choice are
  knockouts."""
  return (draw or {}).get('format') or KNOCKOUT


def group_sizes(count):
  """One group up to GROUP_MAX players, two above (the first gets the odd
  player)."""
  if count <= GROUP_MAX:
    return [count]
  return [count - count // 2, count // 2]


def make_group_draw(seed_order, rng=None):
  """Draws the groups for the players in seed_order (best first).

  The seeds are spread over the groups: seeds 1 and 2 head one group each,
  and of every next pair of seeds one is drawn into each group. Everyone
  else is drawn into the open places, a row of every group at a time.

  Returns what make_draw() returns, plus groups (the size of each): a line
  is a place in a group, the first group's places first. No byes."""
  rng = rng or random.SystemRandom()
  players = list(seed_order)
  count = len(players)
  sizes = group_sizes(count)
  groups = len(sizes)
  starts = [sum(sizes[:group]) for group in range(groups)]
  seeds = seed_count(count)
  lines = [None] * count
  taken = [0] * groups

  first = []
  for start in range(0, seeds, groups):
    pot = players[start : start + groups]
    order = list(range(groups))
    if start and len(pot) > 1:
      rng.shuffle(order)
    for player, group in zip(pot, order):
      line = starts[group] + taken[group]
      taken[group] += 1
      lines[line] = player
      first.append([line, player])
  first.sort()

  rest = players[seeds:]
  rng.shuffle(rest)
  open_lines = [
    starts[group] + place
    for place in range(max(sizes))
    for group in range(groups)
    if place < sizes[group] and lines[starts[group] + place] is None
  ]
  steps = [first]
  for line, player in zip(open_lines, rest):
    lines[line] = player
    steps.append([[line, player]])
  return dict(size=count, seeds=players[:seeds], lines=lines, steps=steps, groups=sizes)


def draw_for(fmt, seed_order, rng=None):
  """The draw of a format (make_draw or make_group_draw), which it keeps:
  draw['format']."""
  draw = make_group_draw(seed_order, rng) if fmt == GROUPS else make_draw(seed_order, rng)
  draw['format'] = fmt
  return draw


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


def show_steps(count):
  """How many steps the show of `count` players has: the seeds at once,
  then a name at a time (make_draw, make_group_draw)."""
  return 1 + max(count - seed_count(count), 0)


def auto_gap(total):
  """Seconds between names when the site draws alone: AUTO_GAP, or less in
  a draw so big that it wouldn't fit in half the DRAW_WINDOW."""
  return min(float(AUTO_GAP), (DRAW_WINDOW / 2.0 - FINALE) / max(total - 2, 1))


def is_finale(revealed, total):
  """True when one name is left. It has one place to go to, so nobody draws
  it: the button locks and the name comes by itself after FINALE seconds."""
  return total > 1 and revealed == total - 1


def last_call(draw_at, revealed, total):
  """The latest the next step can come and leave time for the rest: every
  name after it needs its auto_gap and the last one its FINALE, and all of
  it ends DRAW_WINDOW after the draw time."""
  after = total - revealed - 1  # steps that follow the next one
  rest = (after - 1) * auto_gap(total) + FINALE if after > 0 else 0
  return draw_at + timedelta(seconds=DRAW_WINDOW - rest)


def next_reveal_at(draw_at, step_at, revealed, total, auto):
  """When the site draws the next step by itself. The last name comes
  FINALE seconds after the one before it. While the site is drawing alone
  the names come auto_gap apart. While a player holds the button the site
  waits for as long as it can: until the last call."""
  call = last_call(draw_at, revealed, total)
  if is_finale(revealed, total):
    return min(step_at + timedelta(seconds=FINALE), call)
  if auto:
    return min(step_at + timedelta(seconds=auto_gap(total)), call)
  return call


def start_alone_at(draw_at, count):
  """When the site starts the show of `count` players by itself, if nobody
  pressed the Draw button: as late as it can and still be done in time."""
  return last_call(draw_at, 0, show_steps(count))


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
# A Slam is a list of rounds, each a list of places ("slots": one match
# each). The plan of a format says where the two players of every place come
# from: a line of the draw, the winner or the loser of an earlier place, or
# a place in a group's standings. play() fills a plan in with what happened.
def slot_key(round_index, index):
  return '%d-%d' % (round_index, index)


def round_count(size):
  rounds = 0
  while size > 1:
    size //= 2
    rounds += 1
  return rounds


def _spec(key, part, src_a, src_b, group=None):
  return dict(key=key, part=part, src_a=src_a, src_b=src_b, group=group)


def knockout_plan(size, final=True):
  """Rounds of a knockout of `size` lines: keys '0-0', '0-1', ... per round.
  The last one is the final, unless it's the main bracket of a double
  elimination (final=False)."""
  rounds = []
  count = size // 2
  while count >= 1:
    index = len(rounds)
    part = 'final' if final and count == 1 else 'main'
    rounds.append(
      [
        _spec(
          slot_key(index, place),
          part,
          ('win', slot_key(index - 1, 2 * place)) if index else ('line', 2 * place),
          ('win', slot_key(index - 1, 2 * place + 1)) if index else ('line', 2 * place + 1),
        )
        for place in range(count)
      ]
    )
    count //= 2
  return rounds


def double_plan(size):
  """A double elimination: the main bracket (a knockout), the second bracket
  where its losers get another go (keys 'L0-0', ...), and one final ('F')
  between the winners of the two.

  The second bracket takes the losers of the first main round against each
  other, and then, for every later main round, its losers against whoever
  is left (the other way round each time, so two players don't meet again
  right away)."""
  main = knockout_plan(size, final=False)
  if len(main) < 2:
    return knockout_plan(size)

  def key(round_index, place):
    return 'L%d-%d' % (round_index, place)

  second = [
    [
      _spec(
        key(0, place),
        'second',
        ('lose', slot_key(0, 2 * place)),
        ('lose', slot_key(0, 2 * place + 1)),
      )
      for place in range(size // 4)
    ]
  ]
  for step in range(1, len(main)):
    count = size >> (step + 1)
    across = [
      count - 1 - place if step % 2 else (place + count // 2) % count for place in range(count)
    ]
    second.append(
      [
        _spec(
          key(2 * step - 1, place),
          'second',
          ('win', key(2 * step - 2, place)),
          ('lose', slot_key(step, across[place])),
        )
        for place in range(count)
      ]
    )
    if step < len(main) - 1:
      second.append(
        [
          _spec(
            key(2 * step, place),
            'second',
            ('win', key(2 * step - 1, 2 * place)),
            ('win', key(2 * step - 1, 2 * place + 1)),
          )
          for place in range(count // 2)
        ]
      )
  final = [_spec('F', 'final', ('win', main[-1][0]['key']), ('win', second[-1][0]['key']))]
  return main + second + [final]


def group_plan(sizes):
  """Groups, then a knockout: every pair of a group has a place ('G0-0-1':
  group 0, its first and second player). One group sends its top 2 to the
  final ('F'); two groups send theirs to crossed semi-finals ('S-0', 'S-1':
  each winner against the other group's second)."""
  rounds = []
  start = 0
  for group, size in enumerate(sizes):
    rounds.append(
      [
        _spec(
          'G%d-%d-%d' % (group, one, two),
          'group',
          ('line', start + one),
          ('line', start + two),
          group,
        )
        for one in range(size)
        for two in range(one + 1, size)
      ]
    )
    start += size
  if len(sizes) == 1:
    rounds.append([_spec('F', 'final', ('place', 0, 0), ('place', 0, 1))])
  else:
    rounds.append(
      [
        _spec('S-0', 'main', ('place', 0, 0), ('place', 1, 1)),
        _spec('S-1', 'main', ('place', 1, 0), ('place', 0, 1)),
      ]
    )
    rounds.append([_spec('F', 'final', ('win', 'S-0'), ('win', 'S-1'))])
  return rounds


def plan_of(draw):
  fmt = format_of(draw)
  if fmt == GROUPS:
    return group_plan(draw['groups'])
  if fmt == DOUBLE:
    return double_plan(draw['size'])
  return knockout_plan(draw['size'])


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


def _side(source, lines, slots, places):
  """One side of a place: (known, player, void). known: nothing is waited
  for any more. void: nobody was ever going to be there (a bye), as opposed
  to nobody being left (everyone who could come dropped out)."""
  kind = source[0]
  if kind == 'line':
    player = lines[source[1]]
    return True, player, player is None
  if kind == 'place':
    if source[1] not in places:
      return False, None, False
    order = places[source[1]]
    return True, order[source[2]] if source[2] < len(order) else None, False
  slot = slots[source[1]]
  if slot['state'] not in FINAL_STATES:
    return False, None, False
  if kind == 'win':
    return True, slot['winner'], slot['state'] == BYE and slot['winner'] is None
  # The loser goes to the second bracket; a bye has none.
  return True, slot['loser'], slot['state'] == BYE


def play(plan, lines, played=None, dropped=None, order=None, stands=None):
  """A plan filled in with the draw and what happened since.

  lines: the draw, a player or None (a bye) per line.
  played: {slot key: [(player1, player2, sets1, sets2), ...]}, the matches
    that count for each place, oldest first.
  dropped: players who dropped out. A dict can say more: {player: True}
    for whoever left while their group was still being played, who can't
    go through from it (see group_table).
  order: the players in seed order (the last word on a tie in a group).
  stands: {a player who gave their place to an alternate: who holds it
    now} (field()). What the player played counts for the place, and the
    rounds only ever name who holds it now.

  Returns the rounds; each is a list of slots: dict(key, part, group, round,
  index, a, b, sets_a, sets_b, state, winner, loser, counted, src_a, src_b,
  void_a, void_b, was_a, was_b). a and b are None while not known (or for a
  bye); counted says which of the slot's `played` matches made the score;
  part is 'main', 'second', 'group' or 'final'; void_a and void_b say that
  nobody will ever stand on that side (a bye, also one carried into a
  second bracket); was_a and was_b name who really played a match that is
  over, when that was the player the place was taken over from."""
  stands = stands or {}
  raw = played or {}
  played = raw
  if stands:
    lines = [stands.get(player, player) for player in lines]
    order = [stands.get(player, player) for player in order or []]
    played = dict(
      (key, [(stands.get(p1, p1), stands.get(p2, p2), s1, s2) for p1, p2, s1, s2 in rows])
      for key, rows in raw.items()
    )
  gone = dropped or []
  dropped = set(gone)
  slots_by_key = {}
  places = {}  # group -> who goes through, best first, once it's all played
  rounds = []
  for round_index, specs in enumerate(plan):
    slots = []
    for index, spec in enumerate(specs):
      known_a, a, void_a = _side(spec['src_a'], lines, slots_by_key, places)
      known_b, b, void_b = _side(spec['src_b'], lines, slots_by_key, places)
      key = spec['key']
      slot = dict(
        key=key,
        part=spec['part'],
        group=spec['group'],
        round=round_index,
        index=index,
        a=a,
        b=b,
        sets_a=0,
        sets_b=0,
        state=WAITING,
        winner=None,
        loser=None,
        counted=[],
        src_a=spec['src_a'],
        src_b=spec['src_b'],
        void_a=void_a,
        void_b=void_b,
        was_a=None,
        was_b=None,
      )
      if known_a and known_b:
        if a is None or b is None:
          alone = a if b is None else b
          if alone is None:
            slot['state'] = BYE if void_a and void_b else EMPTY
          elif alone in dropped:
            slot['state'] = EMPTY
          else:
            slot['state'] = BYE if (void_b if b is None else void_a) else WALKOVER
            slot['winner'] = alone
        else:
          (sets_a, sets_b), counted = pair_sets(a, b, played.get(key))
          slot.update(sets_a=sets_a, sets_b=sets_b, counted=counted)
          if is_won(sets_a, sets_b):
            slot['state'] = DONE
            slot['winner'], slot['loser'] = (a, b) if sets_a > sets_b else (b, a)
            if stands:
              # Whoever played its last match is who the match shows.
              faces = dict((stands.get(p, p), p) for p in raw[key][counted[-1]][:2])
              slot['was_a'] = faces[a] if faces.get(a, a) != a else None
              slot['was_b'] = faces[b] if faces.get(b, b) != b else None
          elif a in dropped and b in dropped:
            slot['state'] = EMPTY
          elif a in dropped or b in dropped:
            slot['state'] = WALKOVER
            slot['winner'], slot['loser'] = (b, a) if a in dropped else (a, b)
          else:
            slot['state'] = SUSPENDED if sets_a or sets_b else PENDING
      slots_by_key[key] = slot
      slots.append(slot)
    rounds.append(slots)
    if (
      slots and slots[0]['part'] == 'group' and all(slot['state'] in FINAL_STATES for slot in slots)
    ):
      places[slots[0]['group']] = [
        row['player'] for row in group_table(slots, gone, order) if not row['out']
      ]
  return rounds


def build(lines, played=None, dropped=None):
  """A knockout bracket from its draw and what happened since: play() of
  the knockout plan."""
  return play(knockout_plan(len(lines)), lines, played, dropped)


def build_draw(draw, played=None, dropped=None):
  """The rounds of a drawn Slam, whatever its format. draw: as it was
  drawn, or as it stands now (field())."""
  return play(
    plan_of(draw),
    draw['lines'],
    played,
    dropped,
    draw.get('entrants') or draw.get('seeds'),
    draw.get('stands'),
  )


###############################################################################
# After the draw: late wildcards and alternates
###############################################################################
IN = 'in'  # a wildcard given after the draw takes a free place
SWAP = 'swap'  # an alternate takes a player's place over


def field(draw, changes=None):
  """The draw as it stands now: what was drawn, with every late wildcard
  on the free place it got and every alternate in the place they took over.

  changes, in the order they happened: dict(kind='in', player, line) for a
  wildcard on an empty line of a bracket, dict(kind='in', player, group)
  for one who joined a group (as its last place), dict(kind='swap', out,
  player) for an alternate who took the place of `out` over.

  Returns a draw like draw_for() makes, with its entrants (the show's steps
  stay as they were drawn), plus: stands {whoever gave a place up: who
  holds it now}, roots {whoever took a place over: who was drawn into it}
  and added (the lines that got their player after the draw). A seed who
  gave the place up leaves a None in seeds, so the rest keep their
  numbers."""
  now = dict(draw or {})
  lines = list(now.get('lines') or [])
  seeds = list(now.get('seeds') or [])
  groups = list(now.get('groups') or [])
  entrants = list(
    now.get('entrants')
    or seeds + [player for player in lines if player is not None and player not in seeds]
  )
  stands, roots, added = {}, {}, []
  for change in changes or []:
    player = change['player']
    if change['kind'] == SWAP:
      out = change['out']
      lines = [player if other == out else other for other in lines]
      entrants = [player if other == out else other for other in entrants]
      seeds = [None if other == out else other for other in seeds]
      for gone, holder in list(stands.items()):
        if holder == out:
          stands[gone] = player
      stands[out] = player
      roots[player] = roots.pop(out, out)
      continue
    if change.get('group') is not None:
      line = sum(groups[: change['group'] + 1])
      lines.insert(line, player)
      groups[change['group']] += 1
      added = [other + 1 if other >= line else other for other in added]
    else:
      line = change['line']
      lines[line] = player
    added.append(line)
    entrants.append(player)
  now.update(
    lines=lines, seeds=seeds, entrants=entrants, size=len(lines), stands=stands, roots=roots
  )
  now['added'] = added
  if groups:
    now['groups'] = groups
  return now


def keeps_play(before, after):
  """True when every set that counted in `before` still counts in `after`:
  what a change to the field has to pass, so that nothing played is lost."""
  now = dict((slot['key'], slot) for slot in all_slots(after))
  for slot in all_slots(before):
    if slot['sets_a'] or slot['sets_b']:
      other = now.get(slot['key'])
      if not other or (other['sets_a'], other['sets_b']) != (slot['sets_a'], slot['sets_b']):
        return False
  return True


def late_place(draw, changes, player, played=None, dropped=None, rng=None):
  """Where a wildcard given after the draw goes: the change that puts
  `player` there (for field()), or None when there is no room.

  In a bracket that is an empty line, as long as whoever had the bye there
  hasn't played on; the lowest seed gives their bye up first. With groups
  it is a place in the smallest group that takes one (drawn, when they are
  level): one that is still being played, or whose players haven't played
  on in the next round."""
  rng = rng or random.SystemRandom()
  changes = list(changes or [])
  now = field(draw, changes)
  before = build_draw(now, played, dropped)
  if format_of(draw) == GROUPS:
    sizes = now['groups']
    order = list(range(len(sizes)))
    rng.shuffle(order)
    tries = [
      dict(kind=IN, player=player, group=group) for group in sorted(order, key=sizes.__getitem__)
    ]
  else:
    seeding = now['entrants']

    def across(line):
      other = now['lines'][line ^ 1]
      return seeding.index(other) if other in seeding else len(seeding)

    tries = [
      dict(kind=IN, player=player, line=line)
      for line in sorted(bye_lines(now), key=across, reverse=True)
    ]
  for change in tries:
    after = build_draw(field(draw, changes + [change]), played, dropped)
    if keeps_play(before, after):
      return change
  return None


def group_table(slots, dropped=None, order=None):
  """The standings of a group from its places, best first: a list of
  dict(player, played, won, lost, sets_won, sets_lost, gone, out).

  Ordered by matches won, then by the matches between the tied players,
  then by the share of sets won (so playing best of five gives nobody an
  edge over best of three), then by seeding.

  Whoever dropped out is `gone`: what they played stands, and what they
  didn't play counts as a win for the other player. If they left while the
  group was still being played (dropped is a dict and says True for them)
  they are `out` as well: last in the table, and the next one down takes
  their place in the next round. Dropping out later changes nothing here:
  their next opponent simply goes through."""
  barred = (
    set(player for player in dropped if dropped[player]) if isinstance(dropped, dict) else set()
  )
  dropped = set(dropped or [])
  order = list(order or [])
  rows = {}
  beat = set()  # (winner, loser)

  def row(player):
    if player not in rows:
      rows[player] = dict(
        player=player,
        played=0,
        won=0,
        lost=0,
        sets_won=0,
        sets_lost=0,
        gone=player in dropped,
        out=player in barred,
      )
    return rows[player]

  for slot in slots:
    for player in (slot['a'], slot['b']):
      if player is not None:
        row(player)
    if slot['state'] not in (DONE, WALKOVER) or slot['winner'] is None:
      continue
    winner = slot['winner']
    loser = slot['b'] if winner == slot['a'] else slot['a']
    row(winner)['won'] += 1
    row(winner)['played'] += 1
    if loser is None:
      continue
    row(loser)['lost'] += 1
    row(loser)['played'] += 1
    beat.add((winner, loser))
    if slot['state'] == DONE:
      mine, theirs = (
        (slot['sets_a'], slot['sets_b'])
        if winner == slot['a']
        else (slot['sets_b'], slot['sets_a'])
      )
      row(winner)['sets_won'] += mine
      row(winner)['sets_lost'] += theirs
      row(loser)['sets_won'] += theirs
      row(loser)['sets_lost'] += mine

  def share(player):
    total = rows[player]['sets_won'] + rows[player]['sets_lost']
    return Fraction(rows[player]['sets_won'], total) if total else Fraction(0)

  def seed(player):
    return order.index(player) if player in order else len(order)

  def rank(players):
    """Players level on wins, in order: first by the matches between them,
    then by their share of sets, and by seeding when nothing else tells
    them apart. Whenever some are told apart, the ones still level start
    again from the matches between them."""
    if len(players) < 2:
      return list(players)
    among = dict(
      (player, len([1 for other in players if (player, other) in beat])) for player in players
    )
    for value in (among.get, share):
      levels = sorted(set(value(player) for player in players), reverse=True)
      if len(levels) > 1:
        return [
          player for level in levels for player in rank([p for p in players if value(p) == level])
        ]
    return sorted(players, key=seed)

  by_wins = {}
  for player in sorted(rows, key=seed):
    by_wins.setdefault(rows[player]['won'], []).append(player)
  ranked = [player for won in sorted(by_wins, reverse=True) for player in rank(by_wins[won])]
  ranked = [p for p in ranked if not rows[p]['out']] + [p for p in ranked if rows[p]['out']]
  return [rows[player] for player in ranked]


def group_tables(rounds, dropped=None, order=None):
  """[(group, its slots, its standings)] of a Slam with groups, else []."""
  return [
    (slots[0]['group'], slots, group_table(slots, dropped, order))
    for slots in rounds
    if slots and slots[0].get('part') == 'group'
  ]


def group_open(rounds, player):
  """True while the player's group still has matches to play: dropping out
  now means not going through from it."""
  return any(slot['state'] not in FINAL_STATES for slot in group_slots(rounds, player))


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


def semi_final_losers(rounds):
  """Who went out one step before the final: the losers of the two
  semi-finals. In a double elimination nobody is out after the last match
  of the main bracket, so there it's the last two to leave the second
  bracket (third and fourth place). A final straight after one group has
  no semi-finals. Whoever dropped out at that point counts; a bye has
  nobody."""
  slots = dict((slot['key'], slot) for slot in all_slots(rounds))

  def feeders(slot):
    return [slots[source[1]] for source in (slot['src_a'], slot['src_b']) if source[0] == 'win']

  semis = feeders(final(rounds))
  second = [slot for slot in semis if slot['part'] == 'second']
  if second:
    semis = second + feeders(second[0])
  return [slot['loser'] for slot in semis if slot['loser'] is not None]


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
  """Players still in: they have a match to play or to wait for, or their
  group isn't all played yet (so they may still go through)."""
  dropped = set(dropped or [])
  players = []
  for slots in rounds:
    in_play = (
      bool(slots)
      and slots[0].get('part') == 'group'
      and any(slot['state'] not in FINAL_STATES for slot in slots)
    )
    for slot in slots:
      if in_play or slot['state'] in OPEN_STATES or slot['state'] == WAITING:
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


def waiting_for(rounds, slot, player):
  """What `player` waits for in a place whose other side isn't known yet:
  dict(kind='win', slot): the winner of that earlier match,
  dict(kind='lose', slot): its loser (the second bracket),
  dict(kind='place', group, place): a group to be all played (place 0 is
  its winner, 1 its runner-up).
  None when nobody is coming (a bye)."""
  source = slot.get('src_b') if slot['a'] == player else slot.get('src_a')
  if not source or source[0] == 'line':
    return None
  if source[0] == 'place':
    return dict(kind='place', group=source[1], place=source[2])
  return dict(
    kind=source[0], slot=next(other for other in all_slots(rounds) if other['key'] == source[1])
  )


def feeder(rounds, slot, player):
  """The earlier match whose winner (or loser, in a second bracket) will
  face `player` in `slot`, when the other side isn't known yet. None when
  there's no such match."""
  found = waiting_for(rounds, slot, player)
  return found['slot'] if found and found['kind'] in ('win', 'lose') else None


def group_slots(rounds, player):
  """The places of the player's group (all its matches), or [] when the
  player isn't in one."""
  for slots in rounds:
    if (
      slots
      and slots[0].get('part') == 'group'
      and any(player in (slot['a'], slot['b']) for slot in slots)
    ):
      return slots
  return []


def exit_round(rounds, player):
  """The round a player went out in (the last one they were part of)."""
  last = None
  for slot in all_slots(rounds):
    if player in (slot['a'], slot['b']):
      last = slot['round']
  return last


# The stages of a Slam and its types keep their English names in both
# languages, on every page, picture and message (Lipis, 2026-12-22: "use
# english terms for stages everywhere", "also for the slam type"). A round is
# named for one of its matches, and as a heading.
ROUND_NAMES = {1: 'Final', 2: 'Semi-final', 4: 'Quarter-final'}
ROUND_TITLES = {1: 'Final', 2: 'Semi-finals', 4: 'Quarter-finals'}
ROUND_OF = {8: 'Round of 16', 16: 'Round of 32', 32: 'Round of 64', 64: 'Round of 128'}
# Two groups carry the names of two greats, the way the ATP Finals name
# theirs (Lipis, 2026-12-22): Sampras, whose family is from Sparta, and
# Agassi, his great rival.
GROUP_GREATS = ['Sampras', 'Agassi']
GROUP_NAMES = ['Sampras Group', 'Agassi Group']
FORMAT_NAMES = {KNOCKOUT: 'Knockout', DOUBLE: 'Double elimination', GROUPS: 'Groups then knockout'}
# Whoever wins one of these plays the final.
SEMI_FINALS = ('Semi-final', 'Main bracket final', 'Second chance final')


def round_matches(round_index, rounds_count):
  """How many matches a round has: 1 for the final, 2 for the semis..."""
  return 2 ** (rounds_count - 1 - round_index)


def round_name(round_index, rounds_count, heading=False):
  """Name of a round of a knockout: 'Semi-final' for one of its matches,
  or 'Semi-finals' as a heading."""
  matches = round_matches(round_index, rounds_count)
  names = ROUND_TITLES if heading else ROUND_NAMES
  return names.get(matches) or ROUND_OF.get(matches) or 'R%d' % (round_index + 1)


def round_label(rounds, round_index, heading=False):
  """(text, {what goes in its braces}) naming a round of any format:
  for one of its matches, or as the heading of its column."""
  slots = rounds[round_index]
  parts = [(others[0].get('part') or 'main') if others else 'main' for others in rounds]
  part = parts[round_index]
  if part == 'group':
    return (GROUP_NAMES[slots[0]['group']] if parts.count('group') > 1 else 'Group'), {}
  if part == 'final':
    return 'Final', {}
  number = parts[:round_index].count(part) + 1
  if part == 'second':
    if heading:
      return 'Round {n}', dict(n=number)
    if number == parts.count('second'):
      return 'Second chance final', {}
    return 'Second chance, round {n}', dict(n=number)
  if 'second' in parts:
    if heading:
      return 'Round {n}', dict(n=number)
    if number == parts.count('main'):
      return 'Main bracket final', {}
    return 'Main bracket, round {n}', dict(n=number)
  # A plain knockout (or the one after the groups): named by what is left.
  names = ROUND_TITLES if heading else ROUND_NAMES
  return (names.get(len(slots)) or ROUND_OF.get(len(slots)) or 'R%d' % (round_index + 1)), {}


###############################################################################
# The Slam as it went: for the replay
###############################################################################
def _look(slot):
  """What a match box shows of a slot: who really played it, the score and
  which side won."""
  a = slot['a'] if slot.get('was_a') is None else slot['was_a']
  b = slot['b'] if slot.get('was_b') is None else slot['was_b']
  side = None if slot['winner'] is None else slot['winner'] == slot['a']
  return a, b, slot['sets_a'], slot['sets_b'], slot['state'], side


def timeline(draw, moves):
  """The Slam move by move, for the replay that carries on after the draw.

  draw: as it stands now (field()): the places are the ones of today, and
  whoever came after the draw isn't on theirs until their move.

  moves, in the order they happened: ('match', slot key, (player1, player2,
  sets1, sets2)) for a match that counts for that place, ('out', player,
  in_group) for a drop-out (in_group as in play()'s dropped), ('in',
  player) for a wildcard who came after the draw, ('swap', out, player) for
  an alternate who took the place of `out` over.

  Returns the frames: the first is the bracket right after the draw, then
  one for every move that changed something. Each is dict(move, what,
  rounds, dropped, changed, lit): the index of its move and the move itself
  (None for the first), the rounds as they stood and who had dropped out by
  then, the keys of the places that look different from the frame before,
  and of those the ones where something was played or decided (the rest
  only got a player)."""
  plan = plan_of(draw)
  roots = draw.get('roots') or {}
  added = set(draw.get('added') or [])
  home = {}  # whoever came late -> their line
  lines = []
  for line, player in enumerate(draw['lines']):
    first = roots.get(player, player)
    if line in added:
      home[first] = line
      first = None
    lines.append(first)
  order = [roots.get(player, player) for player in draw.get('entrants') or draw.get('seeds') or []]
  played, dropped, stands = {}, {}, {}
  rounds = play(plan, lines, played, dropped, order, stands)
  frames = [dict(move=None, what=None, rounds=rounds, dropped={}, changed=[], lit=[])]
  for index, move in enumerate(moves):
    if move[0] == 'match':
      played.setdefault(move[1], []).append(tuple(move[2]))
    elif move[0] == 'in':
      if move[1] not in home:
        continue
      lines[home[move[1]]] = move[1]
    elif move[0] == 'swap':
      out, player = move[1], move[2]
      for gone, holder in list(stands.items()):
        if holder == out:
          stands[gone] = player
      stands[out] = player
      if out in home:
        home[player] = home.pop(out)
      dropped.pop(out, None)
    else:
      dropped[move[1]] = bool(move[2]) if len(move) > 2 else False
    before = dict((slot['key'], slot) for slot in all_slots(rounds))
    rounds = play(plan, lines, played, dropped, order, dict(stands))
    changed, lit = [], []
    for slot in all_slots(rounds):
      old = before[slot['key']]
      if _look(old) == _look(slot):
        continue
      changed.append(slot['key'])
      if (
        slot['state'] in (DONE, SUSPENDED, WALKOVER)
        and slot['a'] is not None
        and slot['b'] is not None
        and (_look(old)[2:] != _look(slot)[2:])
      ):
        lit.append(slot['key'])
    if changed:
      frames.append(
        dict(move=index, what=move, rounds=rounds, dropped=dict(dropped), changed=changed, lit=lit)
      )
  return frames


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


def events(before, after, dropped=None, stands=None):
  """What happened between two snapshots (stands: field()'s, so that a
  walkover somebody won before giving the place to an alternate isn't news
  again):
  dict(kind='pair', slot, a, b): two players now know they meet,
  dict(kind='walkover', slot, winner, out): winner goes through, out dropped,
  dict(kind='champion', champion, runner_up): it's over,
  dict(kind='reopened'): the final isn't decided any more."""
  before = before or {}
  dropped = set(dropped or [])
  stands = stands or {}
  found = []
  keys = list(after)  # in the order of the rounds: the final is the last one
  for key in keys:
    a, b, state, winner, _ = after[key]
    old = before.get(key) or [None, None, WAITING, None, None]
    if state in OPEN_STATES and {old[0], old[1]} != {a, b}:
      found.append(dict(kind='pair', slot=key, a=a, b=b))
    if state == WALKOVER and (old[2] != WALKOVER or stands.get(old[3], old[3]) != winner):
      out = b if winner == a else a
      if out is not None and out in dropped:
        found.append(dict(kind='walkover', slot=key, winner=winner, out=out))
  if keys:
    a, b, state, winner, _ = after[keys[-1]]
    old = before.get(keys[-1]) or [None, None, WAITING, None, None]
    was_over = old[2] in FINAL_STATES
    if state in FINAL_STATES and (not was_over or old[3] != winner):
      found.append(
        dict(
          kind='champion',
          champion=winner,
          runner_up=(b if winner == a else a) if winner is not None else None,
        )
      )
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
