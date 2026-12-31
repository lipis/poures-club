"""The random segments of Poures TV (Lipis, 2026-12-31: "more random segments", "past games etc").
A match of long ago that somebody has to guess, a mate in one, a question for a lot of potatoes,
the ranking of some old day, a page of teletext, a face that comes out of the fog, two of us that a
slot machine puts on a court, and a number that nobody asked for.

Nobody chooses them, and we neither. One is at the end of every other break, where the works of
art aren't (tv_gallery.py), and a few of them have shows together. For the breaks there are more in
the programme than anybody sees before it is written again, all of them drawn by chance, and those
of the shows are the luck of the day. The browser knows which ones it has had, by their `draw`, and
none comes twice before all of them have been on, in a show neither (site/tv-hat.ts).

Whoever is at the table gets some seconds to say it out loud, and then the screen says it too
(data-tells, site/tv.ts). Each takes as long as any other: what is on goes by the clock, and
everybody has to see the same at the same time.

At the end there are five ads that say something else every time. What is said in them, and in the
questions that are only a joke, is in segments.py. All the rest is true and on the site already, for
everybody."""

from datetime import date
import logging
import random
import zlib

import flask

import chess_club
import clubs
import config
import former
from i18n import format_date
from i18n import format_number
from i18n import get_lang
from i18n import gettext as _
from i18n import surface_name
from i18n import WEEKDAYS
import match_cache
from once import once
import races
import segments
import summits
import tv_desk

from .club_home import url_of
from .history import founder_members
from .history import garmin_members
from .progress import elo_history
from .records import kept_records
from .tv_shows import dice_of
from .tv_shows import has_a_page
from .tv_shows import name_of
from .tv_shows import players_of_chess
from .tv_shows import Scene
from .tv_shows import show
from .tv_spots import days_ago
from .tv_spots import h2h_url
from .tv_spots import KINDS
from .tv_spots import match_url
from .tv_spots import ranked
from .tv_spots import ready
from .tv_spots import REST
from .tv_spots import spot
from .watch import rankings

SECONDS = 14
TELLS = 8  # and after so many it is out
EACH = 5  # of every kind, for the breaks
TRIES = 12  # and then there is nothing to draw from
OLD = 30  # days, before a match is one of the old ones
UPSET = 60  # Elo that the one who won had less
PODIUM = 3
LINES = 6  # on a page of teletext
SOME = 6  # in a show of everything
PAGES = 4
SIGN = 7  # seconds for each of the twelve
TROUBLES = 5  # on the poster of the pill
WORST = 3  # of them, that everybody knows

# Everything that can be drawn: {its name: a function that takes a viewer and the dice}.
SEGMENTS = {}
# The ads at the end, by their names.
JOKES = ('excuses', 'stars', 'lost', 'interruption', 'fukitol')
# What the question for the potatoes can be about.
QUESTIONS = []


def segment(name, club, sign, title, tells=TELLS):
  """Puts a function on the list, and among the ads. It gives what its template asks for, with
  `draw`, which is which one of them it is, or None when there is nothing to draw from."""

  def add(draw):
    def drawn_at(viewer, dice):
      what = draw(viewer, dice)
      return what and dict(what, tells=tells)

    SEGMENTS[name] = drawn_at
    spot(name, club, sign, title, SECONDS)(lambda viewer: about(drawn_at(viewer, random)))
    return draw

  return add


def about(what):
  """It is for nobody in particular."""
  if not what:
    return None
  return dict({'url': ''} | what, near=REST, why=why(), news='')


def why():
  return _('Το βλέπεις κατά τύχη.')


def drawn(name, viewer, dice):
  """One of this kind, or None. One that breaks is only one that nobody sees."""
  try:
    return SEGMENTS[name](viewer, dice)
  except Exception:
    logging.exception('tv.segment failed name=%s', name)
    return None


def for_breaks(viewer):
  """Some of every kind that is in, no two of them the same."""
  found = []
  for kind in KINDS:
    if kind.name not in SEGMENTS or not tv_desk.is_on(tv_desk.SPOT, kind.name):
      continue
    whats = {}
    for _n in range(TRIES):
      what = drawn(kind.name, viewer, random)
      if not what or len(whats) == EACH:
        break
      whats[what['draw']] = what
    found += [ready(kind, about(what)) for what in whats.values()]
  return found


###############################################################################
# What they are drawn from
###############################################################################
@once
def people():
  """{the key of everybody who has ever played: them}, for as long as they have a page."""
  keys = dict.fromkeys(key for row in match_cache.rows() for key in row[1:3])
  return {db.key: db for db in former.members(keys) if has_a_page(db)}


def podium(key):
  """The best three of one of the all-time records, by its key (records.py)."""
  found = [one for _name, group in kept_records()['groups'] for one in group]
  return next((one['top'] for one in found if one['key'] == key), [])


def most(key):
  """The record itself, or 0."""
  best = podium(key)
  return best[0]['value'] if best else 0


@once
def games():
  """[(a game of chess that is over, the two of us who played it)], the first one first."""
  known = players_of_chess()
  found = []
  for game in chess_club.finished():
    dbs = [known.get((game.get(side) or '').lower()) for side in ('White', 'Black')]
    if all(dbs) and chess_club.game_date(game):
      found.append((game, dbs))
  return found


@once
def at_the_board():
  """How many of games() each of us has played, by their key."""
  return segments.Counter(db.key for _game, dbs in games() for db in dbs)


def won_by(game):
  """Which of the two in a game of chess, White is 0, or None."""
  return {'1-0': 0, '0-1': 1}.get(game['Result'])


def worked_out(name, work_out):
  """Something of all the matches, once for as long as nobody plays."""
  return match_cache.cached('tv_segments.' + name, lambda: work_out(match_cache.rows()))


def days():
  return worked_out('days', segments.days_of)


def counts():
  return worked_out('counts', segments.counts)


def some_match(viewer, dice):
  """(the number of an old match, its row), between two who have a page. Or None."""
  rows, known = match_cache.rows(), people()
  for number in dice.sample(range(len(rows)), min(TRIES, len(rows))):
    row = rows[number]
    if row[1] in known and row[2] in known and days_ago(viewer, row[0]) > OLD:
      return number, row
  return None


def standing(day):
  """[(who, their Elo)] on the ranking of a day of long ago, without whoever has left us."""
  known = people()
  found = segments.standing(elo_history(), day, config.ACTIVE_DAYS)
  return [(known[key], elo) for key, elo in found if key in known]


def some_day(viewer, dice, most=PODIUM):
  """(a day of long ago on which somebody played, the ranking on it), or None."""
  old = [day for day in days() if days_ago(viewer, day) > OLD]
  for day in dice.sample(old, min(TRIES, len(old))):
    found = standing(day)
    if len(found) >= most:
      return day, found
  return None


###############################################################################
# Who won?
###############################################################################
@segment('guess', None, 'WHO WON', 'Ποιος κέρδισε;')
def guess(viewer, dice):
  """Two of us and something that is long over: a match, a game of chess, or how fast and how far
  each of them has been."""
  ways = [old_match, old_match, old_game, old_race]
  dice.shuffle(ways)
  return next(filter(None, (way(viewer, dice) for way in ways)), None)


def old_match(viewer, dice):
  found = some_match(viewer, dice)
  if not found:
    return None
  number, row = found
  match_db = match_cache.matches()[number]
  # The one who won is on the left as often as on the right.
  sides = dice.sample((0, 1), 2)
  keys, sets, elos = ([part[n] for n in sides] for part in (row[1:3], row[3:5], row[5:7]))
  won = None if sets[0] == sets[1] else sets.index(max(sets))
  gap = 0 if won is None else round(elos[1 - won] - elos[won])
  return dict(
    draw='guess %s' % match_db.key.id(),
    url=match_url(match_db),
    dbs=[people()[key] for key in keys],
    marks=('', ''),
    scores=sets,
    won=won,
    head=_('Ποιος κέρδισε;'),
    top='%s · %s' % (_('Τένις'), format_date(row[0])),
    more=(
      _('Με {n} Elo λιγότερα. Κανείς δεν το είδε να έρχεται.', n=gap)
      if gap >= UPSET
      else surface_name(match_db.surface)
    ),
  )


def old_game(viewer, dice):
  if not games():
    return None
  number = dice.randrange(len(games()))
  game, dbs = games()[number]
  won, how = won_by(game), game.get('Termination') or ''
  moves = (len(segments.moves_in(game['_moves'])) + 1) // 2
  if won is None:
    more = _('Μετά από {n} κινήσεις, κανένας.', n=moves)
  elif 'checkmate' in how:
    more = _('Ματ, μετά από {n} κινήσεις.', n=moves)
  elif 'time' in how:
    more = _('Τελείωσε ο χρόνος, όχι οι ιδέες.')
  else:
    more = _('Παραίτηση, μετά από {n} κινήσεις.', n=moves)
  return dict(
    draw='guess chess %d' % number,
    url=url_of(clubs.CHESS),
    dbs=dbs,
    marks=(_('Λευκά'), _('Μαύρα')),
    scores=('½', '½') if won is None else ('1', '0') if won == 0 else ('0', '1'),
    won=won,
    head=_('Ποιος κέρδισε;'),
    top='%s · %s' % (_('Σκάκι'), format_date(chess_club.game_date(game))),
    more=more,
  )


# What is asked about the numbers of a watch, by what they measure.
ASKED = {'time': 'Ποιος το έκανε πιο γρήγορα;', 'distance': 'Ποιος πήγε πιο μακριά;'}
ASKED['climb'] = 'Ποιος ανέβηκε πιο πολύ;'
WATCHES = ((clubs.MARATHON, 'Τρέξιμο'), (clubs.CYCLING, 'Ποδήλατο'), (clubs.TRAILS, 'Βουνό'))


def old_race(viewer, dice):
  club, name = dice.choice(WATCHES)
  boards = [
    (board, [row for row in board['rows'] if has_a_page(row['member'])])
    for board in rankings(club, garmin_members(club))
    if board['kind'] in ASKED
  ]
  boards = [(board, rows) for board, rows in boards if len({row['shown'] for row in rows}) > 1]
  if not boards:
    return None
  board, rows = dice.choice(boards)
  first = dice.choice(rows)
  # The rows are in order, the best one first.
  pair = dice.sample([first, dice.choice([r for r in rows if r['shown'] != first['shown']])], 2)
  return dict(
    draw='guess %s %s %s' % (club, board['key'], '-'.join(str(r['member'].key.id()) for r in pair)),
    url=url_of(club),
    dbs=[row['member'] for row in pair],
    marks=('', ''),
    scores=[('%s %s' % (row['shown'], row['unit'])).strip() for row in pair],
    won=int(rows.index(pair[1]) < rows.index(pair[0])),
    head=_(ASKED[board['kind']]),
    top='%s · %s' % (_(name), _(board['name'])),
    more='',
  )


###############################################################################
# Mate in one
###############################################################################
@segment('mate', clubs.CHESS, 'MATE IN ONE', 'Ματ σε μία')
def mate(viewer, dice):
  """The board one move before the end of a game of ours, and then the move."""
  found = [n for n, (game, _dbs) in enumerate(games()) if segments.is_mate(game)]
  if not found:
    return None
  number = dice.choice(found)
  game, dbs = games()[number]
  end = chess_club.ending(game['_moves'], 1)
  if not end:
    return None
  return dict(
    draw='mate %d' % number,
    url=url_of(clubs.CHESS),
    dbs=dbs,
    won=won_by(game),
    day=chess_club.game_date(game),
    end=end,
    move=end['steps'][-1]['san'],
  )


###############################################################################
# For a lot of potatoes
###############################################################################
@segment('quiz', None, 'FINAL ANSWER', 'Ποιος θέλει να γίνει πουρές;')
def quiz(viewer, dice, questions=None):
  """A question with four answers. Whoever is right wins nothing at all."""
  for ask in dice.sample(questions or QUESTIONS, len(questions or QUESTIONS)):
    found = ask(viewer, dice)
    if found:
      text, answers, right, more = found
      return dict(
        draw='quiz %08x' % zlib.crc32(text.encode()),
        text=text,
        answers=list(zip(_('ΑΒΓΔ'), answers)),
        right=right,
        more=more,
        prize=dice.choice(segments.PRIZES),
      )
  return None


def question(times=1):
  """Puts a function on the list, more than once when it has a lot to ask. It gives (the question,
  four answers, which of them is right, what is said once it is out), or None."""

  def add(ask):
    QUESTIONS.extend([ask] * times)
    return ask

  return add


def asked(one):
  """One of the riddles in segments.py."""
  return _(one.text), [_(answer) for answer in one.answers], one.right, _(one.more)


@question(times=4)
def riddle(viewer, dice):
  return asked(dice.choice(segments.RIDDLES))


# Of the all-time records (records.py): what is asked about whoever has one, and how many.
TOPS = {
  'wins': ('Ποιος έχει τις πιο πολλές νίκες στο τένις;', 'Με {n} νίκες.'),
  'win_streak': ('Ποιος έχει κάνει το πιο μεγάλο σερί;', '{n} νίκες στη σειρά.'),
  'no1_days': ('Ποιος έχει μείνει πιο πολλές μέρες στο No. 1;', '{n} μέρες στην κορυφή.'),
  'sets': ('Ποιος έχει πάρει τα πιο πολλά σετ;', '{n} σετ.'),
  'days_played': ('Ποιος έχει πάει τις πιο πολλές μέρες στο γήπεδο;', '{n} μέρες.'),
  'day_matches': (
    'Ποιος έπαιξε τους πιο πολλούς αγώνες σε μία μέρα;',
    '{n} αγώνες, και μετά ύπνο.',
  ),
  'opponents': ('Ποιος έχει παίξει με τους πιο πολλούς;', 'Με {n} διαφορετικούς.'),
}


@question(times=3)
def who_has_most(viewer, dice):
  """Somebody who has more than all the others."""
  key = dice.choice(sorted(TOPS))
  best = podium(key)
  known = people()
  if not best or best[0]['players'][0] not in known:
    return None
  if len(best) > 1 and best[1]['value'] == best[0]['value']:
    return None
  right = best[0]['players'][0]
  found = segments.among(right, [db.key for db in ranked()], dice)
  if not found:
    return None
  text, more = TOPS[key]
  names = [name_of(known[one]) for one in found[0] if one in known]
  if len(names) < segments.ANSWERS:
    return None
  return _(text), names, found[1], _(more, n=format_number(best[0]['value']))


@question()
def who_was_first(viewer, dice):
  """The No. 1 of a New Year's Day."""
  years = sorted({day.year for day in days()})[1:]
  years = [year for year in years if year <= viewer.today.year]
  if not years:
    return None
  day = viewer.today.replace(year=dice.choice(years), month=1, day=1)
  dbs = [db for db, _elo in standing(day)]
  found = dbs and segments.among(dbs[0].key, [db.key for db in dbs[1:]], dice)
  if not found:
    return None
  names = {db.key: name_of(db) for db in dbs}
  return (
    _('Ποιος ήταν No. 1 την Πρωτοχρονιά του {year};', year=day.year),
    [names[key] for key in found[0]],
    found[1],
    _('Και το έλεγε σε όλους.'),
  )


@question(times=3)
def how_many(viewer, dice):
  """Any number that is worth a guess."""
  long_games = [len(segments.moves_in(game['_moves'])) // 2 for game, _dbs in games()]
  mates = sum(segments.is_mate(game) for game, _dbs in games())
  number, text, more = dice.choice(
    (
      (counts().matches, _('Πόσους αγώνες τένις έχουμε παίξει;'), _('Ως τώρα.')),
      (counts().sets, _('Πόσα σετ έχουμε παίξει συνολικά;'), _('Και το ένα ήταν άουτ.')),
      (len(games()), _('Πόσες παρτίδες σκάκι έχουμε τελειώσει μεταξύ μας;'), _('Ως τώρα.')),
      (mates, _('Πόσες παρτίδες μας στο σκάκι τελείωσαν με ματ;'), _('Οι άλλες, από ευγένεια.')),
      (
        max(long_games, default=0),
        _('Πόσες κινήσεις κράτησε η πιο μεγάλη μας παρτίδα στο σκάκι;'),
        _('Κανείς δεν θυμάται την πρώτη.'),
      ),
      (
        most('break'),
        _('Πόσες μέρες κράτησε η πιο μεγάλη παύση μας από το τένις;'),
        _('Οι ρακέτες νόμιζαν ότι τελείωσε.'),
      ),
      (
        most('busiest_day'),
        _('Πόσους αγώνες παίξαμε στην πιο γεμάτη μας μέρα;'),
        _('Και μετά φάγαμε.'),
      ),
    )
  )
  if number < 4:
    return None
  answers, right = segments.among_numbers(number, dice)
  return text, [format_number(one) for one in answers], right, more


@question()
def which_weekday(viewer, dice):
  right = segments.only_first(counts().weekdays)
  if right is None:
    return None
  answers, at = segments.among(right, range(7), dice, order=lambda day: day)
  share = round(100 * counts().weekdays[right] / counts().matches)
  return (
    _('Ποια μέρα παίζουμε πιο πολύ τένις;'),
    [weekday(day) for day in answers],
    at,
    _('Τότε γίνεται το {n}% των αγώνων.', n=share),
  )


def weekday(day):
  """Its name, Monday is 0."""
  name = WEEKDAYS[get_lang()][day]
  return name[0].upper() + name[1:]


@question()
def which_year(viewer, dice):
  years = segments.Counter(row[0].year for row in match_cache.rows())
  right = segments.only_first(years)
  found = right and segments.among(right, years, dice, order=lambda year: year)
  if not found:
    return None
  return (
    _('Ποια χρονιά παίξαμε το πιο πολύ τένις;'),
    [str(year) for year in found[0]],
    found[1],
    _('{n} αγώνες.', n=format_number(years[right])),
  )


@question(times=2)
def how_often(viewer, dice):
  """How many times two of us have met."""
  known, met = people(), worked_out('met', segments.met)
  pairs = sorted(
    (sorted(pair, key=lambda key: key.id()) for pair, times in met.items() if times > 3),
    key=lambda pair: [key.id() for key in pair],
  )
  pairs = [pair for pair in pairs if all(key in known for key in pair)]
  if not pairs:
    return None
  pair = dice.choice(pairs)
  answers, right = segments.among_numbers(met[frozenset(pair)], dice)
  first, second = (name_of(known[key]) for key in pair)
  return (
    _('Πόσες φορές έχουν παίξει τένις: {a} – {b};', a=first, b=second),
    [format_number(one) for one in answers],
    right,
    _('Και θα ξαναπαίξουν.'),
  )


@question(times=3)
def how_it_ended(viewer, dice):
  """The score of an old match."""
  found = some_match(viewer, dice)
  if not found:
    return None
  _number, row = found
  sets = row[3:5]
  ways = segments.scores(sets) if sets[0] != sets[1] else []
  picked = segments.among(tuple(sets), ways, dice, order=lambda way: (way[1] - way[0], way))
  if not picked:
    return None
  first, second = (name_of(people()[key]) for key in row[1:3])
  return (
    _('{day}: πώς τελείωσε το {a} – {b};', day=format_date(row[0]), a=first, b=second),
    ['%d–%d' % way for way in picked[0]],
    picked[1],
    _('Στο τένις, αν κάποιος το ξέχασε.'),
  )


@once
def in_warcraft():
  """[(one of us, their race in the game that we all began with)], of those that the programme
  knows anyway: the founders, and whoever has ever played tennis."""
  known = people() | {db.key: db for db in founder_members() if has_a_page(db)}
  found = [(db, db.wc3_race) for db in known.values() if db.active]
  return [(db, race) for db, race in found if race and race[0] != 'random']


@question(times=2)
def which_race(viewer, dice):
  """The four of Warcraft III, always in the order of the game."""
  if not in_warcraft():
    return None
  db, race = dice.choice(in_warcraft())
  names = [name for key, _icon, name, _colour in races.RACES if key != 'random']
  return (
    _('Ποια φυλή παίζει στο Warcraft III: {name};', name=name_of(db)),
    names,
    names.index(race[2]),
    _('Από το {year}, και δεν αλλάζει.', year=config.FOUNDED_YEAR),
  )


###############################################################################
# The time machine
###############################################################################
@segment('machine', clubs.TENNIS, '88 MPH', 'Η μηχανή του χρόνου', tells=5)
def machine(viewer, dice):
  """The first three of the ranking, as they stood at the end of some old day."""
  found = some_day(viewer, dice)
  if not found:
    return None
  day, table = found
  known = people()
  rows = [match_cache.rows()[number] for number in days()[day]]
  rows = [row for row in rows if row[1] in known and row[2] in known]
  played = ''
  if rows:
    one = dice.choice(rows)
    first, second = sorted(zip(one[1:3], one[3:5]), key=lambda side: -side[1])
    played = '%s – %s %d–%d' % (
      name_of(known[first[0]]),
      name_of(known[second[0]]),
      first[1],
      second[1],
    )
  return dict(
    draw='machine %s' % day.isoformat(),
    url=flask.url_for('progress'),
    day=day,
    now=viewer.today,
    top=table[:PODIUM],
    played=played,
  )


###############################################################################
# Teletext
###############################################################################
@segment('teletext', None, 'PAGE 302', 'Poures Text', tells=2)
def teletext(viewer, dice):
  """A page as they were: what somebody won on some old day, and what is for sale."""
  pages = [page_of_tennis, page_of_tennis, page_of_chess, page_of_ranking, page_of_ads]
  dice.shuffle(pages)
  return next(filter(None, (page(viewer, dice) for page in pages)), None)


def page(number, head, sub, lines, url=''):
  """lines: [(what is on the left, what is on the right, or nothing)]."""
  return dict(
    draw='teletext %d %s' % (number, zlib.crc32(repr(lines).encode())),
    url=url,
    page=number,
    head=head,
    sub=sub,
    lines=lines,
  )


def page_of_tennis(viewer, dice):
  """All that was played on one day."""
  known, rows = people(), match_cache.rows()
  # The more matches on a day, the more often it is on.
  found = some_match(viewer, dice)
  if not found:
    return None
  number, (day, *_rest) = found
  lines = []
  for row in (rows[number] for number in days()[day]):
    if row[1] in known and row[2] in known:
      names = ' – '.join(name_of(known[key]) for key in row[1:3])
      lines.append((names, '%d–%d' % row[3:5]))
  # The shows are one for everybody, and the page of the club isn't (club_home.ranking_url()).
  url = match_url(match_cache.matches()[number])
  return page(302, _('Τένις'), format_date(day, 'full'), lines[:LINES], url)


def page_of_chess(viewer, dice):
  """The games that ended in one month."""
  if not games():
    return None
  day = chess_club.game_date(dice.choice(games())[0])
  lines = []
  for game, dbs in games():
    ended = chess_club.game_date(game)
    if (ended.year, ended.month) == (day.year, day.month):
      score = {0: '1–0', 1: '0–1'}.get(won_by(game), '½–½')
      lines.append((' – '.join(map(name_of, dbs)), score))
  sub = '%s %d' % (_(summits.MONTHS[day.month - 1]), day.year)
  return page(310, _('Σκάκι'), sub, lines[-LINES:], url_of(clubs.CHESS))


def page_of_ranking(viewer, dice):
  found = some_day(viewer, dice, LINES)
  if not found:
    return None
  day, table = found
  lines = [
    ('%d. %s' % (place, name_of(db)), format_number(elo))
    for place, (db, elo) in enumerate(table[:LINES], 1)
  ]
  return page(303, _('Η κατάταξη'), format_date(day), lines, flask.url_for('progress'))


def page_of_ads(viewer, dice):
  lines = [(_(line), '') for line in dice.sample(segments.SMALL_ADS, 4)]
  return page(888, _('Μικρές αγγελίες'), _('Δεν τις έλεγξε κανείς'), lines)


###############################################################################
# Who is it?
###############################################################################
@once
def faces():
  """Everybody with a photo of their own, tennis or chess."""
  found = {**people(), **{db.key: db for db in players_of_chess().values() if has_a_page(db)}}
  return [db for db in sorted(found.values(), key=lambda db: db.key.id()) if db.has_photo()]


@segment('who', None, 'WHO IS IT', 'Ποιος είναι;')
def who(viewer, dice):
  """The face of one of us, from six dots to all of them."""
  if not faces():
    return None
  db = dice.choice(faces())
  matches, first = worked_out('played', segments.played).get(db.key, (0, None))
  at_chess = at_the_board()[db.key]
  text = _('Μέλος, κι ας λέει ό,τι θέλει.')
  if matches > 1:
    text = _('{n} αγώνες τένις, από το {year}.', n=format_number(matches), year=first.year)
  elif at_chess > 1:
    text = _('{n} παρτίδες σκάκι, χωρίς να ιδρώσει.', n=at_chess)
  return dict(
    draw='who %s' % db.key.id(),
    url=flask.url_for('player_profile', username=db.username),
    db=db,
    text=text,
  )


###############################################################################
# The next match, as the machine has it
###############################################################################
@segment('pair', clubs.TENNIS, 'JACKPOT', 'Ποιος με ποιον;', tells=7)
def pair(viewer, dice):
  """Two who still play, and what happened the last time that they did."""
  found = [db for db in ranked() if days_ago(viewer, db.seen) <= config.ACTIVE_DAYS]
  if len(found) < 2:
    found = ranked()
  if len(found) < 2:
    return None
  dbs = dice.sample(found, 2)
  keys = {db.key for db in dbs}
  last = next((row for row in reversed(match_cache.rows()) if {*row[1:3]} == keys), None)
  text = _('Δεν έχουν παίξει ποτέ. Η μηχανή απορεί.')
  if last:
    sets = last[3:5] if last[1] == dbs[0].key else last[4:2:-1]
    text = _('Την τελευταία φορά: {score}, {day}.', score='%d–%d' % sets, day=format_date(last[0]))
  others = [db for db in ranked() if db.key not in keys] or found
  return dict(
    draw='pair %s' % '-'.join(str(db.key.id()) for db in dbs),
    url=h2h_url(*dbs),
    dbs=dbs,
    # What goes by before each of them.
    reels=[[*(dice.choice(others) for _n in range(7)), db] for db in dbs],
    text=text,
  )


###############################################################################
# Useless facts
###############################################################################
@segment('useless', None, 'USELESS FACTS', 'Άχρηστη πληροφορία', tells=3)
def useless(viewer, dice):
  """A number as big as the screen. What it is, comes later."""
  name, number, text = dice.choice([one for one in facts(viewer) if one[1] is not None])
  return dict(
    draw='useless %s' % name,
    number=number,
    text=text,
    which=format_number(dice.randrange(1, 9999)),
  )


def in_chess():
  """(how many moves we have made, how many of them with a knight, how many games ended because
  the time was over)."""

  def work_out():
    moves = [move for game, _dbs in games() for move in segments.moves_in(game['_moves'])]
    on_time = sum('time' in (game.get('Termination') or '') for game, _dbs in games())
    return len(moves), sum(move[0] == 'N' for move in moves), on_time

  return match_cache.cached('tv_segments.chess', work_out, extra=len(games()))


def facts(viewer):
  """[(its name, the number, what it counts)]. Of most of them we have at least two."""
  found, rows = counts(), match_cache.rows()
  moves, knights, on_time = in_chess()
  since = days_ago(viewer, rows[0][0]) if rows else 0
  pause = most('break')
  nights = round(found.sets * segments.MINUTES / 60 / 24)
  tower = round(found.matches * segments.BALLS * segments.BALL)
  eaten = round(found.sets * 2 * segments.BURNT / segments.POTATO)
  said = [
    ('sleep', nights, _('μέρες χωρίς ύπνο, αν παίζαμε όλα τα σετ μας στη σειρά.', n=nights)),
    ('time', on_time, _('παρτίδες σκάκι χάθηκαν επειδή κάποιος ξέχασε ότι παίζει.', n=on_time)),
    ('moves', moves, _('κινήσεις έχουμε κάνει στο σκάκι. Μηδέν θερμίδες.', n=moves)),
    ('knights', knights, _('φορές κουνήσαμε άλογο. Κανένα δεν παραπονέθηκε.', n=knights)),
    ('since', since, _('μέρες από τον πρώτο μας αγώνα. Τα γόνατα τις θυμούνται όλες.', n=since)),
    (
      'unlucky',
      found.unlucky,
      _('φορές χάσαμε σε 13 του μήνα. Και άλλες τόσες κερδίσαμε.', n=found.unlucky),
    ),
    ('pause', pause, _('μέρες μείναμε κάποτε χωρίς τένις. Η πατάτα έβγαλε ρίζες.', n=pause)),
    (
      'tower',
      tower,
      _('μέτρα, αν στοιβάξουμε όλες τις μπάλες μας. Το δοκιμάσαμε. Πέφτουν.', n=tower),
    ),
    ('eaten', eaten, _('πατάτες κάψαμε στο γήπεδο, σε θερμίδες. Τις φάγαμε όλες πίσω.', n=eaten)),
  ]
  shown = [(name, format_number(n), text) for name, n, text in said if n > 1]
  if found.won:
    share = round(100 * found.sweeps / found.won)
    text = _('των αγώνων τελείωσαν χωρίς να πάρει σετ ο άλλος. Δεν λέμε ονόματα.')
    shown.append(('sweeps', '%d%%' % share, text))
  busy = segments.only_first(found.weekdays)
  if busy is not None:
    share = round(100 * found.weekdays[busy] / found.matches)
    text = _('των αγώνων μας έγιναν την ίδια μέρα: {day}.', day=WEEKDAYS[get_lang()][busy])
    shown.append(('weekday', '%d%%' % share, text))
  # This one we always have.
  return [*shown, ('potato', '0', _('πατάτες έχουν κερδίσει αγώνα ως τώρα. Προπονούνται.'))]


###############################################################################
# Ads that say something else every time
###############################################################################
@spot('excuses', None, 'EXCUSES LTD', 'Δικαιολογίες Α.Ε.')
def excuses(viewer):
  """For whoever lost, or is about to: one from the stock, with its number."""
  text = _(random.choice(segments.EXCUSES))
  return about(dict(text=text, which='%03d' % random.randrange(1, 1000)))


def star(number, line, score):
  """What the stars say to one of the twelve."""
  sign = segments.SIGNS[number]
  return dict(
    sky=sign.sky,
    name=_(sign.name),
    since=date(2024, *sign.first),  # of any year
    until=date(2024, *segments.last_day(number)),
    text=_(line),
    score=score,
  )


@spot('stars', None, 'HOROSCOPE', 'Τα ζώδια της πατάτας')
def stars(viewer):
  dice = random
  number = dice.randrange(len(segments.SIGNS))
  return about(star(number, dice.choice(segments.STARS), dice.choice(segments.LUCKY)))


@spot('lost', None, 'LOST AND FOUND', 'Απολεσθέντα')
def lost(viewer):
  """A paper on the board outside the changing rooms."""
  one = random.choice(segments.NOTICES)
  return about(dict(is_lost=one.is_lost, what=_(one.what), text=_(one.line)))


@spot('interruption', None, 'NO SIGNAL', 'Διακοπή', seconds=10)
def interruption(viewer):
  """Nothing is wrong. It is an ad for an old TV."""
  return about(dict(text=_(random.choice(segments.REASONS))))


@spot('fukitol', None, 'FUKITOL', 'Υγεία και αδιαφορία', SECONDS)
def fukitol(viewer):
  """The pill for whatever went wrong. There is a potato in it and nothing else."""
  worst, rest = segments.TROUBLES[:WORST], segments.TROUBLES[WORST:]
  troubles = [_(one) for one in (*worst, *random.sample(rest, TROUBLES - WORST))]
  return about(dict(troubles=troubles, text=_(random.choice(segments.RELIEF))))


###############################################################################
# On the air
###############################################################################
def scenes(viewer, dice, names):
  """One of each of these for a show, and no two the same."""
  had = set()
  for name in names:
    if not tv_desk.is_on(tv_desk.SPOT, name):
      continue
    for _n in range(TRIES):
      what = drawn(name, viewer, dice)
      if not what or what['draw'] not in had:
        break
    if what and what['draw'] not in had:
      had.add(what['draw'])
      yield scene_of(name, what)


def scene_of(name, what, seconds=SECONDS):
  [kind] = [kind for kind in KINDS if kind.name == name]
  return Scene('spot', seconds, what.get('url', ''), _(kind.title), dict(what, spot=name))


@show('random', 'Τυχαίο; Δεν νομίζω.', 'RANDOM', 'dice-5-fill')
def at_random(viewer):
  """Some of all that there is, no two of a kind."""
  dice = dice_of(viewer, 'random')
  yield from scenes(viewer, dice, dice.sample(sorted(SEGMENTS), SOME))


@show('quiz', 'Ποιος θέλει να γίνει πουρές;', 'QUIZ', 'patch-question-fill')
def quiz_night(viewer):
  """Everything that has an answer."""
  names = ('quiz', 'guess', 'quiz', 'mate', 'who', 'quiz')
  yield from scenes(viewer, dice_of(viewer, 'quiz'), names)


@show('teletext', 'Poures Text', 'PAGE 100', 'card-text')
def text_all_night(viewer):
  """For whoever fell asleep in front of it."""
  yield from scenes(viewer, dice_of(viewer, 'teletext'), ['teletext'] * PAGES)


@show('stars', 'Τα ζώδια της πατάτας', 'HOROSCOPE', 'stars')
def all_the_stars(viewer):
  """The twelve of them, from the one of today on."""
  dice = dice_of(viewer, 'stars')
  lines = dice.sample(segments.STARS, len(segments.SIGNS))
  first = segments.sign_of(viewer.today)
  for n, line in enumerate(lines):
    number = (first + n) % len(segments.SIGNS)
    yield scene_of('stars', star(number, line, dice.choice(segments.LUCKY)), SIGN)
