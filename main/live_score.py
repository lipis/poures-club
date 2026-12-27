"""The live score of a tennis match: the rules, the clocks and the numbers.

A live match keeps one list, what was tapped, and everything else is worked
out here from it: who serves, the points, the games, the sets, the breaks, the
statistics, the chances and what the umpire says. So a wrong tap is taken back
by marking it undone, as in poker.py, and nothing can get out of step. Plain
module: no App Engine imports.

There are two ways to keep the score, and they mix freely:
- point by point, by an umpire in the chair (or by anyone with a hand free),
- game by game, by the two players on their own at the change of ends.

The score goes as on the tour: advantage at deuce, a tie-break to 7 at 6-6, the
serve changes with every game (in a tie-break after the first point and then
every two), and the players change ends after the odd games of a set and every
six points of a tie-break. The first with SETS sets wins. If they want more,
"one more set" makes it best of five, and at one set all they can play a super
tie-break to 10 as the last set.

The breaks are the club's own (Lipis, 2026-12-27): CHANGEOVER at a change of
ends and SET_BREAK after a set. They start by themselves with the tap that
caused them, and the next tap ends them. Between points runs the SERVE_CLOCK of
the tour, only while somebody sits in the chair.

Two sides, 0 and 1, in the order the match was made. Actions: {'n': 1..,
'kind': one of the KINDS, 'side': whose it is, 'at': ISO time in UTC, 'by': who
tapped it, 'undone': True once taken back} and, by kind:
- serve: `side` serves now. The first one starts the match, a later one corrects
  who serves this game. 'left' is who stands on the left of the chair.
- play: the ball is in play, so the serve clock stops and the rally is timed.
- point: `side` won it. 'ace': it was one. 'chair': there was an umpire.
- fault: the serve was out. The second in a row is a double fault, and a point.
- late: the server ran out of time: a warning first, a fault from then on.
- game: `side` won the whole game, whatever its points were.
- ends: the players stand the other way round than the site thinks.
- super: the last set is a super tie-break.
- more: the match was over, and they play one more set.
- fix: the score by hand: 'sets' (the games of every set, the one they play
  last), 'points' and 'server'.
"""

import collections
from datetime import datetime
from datetime import timedelta
import functools

SERVE, PLAY, POINT, FAULT, LATE = 'serve', 'play', 'point', 'fault', 'late'
GAME, ENDS, SUPER, MORE, FIX = 'game', 'ends', 'super', 'more', 'fix'
KINDS = [SERVE, PLAY, POINT, FAULT, LATE, GAME, ENDS, SUPER, MORE, FIX]

CHANGEOVER = 60  # seconds of rest at a change of ends (Lipis, 2026-12-27)
SET_BREAK = 180  # and after a set (Lipis, 2026-12-27)
SERVE_CLOCK = 25  # seconds from a point to the next serve, as on the tour
WARM_UP = 300  # seconds of warm-up before the first serve, as on the tour
SETS = 2  # sets that win a match
MOST_SETS = 3  # and with "one more set"
TIE_BREAK, SUPER_TIE_BREAK = 7, 10
CALLS = ['0', '15', '30', '40']

TIME_FORMAT = '%Y-%m-%dT%H:%M:%S'


def stamp(value):
  return value.strftime(TIME_FORMAT)


def parse(text):
  return datetime.fromisoformat(text)


def other(side):
  return 1 - side


def set_winner(games):
  """The side that has won a set with these games, or None: 6-4, 7-5, 7-6."""
  high, low = max(games), min(games)
  if (high == 6 and low <= 4) or (high == 7 and low in (5, 6)):
    return games.index(high)
  return None


def typed_winner(sets, number, games):
  """set_winner() of a set typed by hand. A super tie-break has the games of none,
  1-0, so it counts only as the one that was played."""
  if number < len(sets) and sets[number]['super'] and sets[number]['games'] == list(games):
    return sets[number]['winner']
  return set_winner(games)


def typed_sets(score, sets):
  """The sets typed by hand without the empty ones after the one they play: the box
  offers them all, in case nobody has counted for a while."""
  won = [0, 0]
  for number, games in enumerate(sets):
    side = typed_winner(score.sets, number, games)
    if side is not None:
      won[side] += 1
    if side is None or won[side] == score.to_win:
      return sets[: number + 1] + [games for games in sets[number + 1 :] if any(games)]
  return sets


def new_count():
  """{what was counted: [side 0's, side 1's]}."""
  return collections.defaultdict(lambda: [0, 0])


###############################################################################
# The match, tap by tap
###############################################################################
class Score:
  """A match after some of its actions. replay() makes them."""

  def __init__(self):
    self.to_win = SETS
    self.started = None  # the first serve
    self.at = None  # the last action
    self.server = None  # who serves this game (a tie-break: who started it)
    self.left = 0  # who plays on the left of the chair
    self.sets = []  # the finished ones: games, tiebreak, winner, seconds
    self.games = [0, 0]
    self.points = [0, 0]
    self.super = False  # this set is a super tie-break
    self.faults = 0  # 1: the second serve is next
    self.winner = None
    self.pause = None  # the break they are in: kind, at, seconds
    self.turned = False  # the ends have just changed
    self.clock_from = None  # when the serve clock started, with somebody in the chair
    self.rally_from = None  # when the ball went in play
    self.event = None  # what the last tap did, for the umpire's voice
    self.book = []  # every game with its points, for "point by point"
    self.line = []  # side 0's chance to win, from the first serve on, tap by tap
    self.trail = []  # and what the score was then
    self.marks = []  # where on that line each set ended
    self.count = new_count()
    self.set_counts = collections.defaultdict(new_count)  # the same for each set
    self.runs = {POINT: [0, 0], GAME: [0, 0]}  # in a row, now
    self.deuces = 0  # in the whole match
    self.longest_rally = 0  # seconds, of the rallies that were timed
    self.set_at = None  # when this set started

  # What the score is now ######################################################
  @property
  def tiebreak(self):
    """The points the tie-break they are in goes to, or 0."""
    if self.super:
      return SUPER_TIE_BREAK
    return TIE_BREAK if self.games == [6, 6] else 0

  @property
  def sets_won(self):
    return [len([one for one in self.sets if one['winner'] == side]) for side in (0, 1)]

  @property
  def serving(self):
    """Who serves the next point."""
    if self.server is None or self.winner is not None:
      return None
    if self.tiebreak and (sum(self.points) + 1) // 2 % 2:
      return other(self.server)
    return self.server

  @property
  def ad_court(self):
    """The next point starts from the left half of the court."""
    return sum(self.points) % 2 == 1

  @property
  def deuce(self):
    """How many times this game has been at deuce; 0 in a tie-break."""
    return 0 if self.tiebreak else max(0, min(self.points) - 2)

  @property
  def by_games(self):
    """The last game came whole and nobody has counted a point since: there are no
    points to show."""
    whole = bool(self.book) and self.book[-1].get('whole', False)
    return whole and not any(self.points) and not self.faults

  @property
  def at_deuce(self):
    return bool(self.deuce) and self.points[0] == self.points[1]

  @property
  def can_super(self):
    """One set all, and the last set hasn't started: it can be a super tie-break."""
    return (
      self.winner is None
      and not self.super
      and self.sets_won == [self.to_win - 1] * 2
      and self.games == self.points == [0, 0]
    )

  @property
  def can_go_on(self):
    return self.winner is not None and self.to_win < MOST_SETS

  def changes(self):
    """How many times they have changed ends, by the score alone."""
    played = [one['games'] for one in self.sets] + [self.games]
    ties = [sum(one['tiebreak']) - 1 for one in self.sets if one['tiebreak']]
    ties += [sum(self.points)] if self.tiebreak else []
    return sum((sum(games) + 1) // 2 for games in played) + sum(points // 6 for points in ties)

  def text(self):
    """'6–4 3–2 40–30', side 0's numbers first."""
    sets = ['%d–%d' % set_result(one, 0) for one in self.sets]
    if self.winner is None:
      sets += [] if self.super else ['%d–%d' % tuple(self.games)]
      sets += ['–'.join(self.shown_points())] if any(self.points) else []
    return ' '.join(sets)

  def shown_points(self):
    """['40', 'Ad'], or the plain points of a tie-break."""
    if self.tiebreak:
      return [str(points) for points in self.points]
    mine, theirs = self.points
    if min(mine, theirs) >= 3 and mine != theirs:
      return ['Ad', '40'] if mine > theirs else ['40', 'Ad']
    return [CALLS[min(points, 3)] for points in (mine, theirs)]

  def stake(self):
    """What the next point can decide: who has the game point, how many of them
    in a row, and if it is a break, a set or a match point. None without one."""
    high, low = max(self.points), min(self.points)
    if self.winner is not None or high == low or high + 1 < (self.tiebreak or 4):
      return None
    side = self.points.index(high)
    games = list(self.games)
    games[side] += 1
    takes_set = bool(self.tiebreak) or set_winner(games) is not None
    return {
      'side': side,
      'count': high - low,
      'break': not self.tiebreak and self.server is not None and side != self.server,
      'set': takes_set,
      'match': takes_set and self.sets_won[side] + 1 == self.to_win,
    }

  def big_point(self):
    """The stake worth telling everybody: (what, side, how many), or None."""
    stake = self.stake()
    for what in ('match', 'set', 'break'):
      if stake and stake[what]:
        return what, stake['side'], stake['count']
    return None

  # What a tap does ############################################################
  def apply(self, action):
    at = parse(action['at'])
    kind = action['kind']
    if self.started is None and kind not in (SERVE, ENDS):
      return
    if kind in (POINT, GAME, FAULT, LATE, MORE):
      # They play again, so the break is over.
      self.pause, self.turned, self.clock_from = None, False, None
    self.at = at
    getattr(self, 'do_' + kind)(action, at)

  def do_serve(self, action, at):
    if self.started is None:
      self.started = self.set_at = at
      self.left = action.get('left', self.left)
      self.event = {'kind': 'start'}
      self.server = action['side']
      return
    # Later on it says who serves the next point, in a tie-break too.
    if self.serving != action['side'] and self.winner is None:
      self.server = other(self.server)
      if self.book and self.book[-1]['winner'] is None:
        self.book[-1]['server'] = self.server
    self.event = {'kind': SERVE}

  def do_play(self, action, at):
    self.clock_from, self.rally_from = None, at

  def do_ends(self, action, at):
    self.left = other(self.left)

  def do_fault(self, action, at):
    if self.winner is not None:
      return
    self.rally_from = None
    self.faults += 1
    if self.faults > 1:
      self.win_point(other(self.serving), at, dict(action, double=True))
    else:
      self.add('faults', self.serving)
      self.event = {'kind': FAULT}

  def do_late(self, action, at):
    if self.winner is not None:
      return
    server = self.serving
    self.add('late', server)
    times = self.count['late'][server]
    if times > 1:
      self.do_fault(action, at)
    if times == 1 or self.event['kind'] == FAULT:
      self.event = {'kind': LATE, 'side': server, 'times': times}

  def do_point(self, action, at):
    if self.winner is None:
      self.win_point(action['side'], at, action)

  def win_point(self, side, at, how):
    server, second = self.serving, self.faults > 0
    ace = bool(how.get('ace')) and side == server
    double = bool(how.get('double'))
    stake = self.stake()
    self.add('points', side)
    self.add('served', server)
    self.add('served_won', server, side == server)
    self.add('second' if second else 'first', server)
    self.add('second_won' if second else 'first_won', server, side == server)
    self.add('aces', server, ace)
    self.add('doubles', server, double)
    for what in ('break', 'set', 'match'):
      if stake and stake[what]:
        self.add(what + '_chances', stake['side'])
        self.add(what + '_taken', stake['side'], stake['side'] == side)
    self.in_a_row(POINT, side)
    if self.rally_from and not double:
      rally = int((at - self.rally_from).total_seconds())
      self.longest_rally = max(self.longest_rally, rally)
    self.rally_from = None

    self.points[side] += 1
    self.faults = 0
    self.deuces += self.at_deuce
    marks = [what for what in ('match', 'set', 'break') if stake and stake[what]]
    self.game_now()['points'].append(
      {
        'side': side,
        'shown': self.shown_points(),
        'ace': ace,
        'double': double,
        'big': marks[0] if marks else None,
        'big_side': stake['side'] if marks else None,
      }
    )
    high, low = max(self.points), min(self.points)
    self.event = {'kind': POINT, 'side': side, 'ace': ace, 'double': double}
    if high >= (self.tiebreak or 4) and high - low >= 2:
      self.win_game(side, at)
    elif self.tiebreak and sum(self.points) % 6 == 0:
      self.left, self.turned = other(self.left), True
    if how.get('chair') and self.winner is None:
      # After a break the clock of the serve starts when the break ends.
      rest = self.pause['seconds'] if self.pause else 0
      self.clock_from = at + timedelta(seconds=rest)

  def do_game(self, action, at):
    if self.winner is None:
      self.win_game(action['side'], at, whole=True)

  def win_game(self, side, at, whole=False):
    tiebreak, points = self.tiebreak, list(self.points)
    game = self.game_now()
    broke = not tiebreak and side != self.server
    if not tiebreak:
      self.add('service_games', self.server)
      self.add('held', self.server, not broke)
      self.add('broke', side, broke)
    self.in_a_row(GAME, side)
    self.games[side] += 1
    game.update(winner=side, broke=broke, whole=whole, games=list(self.games), end=at)
    self.points, self.faults, self.rally_from = [0, 0], 0, None
    self.server = other(self.server)
    turn = sum(self.games) % 2 == 1
    if tiebreak or set_winner(self.games) is not None:
      played = None if whole or not tiebreak else points
      self.win_set(side, at, played)
    else:
      self.event = {'kind': GAME, 'side': side, 'broke': broke}
      if turn:
        self.pause = {'kind': ENDS, 'at': at, 'seconds': CHANGEOVER}
    if turn and self.winner is None:
      self.left, self.turned = other(self.left), True

  def win_set(self, side, at, tiebreak=None):
    self.sets.append(
      {
        'games': self.games,
        'tiebreak': tiebreak,
        'super': self.super,
        'winner': side,
        'seconds': int((at - self.set_at).total_seconds()),
      }
    )
    self.set_at = at
    self.games, self.points, self.super = [0, 0], [0, 0], False
    if self.sets_won[side] == self.to_win:
      self.winner, self.pause = side, None
      self.event = {'kind': 'match', 'side': side}
    else:
      self.pause = {'kind': 'set', 'at': at, 'seconds': SET_BREAK}
      self.event = {'kind': 'set', 'side': side}

  def do_super(self, action, at):
    if self.can_super:
      self.super = True
      self.event = {'kind': SUPER}

  def do_more(self, action, at):
    if self.can_go_on:
      self.to_win += 1
      self.winner = None
      if sum(self.sets[-1]['games']) % 2:
        self.left, self.turned = other(self.left), True
      self.pause = {'kind': 'set', 'at': at, 'seconds': SET_BREAK}
      self.event = {'kind': MORE}

  def do_fix(self, action, at):
    """The score as somebody typed it. The numbers so far stay as they are."""
    old, changes = self.sets, self.changes()
    self.sets, self.winner = [], None
    self.games, self.points, self.faults = [0, 0], [0, 0], 0
    for number, games in enumerate(action['sets']):
      side = typed_winner(old, number, games)
      if side is None:
        self.games = list(games)
        break
      same = number < len(old) and old[number]['games'] == games
      self.sets.append(
        old[number]
        if same
        else {
          'games': list(games),
          'tiebreak': None,
          'super': False,
          'winner': side,
          'seconds': old[number]['seconds'] if number < len(old) else 0,
        }
      )
      if self.sets_won[side] == self.to_win:
        self.winner = side
        break
    if any(self.games):
      self.super = False  # they play a whole set after all
    if self.winner is None:
      self.points = list(action.get('points') or [0, 0])
      if self.serving != action['server']:
        self.server = other(self.server)
    if (self.changes() - changes) % 2:
      self.left = other(self.left)
    if self.book and self.book[-1]['winner'] is None:
      self.book.pop()
    self.runs = {POINT: [0, 0], GAME: [0, 0]}
    self.event = {'kind': FIX}

  # Keeping count ##############################################################
  def add(self, what, side, by=1):
    for count in (self.count, self.set_counts[len(self.sets)]):
      count[what][side] += by

  def in_a_row(self, kind, side):
    self.runs[kind][side] += 1
    self.runs[kind][other(side)] = 0
    best = self.count['row_' + kind]
    best[side] = max(best[side], self.runs[kind][side])

  def game_now(self):
    """The game they are in, as the book keeps it."""
    if not self.book or self.book[-1]['winner'] is not None:
      self.book.append(
        {
          'set': len(self.sets),
          'server': self.server,
          'tiebreak': self.tiebreak,
          'points': [],
          'winner': None,
          'start': self.book[-1]['end'] if self.book else self.started,
        }
      )
    return self.book[-1]


def live_actions(actions, now=None):
  """The actions that count: not taken back, and not of the future."""
  until = stamp(now) if now else None
  return [
    action
    for action in actions or []
    if not action.get('undone') and (until is None or action['at'] <= until)
  ]


def replay(actions, now=None, chance=None):
  """The match after its actions. With `chance`, side 0's chance to win a set,
  its line of chances is worked out too."""
  score = Score()
  point = point_chance(chance) if chance else None
  for action in live_actions(actions, now):
    sets = len(score.sets)
    score.apply(action)
    if point and score.started and (action['kind'] not in (PLAY, ENDS, SERVE) or not score.line):
      score.line.append(win_chance(score, point))
      score.trail.append(score.text())
      if len(score.sets) > sets:
        score.marks.append(len(score.line) - 1)
      if score.book and score.book[-1]['winner'] is not None:
        score.book[-1]['chance'] = score.line[-1]
  return score


def check(score, kind, action):
  """Why this tap can't count now, or None. The words are in control/live.py."""
  if kind == SERVE:
    return None if action.get('side') in (0, 1) else 'side'
  if score.started is None and kind != ENDS:
    return 'not-started'
  if kind in (POINT, GAME) and action.get('side') not in (0, 1):
    return 'side'
  if kind == SUPER:
    return None if score.can_super else 'no-super'
  if kind == MORE:
    return None if score.can_go_on else 'no-more'
  if score.winner is not None and kind != ENDS:
    return 'over'
  return check_fix(score, action) if kind == FIX else None


def check_fix(score, action):
  sets, to_win = action.get('sets') or [], score.to_win
  if not 1 <= len(sets) <= to_win * 2 - 1 or action.get('server') not in (0, 1):
    return 'score'
  won = [0, 0]
  for number, games in enumerate(sets):
    side = typed_winner(score.sets, number, games)
    if side is None:
      # Only the last one can be unfinished, and no set gets past 6-6.
      if number < len(sets) - 1 or max(games) > 6 or min(games) < 0:
        return 'score'
      break
    won[side] += 1
    if won[side] == to_win and number < len(sets) - 1:
      return 'score'
  points = action.get('points') or [0, 0]
  high, low = max(points), min(points)
  is_super = score.super and not any(sets[-1])
  tiebreak = SUPER_TIE_BREAK if is_super else TIE_BREAK if list(sets[-1]) == [6, 6] else 0
  won_it = high >= tiebreak and high - low > 1 if tiebreak else high > 4 or (high == 4 and low != 3)
  return 'score' if low < 0 or won_it else None


def undo(actions):
  """Takes back the last tap that changed the score. True if there was one."""
  for action in reversed(actions):
    if action.get('undone'):
      continue
    action['undone'] = True
    if action['kind'] != PLAY:
      return True
  return False


###############################################################################
# The clocks
###############################################################################
def seconds_played(score, now, ended=None):
  if not score.started:
    return 0
  return max(0, int(((ended or now) - score.started).total_seconds()))


def break_left(score, now):
  """Seconds left of the break they are in; 0 when it's over, None without one."""
  if not score.pause:
    return None
  end = score.pause['at'] + timedelta(seconds=score.pause['seconds'])
  return max(0, int((end - now).total_seconds()))


###############################################################################
# The chances
#
# Every point is taken to be as likely as the one before, whoever serves: in a
# club the serve isn't the weapon it is on the tour. The chance of a point is
# the one that makes a whole set come out as the Elo of the two says.
###############################################################################
@functools.lru_cache(maxsize=4096)
def race_chance(p, mine, theirs, to):
  """The chance to win a game (to 4) or a tie-break (to 7 or 10), two clear."""
  if min(mine, theirs) >= to - 1:
    deuce = p * p / (p * p + (1 - p) * (1 - p))
    return {0: deuce, 1: p + (1 - p) * deuce, -1: p * deuce}.get(
      mine - theirs, float(mine > theirs)
    )
  if max(mine, theirs) >= to:
    return float(mine > theirs)
  won = race_chance(p, mine + 1, theirs, to)
  return p * won + (1 - p) * race_chance(p, mine, theirs + 1, to)


@functools.lru_cache(maxsize=4096)
def games_chance(p, mine, theirs):
  """The chance to win a set from these games, with a new game about to start."""
  winner = set_winner([mine, theirs])
  if winner is not None:
    return float(winner == 0)
  if mine == theirs == 6:
    return race_chance(p, 0, 0, TIE_BREAK)
  game = race_chance(p, 0, 0, 4)
  won = games_chance(p, mine + 1, theirs)
  return game * won + (1 - game) * games_chance(p, mine, theirs + 1)


@functools.lru_cache(maxsize=512)
def sets_chance(a_set, mine, theirs, to_win):
  if to_win in (mine, theirs):
    return float(mine == to_win)
  won = sets_chance(a_set, mine + 1, theirs, to_win)
  return a_set * won + (1 - a_set) * sets_chance(a_set, mine, theirs + 1, to_win)


@functools.lru_cache(maxsize=512)
def point_chance(set_chance):
  """The chance of one point behind a chance to win a set."""
  low, high = 0.2, 0.8
  for _step in range(30):
    middle = (low + high) / 2
    if games_chance(middle, 0, 0) < set_chance:
      low = middle
    else:
      high = middle
  return round((low + high) / 2, 5)


def win_chance(score, point):
  """Side 0's chance to win the match from here."""
  if score.winner is not None:
    return float(score.winner == 0)
  mine, theirs = score.points
  if score.super:
    this_set = race_chance(point, mine, theirs, SUPER_TIE_BREAK)
  elif score.tiebreak:
    this_set = race_chance(point, mine, theirs, TIE_BREAK)
  else:
    game = race_chance(point, mine, theirs, 4)
    a, b = score.games
    this_set = game * games_chance(point, a + 1, b) + (1 - game) * games_chance(point, a, b + 1)
  a_set = games_chance(point, 0, 0)
  won, lost = score.sets_won
  return this_set * sets_chance(a_set, won + 1, lost, score.to_win) + (1 - this_set) * sets_chance(
    a_set, won, lost + 1, score.to_win
  )


###############################################################################
# The numbers
###############################################################################
def stats(score, number=None):
  """The numbers of the match, or of its set with this number (from 0), group by
  group, the way the tour lists them: [(group, [(key, [mine, theirs], [out of, out
  of] or None)])]. Only what was really kept: nothing about the serve until somebody
  has called a fault or an ace, and nothing about points in a match kept game by
  game."""
  whole = number is None
  count = score.count if whole else score.set_counts[number]
  serve_kept = any(sum(score.count[what]) for what in ('faults', 'aces', 'doubles'))
  serve, back, points = [], [], []
  served, served_won = count['served'], count['served_won']
  if any(served):
    if serve_kept:
      serve += [
        ('aces', count['aces'], None),
        ('doubles', count['doubles'], None),
        ('first_in', count['first'], served),
        ('first_won', count['first_won'], count['first']),
        ('second_won', count['second_won'], count['second']),
      ]
    chances, taken = count['break_chances'], count['break_taken']
    faced = chances[::-1]
    serve.append(('break_saved', [faced[side] - taken[other(side)] for side in (0, 1)], faced))
    back = [
      ('return_won', [served[other(s)] - served_won[other(s)] for s in (0, 1)], served[::-1]),
      ('break_won', taken, chances),
    ]
    points = [
      ('points_won', count['points'], [sum(count['points'])] * 2),
      ('serve_won', served_won, served),
    ]
    for what in ('set', 'match'):
      if any(count[what + '_chances']):
        points.append((what + '_points', count[what + '_taken'], count[what + '_chances']))
    if whole:
      points.append(('row_points', count['row_point'], None))
  if any(count['service_games']):
    serve.append(('held', count['held'], count['service_games']))
    points.append(('games_won', games_won(score, number), None))
    if whole:
      points.append(('row_games', count['row_game'], None))
  groups = [('serve', serve), ('return', back), ('points', points)]
  return [(group, rows) for group, rows in groups if rows]


def games_won(score, number=None):
  played = [[0, 0] if one['super'] else one['games'] for one in score.sets] + [score.games]
  if number is not None:
    return played[number]
  return [sum(games[side] for games in played) for side in (0, 1)]


def longest_game(score):
  """The game with the most points, once there was one with a deuce, or None."""
  games = [game for game in score.book if not game['tiebreak'] and len(game['points']) > 7]
  return max(games, key=lambda game: len(game['points'])) if games else None


def tie_breaks(score):
  """Every tie-break point by point: [(set number from 0, [who won each point], its
  score)], the one they are in too."""
  return [
    (game['set'], [point['side'] for point in game['points']], tie_break_score(game))
    for game in score.book
    if game['tiebreak'] and game['points']
  ]


def tie_break_score(game):
  won = [point['side'] for point in game['points']]
  return [won.count(0), won.count(1)]


###############################################################################
# What the umpire says
#
# In English for everybody, as on the tour. The server's points come first, and
# in a tie-break the leader's.
###############################################################################
SPOKEN = ['love', 'fifteen', 'thirty', 'forty']
NUMBERS = 'zero one two three four five six seven eight nine ten eleven twelve'.split()
ORDINALS = ['first', 'second', 'third', 'fourth', 'fifth']


def spoken(number):
  return NUMBERS[number] if number < len(NUMBERS) else str(number)


def call(score, names):
  """The umpire's words for the last tap, '' when there is nothing to say."""
  event = score.event or {}
  kind, side = event.get('kind'), event.get('side')
  if kind == 'start':
    return '%s set. %s to serve. Play.' % (ORDINALS[0].capitalize(), names[score.serving])
  if kind == FAULT:
    return 'Fault.'
  if kind == LATE:
    end = 'Warning' if event['times'] == 1 else 'Fault'
    return 'Time violation. %s, %s.' % (end, names[side])
  if kind == POINT:
    before = 'Double fault. ' if event.get('double') else ''
    return before + call_points(score, names)
  if kind == GAME:
    return 'Game, %s. %s' % (names[side], call_games(score, names))
  if kind == 'set':
    return call_set(score, names)
  if kind == 'match':
    return 'Game, set and match, %s. %s.' % (names[side], ', '.join(call_result(score, side)))
  if kind == SUPER:
    return 'Super tie-break. %s to serve.' % names[score.serving]
  if kind == MORE:
    number = ORDINALS[min(len(score.sets), 4)]
    return '%s set. %s to serve.' % (number.capitalize(), names[score.serving])
  return ''


def call_points(score, names):
  mine, theirs = score.points
  if score.tiebreak:
    if mine == theirs:
      return '%s all.' % spoken(mine).capitalize()
    leader = 0 if mine > theirs else 1
    high, low = max(mine, theirs), min(mine, theirs)
    return '%s–%s, %s.' % (spoken(high).capitalize(), spoken(low), names[leader])
  if min(mine, theirs) >= 3:
    if mine == theirs:
      return 'Deuce.'
    return 'Advantage, %s.' % names[0 if mine > theirs else 1]
  first = score.points[score.serving]
  second = score.points[other(score.serving)]
  if first == second:
    return '%s all.' % SPOKEN[first].capitalize()
  return '%s–%s.' % (SPOKEN[first].capitalize(), SPOKEN[second])


def call_games(score, names):
  mine, theirs = score.games
  number = ORDINALS[min(len(score.sets), 4)]
  if score.tiebreak:
    return 'Six games all. Tie-break.'
  if mine == theirs:
    games = 'game' if mine == 1 else 'games'
    return '%s %s all, %s set.' % (spoken(mine).capitalize(), games, number)
  leader = 0 if mine > theirs else 1
  high, low = max(mine, theirs), min(mine, theirs)
  games = 'game' if high == 1 else 'games'
  low = 'love' if not low else spoken(low)
  return '%s leads, %s %s to %s, %s set.' % (names[leader], spoken(high), games, low, number)


def call_set(score, names):
  last = score.sets[-1]
  side = last['winner']
  high, low = last['games'][side], last['games'][other(side)]
  text = 'Game and %s set, %s, %s games to %s.' % (
    ORDINALS[len(score.sets) - 1],
    names[side],
    spoken(high),
    spoken(low) if low else 'love',
  )
  won = score.sets_won
  if won[0] == won[1]:
    text += ' %s all.' % ('One set' if won[0] == 1 else '%s sets' % spoken(won[0]).capitalize())
  return text


def call_result(score, side):
  """The sets as the umpire reads them, the winner's games first."""
  return ['%d–%d' % set_result(one, side) for one in score.sets]


def set_result(one, side):
  """The two numbers of a set, `side` first; a super tie-break shows its points."""
  numbers = one['tiebreak'] if one['super'] and one['tiebreak'] else one['games']
  return numbers[side], numbers[other(side)]
