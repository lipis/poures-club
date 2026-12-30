"""The Counter Tilt Unit (control/poker_cameras.py): who of the club has had enough.

Tilt is what poker players call it when somebody loses and can't let go. Here it comes from
whatever they lost in a row, in everything of ours that has a winner: tennis, chess and the
nights at the table. The more they lose, the further their picture leans, and the softer the
potato gets: raw, boiling, mash. Whoever wins in a row is a hot potato, and from whoever hasn't
played for months there is no signal.

Plain module: no App Engine imports. Whoever calls it has the results already."""

from collections import Counter
from collections import namedtuple
import itertools

# Something that they played. won: None for a draw. buys: how many times they paid to sit
# down, at a table of ours.
Played = namedtuple('Played', 'day club won buys', defaults=(0,))

# What the cameras make of it. tilt: 0 to 100. run: how many they won in a row, or lost when it
# is below zero. where: {club: how many of them}, the most first. day: of the last thing they
# played, None when there was none. buys: how many they took in a night they lost, when that
# was too many.
Report = namedtuple('Report', 'state tilt run where day buys')
MASH, BOILING, HOT, RAW, GONE = STATES = 'mash', 'boiling', 'hot', 'raw', 'gone'

EACH = 22  # for everything they lost in a row
ANGRY = 15  # for a night of too many buy-ins
MANY = 3  # that many
IS_MASH, IS_BOILING = 70, 35  # from how much tilt on
IS_HOT = 3  # from how many wins on
# Time heals: so many days later that much of it is left. Past the last one nobody knows.
LEFT = (7, 1), (14, 0.85), (30, 0.6), (60, 0.35)


def report(results, today):
  """The Report on somebody, from all that they Played, in any order."""
  results = sorted(results, key=lambda one: one.day, reverse=True)
  day = results[0].day if results else None
  left = next((left for days, left in LEFT if day and (today - day).days <= days), 0)
  decided = [one for one in results if one.won is not None]
  if not left or not decided:
    return Report(RAW if left else GONE, 0, 0, {}, day, 0)
  won = decided[0].won
  streak = list(itertools.takewhile(lambda one: one.won == won, decided))
  where = dict(Counter(one.club for one in streak).most_common())
  if won:
    return Report(HOT if len(streak) >= IS_HOT else RAW, 0, len(streak), where, day, 0)
  buys = max(one.buys for one in streak)
  buys = buys if buys >= MANY else 0
  tilt = round(min(100, EACH * len(streak) + (ANGRY if buys else 0)) * left)
  state = MASH if tilt >= IS_MASH else BOILING if tilt >= IS_BOILING else RAW
  return Report(state, tilt, -len(streak), where, day, buys)


def order(one):
  """The key to sort reports by: whoever is closest to mash first, and then the winners."""
  return STATES.index(one.state), -one.tilt, -abs(one.run)
