"""The match under construction, on Poures TV: two potatoes that play on a court which isn't ready
yet, all of it triangles (virtual_match.py has what happens on it).

It is there "until we're gonna get replays actually" (2027-01-01): at four in the afternoon it is on
while nobody has counted a match of ours to its last point (tv_guide.py), and whoever has the desk
of the channel can put it on now, at any time.

Nobody may take it for a live one (the same day: "So everybody will know that it's not live in any
way"). So it says VIRTUAL and NOT LIVE for as long as it is on, the scoreboard says that it is under
construction, and nowhere near it is a LIVE. It is no live_db: there are no bets on it, no stand and
no notifications, and nothing that counts matches knows of it.

Only the court is in 3D (site/virtual-court.ts). The scoreboard, the line with the sets and the
numbers of a break are those of any other match. film() is all that the screen gets, and
site/virtual-match.ts plays it: whatever second it is asked for, it knows where everything is."""

import types

import flask
from google.appengine.api import memcache

import config
import i18n
from i18n import gettext as _
import live_score
import slam_store
import virtual_match

from . import live
from .tv_replay import BIG
from .tv_replay import tag_of

from main import app

NAMES = ('Πουρές', 'Τηγανητή')  # mashed and fried
KEPT = 3600
DAYS = (-1, 1)  # that somebody can still have open, or have already, somewhere else in the world
ROWS = {
  'aces': 'Άσοι',
  'doubles': 'Διπλά λάθη',
  'first_in': 'Πρώτο σερβίς μέσα',
  'first_won': 'Πόντοι με το πρώτο σερβίς',
  'second_won': 'Πόντοι με το δεύτερο σερβίς',
  'fastest': 'Το πιο γρήγορο σερβίς',
  'winners': 'Κερδισμένα χτυπήματα',
  'unforced': 'Αβίαστα λάθη',
  'ran': 'Έτρεξαν',
  'break_won': live.STATS['break_won'],
  'points_won': live.STATS['points_won'],
}
UNITS = {'fastest': 'km/h', 'ran': 'm'}
FEWER = ('doubles', 'unforced')  # the best is whoever has fewer
PAGES = {'serve': 'Σερβίς', 'rally': 'Ράλι'}


def names():
  return [_(name) for name in NAMES]


def sides():
  return [
    {'side': n, 'name': name, 'photo': '/p/img/tv/virtual-%d.svg' % n, 'flag': ''}
    for n, name in enumerate(names())
  ]


def look(score):
  """All that the scoreboard and the umpire have to say of a score."""
  columns, big = live.columns(score), live.big_text(types.SimpleNamespace(slam=None), score)
  return {
    'sets': [list(numbers) for numbers, _small, _winner in columns],
    'ties': [small for _numbers, small, _winner in columns],
    'won': [winner for _numbers, _small, winner in columns],
    'points': score.shown_points(),
    'serves': score.serving,
    'big': big,
    'tag': tag_of(score) or live.news_text(score) or '',
    'call': live_score.call(score, names()),
    'set': min(len(score.sets), len(columns) - 1),
    'winner': score.winner,
  }


def rows_of(page):
  """The numbers of a page as the breaks of a live match write them."""
  found = []
  for key, values, of in page:
    row = live.stat_row(key, _(ROWS[key]), values, of)
    if key in UNITS:
      for value in row['sides']:
        value['small'] = UNITS[key]
    if key == 'ran':
      row['best'] = None
    elif key in FEWER and row['best'] is not None:
      row['best'] = 1 - row['best']
    found.append(row)
  return found


def film(day):
  """What the screen plays, and what its template asks for. day: a number, date.toordinal()."""
  key = 'tv:virtual:%s:%d:%s' % (config.CURRENT_VERSION_ID, day, i18n.get_lang())
  found = memcache.get(key)
  if found is None:
    found = written(day)
    memcache.set(key, found, time=KEPT)
  return found


def written(day):
  """scenes: of virtual_match.play(), each with its board, what the umpire says of it ('call'), and
  the numbers of the pages that are on in it, [[which one, when]]."""
  _score, scenes = virtual_match.of_the_day(day, look)
  shown, pages, parts, called = [], [], [], None
  for one in scenes:
    values = {what: one[what] for what in one if what not in ('board', 'pages', 'longest')}
    found = dict(one['board'], **values, pages=[])
    # A score is news once, and after a break nobody says it again.
    found['call'], called = '' if found['call'] == called else found['call'], found['call']
    for name, rows, at in one.get('pages', ()):
      found['pages'].append([len(pages), round(at, 2)])
      pages.append(dict(page_of(name, one), rows=rows_of(rows)))
    big = found['big']
    if not parts or parts[-1][0] != found['set'] + 1:
      parts.append((found['set'] + 1, 0, []))
    number, seconds, marks = parts[-1]
    if one['kind'] == 'point' and big and big['what'] in BIG:
      marks.append((seconds, big['what']))
    parts[-1] = (number, seconds + one['lasts'], marks)
    shown.append(rounded(found))
  return {
    'length': round(sum(one['lasts'] for one in shown), 2),
    'sets': len(shown[-1]['sets']),
    'pages': pages,
    'scenes': shown,
    'parts': [
      (number, round(seconds, 2), [(round(100 * at / seconds, 2), what) for at, what in marks])
      for number, seconds, marks in parts
    ],
  }


def rounded(value):
  """Centimeters and hundredths of a second are enough, and a lot less to carry."""
  if isinstance(value, float):
    return round(value, 2)
  if isinstance(value, dict):
    return {key: rounded(one) for key, one in value.items()}
  return [rounded(one) for one in value] if isinstance(value, (list, tuple)) else value


def page_of(name, one):
  """What is over the numbers of a page, and the big ones in it: of the set that is over, or of all
  the sets."""
  board = one['board']
  done = [numbers for numbers, winner in zip(board['sets'], board['won']) if winner is not None]
  if name == 'set':
    numbers = done[-1]
    return {'title': 'SET %d' % len(done), 'sub': '', 'big': numbers, 'note': ''}
  if name == 'match':
    sets = [board['won'].count(side) for side in (0, 1)]
    note = ', '.join('%d–%d' % tuple(numbers) for numbers in done)
    return {'title': 'GAME, SET & MATCH', 'sub': '', 'big': sets, 'note': note}
  note = _('Ο πιο μακρύς πόντος: {n} χτυπήματα', n=one['longest'])
  if name == 'set-stats':
    return {'title': 'SET %d' % len(done), 'sub': 'STATISTICS', 'big': None, 'note': ''}
  return {
    'title': 'MATCH STATS',
    'sub': _(PAGES[name]),
    'big': None,
    'note': note if name == 'rally' else '',
  }


def address(day=None):
  """Where the screen finds it. Another one every day and in every language, so that the browser can
  keep it."""
  day = day or slam_store.today().toordinal()
  return flask.url_for('tv_virtual_film', day=day, v=i18n.get_lang())


@app.route('/tv/virtual/<int:day>/film/')
def tv_virtual_film(day):
  """The court, the scoreboard and all that happens (tv/virtual.html), for the scene that plays
  it."""
  first, last = (slam_store.today().toordinal() + days for days in DAYS)
  if not first <= day <= last:
    flask.abort(404)
  found = film(day)
  response = flask.make_response(
    flask.render_template(
      'tv/virtual.html',
      film=found,
      # What plays it asks for no more than this.
      data={what: found[what] for what in ('length', 'scenes')},
      sides=sides(),
      server=names()[found['scenes'][0]['server']],
    )
  )
  response.headers['Cache-Control'] = 'private, max-age=3600'
  return response
