"""The crazy ones (Lipis, 2026-12-30: "the crazy ones!"): what one of us did and nobody in their
right mind does. Poures TV has them for when nobody plays (control/tv_crazy.py).

There is nothing new here. Each of them is a number that is on one of our pages already, in the
rankings of the watches, in the all-time records or in the games of chess. It takes one of these
to be crazy (ENOUGH), and they are far on purpose: a long run is a long run, but two marathons
one after the other are something else.

Whoever has run a marathon under three hours comes first, always. The rest is the luck of the
day, and everybody has a turn before anybody has two.

Plain module: no App Engine imports. Tests in tests/crazy_test.py."""

from collections import Counter
from collections import namedtuple
from datetime import date

import chess_club
import garmin_club
import trails

SUB_3 = 'sub-3'
RUN, RIDE, CLIMB, TOP, EARTH = 'run', 'ride', 'climb', 'top', 'earth'
STREAK, UPSET, COURT, CHESS = 'streak', 'upset', 'court', 'chess'

OLYMPUS = next(metres for metres, name in trails.PEAKS if name == 'Όλυμπος')
TWO_MARATHONS = 2 * garmin_club.LENGTHS[6]  # metres

ENOUGH = {
  RUN: 50_000,  # metres, in one go
  RIDE: 200_000,  # the same on a bike
  CLIMB: OLYMPUS,  # metres of climb on a bike, in one go
  TOP: OLYMPUS - trails.NEAR,  # metres over the sea
  EARTH: garmin_club.EARTH,  # kilometres since they have a watch
  STREAK: 15,  # wins in a row
  UPSET: 300,  # Elo that the one who lost had more
  COURT: 300,  # days with a match
  CHESS: 100,  # days for one game
}

# who: whoever did it, by their keys: one, or the two of a game of chess. value: in the unit of
# ENOUGH, and the seconds of a marathon under three hours. day: when, if somebody wrote it down.
# more: what else there is to say: the name of the race, which match it was, or that the game was
# a draw.
Feat = namedtuple('Feat', 'kind who value day more', defaults=(None, None))

# The records of records.py that make somebody one of these.
RECORDS = {'win_streak': STREAK, 'upset': UPSET, 'days_played': COURT}


def sub_3s(boards):
  """Of the rankings of the Marathon club (garmin_club.rankings()). Whoever did it first stays
  first, also when somebody comes who is faster."""
  found = [
    Feat(SUB_3, (row['member'].key,), round(row['value']), row['date'], row['name'])
    for row in garmin_club.sub_3(boards)
  ]
  return sorted(found, key=lambda feat: feat.day or date.max)


def in_ranking(kind, board):
  """What is enough in one of the rankings."""
  return [
    Feat(kind, (row['member'].key,), row['value'], row.get('date'))
    for row in board['rows']
    if row['value'] >= ENOUGH[kind]
  ]


def in_records(groups):
  """The same in the all-time records, as records.records() has them in groups."""
  return [
    Feat(kind, (entry['players'][0],), entry['value'], entry.get('date'), entry.get('match'))
    for _name, group in groups
    for record in group
    if (kind := RECORDS.get(record['key']))
    for entry in record['top']
    if entry['value'] >= ENOUGH[kind]
  ]


def in_chess(games, members):
  """The games that nobody was in a hurry to finish. members: {their name there: the key}."""
  found = []
  for game in games:
    who = tuple(members.get((game.get(side) or '').lower()) for side in ('White', 'Black'))
    days = chess_club.days_of(game)
    if all(who) and days >= ENOUGH[CHESS]:
      is_draw = game['Result'] == '1/2-1/2'
      found.append(Feat(CHESS, who, days, chess_club.game_date(game), is_draw))
  return found


def turn_of(feat, picked):
  """How long one waits after these: behind whoever has had no turn, and then behind what nobody
  has done yet."""
  turns = Counter(who for one in picked for who in one.who)
  return max(turns[who] for who in feat.who), sum(one.kind == feat.kind for one in picked)


def chosen(feats, dice, most=8):
  """As many of them as a show has room for. dice: a random.Random."""
  picked = [feat for feat in feats if feat.kind == SUB_3][:most]
  rest = [feat for feat in feats if feat.kind != SUB_3]
  dice.shuffle(rest)
  while rest and len(picked) < most:
    picked.append(min(rest, key=lambda feat: turn_of(feat, picked)))
    rest.remove(picked[-1])
  return picked
