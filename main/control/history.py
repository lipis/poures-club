# coding: utf-8

from datetime import date

import flask
from google.appengine.api import memcache

import chess_club
import clubs as club_keys
import config
import i18n
import history as club_history
import match_cache
import model

from main import app


# The founding members: (name, username of their player page or None).
FOUNDERS = []

# Every Poures club: (key, icon, name, detail, anchor). Names and details are
# Greek source text with English in i18n.EN. Clubs without an anchor have no
# story on the page yet, so they are shown faded. Sorted by kind (ball games,
# endurance, mind games) with no headings; the clubs the admin started come
# next (clubs_now()) and "Everything" stays last.
# Icons are main/static/img/clubs/<icon>.svg.
CLUBS = [
  (u'tennis', u'tennis', u'Τένις', u'Από το 2021, με βαθμολογία Elo', u'#tennis'),
  (u'padel', u'padel', u'Padel', u'', None),
  (u'beach-volley', u'beach-volley', u'Beach volley', u'', None),
  (u'3on3', u'3on3', u'3 on 3', u'', None),
  (u'marathon', u'marathon', u'Μαραθώνιος', u'', None),
  (u'cycling', u'cycling', u'Ποδήλατο', u'', None),
  (u'warcraft3', u'warcraft', u'Warcraft III', u'', None),
  (u'chess', u'chess', u'Σκάκι', u'Στο chess.com από το 2012', '/history/chess/'),
  (u'poker', u'poker', u'Πόκερ', u'Home games, online και σε όλο τον κόσμο', None),
  (None, u'everything', u'Τα πάντα', u'Ό,τι παίζεται, από το {year}', None),
]


def short(text, size=70):
  """First sentence, so a long write-up doesn't stretch every tile; the
  club's own page has it all. The English comes from i18n.EXTRA."""
  first = (text or '').split('. ')[0].rstrip('.')
  if first and first != (text or '').rstrip('.'):
    import i18n
    english = i18n.EXTRA.get(text, '')
    if english:
      i18n.EXTRA[first] = english.split('. ')[0].rstrip('.')
  return first[:size]


def clubs_now():
  """CLUBS with the clubs the admin started before "Everything"; those link
  to their own page."""
  from control import club_start
  started = [
    (db.key.id(), db.icon, db.name_el, short(db.about_el), flask.url_for('club_join', key=db.key.id()))
    for db in club_start.started_dbs()
  ]
  return CLUBS[:-1] + started + CLUBS[-1:]


@app.route('/history/')
def history():
  today = date.today()
  active_days = config.CONFIG_DB.days
  story = match_cache.cached(
    'history', lambda: club_history.history(match_cache.rows(), today, active_days),
    extra=(today, active_days))

  player_dbs = model.User.query(model.User.permissions == 'player').fetch()
  players = {p.key: p for p in player_dbs}
  # The ranking went live when the first players signed up.
  launched = min([p.created for p in player_dbs], default=None)

  return flask.render_template(
    'history.html',
    html_class='history-page',
    title=u'Ιστορία',
    description=i18n.gettext(u'Η ιστορία του {brand}: οι Πουρέδες από το {year}, οι κλαμπ τους και τα χρόνια του τένις με ρεκόρ και No. 1.', brand=config.CONFIG_DB.brand_name, year=config.CONFIG_DB.founded_year),
    story=story,
    players=players,
    launched=launched.date() if launched else None,
    founded=config.CONFIG_DB.founded_year,
    founders=FOUNDERS,
    clubs=clubs_now(),
    owners=club_owners(),
    players_by_username={p.username: p for p in player_dbs},
    today=today,
  )


def club_owners():
  """{club key: active member} for the clubs that have an owner."""
  owner_dbs = [db for db in model.User.query(model.User.owns > '') if db.active]
  return club_keys.owners(owner_dbs)


def chess_members():
  """Active chess club members with their chess.com username on the profile."""
  return [
    db for db in model.User.query(model.User.clubs == 'chess')
    if db.active and db.chess
  ]


def chess_running(names):
  """Running games between us, asked from chess.com at most every 30 minutes."""
  key = 'chess-running:' + ','.join(sorted(names))
  games = memcache.get(key)
  if games is None:
    games = chess_club.running(names)
    memcache.set(key, games, time=30 * 60)
  return games


@app.route('/history/chess/')
def history_chess():
  players = chess_club.handles(chess_members())
  names = [handle.lower() for handle, _, _ in players]
  stats = chess_club.load([handle.lower() for handle, _, _ in players])
  first_year = stats['first'].year if stats['first'] else None
  elo_rows = chess_club.elo_table(players)
  everyone = chess_club.table(stats, players)
  # Only the top of the club Elo get the head-to-head table; everyone is in
  # the Elo ranking, so the page stays small as more players join.
  top = {row['username'] for row in elo_rows[:chess_club.TOP]}
  return flask.render_template(
    'history_chess.html',
    html_class='history-page',
    title=u'Σκάκι',
    description=i18n.gettext(u'Οι Poures στο σκάκι: {n} παρτίδες μεταξύ μας στο chess.com από το {year}, σε έναν πίνακα.', n=stats['games'], year=first_year),
    rows=chess_club.table(stats, [p for p in players if p[0].lower() in top]),
    player_count=len(everyone),
    top=chess_club.TOP,
    elo_rows=elo_rows,
    challenge_url=chess_club.CHALLENGE_URL,
    running=chess_running(names)[:4],
    recent=chess_club.recent(names),
    chess_board=chess_club.board,
    by_handle={handle.lower(): (handle, name, member) for handle, name, member in players},
    players=players,
    games=stats['games'],
    first_year=first_year,
    last_game=stats['last'],
    updated=chess_club.updated(),
  )


@app.route('/history/chess/usernames.json')
def history_chess_usernames():
  # bin/chess_update.py downloads the games of everyone on this list.
  return flask.jsonify(chess_club.usernames(chess_members()))


@app.route('/history/chess/poures.pgn')
def history_chess_pgn():
  response = flask.send_file(chess_club.PGN_PATH, mimetype='application/x-chess-pgn', max_age=3600)
  response.headers['Content-Disposition'] = 'inline; filename="poures.pgn"'
  return response
