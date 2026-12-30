"""The page of whoever is on top of the ranking and hardly ever comes down, hidden like
the others (secret_pages.py).

All of its numbers are worked out from the matches, the same ones that the ranking and
the records show to everybody, so they are right after the next match too: numbers()
has them. The page draws their Elo as a mountain with the best of the rest as the hill
in front of it, puts their weeks at No. 1 next to the ones of the ATP, with the day they
went past each of them, and names everybody who ever beat them, with the match.

What isn't a number comes in one file, which the page takes and keeps in the datastore
(control/champ.py): the words about them, the pictures and which match was on the day of
the photo. clean() has what is in it. Without it the page stands on its numbers.
"""

import collections
from datetime import datetime
from datetime import timedelta

import achievements
import band
import my_runs
import pourcedes
import records

CHAMP = 'mike'

LANGS = ('el', 'en', 'es', 'da')  # a file needs these, and may have more
# kicker, title and story are on top, photo is what the photo shows, visits and visits_text
# are about the weeks they played in, total what `each` adds up to ({n}), end the last line.
WORDS = ('kicker', 'title', 'story', 'photo', 'visits', 'visits_text', 'total', 'end')
# figure and face are the one of the photo, cut out. front and sign stand before them at the
# top, and road goes with the weeks: drawings, shown as pictures, so no script in them runs.
PICTURES = {
  'photo': 'jpg',
  'figure': 'webp',
  'face': 'jpg',
  'front': 'svg',
  'sign': 'svg',
  'road': 'svg',
  'share': 'jpg',
}

# Weeks at No. 1 of the ATP, all of a career, and the most years in a row that ended there
# (atptour.com, December 2026). Not of those who can still add to them.
GREATS = (
  ('Novak Djokovic', 428),
  ('Roger Federer', 310),
  ('Pete Sampras', 286),
  ('Ivan Lendl', 270),
  ('Jimmy Connors', 268),
  ('Rafael Nadal', 209),
  ('John McEnroe', 170),
  ('Björn Borg', 109),
  ('Andre Agassi', 101),
)
MOST_YEARS = 6
RAFA = 'Rafael Nadal'  # his days are at the top, under theirs
NEWS = timedelta(7)  # that they have just gone past somebody

WIDTH, HEIGHT = 1000, 400  # of the drawing of the mountain
MARGIN = 60  # on its left and its right, for the flags at the ends
TURN = 24  # days between two corners of its lines
STEP = 50  # Elo: the ground and the sky of it are at one of these
SNOW = 0.24  # of the way from the peak to the ground

Match = collections.namedtuple('Match', 'index day other sets against elo diff')


def can_add(user_db):
  """Who adds the file: the one who made the page."""
  return my_runs.is_owner(user_db)


###############################################################################
# The file
###############################################################################
def clean(data):
  """An uploaded file without its pictures, or ValueError: {match, at, each, words}.
  match is the id of the match on the day of the photo, at when that was taken, and
  each how much one more week adds to the total of the words."""
  try:
    found = {
      'match': int(data['match']),
      'at': datetime.strptime(data['at'], '%Y-%m-%dT%H:%M').isoformat(),
      'each': int(data['each']),
      'words': band.said(data['words'], WORDS, LANGS),
    }
  except (AttributeError, LookupError, TypeError, ValueError) as error:
    raise ValueError('Not a file of a champion') from error
  if found['each'] < 0 or not all('{n}' in words['total'] for words in found['words'].values()):
    raise ValueError('No total')
  return found


###############################################################################
# Their matches
###############################################################################
def matches_of(rows, me):
  """Their matches, the first one first, from their side of the net. index is the place
  in rows."""
  found = []
  for index, (day, one, two, sets1, sets2, elo1, elo2, diff1, diff2) in enumerate(rows):
    if me == one:
      found.append(Match(index, day, two, sets1, sets2, elo1, diff1))
    elif me == two:
      found.append(Match(index, day, one, sets2, sets1, elo2, diff2))
  return found


def won(match):
  return match.sets > match.against


def lost(match):
  return match.sets < match.against


def score(matches):
  """Their sets and those of the others."""
  return sum(match.sets for match in matches), sum(match.against for match in matches)


def longest(matches, fits):
  """The most in a row that fit, the first time it was so many."""
  best, now = [], []
  for match in matches:
    now = [*now, match] if fits(match) else []
    if len(now) > len(best):
      best = now
  return best


def unbeaten(matches, today):
  """The longest time between two defeats: {days, since, until, end}, where end is the
  match that ended it, or None if it still goes on."""
  ends = [(matches[0].day, None)]
  ends += [(match.day, match) for match in matches if lost(match)] + [(today, None)]
  before, after = max(zip(ends, ends[1:]), key=lambda pair: pair[1][0] - pair[0][0])
  return {
    'days': (after[0] - before[0]).days,
    'since': before[0],
    'until': after[0],
    'end': after[1],
  }


def answers(matches):
  """How the next match went with whoever had just beaten them: [won, lost, level]."""
  tally, waiting = [0, 0, 0], set()
  for match in matches:
    if match.other in waiting:
      tally[0 if won(match) else 1 if lost(match) else 2] += 1
    waiting.discard(match.other)
    if lost(match):
      waiting.add(match.other)
  return tally


def rivals(matches):
  """Everybody they have played, whoever beat them most first: {who, matches, wins, sets, given},
  where wins are the matches that the other one won and sets are the other one's too. given is
  how many matches went the other way, and so how many small cars (pourcedes.py)."""
  by_other = {}
  for match in matches:
    by_other.setdefault(match.other, []).append(match)
  rows = [
    {
      'who': other,
      'matches': len(some),
      'wins': [match for match in some if lost(match)],
      'sets': score(some)[1],
      'given': sum(won(match) for match in some),
    }
    for other, some in by_other.items()
  ]
  return sorted(rows, key=lambda row: (-len(row['wins']), -row['sets'], row['matches']))


def shelves(rows, me):
  """Whoever has cars in the garage, out of rivals(): the most of them first, but `me` before
  everybody."""
  given = [row for row in rows if row['given']]
  return sorted(given, key=lambda row: (row['who'] != me, -row['given']))


def visits(matches, today):
  """Every week since their first match, in rows of a year: {rows: [(year, [{week, day,
  state}])], came, total}. The state is 'won' if nobody beat them that week, 'lost' if
  somebody did and '' if they didn't play."""
  states = {}
  for match in matches:
    week = match.day.isocalendar()[:2]
    states[week] = 'lost' if lost(match) or states.get(week) == 'lost' else 'won'
  rows, day = {}, matches[0].day - timedelta(matches[0].day.weekday())
  while day <= today:
    year, week = day.isocalendar()[:2]
    state = states.get((year, week), '')
    rows.setdefault(year, []).append({'week': week, 'day': day, 'state': state})
    day += timedelta(7)
  return {
    'rows': list(rows.items()),
    'came': len(states),
    'total': sum(len(weeks) for weeks in rows.values()),
  }


###############################################################################
# No. 1
###############################################################################
def ladder(days):
  """Them and the greats of the ATP, the most weeks first: [(name, weeks)], where they
  are None. With the same weeks they are above: theirs has some days more."""
  rows = [*GREATS, (None, days // 7)]
  return sorted(rows, key=lambda row: (-row[1], row[0] is not None))


def next_great(days, today):
  """(name, day): whom they go past next and when, if they stay on top. None with
  nobody left."""
  above = [great for great in GREATS if great[1] >= days // 7]
  if not above:
    return None
  name, weeks = min(above, key=lambda great: great[1])
  return name, today + timedelta((weeks + 1) * 7 - days)


def passed(reigns, me):
  """{name: day} of the greats that are behind them, and when they went past each: the day
  with a whole week more. reigns is as in records.py."""
  found, before = {}, 0
  for who, since, until, days in reigns:
    if who != me:
      continue
    for name, weeks in GREATS:
      left = (weeks + 1) * 7 - before
      if 0 < left <= days:
        # The day of a match counts at once, so by then they may be a day ahead.
        found[name] = min(since + timedelta(left), until)
    before += days
  return found


def under(passed, today):
  """[(name, days, new)] of whoever is at the top under them: Nadal, and before him the
  one they have just gone past, who is news for a week."""
  rows = []
  for name, weeks in GREATS:
    new = name in passed and today - passed[name] < NEWS
    if new or (name == RAFA and name in passed):
      rows.append((name, weeks * 7, new))
  return rows


def in_a_row(years, last):
  """How many of the years one after the other, up to the last one."""
  count = 0
  while last - count in years:
    count += 1
  return count


###############################################################################
# The mountain
###############################################################################
def heights(day_totals, day_start, me):
  """[(day, their Elo, the best Elo of the others)] after every day with a match."""
  elos, points = {}, []
  for day in sorted(day_totals):
    for player, total in day_totals[day].items():
      elos[player] = day_start[day][player] + total
    if me in elos:
      others = [elo for player, elo in elos.items() if player != me]
      points.append((day, elos[me], max(others, default=elos[me])))
  return points


def mountain(points, today, stops):
  """The two lines of the drawing, from the first match to today: {theirs, others, snow},
  and where each day of stops is on theirs, in % of the width and of the height. The lines
  turn on those days and every TURN days between them, so it is a mountain and not a saw."""
  first = points[0][0]
  days = (today - first).days
  corners = set(stops)
  for count in range(0, days, TURN):
    day = first + timedelta(count)
    if all(abs((day - stop).days) > TURN / 2 for stop in stops):
      corners.add(day)
  rows = []
  for day in sorted(corners):
    _day, elo, others = max(point for point in points if point[0] <= day)
    rows.append((MARGIN + (WIDTH - 2 * MARGIN) * (day - first).days / max(1, days), elo, others))
  low = min(min(row[1:]) for row in rows) // STEP * STEP - STEP
  high = max(max(row[1:]) for row in rows) // STEP * STEP + 2 * STEP
  down = lambda elo: HEIGHT * (high - elo) / (high - low)
  # Level before the first corner and after the last one, and some more on both sides: the
  # page draws them a second time, a little to the side, for their shade.
  rows = [(-MARGIN, *rows[0][1:]), *rows, (WIDTH + MARGIN, *rows[-1][1:])]
  theirs = [(x, down(elo)) for x, elo, _ in rows]
  peak = min(y for _, y in theirs)
  spots = {
    day: (100 * x / WIDTH, 100 * y / HEIGHT)
    for day, (x, y) in zip(sorted(corners), theirs[1:])
    if day in stops
  }
  return {
    'theirs': theirs,
    'others': [(x, down(others)) for x, _, others in rows],
    'snow': peak + SNOW * (HEIGHT - peak),
  }, spots


def moments(matches, reigns, points, me, today):
  """The days that made the mountain, the first one first: {kind, day, match, ...}, where
  match is None or the one to look at, and the rest is what its words need."""
  days = {}
  for match in matches:
    days.setdefault(match.day, []).append(match)
  first = matches[0]
  streak = longest(matches, won)
  worst = min(days.values(), key=lambda some: sum(match.diff for match in some))
  peak = max(points, key=lambda point: point[1])
  quiet = unbeaten(matches, today)
  away = max((reign for reign in reigns if reign[0] != me), key=lambda one: one[3], default=None)
  if away and away[1] < first.day:
    away = None  # before their time
  rows = [
    {'kind': 'first', 'day': first.day, 'match': first, 'won': won(first)},
    {'kind': 'peak', 'day': peak[0], 'elo': peak[1], 'others': max(point[2] for point in points)},
  ]
  if len(streak) > 1:
    rows.append(
      {
        'kind': 'streak',
        'day': streak[0].day,
        'until': streak[-1].day,
        'n': len(streak),
        'sets': score(streak),
      }
    )
  fall = sum(match.diff for match in worst)
  if fall < 0:
    rows.append(
      {
        'kind': 'worst',
        'day': worst[0].day,
        'match': worst[0],
        'n': -fall,
        'won': all(won(match) for match in worst),
        'sets': score(worst),
      }
    )
  if away:
    rows.append({'kind': 'away', 'day': away[1], 'who': away[0], 'n': away[3]})
  if away and reigns[-1][0] == me:
    rows.append({'kind': 'back', 'day': reigns[-1][1], 'n': reigns[-1][3]})
  if quiet['end']:
    rows.append(
      {
        'kind': 'quiet',
        'day': quiet['until'],
        'match': quiet['end'],
        'n': quiet['days'],
        'since': quiet['since'],
        'who': quiet['end'].other,
      }
    )
  _day, elo, others = points[-1]
  rows.append({'kind': 'today', 'day': today, 'elo': elo, 'gap': elo - others})
  return sorted(rows, key=lambda row: row['day'])


###############################################################################
# All of it
###############################################################################
def numbers(rows, me, today, active_days):
  """What the page says about `me`, or None before their first match. rows are those of
  match_cache.rows(), and active_days is how long a player stays in the ranking without a
  match (records.py counts the days at No. 1 the same way)."""
  matches = matches_of(rows, me)
  if not matches:
    return None
  _stats, day_totals, day_start = achievements.player_stats(rows)
  reigns = records.reigns(day_totals, day_start, today, active_days)
  days = sum(reign[3] for reign in reigns if reign[0] == me)
  behind = passed(reigns, me)
  points = heights(day_totals, day_start, me)
  stops = moments(matches, reigns, points, me, today)
  drawing, spots = mountain(points, today, {stop['day'] for stop in stops})
  for stop in stops:
    stop['x'], stop['y'] = spots[stop['day']]
  by_day = {}
  for match in matches:
    by_day.setdefault(match.day, []).append(match)
  sets, against = score(matches)
  ranks = achievements.year_end_ranks(day_totals, day_start, today.year)
  years = [year for year, order in sorted(ranks.items()) if order[0] == me]
  on_top = reigns[-1][0] == me
  return {
    'first': matches[0].day,
    'matches': len(matches),
    'won': sum(won(match) for match in matches),
    'lost': sum(lost(match) for match in matches),
    'sets': sets,
    'against': against,
    'odds': against / (sets + against),
    'whitewashes': sum(match.sets == 3 and not match.against for match in matches),
    'court_days': len(by_day),
    'clean_days': sum(all(won(match) for match in some) for some in by_day.values()),
    'streak': longest(matches, won),
    'papers': pourcedes.papers([won(match) for match in matches]),
    'unbeaten': unbeaten(matches, today),
    'answers': answers(matches),
    'most_lost': len(longest(matches, lost)),
    'on_top': on_top,
    'days': days,
    'others_days': sum(reign[3] for reign in reigns) - days,
    'ladder': ladder(days),
    'passed': behind,
    'under': under(behind, today),
    'last_great': max(behind.items(), key=lambda one: one[1], default=None),
    'next_great': next_great(days, today) if on_top else None,
    'years': years,
    'years_in_a_row': in_a_row(years, today.year - 1),
    'mountain': drawing,
    'moments': stops,
    'visits': visits(matches, today),
    'rivals': rivals(matches),
  }
