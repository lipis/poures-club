"""The Poures Chess Tour: a year of chess with points, and the best of it play for the title.

It is made like the Champions Chess Tour of the big ones: a win is worth 3 points, a draw 1
and a defeat nothing, so whoever plays more can only gain. The points don't look at how
strong the other one is. That is what the Elo is for, and it doesn't change from them.

The same games count as for the Elo of the club, the daily ones between two members
(chess_club.rated). They take weeks, so a game belongs to the year it ends in. A tour has the
ones that end from December 1 to November 30 and the name of the year it closes in: what
ends while the World Championship is on is for the next one, and no win falls in between.

The games come in once a week (chess_club.updated). The points of a tour are final with the
first update after its last day, and not on the day itself (is_final).

When it closes, the best PLACES of it are the candidates for the title. The rest of the way
is in chess_title.py: they play each other, and whoever is left plays the World Champion, who
has waited there all year and has no place in here (number()).

Pure Python on the games of chess_club: dicts with White, Black, Result and EndDate."""

from datetime import date
from datetime import timedelta
import re

import chess_club

FIRST = 2026  # the first one
START = (12, 1)  # December 1 of the year before
END = (11, 30)  # November 30: the World Championship starts the day after
PLACES = 4  # so many candidates for the title
WIN, DRAW = 3, 1

ROUND = re.compile(r'\s*-\s*Round \d+$')  # what chess.com adds to the name of a tournament


###############################################################################
# The calendar
###############################################################################
def window(year):
  """(first day, last day) of the tour of a year."""
  return date(year - 1, *START), date(year, *END)


def year_of(day):
  """The tour that a game which ends on this day counts for."""
  return day.year if day <= date(day.year, *END) else day.year + 1


def closed_year(day):
  """The last tour that has closed: its World Championship is the one to play."""
  return year_of(day) - 1


def years(today):
  """Every tour there is, the oldest first. The new one starts on the day after."""
  return list(range(FIRST, max(year_of(today), FIRST) + 1))


def current(today):
  """The one to look at first, with the name of the year that we are in. In December that is
  the one that has just closed: its title is being played for."""
  return max(today.year, FIRST)


def is_open(year, today):
  first, last = window(year)
  return first <= today <= last


def days_left(year, today):
  """Days still to play after today: 0 on the last one and after it."""
  return max((window(year)[1] - today).days, 0)


def is_final(year, updated):
  """Whether every game of it is in: the games were updated after its last day."""
  return bool(updated and updated > window(year)[1])


def next_update(today):
  """The day that brings the games of the week: the next Monday."""
  return today + timedelta(7 - today.weekday())


###############################################################################
# The points
###############################################################################
def points(won, drawn):
  return WIN * won + DRAW * drawn


def standings(games, year):
  """The tour of a year, best first. Each row is a dict: player (the lower-case username),
  points, games, won, drawn, lost and last (the day of their last one). Level on points:
  whoever has won more, then whoever needed fewer games for it."""
  first, last = window(year)
  table = {}
  for game in games:
    day = chess_club.game_date(game)
    if not day or not first <= day <= last:
      continue
    white, black = game['White'].lower(), game['Black'].lower()
    score = chess_club.SCORES[game['Result']]
    for player, mine in ((white, score), (black, 1 - score)):
      row = table.setdefault(player, dict(player=player, won=0, drawn=0, lost=0, last=day))
      row[{1.0: 'won', 0.5: 'drawn', 0.0: 'lost'}[mine]] += 1
      row['last'] = max(row['last'], day)
  for row in table.values():
    row['games'] = row['won'] + row['drawn'] + row['lost']
    row['points'] = points(row['won'], row['drawn'])
  return sorted(
    table.values(), key=lambda row: (-row['points'], -row['won'], row['games'], row['player'])
  )


def number(table, champion=None, places=PLACES):
  """The standings with their places: copies of the rows, each with
  place: 1, 2, 3..., or None for the champion, who keeps the row and gives the place to the
    next one: the title match is where they are already,
  behind: points to the place above, None for the first,
  is_in: whether the place is one of a candidate,
  is_line: the last of the candidates, when somebody comes after them (the page draws the
    line under them)."""
  rows, place, last = [], 0, None
  for row in table:
    row = dict(row, place=None, behind=None, is_in=False, is_line=False)
    if row['player'] != champion:
      place += 1
      row.update(place=place, is_in=place <= places)
      if last:
        row['behind'] = last['points'] - row['points']
        last['is_line'] = last['is_in'] and not row['is_in']
      last = row
    rows.append(row)
  return rows


def events(games, year):
  """The tournaments of chess.com with games in a tour, the last one first. Each is a dict:
  name, url, games, first and last (the days of the first and the last one that ended) and
  rows, as in standings(). It is only another way to meet: their points are in the standings
  already."""
  first, last = window(year)
  found = {}
  for game in games:
    day = chess_club.game_date(game)
    if game.get('Tournament') and day and first <= day <= last:
      found.setdefault(game['Tournament'], []).append(game)
  rows = []
  for url, played in found.items():
    days = [chess_club.game_date(game) for game in played]
    rows.append(
      dict(
        name=ROUND.sub('', played[-1].get('Event') or ''),
        url=url,
        games=len(played),
        first=min(days),
        last=max(days),
        rows=standings(played, year),
      )
    )
  return sorted(rows, key=lambda event: event['last'], reverse=True)


def of(user_db):
  """How a member stands in the tour and what they have won, for the page of a player
  (chess_store.Standing), or None for whoever isn't in it."""
  import chess_store

  return chess_store.standing_of(user_db)
