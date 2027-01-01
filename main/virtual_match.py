"""A tennis match that nobody has played, shot by shot, for Poures TV while there is none of ours to
play again (2027-01-01: "a really nice virtual tennis game with the real points
like break points and stuff like that and stats in between").

It is not a live match (live_store.py), not even a virtual one of those: there are no taps, nobody
bets on it, nobody hears of it and nothing of it is saved. The two who play are potatoes. Here is what
happens on the court, and control/tv_virtual.py puts it on the screen.

1. The score is that of any match (live_score.py): deuces, breaks, tie-breaks, who serves and from
   which end.
2. The points aren't drawn from a hat. Somebody serves, the other one runs for it, and whether they
   get there is up to how far it is and how long the ball takes. So an ace is a serve that was out of
   reach, and whoever had to run far misses more. Here we know how a point was won, and there are
   aces, double faults and winners to count, which nobody has to do in a match of ours.
3. All of it has its second: where the ball is, in legs, and where the two are. So every screen
   shows the same thing at the same moment, and one can go back and ahead in it.
4. MATCHES are the ones that are worth it, of many that were played: two close sets, both of them break, and there is a tie-break or a match point that somebody saves. It takes less
   time than a real one, because nobody needs 25 seconds to serve.

Meters and seconds. x goes from left to right and y from the near end to the far one, with the net
at 0, as in live_stage.py. Plain module: no App Engine imports. Tests in tests/virtual_match_test.py."""

import collections
from datetime import datetime
import itertools
import math
import random

import live_score
from live_stage import BASELINE
from live_stage import NET_MIDDLE
from live_stage import SERVICE
from live_stage import SINGLES

G = 9.8
START = datetime(2027, 1, 1)  # of its clock. Nobody sees it.
SHORTEST, LONGEST = 20 * 60, 32 * 60  # of a whole match. The desk lets go of a show after forty.

# What each of them is good at. serve: km/h, of a first one. first: how many of those are in. calm:
# how seldom they miss. fast: meters in a second, from standing still. hand: 1 for the right one, -1 for the left.
Player = collections.namedtuple('Player', 'serve first calm fast hand')
PLAYERS = (Player(197, 0.63, 1.02, 3.95, 1), Player(185, 0.66, 1.04, 4.0, -1))

INTRO = (6.5, 7.5)  # the court is put together, and then who plays
WALK = 1.7  # to their places
TAP = 0.52  # the ball on the ground before a serve, each time
TOSS = 0.7
AGAIN = 1.2  # before the second serve
CALLED = 0.5  # from the end of a rally to its score
SEEN = 1.1  # the new score, before they walk
HEARD = 1.1  # and longer, when something was decided
TURN = 7  # they change ends, without a rest
PAGE = 7  # of the numbers, in a break
SIT = 2.6  # the way to the bench, and the one from there
THE_END = 9
REACT = 0.16
RETURN = 0.84  # as fast as in a rally, when they have to read a serve first
TALL = 1.2  # times: on the screen they are a little bigger than people, or nobody would see them
REACH = 0.84 * TALL  # from a player to the ball
BENCH = 7.6  # from the middle
LINE = 0.05  # a ball that touches it is in

# The ones that are worth it: seeds that is_good() says yes to. Whatever changes what happens on the
# court needs new ones, and a test says so.
MATCHES = (
  40127, 11182, 10512, 20280, 10269, 10243, 11194, 10998, 30097, 10976, 10432, 10330, 41485, 11003,
)  # fmt: skip

NAMES = 'aces doubles firsts first_in first_won seconds second_won winners unforced ran'.split()


def flight(z0, z1, lasts, part):
  """How high a ball is after this part of a leg. The same as in site/virtual-court.ts."""
  return z0 + (z1 - z0) * part + G / 2 * lasts * lasts * part * (1 - part)


def dist(a, b):
  return math.hypot(a[0] - b[0], a[1] - b[1])


def toward(a, b, most):
  """From a to b, as far as one gets with so many meters."""
  far = dist(a, b)
  part = min(1, most / far) if far else 1
  return a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part


###############################################################################
# One point
###############################################################################
class Point:
  """A point as it is played. legs: of the ball, [when, how long, from x, y, z, to x, y, z]. runs: of
  each, [when, x, y], and they go straight from one to the next. hits: [when, who, how]: 'serve',
  'fore', 'back' or 'miss'. says: [when, the words of an umpire]. signs: [when, what, a number], for
  the corner of the screen."""

  def __init__(self, dice, server, near, is_ad, spots):
    self.dice, self.server, self.near = dice, server, near
    self.legs, self.hits, self.says, self.signs = [], [], [], []
    self.runs = [[[0, *spots[side]]] for side in (0, 1)]
    self.at = WALK
    self.shots = 0
    self.count = collections.Counter()  # (what, whose) of NAMES
    self.fastest = [0, 0]
    self.how = ''
    self.side = 1 if (self.end(server) < 0) != is_ad else -1  # of the court that they serve from
    self.stand()

  def end(self, side):
    """-1 for whoever is at the near end."""
    return -1 if side == self.near else 1

  def ready(self, side):
    """Where they wait for the serve, or serve from."""
    end = self.end(side)
    if side == self.server:
      return self.side * 1.1, end * (BASELINE + 0.35)
    return -self.side * 3.6, end * (BASELINE + 1.1)

  def stand(self):
    for side in (0, 1):
      self.go(side, self.at, self.ready(side))

  def go(self, side, at, spot):
    if at > self.runs[side][-1][0]:
      self.runs[side].append([at, *spot])

  def leg(self, a, b, lasts):
    self.legs.append([self.at, lasts, *a, *b])
    self.at += lasts

  def over_the_net(self, a, b, speed):
    """How long a ball takes from a to where it bounces, if it has to get over the net. A slow one
    goes higher."""
    lasts = dist(a, b) / speed
    part = a[1] / (a[1] - b[1])
    while flight(a[2], b[2], lasts, part) < NET_MIDDLE + 0.18:
      lasts *= 1.04
    return lasts

  def play(self):
    """Who wins it."""
    winner = self.first_or_second()
    self.count[self.how, winner if self.how in ('aces', 'winners') else 1 - winner] += 1
    for side in (0, 1):
      steps = self.runs[side][2:]  # without the walk to their places
      self.count['ran', side] = sum(dist(a[1:], b[1:]) for a, b in itertools.pairwise(steps))
    return winner

  # The serve ##################################################################
  def first_or_second(self):
    server, me = self.server, PLAYERS[self.server]
    self.count['firsts', server] += 1
    while True:
      kind = self.serve(True, me.first)
      if kind == 'let':
        self.says.append([self.at, 'Let. First service.'])
        self.at += AGAIN
        continue
      break
    is_first = kind == 'in'
    if is_first:
      self.count['first_in', server] += 1
    else:
      self.says.append([self.at, 'Fault.'])
      self.at += AGAIN
      self.count['seconds', server] += 1
      if self.serve(False, 0.91) != 'in':
        self.says.append([self.at, 'Fault.'])
        self.signs.append([self.at, 'DOUBLE FAULT', ''])
        self.how = 'doubles'
        return 1 - server
    winner = self.rally()
    if winner == server:
      self.count['first_won' if is_first else 'second_won', server] += 1
    return winner

  def serve(self, is_first, chance):
    """'in', and then the ball has just bounced, 'out', 'net' or 'let'."""
    dice, me, end = self.dice, PLAYERS[self.server], self.end(self.server)
    x, y = self.ready(self.server)
    hand = x - end * me.hand * 0.35 * TALL
    for _tap in range(dice.randint(2, 3) if is_first else 2):
      self.leg((hand, y - end * 0.5, 0.95), (hand, y - end * 0.5, 0), TAP / 2)
      self.leg((hand, y - end * 0.5, 0), (hand, y - end * 0.5, 0.95), TAP / 2)
    hit = (hand, y - end * 0.45, 2.65 * TALL)
    self.leg((hand, y - end * 0.5, 1.2), hit, TOSS)
    kmh = me.serve * dice.uniform(0.91, 1.08) if is_first else me.serve * dice.uniform(0.76, 0.86)
    self.go(self.server, self.at, (x, y))  # not a step before that
    self.hits.append([self.at, self.server, 'serve'])
    self.shots = 1
    # To the corner, to the body, or down the middle.
    wide = dice.choice((0.35, 0.5, 3.0, 3.7, 3.85)) + dice.uniform(-0.15, 0.2)
    spot = [-self.side * wide, -end * dice.uniform(4.9, 6.1), 0]
    luck = dice.random()
    if luck > chance:
      if dice.random() < 0.4:
        self.into_the_net(hit, spot, kmh / 3.6 * 0.8)
        return 'net'
      spot[1] = -end * (SERVICE + dice.uniform(0.15, 0.9))
    elif luck < 0.02 and is_first:
      self.leg(hit, (hand * 0.6, 0, NET_MIDDLE + 0.06), 12 / (kmh / 3.6 * 0.8))
      self.leg((hand * 0.6, 0, NET_MIDDLE + 0.06), (-self.side * 2, -end * 4, 0), 0.75)
      self.roll(0.5)
      return 'let'
    self.leg(hit, spot, self.over_the_net(hit, spot, kmh / 3.6 * 0.8))
    if luck > chance:
      self.roll(0.5)
      return 'out'
    self.signs.append([self.at, '', round(kmh)])
    self.fastest[self.server] = round(kmh)
    return 'in'

  def into_the_net(self, a, b, speed):
    """It stays on this side, whoever it was for."""
    x, side = a[0] + (b[0] - a[0]) * 0.5, math.copysign(1, a[1])
    low = self.dice.uniform(0.35, 0.75)
    self.leg(a, (x, side * 0.08, low), dist(a, (x, 0)) / speed)
    self.leg((x, side * 0.08, low), (x, side * 0.5, 0), 0.34)
    self.leg((x, side * 0.5, 0), (x, side * 1.3, 0), 0.7)

  def roll(self, lasts):
    """After a bounce that nobody follows, it goes on as it came."""
    _when, before, x0, y0, _z0, x1, y1, _z1 = self.legs[-1]
    part = 0.55 * lasts / before
    spot = (x1 + (x1 - x0) * part, y1 + (y1 - y0) * part, 0)
    self.leg((x1, y1, 0), spot, lasts)

  # The rally ##################################################################
  def rally(self):
    """The ball has just bounced in the box. They hit it until one of them can't."""
    hitter, stands = self.server, [list(self.ready(side)) for side in (0, 1)]
    while True:
      other, sent = 1 - hitter, self.legs[-1]
      # Where the other one can hit it, on its way after the bounce.
      bounce, end = sent[5:7], self.end(other)
      deep = abs(bounce[1]) + 2.6 if self.shots > 1 else BASELINE + 0.7
      deep = min(max(deep, abs(bounce[1]) + 2.2), BASELINE + 2.4)
      slope = (bounce[0] - sent[2]) / (bounce[1] - sent[3])
      meet = (bounce[0] + slope * (end * deep - bounce[1]), end * deep)
      lasts = dist(bounce, meet) / (dist(sent[2:4], bounce) / sent[1] * 0.62)
      me = PLAYERS[other]
      right = -end * me.hand  # where their forehand is
      is_fore = (meet[0] - stands[other][0]) * right > -0.25
      body = (meet[0] - (right if is_fore else -right) * REACH, meet[1] + end * 0.15)
      left = sent[1] + lasts - REACT
      fast = me.fast * (RETURN if self.shots == 1 else 1)
      needs = dist(stands[other], body) / (left * fast)
      self.go(other, sent[0] + REACT, stands[other])
      if needs > 1:
        # Out of reach: they stop when they see it.
        self.go(other, sent[0] + REACT + left * 0.9, toward(stands[other], body, left * fast * 0.8))
        self.how = 'aces' if self.shots == 1 else 'winners'
        self.signs.append([self.at + 0.3, 'ACE' if self.shots == 1 else 'WINNER', ''])
        self.roll(0.85)
        self.roll(0.55)
        return hitter
      self.leg((*bounce, 0), (*meet, 0.95), lasts)
      self.go(other, self.at, body)
      self.hits.append([self.at, other, 'fore' if is_fore else 'back'])
      self.shots += 1
      # Meanwhile whoever has just hit it goes back to the middle.
      home = (stands[hitter][0] * 0.12, self.end(hitter) * (BASELINE + 0.7))
      stands[hitter] = list(toward(stands[hitter], home, (sent[1] + lasts) * 4.4))
      self.go(hitter, self.at, stands[hitter])
      stands[other] = list(body)
      hitter = other
      if not self.hit(hitter, meet, needs, stands[1 - hitter]):
        return 1 - hitter

  def hit(self, side, meet, needs, theirs):
    """Whether the ball is in, and then it has just bounced. needs: how much of what they can they
    had to run for it. theirs: where the other one is."""
    dice, me, end = self.dice, PLAYERS[side], self.end(side)
    hit = (*meet, 0.95)
    is_bold = dice.random() < 0.3 + 0.25 * (abs(theirs[0]) > 2) - 0.3 * (needs > 0.75)
    wide = dice.uniform(2.9, 3.95) if is_bold else dice.uniform(0.3, 2.9)
    way = -math.copysign(1, theirs[0]) if dice.random() < 0.7 else math.copysign(1, theirs[0])
    spot = [way * wide, -end * dice.uniform(7.6, 11.3), 0]
    speed = dice.uniform(23, 28) + 3.5 * is_bold - 5 * needs * needs
    if self.shots == 2:
      speed -= 2  # a return
    miss = (0.085 + 0.07 * is_bold + 0.3 * max(0, needs - 0.45)) / me.calm
    if dice.random() >= miss:
      self.leg(hit, spot, self.over_the_net(hit, spot, speed))
      return True
    is_forced = needs > 0.62 or (self.shots == 2 and needs > 0.35)
    self.how = 'forced' if is_forced else 'unforced'
    if dice.random() < 0.45:
      self.into_the_net(hit, spot, speed)
      return False
    far = dice.uniform(LINE, 0.9)
    if is_bold and dice.random() < 0.6:
      spot[0] = way * (SINGLES + 0.08 + far)
    else:
      spot[1] = -end * (BASELINE + 0.08 + far)
    self.leg(hit, spot, self.over_the_net(hit, spot, speed))
    self.says.append([self.at + 0.1, 'Out.'])
    self.roll(0.6)
    return False


###############################################################################
# The whole match
###############################################################################
class Numbers:
  """What there is to count, of the match or of one set of it."""

  def __init__(self):
    self.count, self.fastest, self.longest = collections.Counter(), [0, 0], 0

  def add(self, point):
    self.count.update(point.count)
    self.fastest = [max(pair) for pair in zip(self.fastest, point.fastest)]
    self.longest = max(self.longest, point.shots)

  def of(self, what):
    return [self.count[what, side] for side in (0, 1)]

  def pages(self, score, number=None):
    """{its name: [(what, [mine, theirs], [out of, out of] or None)]}, as live_score.stats(). number:
    of a set, from 0."""
    told = {
      key: (key, values, of)
      for _group, rows in live_score.stats(score, number)
      for key, values, of in rows
    }
    of, points = self.of, [told[key] for key in ('break_won', 'points_won')]
    return {
      'serve': [
        ('aces', of('aces'), None),
        ('doubles', of('doubles'), None),
        ('first_in', of('first_in'), of('firsts')),
        ('first_won', of('first_won'), of('first_in')),
        ('second_won', of('second_won'), of('seconds')),
        ('fastest', self.fastest, None),
      ],
      'rally': [
        ('winners', of('winners'), None),
        ('unforced', of('unforced'), None),
        *points,
        ('ran', [round(one) for one in of('ran')], None),
      ],
    }


def play(seed, look):
  """A match from the first serve to the last ball: [{'kind': 'intro', 'point', 'turn', 'break' or
  'end', 'board': look(score) as the score is then, 'lasts'}]. A point has the legs, the runs and
  the rest of a Point, 'server', 'wins' and 'dead': when its score is on. A break has the 'pages'
  with the numbers, [(a name, its rows, when)], and the last one of a set says so ('set')."""
  dice, score, stamp = random.Random(seed), live_score.Score(), live_score.stamp(START)
  tap = lambda kind, side: score.apply({'kind': kind, 'side': side, 'at': stamp})  # noqa: E731
  server = dice.randrange(2)
  tap(live_score.SERVE, server)
  whole, numbers = Numbers(), Numbers()  # and of this set
  spots = [[-1.6 + 3.2 * side, -9] for side in (0, 1)]
  scenes = [scene('intro', look(score), sum(INTRO), spots, server=server)]
  breaks = 0
  while score.winner is None:
    board, stake = look(score), score.stake()
    is_big = bool(stake and (stake['break'] or stake['set']))
    point = Point(dice, score.serving, score.left, score.ad_court, spots)
    wins = point.play()
    sets, games = len(score.sets), sum(score.games)
    tap(live_score.POINT, wins)
    whole.add(point)
    numbers.add(point)
    dead = point.at + CALLED
    is_game = len(score.sets) > sets or sum(score.games) > games
    lasts = dead + SEEN + HEARD * (is_big or is_game)
    spots = [list(point.runs[side][-1][1:]) for side in (0, 1)]
    scenes.append(
      scene(
        'point', board, lasts, spots, legs=point.legs, runs=point.runs, hits=point.hits,
        says=point.says, signs=point.signs, server=point.server, wins=wins, dead=dead,
        how=point.how, shots=point.shots,
      )
    )  # fmt: skip
    if score.winner is not None:
      break
    is_set = len(score.sets) > sets
    if is_set or (score.turned and score.pause and sum(score.games) > 1):
      # After the first game of a set they only change ends, as on the tour.
      if is_set:
        pages = [('set', []), ('set-stats', numbers.pages(score, sets)['rally'])]
        pages.append(('serve', whole.pages(score)['serve']))
        numbers = Numbers()
      else:
        name = ('serve', 'rally')[breaks % 2]
        pages, breaks = [(name, whole.pages(score)[name])], breaks + 1
      lasts = 2 * SIT + PAGE * len(pages)
      pages = [(name, rows, SIT + PAGE * n) for n, (name, rows) in enumerate(pages)]
      spots, runs = across(score, spots, lasts)
      scenes.append(
        scene('break', look(score), lasts, spots, runs=runs, pages=pages, longest=whole.longest)
      )
    elif score.turned:
      spots, runs = across(score, spots, TURN)
      scenes.append(scene('turn', look(score), TURN, spots, runs=runs))
  # They shake hands at the net, and then there are the numbers of all of it.
  end = [-1 if side == score.left else 1 for side in (0, 1)]
  runs = [[[0, *spots[side]], [3.2, 0.4, end[side] * 0.9]] for side in (0, 1)]
  pages = [('match', [])] + list(whole.pages(score).items())
  pages = [(*page, THE_END + PAGE * n) for n, page in enumerate(pages)]
  lasts = THE_END + PAGE * len(pages)
  spots = [one[-1][1:] for one in runs]
  scenes.append(
    scene('end', look(score), lasts, spots, runs=runs, pages=pages, longest=whole.longest)
  )
  return score, scenes


def scene(kind, board, lasts, spots, **values):
  empty = {
    'legs': [],
    'runs': [[[0, *spot]] for spot in spots],
    'hits': [],
    'says': [],
    'signs': [],
  }
  return dict(empty, kind=kind, board=board, lasts=lasts, **values)


def across(score, spots, lasts):
  """They go around the net, each on a side of its own, and sit down on the way if there is time:
  (where they are then, how they got there)."""
  runs, found = [], []
  for side in (0, 1):
    # score.left is already who is at the near end from here on.
    end, x = (-1 if side == score.left else 1), BENCH - 0.9 * side
    there = [0.8 - 1.6 * side, end * (BASELINE + 0.5)]
    half = (lasts - 2 * SIT) if lasts > 2 * SIT else 0
    sits = lasts / 2 - half / 2
    if half:
      way = [[sits, x, end * 3], [sits + half, x, end * 3]]
    else:
      way = [[lasts * 0.35, x, -end * 2], [lasts * 0.65, x, end * 2]]
    runs.append([[0, *spots[side]], *way, [lasts, *there]])
    found.append(there)
  return found, runs


def is_good(score, scenes):
  """Whether somebody would stay for it."""
  count = score.count
  saved = sum(count['match_chances']) - sum(count['match_taken'])
  return (
    len(score.sets) == live_score.SETS
    and all(min(one['games']) >= 3 for one in score.sets)
    and (saved > 0 or any(one['tiebreak'] for one in score.sets))
    and min(count['broke']) > 0
    and SHORTEST < sum(one['lasts'] for one in scenes) < LONGEST
  )


def of_the_day(day, look):
  """Another one every day, and the same for everybody: (the score, the scenes). day: a number."""
  return play(MATCHES[day % len(MATCHES)], look)
