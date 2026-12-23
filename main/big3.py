"""The hidden /big3/: every match between Rafa, Roger and Nole, all vs all
like the chess club's table, what the three did together, and at the end
Murray, the fourth of the Big 4.

Lipis, 2026-12-22: "a nice all vs all like in chess but for tennis on speed",
"all the highlights and stuff on these 3 as a whole" and "at the end murray's
highlights against those 3 and why he was the big 4". Hidden like the tributes
of legends.py: nothing links here.

The matches come from the rivalry pages on Wikipedia, whose own totals the
tests check. Walkovers don't count. Nole still plays, so his share of NUMBERS
is as of legends.NOLE_UNTIL. No App Engine imports.
"""

import collections

import legends

# round: a key of ROUNDS. score: from the winner's side, no tie break points.
Match = collections.namedtuple('Match', 'year event surface round winner loser score')

SLAMS = ('Australian Open', 'Roland Garros', 'Wimbledon', 'US Open')
SHORT = dict(zip(SLAMS, ('AO', 'RG', 'Wim', 'USO'), strict=True))  # on phones
# The three in the order the page has them: whoever won the most Slams first.
NAMES = {'nole': 'Nole', 'rafa': 'Rafa', 'roger': 'Roger'}
FLAGS = {'rafa': 'es', 'roger': 'ch', 'nole': 'rs', 'murray': 'gb'}
# Their faces on the buttons of the game: the tour's (static/img/tour/players/).
FACES = {
  'nole': legends.Photo(
    'djokovic.jpg', '', 'Novak_Djokovic_(40021939483).jpg', 'Carine06', 'CC BY-SA 2.0'
  ),
  'rafa': legends.Photo(
    'nadal.jpg', '', 'Rafael_Nadal_(16207904747).jpg', 'Tatiana', 'CC BY-SA 2.0'
  ),
  'roger': legends.Photo(
    'federer.jpg', '', 'Roger_Federer_2015_(cropped).jpg', 'Tatiana', 'CC BY-SA 2.0'
  ),
}
PAIRS = (('nole', 'rafa'), ('nole', 'roger'), ('rafa', 'roger'))
ROUNDS = {
  'final': 'Τελικός',
  'semi': 'Ημιτελικός',
  'quarter': 'Προημιτελικός',
  'r16': 'Γύρος των 16',
  'r32': 'Γύρος των 32',
  'r64': 'Γύρος των 64',
  'group': 'Όμιλος',
  'team': 'Ομαδικό',
}

# In the order they were played.
# fmt: off
MATCHES = tuple(Match(*row) for row in (
  (2004, 'Miami', 'hard', 'r32', 'rafa', 'roger', '6-3 6-3'),
  (2005, 'Miami', 'hard', 'final', 'roger', 'rafa', '2-6 6-7 7-6 6-3 6-1'),
  (2005, 'Roland Garros', 'clay', 'semi', 'rafa', 'roger', '6-3 4-6 6-4 6-3'),
  (2006, 'Dubai', 'hard', 'final', 'rafa', 'roger', '2-6 6-4 6-4'),
  (2006, 'Monte-Carlo', 'clay', 'r64', 'roger', 'nole', '6-3 2-6 6-3'),
  (2006, 'Monte-Carlo', 'clay', 'final', 'rafa', 'roger', '6-2 6-7 6-3 7-6'),
  (2006, 'Rome', 'clay', 'final', 'rafa', 'roger', '6-7 7-6 6-4 2-6 7-6'),
  (2006, 'Roland Garros', 'clay', 'quarter', 'rafa', 'nole', '6-4 6-4 RET'),
  (2006, 'Roland Garros', 'clay', 'final', 'rafa', 'roger', '1-6 6-1 6-4 7-6'),
  (2006, 'Wimbledon', 'grass', 'final', 'roger', 'rafa', '6-0 7-6 6-7 6-3'),
  (2006, 'Davis Cup', 'hard', 'team', 'roger', 'nole', '6-3 6-2 6-3'),
  (2006, 'ATP Finals', 'hard', 'semi', 'roger', 'rafa', '6-4 7-5'),
  (2007, 'Australian Open', 'hard', 'r16', 'roger', 'nole', '6-2 7-5 6-3'),
  (2007, 'Dubai', 'hard', 'quarter', 'roger', 'nole', '6-3 6-7 6-3'),
  (2007, 'Indian Wells', 'hard', 'final', 'rafa', 'nole', '6-2 7-5'),
  (2007, 'Miami', 'hard', 'quarter', 'nole', 'rafa', '6-3 6-4'),
  (2007, 'Monte-Carlo', 'clay', 'final', 'rafa', 'roger', '6-4 6-4'),
  (2007, 'Rome', 'clay', 'quarter', 'rafa', 'nole', '6-2 6-3'),
  (2007, 'Hamburg', 'clay', 'final', 'roger', 'rafa', '2-6 6-2 6-0'),
  (2007, 'Roland Garros', 'clay', 'semi', 'rafa', 'nole', '7-5 6-4 6-2'),
  (2007, 'Roland Garros', 'clay', 'final', 'rafa', 'roger', '6-3 4-6 6-3 6-4'),
  (2007, 'Wimbledon', 'grass', 'semi', 'rafa', 'nole', '3-6 6-1 4-1 RET'),
  (2007, 'Wimbledon', 'grass', 'final', 'roger', 'rafa', '7-6 4-6 7-6 2-6 6-2'),
  (2007, 'Canada', 'hard', 'semi', 'nole', 'rafa', '7-5 6-3'),
  (2007, 'Canada', 'hard', 'final', 'nole', 'roger', '7-6 2-6 7-6'),
  (2007, 'US Open', 'hard', 'final', 'roger', 'nole', '7-6 7-6 6-4'),
  (2007, 'ATP Finals', 'hard', 'group', 'rafa', 'nole', '6-4 6-4'),
  (2007, 'ATP Finals', 'hard', 'semi', 'roger', 'rafa', '6-4 6-1'),
  (2008, 'Australian Open', 'hard', 'semi', 'nole', 'roger', '7-5 6-3 7-6'),
  (2008, 'Indian Wells', 'hard', 'semi', 'nole', 'rafa', '6-3 6-2'),
  (2008, 'Monte-Carlo', 'clay', 'semi', 'roger', 'nole', '6-3 3-2 RET'),
  (2008, 'Monte-Carlo', 'clay', 'final', 'rafa', 'roger', '7-5 7-5'),
  (2008, 'Hamburg', 'clay', 'semi', 'rafa', 'nole', '7-5 2-6 6-2'),
  (2008, 'Hamburg', 'clay', 'final', 'rafa', 'roger', '7-5 6-7 6-3'),
  (2008, 'Roland Garros', 'clay', 'semi', 'rafa', 'nole', '6-4 6-2 7-6'),
  (2008, 'Roland Garros', 'clay', 'final', 'rafa', 'roger', '6-1 6-3 6-0'),
  (2008, "Queen's Club", 'grass', 'final', 'rafa', 'nole', '7-6 7-5'),
  (2008, 'Wimbledon', 'grass', 'final', 'rafa', 'roger', '6-4 6-4 6-7 6-7 9-7'),
  (2008, 'Cincinnati', 'hard', 'semi', 'nole', 'rafa', '6-1 7-5'),
  (2008, 'Olympics', 'hard', 'semi', 'rafa', 'nole', '6-4 1-6 6-4'),
  (2008, 'US Open', 'hard', 'semi', 'roger', 'nole', '6-3 5-7 7-5 6-2'),
  (2009, 'Australian Open', 'hard', 'final', 'rafa', 'roger', '7-5 3-6 7-6 3-6 6-2'),
  (2009, 'Davis Cup', 'clay', 'team', 'rafa', 'nole', '6-4 6-4 6-1'),
  (2009, 'Miami', 'hard', 'semi', 'nole', 'roger', '3-6 6-2 6-3'),
  (2009, 'Monte-Carlo', 'clay', 'final', 'rafa', 'nole', '6-3 2-6 6-1'),
  (2009, 'Rome', 'clay', 'semi', 'nole', 'roger', '4-6 6-3 6-3'),
  (2009, 'Rome', 'clay', 'final', 'rafa', 'nole', '7-6 6-2'),
  (2009, 'Madrid', 'clay', 'semi', 'rafa', 'nole', '3-6 7-6 7-6'),
  (2009, 'Madrid', 'clay', 'final', 'roger', 'rafa', '6-4 6-4'),
  (2009, 'Cincinnati', 'hard', 'semi', 'nole', 'rafa', '6-1 6-4'),
  (2009, 'Cincinnati', 'hard', 'final', 'roger', 'nole', '6-1 7-5'),
  (2009, 'US Open', 'hard', 'semi', 'roger', 'nole', '7-6 7-5 7-5'),
  (2009, 'Basel', 'hard', 'final', 'nole', 'roger', '6-4 4-6 6-2'),
  (2009, 'Paris Masters', 'hard', 'semi', 'nole', 'rafa', '6-2 6-3'),
  (2009, 'ATP Finals', 'hard', 'group', 'nole', 'rafa', '7-6 6-3'),
  (2010, 'Madrid', 'clay', 'final', 'rafa', 'roger', '6-4 7-6'),
  (2010, 'Canada', 'hard', 'semi', 'roger', 'nole', '6-1 3-6 7-5'),
  (2010, 'US Open', 'hard', 'semi', 'nole', 'roger', '5-7 6-1 5-7 6-2 7-5'),
  (2010, 'US Open', 'hard', 'final', 'rafa', 'nole', '6-4 5-7 6-4 6-2'),
  (2010, 'Shanghai', 'hard', 'semi', 'roger', 'nole', '7-5 6-4'),
  (2010, 'Basel', 'hard', 'final', 'roger', 'nole', '6-4 3-6 6-1'),
  (2010, 'ATP Finals', 'hard', 'group', 'rafa', 'nole', '7-5 6-2'),
  (2010, 'ATP Finals', 'hard', 'semi', 'roger', 'nole', '6-1 6-4'),
  (2010, 'ATP Finals', 'hard', 'final', 'roger', 'rafa', '6-3 3-6 6-1'),
  (2011, 'Australian Open', 'hard', 'semi', 'nole', 'roger', '7-6 7-5 6-4'),
  (2011, 'Dubai', 'hard', 'final', 'nole', 'roger', '6-3 6-3'),
  (2011, 'Indian Wells', 'hard', 'semi', 'nole', 'roger', '6-3 3-6 6-2'),
  (2011, 'Indian Wells', 'hard', 'final', 'nole', 'rafa', '4-6 6-3 6-2'),
  (2011, 'Miami', 'hard', 'semi', 'rafa', 'roger', '6-3 6-2'),
  (2011, 'Miami', 'hard', 'final', 'nole', 'rafa', '4-6 6-3 7-6'),
  (2011, 'Madrid', 'clay', 'semi', 'rafa', 'roger', '5-7 6-1 6-3'),
  (2011, 'Madrid', 'clay', 'final', 'nole', 'rafa', '7-5 6-4'),
  (2011, 'Rome', 'clay', 'final', 'nole', 'rafa', '6-4 6-4'),
  (2011, 'Roland Garros', 'clay', 'semi', 'roger', 'nole', '7-6 6-3 3-6 7-6'),
  (2011, 'Roland Garros', 'clay', 'final', 'rafa', 'roger', '7-5 7-6 5-7 6-1'),
  (2011, 'Wimbledon', 'grass', 'final', 'nole', 'rafa', '6-4 6-1 1-6 6-3'),
  (2011, 'US Open', 'hard', 'semi', 'nole', 'roger', '6-7 4-6 6-3 6-2 7-5'),
  (2011, 'US Open', 'hard', 'final', 'nole', 'rafa', '6-2 6-4 6-7 6-1'),
  (2011, 'ATP Finals', 'hard', 'group', 'roger', 'rafa', '6-3 6-0'),
  (2012, 'Australian Open', 'hard', 'semi', 'rafa', 'roger', '6-7 6-2 7-6 6-4'),
  (2012, 'Australian Open', 'hard', 'final', 'nole', 'rafa', '5-7 6-4 6-2 6-7 7-5'),
  (2012, 'Indian Wells', 'hard', 'semi', 'roger', 'rafa', '6-3 6-4'),
  (2012, 'Monte-Carlo', 'clay', 'final', 'rafa', 'nole', '6-3 6-1'),
  (2012, 'Rome', 'clay', 'semi', 'nole', 'roger', '6-2 7-6'),
  (2012, 'Rome', 'clay', 'final', 'rafa', 'nole', '7-5 6-3'),
  (2012, 'Roland Garros', 'clay', 'semi', 'nole', 'roger', '6-4 7-5 6-3'),
  (2012, 'Roland Garros', 'clay', 'final', 'rafa', 'nole', '6-4 6-3 2-6 7-5'),
  (2012, 'Wimbledon', 'grass', 'semi', 'roger', 'nole', '6-3 3-6 6-4 6-3'),
  (2012, 'Cincinnati', 'hard', 'final', 'roger', 'nole', '6-0 7-6'),
  (2012, 'ATP Finals', 'hard', 'final', 'nole', 'roger', '7-6 7-5'),
  (2013, 'Indian Wells', 'hard', 'quarter', 'rafa', 'roger', '6-4 6-2'),
  (2013, 'Monte-Carlo', 'clay', 'final', 'nole', 'rafa', '6-2 7-6'),
  (2013, 'Rome', 'clay', 'final', 'rafa', 'roger', '6-1 6-3'),
  (2013, 'Roland Garros', 'clay', 'semi', 'rafa', 'nole', '6-4 3-6 6-1 6-7 9-7'),
  (2013, 'Canada', 'hard', 'semi', 'rafa', 'nole', '6-4 3-6 7-6'),
  (2013, 'Cincinnati', 'hard', 'quarter', 'rafa', 'roger', '5-7 6-4 6-3'),
  (2013, 'US Open', 'hard', 'final', 'rafa', 'nole', '6-2 3-6 6-4 6-1'),
  (2013, 'Beijing', 'hard', 'final', 'nole', 'rafa', '6-3 6-4'),
  (2013, 'Paris Masters', 'hard', 'semi', 'nole', 'roger', '4-6 6-3 6-2'),
  (2013, 'ATP Finals', 'hard', 'group', 'nole', 'roger', '6-4 6-7 6-2'),
  (2013, 'ATP Finals', 'hard', 'semi', 'rafa', 'roger', '7-5 6-3'),
  (2013, 'ATP Finals', 'hard', 'final', 'nole', 'rafa', '6-3 6-4'),
  (2014, 'Australian Open', 'hard', 'semi', 'rafa', 'roger', '7-6 6-3 6-3'),
  (2014, 'Dubai', 'hard', 'semi', 'roger', 'nole', '3-6 6-3 6-2'),
  (2014, 'Indian Wells', 'hard', 'final', 'nole', 'roger', '3-6 6-3 7-6'),
  (2014, 'Miami', 'hard', 'final', 'nole', 'rafa', '6-3 6-3'),
  (2014, 'Monte-Carlo', 'clay', 'semi', 'roger', 'nole', '7-5 6-2'),
  (2014, 'Rome', 'clay', 'final', 'nole', 'rafa', '4-6 6-3 6-3'),
  (2014, 'Roland Garros', 'clay', 'final', 'rafa', 'nole', '3-6 7-5 6-2 6-4'),
  (2014, 'Wimbledon', 'grass', 'final', 'nole', 'roger', '6-7 6-4 7-6 5-7 6-4'),
  (2014, 'Shanghai', 'hard', 'semi', 'roger', 'nole', '6-4 6-4'),
  (2015, 'Dubai', 'hard', 'final', 'roger', 'nole', '6-3 7-5'),
  (2015, 'Indian Wells', 'hard', 'final', 'nole', 'roger', '6-3 6-7 6-2'),
  (2015, 'Monte-Carlo', 'clay', 'semi', 'nole', 'rafa', '6-3 6-3'),
  (2015, 'Rome', 'clay', 'final', 'nole', 'roger', '6-4 6-3'),
  (2015, 'Roland Garros', 'clay', 'quarter', 'nole', 'rafa', '7-5 6-3 6-1'),
  (2015, 'Wimbledon', 'grass', 'final', 'nole', 'roger', '7-6 6-7 6-4 6-3'),
  (2015, 'Cincinnati', 'hard', 'final', 'roger', 'nole', '7-6 6-3'),
  (2015, 'US Open', 'hard', 'final', 'nole', 'roger', '6-4 5-7 6-4 6-4'),
  (2015, 'Beijing', 'hard', 'final', 'nole', 'rafa', '6-2 6-2'),
  (2015, 'Basel', 'hard', 'final', 'roger', 'rafa', '6-3 5-7 6-3'),
  (2015, 'ATP Finals', 'hard', 'group', 'roger', 'nole', '7-5 6-2'),
  (2015, 'ATP Finals', 'hard', 'semi', 'nole', 'rafa', '6-3 6-3'),
  (2015, 'ATP Finals', 'hard', 'final', 'nole', 'roger', '6-3 6-4'),
  (2016, 'Doha', 'hard', 'final', 'nole', 'rafa', '6-1 6-2'),
  (2016, 'Australian Open', 'hard', 'semi', 'nole', 'roger', '6-1 6-2 3-6 6-3'),
  (2016, 'Indian Wells', 'hard', 'semi', 'nole', 'rafa', '7-6 6-2'),
  (2016, 'Rome', 'clay', 'quarter', 'nole', 'rafa', '7-5 7-6'),
  (2017, 'Australian Open', 'hard', 'final', 'roger', 'rafa', '6-4 3-6 6-1 3-6 6-3'),
  (2017, 'Indian Wells', 'hard', 'r16', 'roger', 'rafa', '6-2 6-3'),
  (2017, 'Miami', 'hard', 'final', 'roger', 'rafa', '6-3 6-4'),
  (2017, 'Madrid', 'clay', 'semi', 'rafa', 'nole', '6-2 6-4'),
  (2017, 'Shanghai', 'hard', 'final', 'roger', 'rafa', '6-4 6-3'),
  (2018, 'Rome', 'clay', 'semi', 'rafa', 'nole', '7-6 6-3'),
  (2018, 'Wimbledon', 'grass', 'semi', 'nole', 'rafa', '6-4 3-6 7-6 3-6 10-8'),
  (2018, 'Cincinnati', 'hard', 'final', 'nole', 'roger', '6-4 6-4'),
  (2018, 'Paris Masters', 'hard', 'semi', 'nole', 'roger', '7-6 5-7 7-6'),
  (2019, 'Australian Open', 'hard', 'final', 'nole', 'rafa', '6-3 6-2 6-3'),
  (2019, 'Rome', 'clay', 'final', 'rafa', 'nole', '6-0 4-6 6-1'),
  (2019, 'Roland Garros', 'clay', 'semi', 'rafa', 'roger', '6-3 6-4 6-2'),
  (2019, 'Wimbledon', 'grass', 'semi', 'roger', 'rafa', '7-6 1-6 6-3 6-4'),
  (2019, 'Wimbledon', 'grass', 'final', 'nole', 'roger', '7-6 1-6 7-6 4-6 13-12'),
  (2019, 'ATP Finals', 'hard', 'group', 'roger', 'nole', '6-4 6-3'),
  (2020, 'ATP Cup', 'hard', 'team', 'nole', 'rafa', '6-2 7-6'),
  (2020, 'Australian Open', 'hard', 'semi', 'nole', 'roger', '7-6 6-4 6-3'),
  (2020, 'Roland Garros', 'clay', 'final', 'rafa', 'nole', '6-0 6-2 7-5'),
  (2021, 'Rome', 'clay', 'final', 'rafa', 'nole', '7-5 1-6 6-3'),
  (2021, 'Roland Garros', 'clay', 'semi', 'nole', 'rafa', '3-6 6-3 7-6 6-2'),
  (2022, 'Roland Garros', 'clay', 'quarter', 'rafa', 'nole', '6-2 4-6 6-2 7-6'),
  (2024, 'Olympics', 'clay', 'r32', 'nole', 'rafa', '6-1 6-4'),
))
# fmt: on

# The hero: the four of them at Nadal's farewell, Roland Garros, May 2025. Not
# a free photo, so it's Getty's own embed (free for sites that sell nothing):
# the values of the code Lipis copied there. Another photo needs a new code.
# Their terms don't let us crop it or hide their line and credit; caption is
# their own switch for the text over the photo.
PHOTO = {
  'id': 'YhPY8A4VRkRkK5KQBv77sQ',
  'sig': 'sfaaFGdIcdA25v4SC8zXu6OgXr4UMxNBZgHCXTVI3K0=',
  'w': '594px',
  'h': '370px',
  'items': '2216995818',
  'caption': False,
  'tld': 'com',
  'is360': False,
}

YEARS = tuple(range(MATCHES[0].year, MATCHES[-1].year + 1))


def table(matches=MATCHES):
  """The all vs all: a row for each of the three, in the order of
  NAMES, with (wins, losses) against each of the others (None against himself)."""
  won = collections.Counter((match.winner, match.loser) for match in matches)
  rows = []
  for key in NAMES:
    wins = sum(won[key, other] for other in NAMES)
    losses = sum(won[other, key] for other in NAMES)
    share = 100 * wins / (wins + losses) if wins + losses else 0
    rows.append({'key': key, 'wins': wins, 'losses': losses, 'share': share})
  for row in rows:
    row['cells'] = [
      None
      if other['key'] == row['key']
      else (other['key'], won[row['key'], other['key']], won[other['key'], row['key']])
      for other in rows
    ]
  return rows


def timeline():
  """For each pair: its score and its matches by year, as (number in MATCHES,
  match), for every year of YEARS."""
  rows = []
  for one, two in PAIRS:
    years = {year: [] for year in YEARS}
    for number, match in enumerate(MATCHES):
      if {match.winner, match.loser} == {one, two}:
        years[match.year].append((number, match))
    played = [match for matches in years.values() for _, match in matches]
    wins = sum(match.winner == one for match in played)
    rows.append((one, two, wins, len(played) - wins, years))
  return rows


# The Slams from the first one of the three to the last one so far that one of
# them won, and who took the rest. In 2020 Wimbledon wasn't played.
OTHERS = {
  (2003, 'US Open'): 'Roddick',
  (2004, 'Roland Garros'): 'Gaudio',
  (2005, 'Australian Open'): 'Safin',
  (2009, 'US Open'): 'del Potro',
  (2012, 'US Open'): 'Murray',
  (2013, 'Wimbledon'): 'Murray',
  (2014, 'Australian Open'): 'Wawrinka',
  (2014, 'US Open'): 'Čilić',
  (2015, 'Roland Garros'): 'Wawrinka',
  (2016, 'Wimbledon'): 'Murray',
  (2016, 'US Open'): 'Wawrinka',
  (2020, 'US Open'): 'Thiem',
  (2021, 'US Open'): 'Medvedev',
  (2022, 'US Open'): 'Alcaraz',
  (2023, 'Wimbledon'): 'Alcaraz',
}
OTHER_FLAGS = {
  'Roddick': 'us',
  'Gaudio': 'ar',
  'Safin': 'ru',
  'del Potro': 'ar',
  'Murray': 'gb',
  'Wawrinka': 'ch',
  'Čilić': 'hr',
  'Thiem': 'at',
  'Medvedev': 'ru',
  'Alcaraz': 'es',
}
_SLAM_WINNERS = {
  (year, event): one.key
  for one in legends.PLAYERS
  for event, _, years in one.slams
  for year in years
}
_FIRST, _LAST = min(year for year, _ in _SLAM_WINNERS), max(year for year, _ in _SLAM_WINNERS)
# (year, ((key of one of the three or None, the name to show or None), ...)),
# a cell for each of SLAMS.
WALL = tuple(
  (
    year,
    tuple(
      (
        _SLAM_WINNERS.get((year, event)),
        NAMES.get(_SLAM_WINNERS.get((year, event))) or OTHERS.get((year, event)),
      )
      for event in SLAMS
    ),
  )
  for year in range(_FIRST, _LAST + 1)
)
SLAMS_WON = len(_SLAM_WINNERS)
SLAMS_PLAYED = SLAMS_WON + len(OTHERS)
CLEAN_YEARS = sum(all(key for key, _ in row) for _, row in WALL)


def longest_run():
  """The most Slams in a row that stayed between the three."""
  best = run = 0
  for _, row in WALL:
    for key, name in row:
      if name:  # skips the ones that weren't played
        run = run + 1 if key else 0
        best = max(best, run)
  return best


# Slam finals of those years with none of the three in them.
WITHOUT_THEM = (
  (2003, 'US Open'),  # Roddick-Ferrero
  (2004, 'Roland Garros'),  # Gaudio-Coria
  (2005, 'Australian Open'),  # Safin-Hewitt
  (2014, 'US Open'),  # Čilić-Nishikori
  (2016, 'Wimbledon'),  # Murray-Raonic
  (2020, 'US Open'),  # Thiem-Zverev
  (2022, 'US Open'),  # Alcaraz-Ruud
)

# How the big trophies were split: (what, from when to when, wins of each of
# the three, all of them). Each runs from the first one to the last one so far
# that one of the three won, except No. 1, which has the years 2004 to 2023.
SHARES = (
  ('Grand Slam', '2003–2023', dict(legends.SLAM_TITLES), SLAMS_PLAYED),
  ('Masters 1000', '2002–2023', {'rafa': 36, 'roger': 28, 'nole': 40}, 186),
  ('ATP Finals', '2003–2023', {'rafa': 0, 'roger': 6, 'nole': 7}, 21),
  ('No. 1 στο τέλος της χρονιάς', '2004–2023', {'rafa': 5, 'roger': 5, 'nole': 8}, 20),
)
# The trophies proper: No. 1 is a place, not a cup.
TROPHIES = sum(sum(won.values()) for _, _, won, _ in SHARES[:3])
TROPHIES_PLAYED = sum(played for *_, played in SHARES[:3])
# Everyone else who won a Slam in those years: (name, how many), most first.
THE_REST = tuple(
  sorted(collections.Counter(OTHERS.values()).items(), key=lambda one: (-one[1], one[0]))
)

NUMBERS = (
  (longest_run(), 'Grand Slam στη σειρά μόνο οι τρεις τους'),
  (CLEAN_YEARS, 'χρονιές που δεν άφησαν ούτε ένα Grand Slam σε άλλον'),
  (
    sum(any(key for key, _ in row) for _, row in WALL),
    'χρονιές σερί με ένα τουλάχιστον Grand Slam δικό τους',
  ),
  (
    SLAMS_PLAYED - len(WITHOUT_THEM),
    'από τους 81 τελικούς Grand Slam είχαν μέσα έναν τουλάχιστον από τους τρεις',
  ),
  (
    sum(match.event in SLAMS and match.round == 'final' for match in MATCHES),
    'τελικοί Grand Slam μεταξύ τους',
  ),
  (947, 'εβδομάδες στο No. 1'),
  (297, 'τίτλοι'),
  (14, 'του Sampras ήταν το ρεκόρ στα Grand Slam. Το πέρασαν και οι τρεις.'),
)

# (year, who won it or None, heading, text)
MOMENTS = (
  (
    2006,
    'rafa',
    'Πέντε ώρες στη Ρώμη',
    'Ο Roger είχε δύο match point. Ο Rafa το πήρε στο tie break του πέμπτου.',
  ),
  (
    2008,
    'rafa',
    'Ο τελικός',
    'Wimbledon, 4 ώρες και 48 λεπτά, σχεδόν νύχτα. Rafa, 9-7 στο πέμπτο.',
  ),
  (
    2011,
    'roger',
    'Το δάχτυλο του Roger',
    'Ο Nole είχε 41-0 μέσα στη χρονιά. Ο Roger τον σταμάτησε στον ημιτελικό του Παρισιού.',
  ),
  (
    2011,
    'nole',
    'Το forehand',
    'Ημιτελικός στη Νέα Υόρκη, δύο match point για τον Roger. Ο Nole έπαιξε το return με όλη του τη δύναμη και γύρισε το ματς.',
  ),
  (
    2012,
    'nole',
    '5 ώρες και 53 λεπτά',
    'Τελικός στη Μελβούρνη με τον Rafa. Στην απονομή τούς έφεραν καρέκλες.',
  ),
  (2013, 'rafa', '9-7 στο Παρίσι', 'Ημιτελικός, Rafa και Nole, και πέμπτο σετ χωρίς tie break.'),
  (
    2019,
    'nole',
    '13-12 στο πέμπτο',
    'Τελικός του Wimbledon, 4 ώρες και 57 λεπτά. Ο Roger είχε δύο match point στο σερβίς του.',
  ),
  (
    2020,
    'rafa',
    'Είκοσι και είκοσι',
    'Rafa, 6-0, 6-2, 7-5 τον Nole στο Παρίσι, και έπιασε τα 20 Grand Slam του Roger.',
  ),
  (
    2022,
    None,
    'Και οι τρεις στην ίδια ομάδα',
    'Laver Cup στο Λονδίνο, για το αντίο του Roger. Στον πάγκο έκλαιγαν όλοι.',
  ),
  (
    2024,
    'nole',
    'Το εξηκοστό',
    'Ολυμπιακοί στο Παρίσι, Nole και Rafa για τελευταία φορά, στο γήπεδο του Rafa.',
  ),
)

# Murray: his wins and losses against each of the three.
MURRAY = (('nole', 11, 25), ('rafa', 7, 17), ('roger', 11, 14))
MURRAY_WHY = (
  (5, 'χρονιές σερί, 2008 με 2012, οι τέσσερίς τους έκλεισαν στο Top 4'),
  (4, 'Grand Slam με τους τέσσερις στα ημιτελικά'),
  (14, 'τελικοί που κέρδισε απέναντι στους τρεις'),
  (41, 'εβδομάδες στο No. 1'),
)
MURRAY_MOMENTS = (
  (
    2008,
    'Η είσοδος',
    'Κερδίζει τον Rafa, τότε No. 1, στον ημιτελικό του US Open και μπαίνει στον πρώτο του μεγάλο τελικό.',
  ),
  (
    2012,
    'Το χρυσό στο Wimbledon',
    'Τέσσερις εβδομάδες αφού έχασε εκεί τον τελικό από τον Roger, τον κερδίζει 6-2, 6-1, 6-4 για το ολυμπιακό χρυσό. Στον ημιτελικό είχε κερδίσει τον Nole.',
  ),
  (2012, 'Το πρώτο Grand Slam', 'US Open, πέντε σετ με τον Nole.'),
  (
    2013,
    'Μετά από 77 χρόνια',
    'Κερδίζει τον Nole σε τρία σετ στο Wimbledon. Βρετανός είχε να το πάρει από το 1936.',
  ),
  (2015, 'Και στο χώμα', 'Τελικός στη Μαδρίτη, 6-3, 6-2 τον Rafa μέσα στην Ισπανία.'),
  (
    2016,
    'No. 1',
    'Το τελευταίο ματς της χρονιάς με τον Nole ήταν για την κορυφή. Το πήρε 6-3, 6-4. Από το 2004 έκλεινε No. 1 πάντα ένας από τους τρεις.',
  ),
)
