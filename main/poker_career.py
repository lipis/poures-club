"""The career of whoever plays poker with us, for the page of their persona and for the table
of all time (control/poker_persona.py). It is what the ATP keeps about a tennis player and
The Hendon Mob about a poker one, out of the only thing that counts here, the tournaments
(Lipis, 2026-12-30).

1. How many times they finished first, second and third.
2. The highest Elo they ever had, the best place they had with it, and their days at the top.
3. The hand they hold. Two cards are their own, the ones that their persona likes the most
   (poker_cast.py). The five on the table are their last five tournaments, as they come out in
   Texas Hold'em: three for the flop, then the turn and the river, and after that the oldest
   leaves for the newest. A first place is an ace, a second one a king, a third one a queen,
   and so on. The place is skill, the suit is luck.

Nights come in as in poker_stats.py: closed and real, the oldest first. Nothing that comes out
says when they were or what they were for, so all of it can be shown to everybody. A
tournament that closed by itself has no place for whoever was still in it.

Plain module: no App Engine imports. Tests in tests/poker_career_test.py."""

from collections import namedtuple
from datetime import timedelta
import hashlib
import math

import poker_hands
import poker_stats
import poker_tour

BOARD = 5

# played: tournaments. podium: how many times first, second and third. best: the best place
# ever, None when they never got one. elo, rank and days: the highest, and what came with it.
# results: a Result for every tournament with a place, the first one first.
Career = namedtuple('Career', 'played podium best elo rank days results')
# place: where they finished. suits: all four, in the order that luck has them for that night.
Result = namedtuple('Result', 'place suits')
# The hand of a persona. own and board: lists of Card. best: the faces of the best five, name:
# what they are, in words, and worth is for telling which hand is better. waits: how many
# cards of the board are still to come.
Hand = namedtuple('Hand', 'own board best name worth waits')
# face: a poker_hands.Face, None while it lies face down. place: the one that dealt it, on the
# board. used: whether it is one of the best five.
Card = namedtuple('Card', 'face place used')


###############################################################################
# The career
###############################################################################
def _places(night_db):
  """{player id: place} in a tournament, for whoever got one."""
  shared = poker_stats.undecided(night_db)
  standings = poker_tour.standings(night_db.actions, night_db.deal)
  return {
    pid: place for place, ids in standings if place and not (shared and place == 1) for pid in ids
  }


def _suits(night_id, user_id):
  """The same every time, and different for each of them."""

  def luck(suit):
    return hashlib.sha256(('%s %s %s' % (night_id, user_id, suit)).encode()).digest()

  return sorted((suit[0] for suit in poker_hands.SUITS), key=luck)


class _Line:
  """What is known of a player so far."""

  def __init__(self):
    self.played, self.now, self.elo, self.rank = 0, poker_tour.START, 0, None
    self.top, self.results = timedelta(), []

  def career(self):
    places = [result.place for result in self.results]
    return Career(
      played=self.played,
      podium=tuple(places.count(place) for place in (1, 2, 3)),
      best=min(places, default=None),
      elo=self.elo,
      rank=self.rank,
      days=math.ceil(self.top / timedelta(days=1)),
      results=self.results,
    )


def careers(nights, per_night, user_ids, now):
  """{member id: Career} of those of user_ids who have played a tournament. per_night: what
  poker_tour.run_elo() says about these nights. The ranking is the one of
  poker_stats.elo_table(), with nobody else in it."""
  lines, first, since = {}, None, None
  for night_db in nights:
    changes = per_night.get(night_db.key.id(), {}) if night_db.tournament else {}
    places = _places(night_db) if changes else {}
    for player in night_db.players or []:
      user_id, pid = player['user'], player['id']
      if user_id not in user_ids or pid not in changes:
        continue
      line = lines.setdefault(user_id, _Line())
      line.played += 1
      line.now += changes[pid]
      line.elo = max(line.elo, line.now)
      if pid in places:
        line.results.append(Result(places[pid], _suits(night_db.key.id(), user_id)))
    if not changes or not lines:
      continue
    ranking = sorted(lines, key=lambda one: (-lines[one].now, -lines[one].played, one))
    for rank, user_id in enumerate(ranking, start=1):
      lines[user_id].rank = min(lines[user_id].rank or rank, rank)
    if ranking[0] != first:
      if first is not None:
        lines[first].top += night_db.starts_at - since
      first, since = ranking[0], night_db.starts_at
  if first is not None:
    lines[first].top += max(now - since, timedelta())
  return {user_id: line.career() for user_id, line in lines.items()}


def greatness(career):
  """The order of the table of all time, as in the Olympics: whoever has more first places,
  then more second and third ones, and then the highest Elo."""
  return [-times for times in career.podium] + [-career.elo, career.played]


###############################################################################
# The hand
###############################################################################
def _deal(results, own):
  """The card of each tournament. No card is twice in the same hand, so one that is there
  already gets the next suit. None is left for a fifth ace: that one has no suit."""
  dealt = []
  for result in results:
    rank = poker_hands.RANKS[max(0, len(poker_hands.RANKS) - result.place)]
    seen = {card[-1] for card in own + dealt[1 - BOARD :] if card[:-1] == rank}
    dealt.append(rank + next((suit for suit in result.suits if suit not in seen), '?'))
  return dealt[-BOARD:]


def hand(own, career=None):
  """The Hand of whoever has these two cards (the hand of a persona, 'As Kh') and this
  career, None before the first tournament."""
  own = own.split()
  results = career.results if career else []
  board = _deal(results, own)
  best = poker_hands.best([card for card in own + board if card[-1] != '?'])

  def card_of(card, place=None):
    face = None if card[-1] == '?' else poker_hands.face(card)
    return Card(face or poker_hands.Face(card[:-1], None, False, None), place, card in best)

  waits = BOARD - len(board)
  places = [result.place for result in results[-BOARD:]]
  return Hand(
    own=[card_of(card) for card in own],
    board=[card_of(*one) for one in zip(board, places)] + [Card(None, None, False)] * waits,
    best=[poker_hands.face(card) for card in best],
    name=poker_hands.name(best),
    worth=poker_hands.worth(best),
    waits=waits,
  )
