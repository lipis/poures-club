"""The Race to the Poures Finals: the standings of a calendar year.

Every match played from January 1 to November 30 counts, Slam or not. Each
set won earns the Elo points that set was worth (half the K factor against
an equal player, more against a stronger one) and a lost set costs nothing,
so playing more can only help. A Slam that ends in that time adds a bonus
for its champion, its runner-up and whoever lost in its semi-finals.

Race points are counted here and nowhere else: nobody's Elo changes. This
is the first version of the points, to be tuned as the Race is played: the
numbers to turn are the constants below.

The best of a year's Race play the Poures Finals, a Slam of their own that
starts the day after the Race closes (model.Slam.finals_year; slam_store.py
has who qualifies). November is the run-up: the Finals can be set up, and
whoever still has a Slam match to play is told every week to get on with it.

Pure Python on plain tuples, like review.py:
  rows = [(date, player1, player2, sets1, sets2, elo1, elo2, diff1, diff2)]
elo1/elo2 are the ratings the match was rated with (the start of its day).
"""

from datetime import date
from datetime import timedelta

import rating
import slams

START = (1, 1)  # January 1
END = (11, 30)  # November 30: the Poures Finals start the day after
PLACES = (4, 8)  # the top 4 or the top 8 play the Poures Finals
RUN_UP = (11, 1)  # November 1: the run-up to the Finals starts
SETUP_UNTIL = (1, 31)  # the Finals of last year's Race can still be set up until January 31
NUDGE_DAYS = 7  # how often an unfinished Slam hears "get on with it" in the run-up
SETUP_DAYS = 7  # whoever runs the Slams is asked to set the Finals up this long before they start

CHAMPION = 'champion'
RUNNER_UP = 'runner_up'
SEMI = 'semi'  # lost in a semi-final
BONUS = {CHAMPION: 150, RUNNER_UP: 90, SEMI: 45}


###############################################################################
# The calendar
###############################################################################
def window(year):
  """(first day, last day) of a year's Race."""
  return date(year, *START), date(year, *END)


def phase(year, today):
  """'ahead' (it hasn't started), 'open' or 'closed'."""
  first, last = window(year)
  if today < first:
    return 'ahead'
  return 'open' if today <= last else 'closed'


def days_left(year, today):
  """Days still to play after today: 0 on the last day and after it."""
  return max((window(year)[1] - today).days, 0)


def years(rows, today):
  """The years with a Race to show, oldest first: every year with a match
  that counted, and this year's Race from its first day on."""
  found = set(row[0].year for row in rows if counts(row[0]))
  found.add(today.year)
  return sorted(found)


def counts(day):
  """True for a day inside the Race of its year."""
  first, last = window(day.year)
  return first <= day <= last


###############################################################################
# The Poures Finals
###############################################################################
def finals_day(year):
  """The day a year's Poures Finals start: the day after its Race closes."""
  return window(year)[1] + timedelta(days=1)


def season(today):
  """The year whose Finals can be set up today: from the start of its
  run-up to SETUP_UNTIL of the year after. None for the rest of the year."""
  if today >= date(today.year, *RUN_UP):
    return today.year
  if today <= date(today.year, *SETUP_UNTIL):
    return today.year - 1
  return None


def last_race(today):
  """The Race a rehearsal of the Finals takes its players from: the one
  whose Finals can be set up, else last year's."""
  return season(today) or today.year - 1


def nudge_days(year):
  """The days of the run-up on which whoever still has a Slam match to play
  is told that the Finals are coming: every NUDGE_DAYS from its first day to
  the last day of the Race."""
  day, last = date(year, *RUN_UP), window(year)[1]
  days = []
  while day <= last:
    days.append(day)
    day += timedelta(days=NUDGE_DAYS)
  return days


def setup_days(year):
  """The days whoever runs the Slams is reminded to set the Finals up, while
  nobody has: SETUP_DAYS before they start, and the day they start."""
  start = finals_day(year)
  return [start - timedelta(days=SETUP_DAYS), start]


def suggested_places(count):
  """How many play the Finals of a Race with `count` players in it: the
  bigger of PLACES when that is at most half of them, else the smaller."""
  small, big = PLACES
  return big if count >= 2 * big else small


###############################################################################
# The points
###############################################################################
def set_points(elo1, elo2, sets1, sets2, k):
  """(points of player 1, points of player 2) of a match: what the sets
  each of them won were worth in Elo. The sets they lost cost nothing."""
  won1 = rating.set_diff(elo1, elo2, 1, k)[0]
  won2 = rating.set_diff(elo1, elo2, 0, k)[1]
  return won1 * sets1, won2 * sets2


def placings(rounds):
  """{player: CHAMPION | RUNNER_UP | SEMI} of a Slam that is over (rounds
  as slams.play() gives them): who gets a bonus, and for what."""
  if not slams.is_over(rounds):
    return {}
  found = dict((player, SEMI) for player in slams.semi_final_losers(rounds))
  runner_up, champion = slams.runner_up(rounds), slams.champion(rounds)
  if runner_up is not None:
    found[runner_up] = RUNNER_UP
  if champion is not None:
    found[champion] = CHAMPION
  return found


def standings(rows, year, k, slam_results=()):
  """The Race of a year, best first. Each row is a dict: player, points
  (set_points + bonus, in whole points), set_points, bonus, sets (won),
  matches, and slams, a list of (slam, place, points) for the bonuses.

  slam_results: [(the day it ended, slam, {player: place})] of the Slams
  that are over; a Slam that ended inside the Race adds its bonus. Equal on
  points: whoever won more sets, then whoever played fewer matches."""
  first, last = window(year)
  table = {}

  def row_of(player):
    if player not in table:
      table[player] = dict(
        player=player, points=0.0, set_points=0.0, bonus=0, sets=0, matches=0, slams=[]
      )
    return table[player]

  for row in rows:
    day, player1, player2, sets1, sets2, elo1, elo2 = row[:7]
    if not first <= day <= last:
      continue
    points1, points2 = set_points(elo1, elo2, sets1, sets2, k)
    for player, sets, points in ((player1, sets1, points1), (player2, sets2, points2)):
      if player is None:
        continue
      entry = row_of(player)
      entry['matches'] += 1
      entry['sets'] += sets
      entry['set_points'] += points
  for day, slam, places in slam_results:
    if day is None or not first <= day <= last:
      continue
    for player, place in places.items():
      entry = row_of(player)
      entry['bonus'] += BONUS[place]
      entry['slams'].append((slam, place, BONUS[place]))
  for entry in table.values():
    # Whole points, as the page shows them: two players level on the page
    # are level in the order too, and no fraction nobody sees splits them.
    entry['points'] = int(round(entry['set_points'] + entry['bonus']))
  return sorted(
    table.values(),
    key=lambda entry: (-entry['points'], -entry['sets'], entry['matches'], str(entry['player'])),
  )


def number(table, out=(), places=PLACES):
  """The standings with their places: copies of the rows, each with
    place: 1, 2, 3... among the players who can still play the Finals; None
      for those in `out` (no longer on the ranking), who keep their row,
    behind: points to the place above (None for the first),
    cut: the smallest of `places` the row is inside (None below them all),
    line: that number on the last row inside it, when others come after it
      (where the page draws the line).
  places: the sizes the Finals can have; just the one they got once they
  are set up."""
  out = set(out)
  rows = []
  place = 0
  last = None
  for entry in table:
    entry = dict(entry, place=None, behind=None, cut=None, line=None)
    if entry['player'] not in out:
      place += 1
      entry['place'] = place
      entry['cut'] = next((size for size in places if place <= size), None)
      if last is not None:
        entry['behind'] = last['points'] - entry['points']
        if last['cut'] != entry['cut']:
          last['line'] = last['cut']
      last = entry
    rows.append(entry)
  return rows
