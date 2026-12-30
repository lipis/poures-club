"""The night on Poures TV (poker_tv.py) in about eight minutes, for whoever runs the club: to
see it before the night, and to show it. It is the same show with a night that nobody
plays: nothing of it is saved, and its clock jumps to the next hour whenever something is
about to happen. Plain module: no App Engine imports."""

from collections import namedtuple
from datetime import timedelta

import poker
import poker_press as press
import poker_tv

# Seconds of the announcer before the table, with his last words (site/poker-tv.ts).
FINAL = 53
# Seconds: the square, what is on until the first hand, the game, and its end.
SQUARE, SPOTS, ROOM, OVER = 50, 108, 170 + FINAL, 50
CLOSE = 30  # how long the potato takes to come down
PACE = 30  # of the hidden game: ten minutes in twenty seconds

# Who is at the table, with an Elo out of nowhere.
TABLE = (
  ('mads-allinsen', 1540), ('freja-riverdal', 1512), ('tex-holden', 1466),
  ('jussi-pottinen', 1525), ('penny-potts', 1489), ('marco-rilancio', 1561),
  ('xiomara-arenal', 1478), ('hiro-orimasen', 1503),
)  # fmt: skip

IN, MORE, OUT = poker.BUY_IN, poker.TOP_UP, poker.OUT
# (seconds into the game, what, who). What one takes home is never said. They have sat down
# by the time that the announcer is done, and all the rest comes after him.
SCRIPT = (
  *((n, IN, n) for n in range(6)),
  *((second + FINAL, kind, who) for second, kind, who in (
    (30, IN, 7), (46, MORE, 2), (64, IN, 6), (74, MORE, 6), (86, OUT, 2), (100, MORE, 4),
    (112, OUT, 7), (124, MORE, 6), (134, OUT, 6), (146, OUT, 0), (152, OUT, 3), (158, OUT, 4),
    (164, OUT, 1), (168, OUT, 5),
  )),
)  # fmt: skip
WALKS = {1: 6000, 3: 1000, 4: 2000, 5: 15000}  # who has something in their pocket at the end
# (seconds into the game, what the clock on the wall says then).
CHAPTERS = (
  (0, (1, 0, 0)),
  (42 + FINAL, (2, 17, 24)),
  (82 + FINAL, (3, 48, 9)),
  (120 + FINAL, (5, 26, 40)),
  (150 + FINAL, (6, 58, 12)),
)

# What is on until then, a little of everything.
PROGRAMME = (
  (press.SPLIT, ''), (press.PAPER, 'TV IS THE NEW MOVIES'), (press.PAGE, 'freja-riverdal'),
  (press.POST, 'freja-riverdal'), (press.AD, 'phone'), (press.STAR, 'shoes'), (press.CLUB, 'tennis'),
  (press.PAGE, 'jussi-pottinen'), (press.POST, 'jussi-pottinen'), (press.AD, 'online'),
  (press.CLUB, 'chess'), (press.PAPER, 'THEY’RE BACK. NOBODY CARES.'), (press.SPLIT, ''),
)  # fmt: skip

Demo = namedtuple('Demo', 'times status closed players actions')


def ends(start):
  """When it is over, for good."""
  return start + timedelta(seconds=SQUARE + SPOTS + ROOM + OVER) + poker_tv.MINUTE


def at(start, now):
  """The night of this moment, for one that started then."""
  midnight = start + timedelta(seconds=SQUARE)
  starts = midnight + poker_tv.MINUTE + timedelta(seconds=SPOTS)
  closed = starts + timedelta(seconds=ROOM)
  status = 'open' if now < starts else 'live' if now < closed else 'closed'
  players = [{'id': 'g%d' % n, 'user': None} for n in range(len(TABLE))]
  actions = [
    {
      'n': n,
      'kind': kind,
      'player': 'g%d' % who,
      'cents': WALKS.get(who, 0) if kind == OUT else 2000,
      'at': poker.stamp(starts + timedelta(seconds=second)),
    }
    for n, (second, kind, who) in enumerate(SCRIPT, start=1)
    if starts + timedelta(seconds=second) <= now
  ]
  times = poker_tv.Times(midnight, starts)
  return Demo(times, status, closed if status == 'closed' else None, players, actions)


def start_of(act, now):
  """When it must have started for this act to begin right now."""
  gone = {
    poker_tv.SQUARE: 0,
    poker_tv.CHANGE: SQUARE,
    poker_tv.SPOTS: SQUARE + poker_tv.MINUTE.total_seconds(),
    poker_tv.ROOM: SQUARE + poker_tv.MINUTE.total_seconds() + SPOTS,
    poker_tv.OVER: SQUARE + poker_tv.MINUTE.total_seconds() + SPOTS + ROOM,
  }[act]
  return now - timedelta(seconds=gone)


def programme(times):
  """What is on between the change of the year and the first hand. A film is on for as long as
  it takes (press.STARS), and the rest share what is left."""
  found, at_ = [], times.midnight + poker_tv.MINUTE
  films = [press.SECONDS[kind] for kind, _key in PROGRAMME if kind == press.STAR]
  each = (SPOTS - sum(films)) / (len(PROGRAMME) - len(films))
  for kind, key in PROGRAMME:
    seconds = press.SECONDS[kind] if kind == press.STAR else each
    found.append(press.Slot(at_, seconds, kind, key))
    at_ += timedelta(seconds=seconds)
  return found
