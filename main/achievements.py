"""Achievements and personal records, worked out from the full match history.

Pure Python on plain tuples so it is easy to test:
  rows = [(date, player1, player2, sets1, sets2, elo1, elo2, diff1, diff2)]
where player1/player2 are any hashable ids, elo1/elo2 the ratings at the start
of that day (as stored on the match) and diff1/diff2 the Elo change.
"""

from collections import defaultdict

MATCH_MILESTONES = (500, 250, 100, 50, 10)
WIN_MILESTONES = (250, 100, 50, 25)


def _sorted(rows):
  return sorted(rows, key=lambda r: r[0])


def player_stats(rows):
  """{player: dict(matches, wins, losses, draws, best_win_streak,
  worst_loss_streak, peak_elo, peak_date, best_day, best_day_date,
  biggest_upset, upset_date, upset_opponent, opponents)}"""
  stats = defaultdict(
    lambda: {
      'matches': 0,
      'wins': 0,
      'losses': 0,
      'draws': 0,
      'best_win_streak': 0,
      'worst_loss_streak': 0,
      'peak_elo': 0,
      'peak_date': None,
      'best_day': 0,
      'best_day_date': None,
      'biggest_upset': 0,
      'upset_date': None,
      'upset_opponent': None,
      'opponents': defaultdict(int),
      '_win': 0,
      '_loss': 0,
    }
  )
  day_totals = defaultdict(lambda: defaultdict(float))  # date -> player -> diff
  day_start = defaultdict(dict)  # date -> player -> start elo

  for day, p1, p2, s1, s2, elo1, elo2, d1, d2 in _sorted(rows):
    for me, other, mine, theirs, elo_me, elo_other, diff in (
      (p1, p2, s1, s2, elo1, elo2, d1),
      (p2, p1, s2, s1, elo2, elo1, d2),
    ):
      st = stats[me]
      st['matches'] += 1
      st['opponents'][other] += 1
      if mine > theirs:
        st['wins'] += 1
        st['_win'] += 1
        st['_loss'] = 0
        gap = (elo_other or 0) - (elo_me or 0)
        if gap > st['biggest_upset']:
          st['biggest_upset'], st['upset_date'], st['upset_opponent'] = gap, day, other
      elif mine < theirs:
        st['losses'] += 1
        st['_loss'] += 1
        st['_win'] = 0
      else:
        st['draws'] += 1
        st['_win'] = st['_loss'] = 0
      st['best_win_streak'] = max(st['best_win_streak'], st['_win'])
      st['worst_loss_streak'] = max(st['worst_loss_streak'], st['_loss'])
      day_totals[day][me] += diff or 0
      day_start[day].setdefault(me, elo_me or 0)

  for day in sorted(day_totals):
    for player, total in day_totals[day].items():
      st = stats[player]
      end = day_start[day][player] + total
      if end > st['peak_elo']:
        st['peak_elo'], st['peak_date'] = end, day
      if total > st['best_day']:
        st['best_day'], st['best_day_date'] = total, day

  for st in stats.values():
    st.pop('_win')
    st.pop('_loss')
    st['opponents'] = dict(st['opponents'])
  return dict(stats), day_totals, day_start


def year_end_ranks(day_totals, day_start, before_year):
  """{year: [players by end-of-year Elo]} for every year before before_year,
  among the players who played that year."""
  last_elo = {}
  per_year = defaultdict(dict)
  for day in sorted(day_totals):
    for player, total in day_totals[day].items():
      last_elo[player] = day_start[day][player] + total
      per_year[day.year][player] = last_elo[player]
  return {
    year: sorted(elos, key=lambda p: -elos[p])
    for year, elos in per_year.items()
    if year < before_year
  }


def days_at_no1(day_totals, day_start, today, active_days):
  """{player: days at No. 1}. After every match day the leader is the
  highest Elo among players who played in the last active_days days, and
  they hold it until the next match day (or today)."""
  last_elo, last_played = {}, {}
  days = sorted(day_totals)
  held = defaultdict(int)
  for i, day in enumerate(days):
    for player, total in day_totals[day].items():
      last_elo[player] = day_start[day][player] + total
      last_played[player] = day
    active = [p for p in last_elo if (day - last_played[p]).days < active_days]
    if not active:
      continue
    leader = max(active, key=lambda p: last_elo[p])
    until = days[i + 1] if i + 1 < len(days) else today
    held[leader] += max(1, (until - day).days)
  return dict(held)


def achievements(rows, this_year, today=None, active_days=None, current_no1=None):
  """{player: [achievement dicts]} plus the per-player stats.

  Each achievement: dict(kind, icon, title, detail, tier) where tier is
  gold / silver / bronze / record / milestone / fun."""
  stats, day_totals, day_start = player_stats(rows)
  result = defaultdict(list)

  for year, ranking in sorted(
    year_end_ranks(day_totals, day_start, this_year).items(), reverse=True
  ):
    for place, player in enumerate(ranking[:3]):
      result[player].append(
        {
          'kind': 'year',
          'icon': ['🏆', '🥈', '🥉'][place],
          'place': place + 1,
          'year': year,
          'tier': ['gold', 'silver', 'bronze'][place],
        }
      )

  if today and active_days:
    for player, days in days_at_no1(day_totals, day_start, today, active_days).items():
      stats[player]['days_at_no1'] = days
      result[player].append(
        {
          'kind': 'no1_now' if player == current_no1 else 'former_no1',
          'icon': '👑',
          'value': days,
          'tier': 'gold' if player == current_no1 else 'record',
        }
      )

  def record(key, kind, icon, tier, minimum=1):
    best = max([st[key] for st in stats.values()] or [0])
    if best < minimum:
      return
    for player, st in stats.items():
      if st[key] == best:
        result[player].append({'kind': kind, 'icon': icon, 'value': best, 'tier': tier})

  record('best_win_streak', 'win_streak', '🔥', 'record', 2)
  record('peak_elo', 'peak_elo', '⛰️', 'record')
  record('wins', 'most_wins', '💪', 'record')
  record('matches', 'most_matches', '🏃', 'record')
  record('best_day', 'best_day', '🚀', 'record')
  record('biggest_upset', 'upset', '🗡️', 'record', 1)
  record('losses', 'most_losses', '🫠', 'fun')
  record('worst_loss_streak', 'loss_streak', '🌧️', 'fun', 2)

  for player, st in stats.items():
    for milestone in MATCH_MILESTONES:
      if st['matches'] >= milestone:
        result[player].append(
          {'kind': 'matches', 'icon': '🎾', 'value': milestone, 'tier': 'milestone'}
        )
        break
    for milestone in WIN_MILESTONES:
      if st['wins'] >= milestone:
        result[player].append(
          {'kind': 'wins', 'icon': '✅', 'value': milestone, 'tier': 'milestone'}
        )
        break

  return dict(result), stats
