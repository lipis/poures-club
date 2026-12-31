"""What the TV in the header says of a poker night that is on (control/tv_header.py): two rows,
as the scoreboard of a match has them, a clock and one word. Of a cash game who is still at the
table, how many times somebody bought in again and how long it has been on. Of a tournament the
blinds, how many are left of those who sat down, and the time that is left in the level.

It is in English in every language, as everything that our boards write. There is no amount of
money in it, no name and no place: a header can be open in front of anybody.

Plain module: no App Engine imports. Tests in tests/poker_board_test.py."""

from collections import namedtuple
from datetime import timedelta

import poker_tour
import poker_tv

NEWS = timedelta(minutes=10)  # so long after it happened, the word goes


class Board(
  namedtuple('Board', 'rows word since until left', defaults=('', None, None, None))
):
  """rows: two (icon, what it is, the number). word: what just happened, or ''. since: when its
  clock began to count up. until: when it gets to zero. left: the seconds on a clock that
  somebody has stopped."""

  @property
  def said(self):
    """The same for whoever doesn't see it."""
    return ', '.join('%s %s' % row[1:] for row in self.rows)


def of(night_db, now):
  """The board of a night that is on (model.PokerNight)."""
  if night_db.tournament:
    return of_tournament(night_db.actions, night_db.clock, night_db.setup, night_db.payouts, now)
  return of_cash(night_db.players, night_db.actions, now)


def of_cash(players, actions, now):
  seats, events = poker_tv.seats(players, actions), poker_tv.events(actions)
  rows = (
    ('people-fill', 'PLAYERS', str(sum(1 for seat in seats if seat.state == 'in'))),
    ('arrow-repeat', 'RE-BUYS', str(sum(max(0, seat.bullets - 1) for seat in seats))),
  )
  is_news = bool(events) and now - events[-1].at < NEWS
  word = poker_tv.WORDS[events[-1].what] if is_news else ''
  return Board(rows, word, since=events[0].at if events else None)


def of_tournament(actions, clock, setup, payouts, now):
  clock = poker_tour.normalize(clock, setup, now)
  pot, lines = poker_tour.replay(actions)[:2]
  left = sum(1 for line in lines.values() if line['playing'])
  small, big = setup['levels'][clock['level']]
  rows = (
    ('layers-fill', 'LEVEL %d' % (clock['level'] + 1), '%d/%d' % (small, big)),
    ('people-fill', 'LEFT', '%d/%d' % (left, poker_tour.entrants(actions))),
  )
  if not clock['started']:
    return Board(rows, 'SIT DOWN')
  if not poker_tour.running(clock):
    return Board(rows, 'PAUSED', left=int(clock['left']))
  paid = len([cents for cents in poker_tour.payouts(pot, actions, payouts) if cents])
  if clock['break']:
    word = 'BREAK'
  elif poker_tour.late_open(clock, setup):
    word = ''  # whoever is out can still come back
  elif left == 2:
    word = 'HEADS UP'
  else:
    # The next one out is the last to go home with nothing.
    word = 'BUBBLE' if paid > 1 and left == paid + 1 else ''
  # The same second, whenever somebody asks.
  until = now + timedelta(seconds=clock['left'] + 0.5)
  return Board(rows, word, until=until.replace(microsecond=0))
