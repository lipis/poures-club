"""The World Championship of chess: "you have to beat the champ to be the champ".

The World Champion doesn't have to earn a place. They wait in the title match, and the title
is theirs until somebody takes it from them there. It doesn't matter who is higher in the Elo
or who has more points (Lipis, 2026-12-30). Those only decide who gets to try: the best of the
tour (chess_tour.py) are the candidates. A draw puts them in a small bracket, and whoever is
left plays the champion.

Two games for a match of the candidates and four for the title, half of them with each colour.
One rule settles whatever ends level, so nobody needs one game more: the higher of the two goes
through. In the title match that is the champion, as when Kasparov kept it with 12-12 in 1987,
and between two candidates whoever did better in the tour. So a match is over as soon as the
higher one has half of the points, or the other one more than half.

With nobody to defend it, the title is open: the candidates play for it, and the last match of
their bracket is the title match.

A title counts once it was played for: whoever was only named has none yet (Reign).

Only what happened is saved, as with the Slams: the draw, the games and what the arbiter
decided. play() works out the rest every time, so taking a result back is only taking it out.

Pure Python: players are plain ids. chess_store.py saves all of it and finds the games."""

import collections
import random

import slams

GAMES, TITLE_GAMES = 2, 4
MOST = 8  # candidates in one draw
TITLE = 'title'  # the key of the title match; the others are '<round>-<match>', from 1-0

# The states of a match, and how it was won.
WAITING, OPEN, OVER = 'waiting', 'open', 'over'
SCORE, LEVEL, RULING, BYE = 'score', 'level', 'ruling', 'bye'

# The draw is a small show: a name every so many seconds, and the colours at the end.
STEP = 5
COUNTDOWN = 10 * 60  # for whoever wants to be there

# The stages, by the matches from there to the winner of the bracket (Match.left).
STAGES = {1: 'Candidates Final', 2: 'Semi-final', 3: 'Quarter-final'}

SCORES = {'1-0': (1.0, 0.0), '0-1': (0.0, 1.0), '1/2-1/2': (0.5, 0.5)}  # of White and Black
DRAWS = 0.12  # of the games of a rehearsal


def halves(points):
  """2.5 points as chess writes them: 2½."""
  whole, half = divmod(points, 1)
  return ('%d' % whole if whole or not half else '') + ('½' if half else '')


###############################################################################
# Who plays
###############################################################################
def candidates(order, champion=None, declined=(), added=(), places=4):
  """The candidates in the order of the tour: the best `places` of it without the champion.
  Whoever said no gives the place to the next one, and whoever the arbiter put in is there on
  top of them, in their own place in the order or after everybody who is in it."""
  can = [player for player in order if player != champion and player not in declined]
  extra = [player for player in added if player != champion and player not in declined]
  # A place that is theirs already isn't one more.
  first = [player for player in can if player not in extra][:places]
  picked = [player for player in can if player in first or player in extra]
  return (picked + [player for player in extra if player not in picked])[:MOST]


def can_draw(entrants, champion=None):
  """One of them is enough for a champion to defend the title, and an open one needs two."""
  return len(entrants) >= (1 if champion is not None else 2)


###############################################################################
# The draw
###############################################################################
def draw(entrants, champion=None, rng=None):
  """The bracket of the candidates, best first, and who has White in the first game of every
  match. The best two are at its two ends, so they can only meet in the last match of it.

  dict(entrants, champion, size, lines (a player or None for each line), steps ([line, player]
  in the order that they come out) and white ({key of a match: 0 or 1}))."""
  rng = rng or random.SystemRandom()
  drawn = slams.make_draw(entrants, rng)
  found = dict(
    entrants=list(entrants),
    champion=champion,
    size=drawn['size'],
    lines=drawn['lines'],
    steps=[place for step in drawn['steps'] for place in step],
  )
  found['white'] = {match.key: rng.randrange(2) for match in matches(play(found))}
  return found


def show_seconds(drawn):
  """How long the show takes: every name, and then the colours."""
  return STEP * (len(drawn['steps']) + 1)


def revealed(drawn, seconds):
  """How many names are out, so many seconds after the draw began."""
  return max(0, min(int(seconds // STEP), len(drawn['steps'])))


def curtain(drawn, out):
  """The same draw as it looks while the names come out: only the first `out` of them are in
  it. In the place of every other one is an id below zero, which is nobody's."""
  known = {line for line, _ in drawn['steps'][:out]}
  hide = lambda line, player: player if player is None or line in known else -1 - line
  lines = [hide(line, player) for line, player in enumerate(drawn['lines'])]
  return dict(
    drawn, lines=lines, entrants=[player for player in lines if player is not None], white={}
  )


def swap(drawn, out, new):
  """The same draw with somebody else in the place of `out`, who keeps nothing of it."""
  put = lambda player: new if player == out else player
  return dict(
    drawn,
    entrants=[put(player) for player in drawn['entrants']],
    champion=put(drawn['champion']),
    lines=[put(player) for player in drawn['lines']],
    steps=[[line, put(player)] for line, player in drawn['steps']],
  )


###############################################################################
# The matches
###############################################################################
class Match:
  """A match as it stands.

  players: two ids, None for whoever isn't known yet. higher: which of the two goes through
  when it ends level. first: who has White in the first game. games: the ones that count, in
  the order they ended, as they are saved: dicts with white, black and result. winner: 0, 1 or
  None, and how: SCORE, LEVEL, RULING (the arbiter said so) or BYE. number: which one of its
  stage it is, None for the only one."""

  def __init__(self, key, left, players, higher=None, first=0, games=(), ruling=None):
    self.key, self.players, self.higher, self.first = key, players, higher, first
    self.number = None
    self.left = left  # matches of the bracket from here to its winner: 1 is its last one
    self.is_title = key == TITLE
    self.count = TITLE_GAMES if self.is_title else GAMES
    self.games, self.score, self.winner, self.how = [], [0.0, 0.0], None, None
    self.is_known = None not in players
    if self.is_known:
      self._count(games)
      if ruling and ruling['winner'] in players:
        self.winner, self.how = players.index(ruling['winner']), RULING

  def _count(self, games):
    """The first games that are between these two, for as long as there is something to play
    for and whoever has White has some White left."""
    for game in games:
      if {game['white'], game['black']} != set(self.players) or self.winner is not None:
        continue
      if not self.has_white(game['white']):
        continue
      self.games.append(game)
      of_white, of_black = SCORES[game['result']]
      white = self.players.index(game['white'])
      self.score[white] += of_white
      self.score[1 - white] += of_black
      higher, half = self.higher, self.count / 2
      if self.score[higher] >= half:
        self.winner = higher
      elif self.score[1 - higher] > half:
        self.winner = 1 - higher
    if self.winner is not None:
      self.how = LEVEL if self.score[0] == self.score[1] else SCORE

  def has_white(self, player, also=()):
    """Whether they have a game with White left. also: who has it in the games being played."""
    taken = [game['white'] for game in self.games] + list(also)
    return taken.count(player) < self.count // 2

  @property
  def state(self):
    if self.winner is not None:
      return OVER
    return OPEN if self.is_known else WAITING

  @property
  def winner_id(self):
    return self.players[self.winner] if self.winner is not None else None

  @property
  def loser_id(self):
    return self.players[1 - self.winner] if self.winner is not None else None

  @property
  def stage(self):
    """Its name, the same in every language."""
    return 'Title match' if self.is_title else STAGES[self.left]

  @property
  def label(self):
    """The same, and which one of them it is."""
    return '%s %d' % (self.stage, self.number) if self.number else self.stage

  def needs(self, index):
    """The points that this one still needs."""
    goal = self.count / 2 + (0 if index == self.higher else 0.5)
    return max(goal - self.score[index], 0)

  def slots(self, running=()):
    """Every game of the match in its order, White in turns: dicts with number, white (0 or
    1), game, running and is_off (it is over and nobody needs this one). running: the games on
    chess.com that are for this match, with white and black as in the ones that are saved."""
    waiting, live, found = list(self.games), list(running), []

    def take(games, player):
      """The first of them where this player has White, out of the list."""
      game = next((game for game in games if game['white'] == player), None)
      if game:
        games.remove(game)
      return game

    for n in range(self.count):
      white = (self.first + n) % 2
      game = take(waiting, self.players[white])
      now = take(live, self.players[white]) if not game and self.state == OPEN else None
      is_off = not game and self.state == OVER
      found.append(dict(number=n + 1, white=white, game=game, running=now, is_off=is_off))
    return found


def play(drawn, games=(), rulings=None):
  """Every match as it stands, round by round, with the title match in the last one. games:
  the saved ones, the oldest first, each with the key of its match. rulings: {key: {'winner':
  an id}}, what the arbiter decided."""
  rulings, champion = rulings or {}, drawn['champion']
  order = [champion, *drawn['entrants']]
  white = drawn.get('white') or {}

  def match(key, left, players):
    known = [order.index(player) for player in players if player is not None]
    higher = known.index(min(known)) if len(known) == 2 else None
    return Match(
      key,
      left,
      players,
      higher,
      white.get(key, 0),
      [game for game in games if game['match'] == key],
      rulings.get(key),
    )

  rounds, coming = [], list(drawn['lines'])
  while len(coming) > 1:
    left = slams.bracket_size(len(coming)).bit_length() - 1
    is_title = champion is None and left == 1
    found = []
    for n, players in enumerate(zip(coming[::2], coming[1::2])):
      key = TITLE if is_title else '%d-%d' % (len(rounds) + 1, n)
      one = match(key, left, list(players))
      # A free line, and only in the first round: there is nobody to play.
      if not rounds and not one.is_known:
        one.winner, one.how = (0 if players[1] is None else 1), BYE
      found.append(one)
    real = [one for one in found if one.how != BYE]
    for n, one in enumerate(real if len(real) > 1 else (), 1):
      one.number = n
    rounds.append(found)
    coming = [one.winner_id for one in found]
  if champion is not None:
    rounds.append([match(TITLE, 0, [champion, coming[0]])])
  return rounds


def matches(rounds):
  """Every match that is really played, the title match last."""
  return [match for found in rounds for match in found if match.how != BYE]


def find(rounds, key):
  return next((match for match in matches(rounds) if match.key == key), None)


def title_match(rounds):
  return rounds[-1][0]


def champion_of(rounds):
  """Who has the title after it, or None while they play."""
  return title_match(rounds).winner_id


def has_played(rounds, player):
  """Whether a game of theirs has counted: nobody can take their place after that."""
  return any(player in match.players and match.games for match in matches(rounds))


def is_out(rounds, player):
  return any(match.loser_id == player for match in matches(rounds))


###############################################################################
# The games on chess.com
###############################################################################
def belongs(match, found, opened, known=()):
  """Which of these games are for this match: (the ones that are over, the ones that are being
  played). They are the next ones that the two begin once it has opened, whoever begins first,
  as long as whoever has White has some left. Everything else that they play is for fun.

  found: dicts with white, black, began (seconds), url and result, None while it is played.
  opened: seconds. known: the addresses of the ones that count already or that the arbiter
  took out."""
  if match.state != OPEN:
    return [], []
  over, live, taken = [], [], []
  for game in sorted(found, key=lambda game: game['began']):
    if game['url'] in known or game['began'] < opened:
      continue
    if {game['white'], game['black']} != set(match.players):
      continue
    if not match.has_white(game['white'], taken):
      continue
    taken.append(game['white'])
    (over if game['result'] else live).append(game)
  return over, live


def pretend(match, elos, rng=None):
  """The next game of a rehearsal, as it would probably end: {white, black, result}."""
  rng = rng or random.SystemRandom()
  slot = next(slot for slot in match.slots() if not slot['game'])
  white, black = match.players[slot['white']], match.players[1 - slot['white']]
  expected = 1 / (1 + 10 ** ((elos.get(black, 1500) - elos.get(white, 1500)) / 400))
  if rng.random() < DRAWS:
    result = '1/2-1/2'
  else:
    result = '1-0' if rng.random() < expected else '0-1'
  return dict(white=white, black=black, result=result)


###############################################################################
# The champions
###############################################################################
# years: of the titles that they won or kept, the oldest first. since: the first year of the
# ones in a row that brought them here, or None for whoever has lost it or hasn't played for
# it yet.
Reign = collections.namedtuple('Reign', 'player years since')


def reigns(history):
  """{player: Reign} of everybody who ever won a title match. history: (year, who had the
  title after it), the oldest first. A year without one changes nothing."""
  found = {}
  last = None
  for year, player in history:
    if last is not None and last != player:
      found[last] = found[last]._replace(since=None)
    before = found.get(player) or Reign(player, [], None)
    found[player] = Reign(player, before.years + [year], before.since or year)
    last = player
  return found
