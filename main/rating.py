"""Pure Elo helpers, free of App Engine imports so they can be unit tested.

The maths is the same one Poures Club has always used:

* Every player starts a day with the rating they finished the previous day.
* Every match of a day is rated against the players' start-of-day ratings.
* Each set counts as a separate game: the per-set diff is multiplied by the
  number of sets each player won.
"""


def probability(rating1, rating2):
  return 1.0 / (1 + 10 ** ((rating1 - rating2) / 400.0))


def set_diff(rating1, rating2, result, k):
  """Diff of a single set. result is 1 if player 1 won it, 0 otherwise."""
  probability1 = probability(rating2, rating1)
  probability2 = probability(rating1, rating2)
  if result == 1:
    return k * (1 - probability1), k * (0 - probability2)
  return k * (0 - probability1), k * (1 - probability2)


def match_diff(elo1, elo2, sets1, sets2, k):
  """Elo diffs (diff1, diff2) of a whole match."""
  diff1 = diff2 = 0.0
  if sets1 > 0:
    won1, won2 = set_diff(elo1, elo2, 1, k)
    diff1 += won1 * sets1
    diff2 += won2 * sets1
  if sets2 > 0:
    lost1, lost2 = set_diff(elo1, elo2, 0, k)
    diff1 += lost1 * sets2
    diff2 += lost2 * sets2
  return diff1, diff2


def rate_day(start_elos, matches, k, default_elo):
  """Rate every match of one day.

  start_elos: {player: rating at the start of the day} for known players.
  matches: iterable of (player1, player2, sets1, sets2).
  Returns (match_results, day_elos) where match_results is a list of
  (elo1, elo2, diff1, diff2) in the same order as matches, and day_elos is
  {player: (start_elo, total_diff_of_the_day)} for everyone in start_elos
  plus every new player of the day.
  """
  day_elos = dict((player, [elo, 0.0]) for player, elo in start_elos.items())
  results = []
  for player1, player2, sets1, sets2 in matches:
    for player in (player1, player2):
      if player not in day_elos:
        day_elos[player] = [float(default_elo), 0.0]
    elo1 = day_elos[player1][0]
    elo2 = day_elos[player2][0]
    diff1, diff2 = match_diff(elo1, elo2, sets1, sets2, k)
    day_elos[player1][1] += diff1
    day_elos[player2][1] += diff2
    results.append((elo1, elo2, diff1, diff2))
  return results, dict((p, tuple(v)) for p, v in day_elos.items())


def replay(matches, k, default_elo):
  """Replay a full history. matches: iterable of dicts with date,
  player1, player2, sets1, sets2 (any order). Returns
  ({match index: (elo1, elo2, diff1, diff2)}, {player: final elo})."""
  by_date = {}
  for index, match in enumerate(matches):
    by_date.setdefault(match['date'], []).append((index, match))
  elos = {}
  rated = {}
  for day in sorted(by_date):
    items = by_date[day]
    results, day_elos = rate_day(
      elos,
      [(m['player1'], m['player2'], m['sets1'], m['sets2']) for _, m in items],
      k,
      default_elo,
    )
    for (index, _), result in zip(items, results):
      rated[index] = result
    elos = dict((p, start + diff) for p, (start, diff) in day_elos.items())
  return rated, elos


def winless(rows, since):
  """Whoever has played and has no place on the ranking yet: their first match was on `since` or
  later, and they haven't won one. A draw is not a win. Their Elo moves like everybody's, so it
  is already right on the day that they get in. rows: (date, player 1, player 2, sets 1, sets 2,
  and anything else), in any order."""
  first, winners = {}, set()
  for day, player1, player2, sets1, sets2, *_ in rows:
    for player in (player1, player2):
      first[player] = min(day, first.get(player, day))
    if sets1 != sets2:
      winners.add(player1 if sets1 > sets2 else player2)
  return {player for player, day in first.items() if day >= since} - winners
