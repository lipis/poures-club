"""The live score of a tennis match: the rules, the clocks and the numbers.

A live match keeps one list, what was tapped, and everything else is worked
out here from it: who serves, the points, the games, the sets, the breaks, the
statistics, the chances and what the umpire says. So a wrong tap is taken back
by marking it undone, as in poker.py, and nothing can get out of step. Plain
module: no App Engine imports.

There are three ways to keep the score, and they mix freely, at any moment of it
(Lipis, 2026-12-27):
- point by point, by an umpire in the chair or by anyone with a hand free,
- game by game, by the two players on their own at the change of ends,
- set by set, by whoever has no time for more.
Each of them only says who won it, in the order they were played. How they won it
is nobody's business: there is no first and second serve here, and no aces.

The score goes as on the tour: advantage at deuce, a tie-break to 7 at 6-6, the
serve changes with every game (in a tie-break after the first point and then
every two), and the players change ends after the odd games of a set and every
six points of a tie-break. The first with SETS sets wins. If they want more,
"one more set" makes it best of five, and at one set all they can play a super
tie-break to 10 as the last set.

The breaks are the club's own (Lipis, 2026-12-27): CHANGEOVER at a change of
ends and SET_BREAK after a set. They start by themselves with the tap that
caused them, and the next tap ends them.

Two sides, 0 and 1, in the order the match was made. Actions: {'n': 1..,
'kind': one of the KINDS, 'side': whose it is, 'at': ISO time in UTC, 'by': who
tapped it, 'chair': True if it was the umpire, 'undone': True once taken back, 'back':
who took it back and when, 'gone': True if something else took its place} and, by kind:
- serve: `side` serves now. The first one starts the match, a later one corrects
  who serves this game. 'left' is who stands on the left of the chair.
- point: `side` won it.
- game: `side` won the whole game, whatever its points were.
- set: `side` won the whole set, with these 'games'. It can be the first tap of a
  match, and then nobody knows who serves until somebody says so, nor for how long
  they had been playing.
- ends: the players stand the other way round than the site thinks.
- super: the last set is a super tie-break.
- more: the match was over, and they play one more set.
- fix: the score by hand: 'sets' (the games of every set, the one they play
  last) and, when somebody counts them, 'points' and 'server'. It can be the first
  tap too, of a match that was on before anybody opened it here.
- had: the 'sets' that each has won by now, out of a match that somebody wrote down by hand
  (live_store.py). Nobody knows the games of the ones that weren't counted here. 'on': and
  they still play, so nobody has won it yet, however many they are. The one that a match began
  with has its 'surface' too.
The matches of the first evening have three more, from when the serve counted too:
see do_fault().

Anybody who knows how to can count along with whoever is counting (Lipis, 2026-12-28).
Two people who saw the same ball say so one after the other, and it counts once:
already().
"""

import collections
from datetime import datetime
from datetime import timedelta
import functools

SERVE, POINT, GAME, SET = 'serve', 'point', 'game', 'set'
ENDS, SUPER, MORE, FIX = 'ends', 'super', 'more', 'fix'
KINDS = [SERVE, POINT, GAME, SET, ENDS, SUPER, MORE, FIX]
HAD = 'had'  # no button says it

CHANGEOVER = 60  # seconds of rest at a change of ends (Lipis, 2026-12-27)
SET_BREAK = 180  # and after a set (Lipis, 2026-12-27)
WARM_UP = 300  # seconds of warm-up before the first serve, as on the tour
SETS = 2  # sets that win a match
MOST_SETS = 3  # and with "one more set"
TIE_BREAK, SUPER_TIE_BREAK = 7, 10
CALLS = ['0', '15', '30', '40']
# The ways a set can end, the winner's games first.
RESULTS = [(6, 0), (6, 1), (6, 2), (6, 3), (6, 4), (7, 5), (7, 6)]
GAME_LASTS = 60  # seconds at least: a set typed quicker than that was over long before
# Nobody plays another point, game or set in so few seconds. A bit too long costs somebody
# one more tap, and a bit too short a wrong score.
SAME = {POINT: 15, GAME: 75, SET: 300}

TIME_FORMAT = '%Y-%m-%dT%H:%M:%S'

# What somebody else has just said, so a tap that says it again doesn't count: `by` and
# `side` as in an action, and `kind`, or UNDO.
Already = collections.namedtuple('Already', 'by kind side')
UNDO, REDO = 'undo', 'redo'
NOBODY = -1  # see shown_sets()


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
  """set_winner() of a set typed by hand. A super tie-break has the games of none, 1-0, and
  so has a set that nobody counted, so it counts only as the one that was played."""
  one = sets[number] if number < len(sets) else None
  if one and (one['super'] or one['bare']) and one['games'] == list(games):
    return one['winner']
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


def points_text(points, tiebreak):
  """['40', 'Ad'], or the plain points of a tie-break."""
  mine, theirs = points
  if tiebreak:
    return [str(mine), str(theirs)]
  if min(mine, theirs) >= 3 and mine != theirs:
    return ['Ad', '40'] if mine > theirs else ['40', 'Ad']
  return [CALLS[min(points, 3)] for points in (mine, theirs)]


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
    self.started = None  # the first serve, or the end of the first set
    self.timed = True  # and it says when they really started
    self.at = None  # the last action
    self.by = None  # what they count: every POINT, GAME or SET, as the last tap did
    self.server = None  # who serves this game (a tie-break: who started it)
    self.left = 0  # who plays on the left of the chair
    # The finished ones: games, tiebreak, super, winner, seconds, and bare when nobody knows
    # its games (do_had()).
    self.sets = []
    self.games = [0, 0]
    self.points = [0, 0]
    self.super = False  # this set is a super tie-break
    self.winner = None
    self.pause = None  # the break they are in: kind, at, seconds
    self.turned = False  # the ends have just changed
    self.event = None  # what the last tap did, for what the umpire says
    self.book = []  # every game with its points, for "point by point"
    self.line = []  # side 0's chance to win, from the first serve on, tap by tap
    self.trail = []  # and what the score was then
    self.marks = []  # where on that line each set began: (the step, its number)
    self.count = new_count()
    self.set_counts = collections.defaultdict(new_count)  # the same for each set
    self.runs = {POINT: [0, 0], GAME: [0, 0]}  # in a row, now
    self.deuces = 0  # in the whole match
    self.set_at = None  # when this set started
    self.faults, self.lates = 0, [0, 0]  # see do_fault()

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
    """Who serves the next point, or None when nobody has said."""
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
  def has_points(self):
    """Somebody counts the points, or can still start to. Else there are none to show."""
    return self.by in (None, POINT)

  @property
  def has_games(self):
    """The same for the games of the set they play."""
    return self.by != SET or any(self.games)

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

  def all_games(self):
    """How many games they have played, a tie-break is one too."""
    return sum(sum(games_of(one)) for one in self.sets) + sum(self.games)

  def changes(self):
    """How many times they have changed ends, by the score alone."""
    played = [games_of(one) for one in self.sets] + [self.games]
    ties = [sum(one['tiebreak']) - 1 for one in self.sets if one['tiebreak']]
    ties += [sum(self.points)] if self.tiebreak else []
    count = sum((sum(games) + 1) // 2 for games in played) + sum(points // 6 for points in ties)
    # Nobody walks to the other side once it is over.
    return count - (self.winner is not None and sum(games_of(self.sets[-1])) % 2)

  def text(self):
    """'6–4 3–2 40–30', side 0's numbers first."""
    sets = ['%d–%d' % tuple(numbers) for numbers, _one, _side in shown_sets(self)]
    if self.winner is None:
      sets += ['%d–%d' % tuple(self.games)] if self.has_games and not self.super else []
      sets += ['–'.join(self.shown_points())] if any(self.points) else []
    return ' '.join(sets)

  def shown_points(self):
    return points_text(self.points, self.tiebreak)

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
    if self.started is None and kind not in (SERVE, SET, ENDS, FIX, HAD):
      return
    if kind in (POINT, GAME, SET, MORE):
      # They play again, so the break is over.
      self.pause, self.turned = None, False
    self.at = at
    getattr(self, 'do_' + kind)(action, at)

  def do_serve(self, action, at):
    if self.started is None:
      self.started = self.set_at = at
      self.left = action.get('left', self.left)
      self.event = {'kind': 'start'}
    else:
      self.event = {'kind': SERVE}
    self.put_server(action['side'])

  def put_server(self, side):
    """`side` serves the next point, in a tie-break too."""
    if self.winner is not None:
      return
    if self.server is None:
      self.server = side
    if self.serving != side:
      self.server = other(self.server)
    if self.book and self.book[-1]['winner'] is None:
      self.book[-1]['server'] = self.server

  def do_ends(self, action, at):
    self.left = other(self.left)
    # What the umpire said last still stands, and it isn't news any more.
    self.event = dict(self.event or {}, old=True)

  def do_point(self, action, at):
    if self.winner is None and self.server is not None:
      self.win_point(action['side'], at)

  def win_point(self, side, at):
    server, stake = self.serving, self.stake()
    self.by = POINT
    self.add('points', side)
    self.add('served', server)
    self.add('served_won', server, side == server)
    for what in ('break', 'set', 'match'):
      if stake and stake[what]:
        self.add(what + '_chances', stake['side'])
        self.add(what + '_taken', stake['side'], stake['side'] == side)
    self.in_a_row(POINT, side)

    self.points[side] += 1
    self.faults = 0
    self.deuces += self.at_deuce
    marks = [what for what in ('match', 'set', 'break') if stake and stake[what]]
    self.game_now()['points'].append(
      {
        'side': side,
        'shown': self.shown_points(),
        'big': marks[0] if marks else None,
        'big_side': stake['side'] if marks else None,
      }
    )
    high, low = max(self.points), min(self.points)
    self.event = {'kind': POINT, 'side': side}
    if high >= (self.tiebreak or 4) and high - low >= 2:
      self.win_game(side, at)
    elif self.tiebreak and sum(self.points) % 6 == 0:
      self.left, self.turned = other(self.left), True

  def do_game(self, action, at):
    if self.winner is None and self.server is not None:
      self.by = GAME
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
    self.points, self.faults = [0, 0], 0
    self.server = other(self.server)
    turn = sum(self.games) % 2 == 1
    if tiebreak or set_winner(self.games) is not None:
      played = None if whole or not tiebreak else points
      self.win_set(side, at, played)
    else:
      self.event = {'kind': GAME, 'side': side, 'broke': broke}
      if turn:
        self.pause = {'kind': ENDS, 'at': at, 'seconds': CHANGEOVER}
    # One of them didn't win a point of it, and the voice has a word for that (Lipis,
    # 2026-12-30).
    self.event['mash'] = not whole and min(points) == 0
    if turn and self.winner is None:
      self.left, self.turned = other(self.left), True

  def do_set(self, action, at):
    """The whole of it in one tap. What was counted of it before stays in the numbers."""
    if self.winner is not None:
      return
    if self.started is None:
      self.started = self.set_at = at
      self.timed = False
    changes, played = self.changes(), self.all_games()
    self.by, self.games = SET, list(action['games'])
    self.leave_game()
    if self.server is not None and (self.all_games() - played) % 2:
      self.server = other(self.server)
    is_odd = sum(self.games) % 2 == 1
    self.win_set(action['side'], at)
    lasted = self.sets[-1]
    if lasted['seconds'] < GAME_LASTS * sum(lasted['games']):
      lasted['seconds'] = 0
    if (self.changes() - changes) % 2:
      self.left = other(self.left)
    self.turned = is_odd and self.winner is None

  def win_set(self, side, at, tiebreak=None):
    self.sets.append(
      {
        'games': self.games,
        'tiebreak': tiebreak,
        'super': self.super,
        'bare': False,
        'winner': side,
        'seconds': int((at - self.set_at).total_seconds()),  # 0: nobody knows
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
      if sum(games_of(self.sets[-1])) % 2:
        self.left, self.turned = other(self.left), True
      self.pause = {'kind': 'set', 'at': at, 'seconds': SET_BREAK}
      self.event = {'kind': MORE}

  def do_fix(self, action, at):
    """The score as somebody typed it. The numbers so far stay as they are."""
    if self.started is None:
      self.started = self.set_at = at
      # They had been playing for a while, and nobody knows since when.
      self.timed = not any(map(any, [*action['sets'], action.get('points') or []]))
    old, changes, played = self.sets, self.changes(), self.all_games()
    self.sets, self.winner = [], None
    self.games = [0, 0]
    self.leave_game()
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
          'bare': False,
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
      self.by = POINT if any(self.points) else self.by
    else:
      self.pause = None
    if action.get('server') is not None:
      self.put_server(action['server'])
    elif self.server is not None and (self.all_games() - played) % 2:
      self.server = other(self.server)
    if (self.changes() - changes) % 2:
      self.left = other(self.left)
    if self.all_games() != played:
      # They have played since the break they were in.
      self.pause, self.turned = None, False
    self.event = {'kind': FIX} if self.winner is None else {'kind': 'match', 'side': self.winner}

  def do_had(self, action, at):
    """By now each of them has so many sets, says somebody who wrote the match down by hand.
    The ones that nobody has counted here go in without their games, and the set that they
    were in is one of them. With 'on' they play at least one more."""
    if self.started is None:
      self.started = self.set_at = at
      self.timed = False
    sets = action['sets']
    if any(won > many for many, won in zip(sets, self.sets_won)):
      self.sets = []  # one of them was counted for the wrong player
    missing = [max(0, many - won) for many, won in zip(sets, self.sets_won)]
    if any(missing):
      self.leave_game()
      self.games, self.super = [0, 0], False
      self.pause, self.turned = None, False
      self.set_at = at
    # Whoever is ahead took the last one.
    ahead = 0 if sets[0] > sets[1] else 1
    for side in (other(ahead), ahead):
      for _set in range(missing[side]):
        self.sets.append(
          {
            'games': [int(side == 0), int(side == 1)],
            'tiebreak': None,
            'super': False,
            'bare': True,
            'winner': side,
            'seconds': 0,
          }
        )
    high, low = max(self.sets_won), min(self.sets_won)
    self.to_win = max(self.to_win, high + 1 if action.get('on') else high, low + 1)
    self.winner = ahead if self.sets_won[ahead] == self.to_win else None
    self.event = {'kind': FIX} if self.winner is None else {'kind': 'match', 'side': self.winner}

  def leave_game(self):
    """Nobody will say how the game they are in ended."""
    self.points, self.faults = [0, 0], 0
    if self.book and self.book[-1]['winner'] is None:
      self.book.pop()
    self.runs = {POINT: [0, 0], GAME: [0, 0]}

  # The serve counted too on the first evening, and the matches of it have these taps. Two
  # faults are still a point, and so is running out of time once too often.
  def do_fault(self, action, at):
    if self.winner is None:
      self.faults += 1
      if self.faults > 1:
        self.win_point(other(self.serving), at)

  def do_late(self, action, at):
    if self.winner is None:
      self.lates[self.serving] += 1
      if self.lates[self.serving] > 1:
        self.do_fault(action, at)

  def do_play(self, action, at):
    """The ball was in play."""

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
    if point and score.started and (not score.line or score.trail[-1] != score.text()):
      score.line.append(win_chance(score, point))
      score.trail.append(score.text())
      if len(score.sets) > sets:
        score.marks.append((len(score.line) - 1, len(score.sets) + 1))
      if score.book and score.book[-1]['winner'] is not None:
        score.book[-1].setdefault('chance', score.line[-1])
  return score


def results(score, side):
  """How `side` can still win the set they play: its games, side 0's first. A super
  tie-break is only won."""
  found = [(1, 0)] if score.super else RESULTS
  found = [list(one if side == 0 else one[::-1]) for one in found]
  return [one for one in found if one[0] >= score.games[0] and one[1] >= score.games[1]]


def check(score, kind, action):
  """Why this tap can't count now, or None. The words are in control/live.py."""
  side = action.get('side')
  if kind in (SERVE, POINT, GAME, SET) and side not in (0, 1):
    return 'side'
  if kind == ENDS:
    return None
  if kind not in (SERVE, SET, FIX) and score.started is None:
    return 'not-started'
  if kind == MORE:
    return None if score.can_go_on else 'no-more'
  if kind == FIX:
    return check_fix(score, action)
  if score.winner is not None:
    return 'over'
  if kind == SUPER:
    return None if score.can_super else 'no-super'
  if kind == SET:
    return None if action.get('games') in results(score, side) else 'score'
  if kind in (POINT, GAME) and score.server is None:
    return 'not-started'
  return None


def check_fix(score, action):
  sets, to_win = action.get('sets') or [], score.to_win
  if not 1 <= len(sets) <= to_win * 2 - 1 or action.get('server') not in (0, 1, None):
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
  if any(points) and score.server is None and action.get('server') is None:
    return 'score'
  high, low = max(points), min(points)
  is_super = score.super and not any(sets[-1])
  tiebreak = SUPER_TIE_BREAK if is_super else TIE_BREAK if list(sets[-1]) == [6, 6] else 0
  won_it = high >= tiebreak and high - low > 1 if tiebreak else high > 4 or (high == 4 and low != 3)
  return 'score' if low < 0 or won_it else None


def already(actions, kind, by, now):
  """What somebody other than `by` has just said, when this tap would say it again: they
  both saw the same ball. A point is the same as whatever was tapped a moment ago, and a
  whole game or set as the last one that ended, however it was counted. None when this is
  news. The score by hand always is: it says how they stand."""

  def is_same(who, at, kind):
    waited = (now - parse(at)).total_seconds()
    return who and who != by and waited < SAME[kind]

  if kind == UNDO:
    for action in actions:
      who, at = action.get('back') or (None, None)
      if who and is_same(who, at, POINT):
        return Already(who, UNDO, None)
    return None
  taps = live_actions(actions)
  if kind in (FIX, REDO) or not taps:
    return None
  if kind in (GAME, SET):
    ended = last_end(taps, kind)
    if ended and is_same(ended.get('by'), ended['at'], kind):
      return Already(ended['by'], kind if 'side' in ended else ended['kind'], ended.get('side'))
  last = taps[-1]
  if is_same(last.get('by'), last['at'], POINT):
    return Already(last['by'], last['kind'], last.get('side'))
  return None


def last_end(taps, kind):
  """The tap that ended the last game, or the last set."""
  score, before, found = Score(), 0, None
  for tap in taps:
    score.apply(tap)
    count = len(score.sets) if kind == SET else score.all_games()
    if count != before:
      before, found = count, tap
  return found


def undo(actions):
  """Takes back the last tap, and returns it. None if there is nothing left."""
  action = next((one for one in reversed(actions) if not one.get('undone')), None)
  if action:
    # Whatever was taken back before this one was tapped can't come again.
    for older in actions[: actions.index(action)]:
      if older.get('undone'):
        older['gone'] = True
    action['undone'] = True
  return action


def undone(actions):
  """The tap that redo() would put back: undo() took it last, and nothing was tapped
  since. Or None."""
  last = None
  for action in reversed(actions or []):
    if action.get('gone'):
      continue
    if not action.get('undone'):
      break
    last = action
  return last


def redo(actions):
  """Puts back what undo() took, one tap at a time, and returns it."""
  action = undone(actions)
  if action:
    del action['undone']
  return action


###############################################################################
# The clocks
###############################################################################
def seconds_played(score, now, ended=None):
  """0 when nobody knows."""
  if not score.started or not score.timed:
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
  of] or None)])]. Only what was really kept: nothing about points in a match kept
  game by game, and nothing but the games in one kept set by set."""
  whole = number is None
  count = score.count if whole else score.set_counts[number]
  serve, back, points = [], [], []
  served, served_won = count['served'], count['served_won']
  if any(served):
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
  if any(games_won(score, number)):
    points.append(('games_won', games_won(score, number), None))
  if whole and any(count['row_game']):
    points.append(('row_games', count['row_game'], None))
  groups = [('serve', serve), ('return', back), ('points', points)]
  return [(group, rows) for group, rows in groups if rows]


def games_won(score, number=None):
  played = [[0, 0] if one['super'] else games_of(one) for one in score.sets] + [score.games]
  if number is not None:
    return played[number]
  return [sum(games[side] for games in played) for side in (0, 1)]


def has_every_point(score):
  """Whether somebody counted all of it, from the first point to the last: then it can be
  played again (replays.py). One game or one set that went down in a single tap, or a score put
  right by hand, and it can't."""
  sets = [*score.sets, {'games': score.games, 'bare': False, 'super': False}]
  if not score.sets or any(one['bare'] for one in sets):
    return False
  for number, one in enumerate(sets):
    is_on = number == len(score.sets)  # they stopped in the middle of it
    games = [game for game in score.book if game['set'] == number]
    left = games.pop() if is_on and games and games[-1]['winner'] is None else None
    if not all(map(is_whole, games)) or (left and not is_whole(left, score.points)):
      return False
    won = [0, 0]
    for game in games:
      won[game['winner']] += 1
      if game['games'] != won:
        return False
    if won != one['games'] or (is_on and any(score.points) and not left):
      return False
  return True


def is_whole(game, points=None):
  """Whether its points, one after the other, end as the game did. points: how far they got in
  one that they never finished."""
  won, to = [0, 0], game['tiebreak'] or 4
  is_over = False
  for point in game['points']:
    if is_over:
      return False
    won[point['side']] += 1
    # Else somebody has put it right by hand since the point before.
    if point['shown'] != points_text(won, game['tiebreak']):
      return False
    is_over = max(won) >= to and max(won) - min(won) > 1
  if points is not None:
    return won == list(points)
  return is_over and not game['whole'] and won.index(max(won)) == game['winner']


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
# It is written on the screen in English for everybody, as on the tour, and the voice of
# the broadcast says it in Greek as well (Lipis, 2026-12-30). The server's points come
# first, and in a tie-break the leader's. The names go in as they are, so the words around
# them fit whoever it is.
###############################################################################
UMPIRE = {
  'en': {
    'numbers': (
      'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen '
      'fifteen sixteen seventeen eighteen nineteen twenty'
    ).split(),
    'points': ['love', 'fifteen', 'thirty', 'forty'],
    'nth': 'first second third fourth fifth sixth seventh eighth ninth tenth'.split(),
    'start': '{nth} set.{serves} Play.',
    'more': '{nth} set.{serves}',
    'super': 'Super tie-break.{serves}',
    'serves': ' {name} to serve.',
    'score': '{first}–{second}.',
    'all': '{number} all.',
    'deuce': 'Deuce.',
    'advantage': 'Advantage, {name}.',
    'ahead': '{high}–{low}, {name}.',
    'tie-break': 'Six games all. Tie-break.',
    'game': 'Game, {name}. ',
    'leads': '{name} leads, {high} {games} to {low}, {nth} set.',
    'games-all': '{number} {games} all, {nth} set.',
    'set': 'Game and {nth} set, {name}, {high} games to {low}.',
    'sets-all': ' {number} {sets} all.',
    'sets': '{name} leads, {high} {sets} to {low}.',
    'match': 'Game, set and match, {name}. {results}.',
    'mash': 'Mashed!',
    'quiet': 'Quiet, please.',
    'time': 'Time.',
    'wrong': 'Correction.',
  },
  'el': {
    'numbers': (
      'μηδέν ένα δύο τρία τέσσερα πέντε έξι επτά οκτώ εννέα δέκα έντεκα δώδεκα δεκατρία '
      'δεκατέσσερα δεκαπέντε δεκαέξι δεκαεπτά δεκαοκτώ δεκαεννέα είκοσι'
    ).split(),
    'points': ['μηδέν', 'δεκαπέντε', 'τριάντα', 'σαράντα'],
    'nth': 'πρώτο δεύτερο τρίτο τέταρτο πέμπτο έκτο έβδομο όγδοο ένατο δέκατο'.split(),
    'start': '{nth} σετ.{serves} Παίξτε.',
    'more': '{nth} σετ.{serves}',
    'super': 'Σούπερ τάι μπρέικ.{serves}',
    'serves': ' Στο σερβίς, {name}.',
    'score': '{first} {second}.',
    'all': '{number} όλα.',
    'deuce': 'Ισοπαλία.',
    'advantage': 'Πλεονέκτημα, {name}.',
    'ahead': '{high} {low}, {name}.',
    'tie-break': 'Έξι όλα. Τάι μπρέικ.',
    'game': 'Γκέιμ, {name}. ',
    'leads': 'Προηγείται {name}, {high} {low}, {nth} σετ.',
    'games-all': '{number} όλα, {nth} σετ.',
    'set': 'Γκέιμ και {nth} σετ, {name}, {high} {low}.',
    'sets-all': ' {number} όλα στα σετ.',
    'sets': 'Προηγείται {name}, {high} {low} στα σετ.',
    'match': 'Γκέιμ, σετ και ματς, {name}. {results}.',
    'mash': 'Πουρές!',
    'quiet': 'Ησυχία, παρακαλώ.',
    'time': 'Χρόνος.',
    'wrong': 'Διόρθωση.',
  },
}


def call(score, names, lang='en'):
  """The umpire's words for the last tap, '' when there is nothing to say."""
  says = UMPIRE[lang]
  event = score.event or {}
  kind, side = event.get('kind'), event.get('side')
  serves = '' if score.serving is None else says['serves'].format(name=names[score.serving])
  if kind in ('start', MORE):
    nth = nth_set(0 if kind == 'start' else len(score.sets), lang)
    return says[kind].format(nth=nth.capitalize(), serves=serves)
  if kind == SUPER:
    return says[kind].format(serves=serves)
  if kind == POINT:
    return call_points(score, names, lang)
  if kind == GAME:
    return says[kind].format(name=names[side]) + call_games(score, names, lang)
  if kind == SET:
    return call_set(score, names, lang)
  if kind == 'match':
    results = ', '.join(call_results(score, side, lang)).capitalize()
    return says[kind].format(name=names[side], results=results)
  if kind == FIX:
    return call_typed(score, names, lang)
  return ''


def aloud(score, names, lang):
  """All that a voice may have to say now, by what it is for. It reads no dashes."""
  says, event = UMPIRE[lang], score.event or {}
  is_news = not event.get('old')
  words = {what: says[what] for what in ('quiet', 'time', 'wrong')}
  words['call'] = call(score, names, lang).replace('–', ' ') if is_news else ''
  words['mash'] = says['mash'] if is_news and event.get('mash') else ''
  return words


def spoken(number, lang):
  numbers = UMPIRE[lang]['numbers']
  return numbers[number] if number < len(numbers) else str(number)


def nth_set(number, lang):
  """The first set is number 0. Nobody has ever played more than ten."""
  words = UMPIRE[lang]['nth']
  return words[min(number, len(words) - 1)]


def call_typed(score, names, lang):
  """The score that somebody typed, as if it had just come to that."""
  if any(score.points):
    return call_points(score, names, lang)
  if any(score.games):
    return call_games(score, names, lang)
  return call_set(score, names, lang) if score.sets else ''


def call_points(score, names, lang):
  says = UMPIRE[lang]
  mine, theirs = score.points
  leader = names[0 if mine > theirs else 1]
  if score.tiebreak:
    high, low = spoken(max(mine, theirs), lang).capitalize(), spoken(min(mine, theirs), lang)
    if mine == theirs:
      return says['all'].format(number=high)
    return says['ahead'].format(high=high, low=low, name=leader)
  if min(mine, theirs) >= 3:
    return says['deuce'] if mine == theirs else says['advantage'].format(name=leader)
  first = says['points'][score.points[score.serving]].capitalize()
  second = says['points'][score.points[other(score.serving)]]
  if mine == theirs:
    return says['all'].format(number=first)
  return says['score'].format(first=first, second=second)


def call_games(score, names, lang):
  says = UMPIRE[lang]
  mine, theirs = score.games
  if score.tiebreak:
    return says['tie-break']
  high, low = max(mine, theirs), min(mine, theirs)
  words = {'nth': nth_set(len(score.sets), lang), 'games': 'game' if high == 1 else 'games'}
  if high == low:
    return says['games-all'].format(number=spoken(high, lang).capitalize(), **words)
  leader = names[0 if mine > theirs else 1]
  return says['leads'].format(name=leader, high=spoken(high, lang), low=lost(low, lang), **words)


def call_set(score, names, lang):
  says = UMPIRE[lang]
  last, won = score.sets[-1], score.sets_won
  side = last['winner']
  high, low = last['games'][side], last['games'][other(side)]
  nth = nth_set(len(score.sets) - 1, lang)
  words = {'name': names[side], 'high': spoken(high, lang), 'low': lost(low, lang)}
  text = '' if last['bare'] else says['set'].format(nth=nth, **words)
  if won[0] == won[1]:
    number = spoken(won[0], lang).capitalize()
    text += says['sets-all'].format(number=number, sets='set' if won[0] == 1 else 'sets')
  elif last['bare']:
    # Nobody knows how it went, only how they stand.
    high, low = max(won), min(won)
    words = {'name': names[won.index(high)], 'sets': 'set' if high == 1 else 'sets'}
    text = says['sets'].format(high=spoken(high, lang), low=lost(low, lang), **words)
  return text.strip()


def lost(games, lang):
  """The games of whoever is behind: none of them is love, as with the points."""
  return spoken(games, lang) if games else UMPIRE[lang]['points'][0]


def call_results(score, side, lang):
  """The sets as the umpire reads them, the winner's games first. The English ones are for
  the screen too, in numbers. When nobody knows the games of them all, it is how many each
  has won."""
  results = [set_result(one, side) for one in score.sets]
  if any(one['bare'] for one in score.sets):
    results = [(score.sets_won[side], score.sets_won[other(side)])]
  if lang == 'en':
    return ['%d–%d' % result for result in results]
  return [' '.join(spoken(number, lang) for number in result) for result in results]


def set_result(one, side):
  """The two numbers of a set, `side` first; a super tie-break shows its points."""
  numbers = one['tiebreak'] if one['super'] and one['tiebreak'] else one['games']
  return numbers[side], numbers[other(side)]


def games_of(one):
  """The games of a finished set, for a sum: none when nobody knows them."""
  return [0, 0] if one['bare'] else one['games']


def shown_sets(score):
  """The finished sets as a scoreboard has them, in order: [(the two numbers, the set, who
  won it)]. Those that nobody knows the games of are one of them, with how many each has won,
  and it belongs to whoever has more, or to NOBODY."""
  found, bare = [], [0, 0]
  for one in score.sets:
    if not one['bare']:
      found.append((set_result(one, 0), one, one['winner']))
      continue
    if not any(bare):
      found.append((bare, one, NOBODY))
    bare[one['winner']] += 1
  winner = NOBODY if bare[0] == bare[1] else bare.index(max(bare))
  return [(numbers, one, winner if numbers is bare else side) for numbers, one, side in found]
