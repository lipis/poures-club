# coding: utf-8
"""The old site (as it was until 2026), read-only, at poures.club/old/.

A small Flask app of its own with the 2023 templates and look. It reads the
same matches as the live site, so it stays current until FREEZE_DATE. After
that day it only shows what was played up to it, as a frozen copy.

Nothing here writes to the datastore: no sign-in, no forms.

static/old/style.css is the 2023 stylesheet, built once from that version's
Less (Bootstrap 3.4.1 + Bootswatch Cosmo + Font Awesome 4.7) with lessc
3.13, plus a few lines at the end for the note under the header.
"""

from datetime import date, datetime, timedelta
import os
from urllib.parse import quote

import flask

import config
import match_cache
import model
import util

FREEZE_DATE = date(2026, 12, 31)
PREFIX = '/old'
NEW_SITE_URL = '/'
# Old pages that have the same page, at the same path, on the live site.
MATCHING_PAGES = {'welcome', 'rules', 'courts', 'player_profile', 'h2h'}

MONTHS = [
  u'Ιανουαρίου', u'Φεβρουαρίου', u'Μαρτίου', u'Απριλίου', u'Μαΐου', u'Ιουνίου',
  u'Ιουλίου', u'Αυγούστου', u'Σεπτεμβρίου', u'Οκτωβρίου', u'Νοεμβρίου', u'Δεκεμβρίου',
]

app = flask.Flask(
  __name__,
  template_folder=os.path.join(os.path.dirname(__file__), 'templates'),
  static_folder=None,
)
app.jinja_env.line_statement_prefix = '#'
app.jinja_env.line_comment_prefix = '##'


def today():
  """Today in Greece."""
  return (datetime.utcnow() + timedelta(hours=2)).date()


def is_frozen():
  return today() > FREEZE_DATE


def date_text(value):
  return u'%d %s %d' % (value.day, MONTHS[value.month - 1], value.year)


app.jinja_env.filters['date_text'] = date_text


class Player(object):
  """A player as the old site showed them, from the matches up to a date."""

  def __init__(self, user_db):
    self.user_db = user_db
    self.key = user_db.key
    self.username = user_db.username
    self.nickname = user_db.nickname
    self.name = user_db.name
    self.elo = 0
    self.rank = config.MAX_PLAYERS ** 2
    self.sets_won = 0
    self.sets_lost = 0
    self.streak = 0
    self.seen = None
    self.day_elo = 0  # Elo at the start of self.seen
    self.day_diff = 0  # Elo won or lost on self.seen

  @property
  def sets_total(self):
    return self.sets_won + self.sets_lost

  def avatar_url_size(self, size=None):
    return self.user_db.avatar_url_size(size)


class Match(object):
  def __init__(self, match_db, players):
    self.id = match_db.key.id()
    self.date = match_db.date
    self.surface = match_db.surface or 'hard'
    self.player1 = players[match_db.player1_key]
    self.player2 = players[match_db.player2_key]
    self.player1_key = match_db.player1_key
    self.player2_key = match_db.player2_key
    self.player1_sets = match_db.player1_sets or 0
    self.player2_sets = match_db.player2_sets or 0
    self.elo1 = match_db.elo1 or 0
    self.elo2 = match_db.elo2 or 0
    self.elo1_diff = match_db.elo1_diff or 0
    self.elo2_diff = match_db.elo2_diff or 0
    self.player1_result = match_db.player1_result
    self.player2_result = match_db.player2_result


def included(match_db):
  """Played by FREEZE_DATE and logged by its end in Greece (UTC+2)."""
  if match_db.date > FREEZE_DATE:
    return False
  logged_before = datetime.combine(FREEZE_DATE + timedelta(1), datetime.min.time()) - timedelta(hours=2)
  return not match_db.created or match_db.created < logged_before


def build(ref_date):
  """Players and matches up to ref_date, like the old daily rank task."""
  user_dbs = model.User.players()
  players = {user_db.key: Player(user_db) for user_db in user_dbs}
  matches = []
  for match_db in match_cache.matches():  # oldest first
    if not included(match_db):
      continue
    if match_db.player1_key not in players or match_db.player2_key not in players:
      continue
    match = Match(match_db, players)
    matches.append(match)
    for player, elo, diff, won, lost, result in (
      (match.player1, match.elo1, match.elo1_diff, match.player1_sets, match.player2_sets, match.player1_result),
      (match.player2, match.elo2, match.elo2_diff, match.player2_sets, match.player1_sets, match.player2_result),
    ):
      if player.seen != match.date:
        player.seen = match.date
        player.day_elo = elo
        player.day_diff = 0
      player.day_diff += diff
      player.sets_won += won
      player.sets_lost += lost
      if result == 'win':
        player.streak = player.streak + 1 if player.streak > 0 else 1
      elif result == 'loss':
        player.streak = player.streak - 1 if player.streak < 0 else -1

  for player in players.values():
    if player.seen:
      player.elo = player.day_elo + player.day_diff

  active_day = ref_date - timedelta(config.CONFIG_DB.days)
  rank = 1
  rank_inactive = config.MAX_PLAYERS
  for player in sorted(players.values(), key=lambda p: -p.elo):
    if player.elo > 0 and player.seen >= active_day:
      player.rank = rank
      rank += 1
    elif player.elo > 0:
      player.rank = rank_inactive
      rank_inactive += 1

  matches.reverse()  # newest first, like the old pages
  by_username = {p.username: p for p in players.values()}
  ranked = sorted([p for p in players.values() if p.elo > 0], key=lambda p: p.rank)
  return {'players': by_username, 'ranked': ranked, 'matches': matches}


def data():
  ref_date = min(today(), FREEZE_DATE)
  return match_cache.cached('old_site', lambda: build(ref_date), extra=ref_date)


def new_page_url():
  """The same page on the live site, or None if there isn't one."""
  if flask.request.endpoint in MATCHING_PAGES:
    return flask.request.path  # without the /old prefix
  return None


@app.context_processor
def inject():
  return {
    'config': config,
    'frozen': is_frozen(),
    'freeze_date': FREEZE_DATE,
    'new_site_url': NEW_SITE_URL,
    'new_page_url': new_page_url(),
    'html_class': '',
    'title': '',
  }


@app.after_request
def no_index(response):
  response.headers['X-Robots-Tag'] = 'noindex'
  return response


###############################################################################
# Pages
###############################################################################
@app.route('/')
def welcome():
  d = data()
  return flask.render_template(
    'welcome.html',
    title='Tennis',
    html_class='welcome',
    ranked_player_dbs=d['ranked'],
    match_dbs=d['matches'],
  )


@app.route('/rules/')
def rules():
  player_dbs = [p for p in data()['ranked'] if p.rank < config.MAX_PLAYERS]
  return flask.render_template(
    'rules.html',
    title=u'Κανόνες',
    html_class='rules',
    player_dbs=player_dbs if len(player_dbs) >= 3 else None,
  )


@app.route('/courts/')
def courts():
  court_dbs, _ = model.Court.get_dbs(limit=-1, order='name')
  return flask.render_template(
    'courts.html',
    title=u'Γήπεδα',
    html_class='court',
    court_dbs=court_dbs,
  )


@app.route('/<username>/')
def player_profile(username):
  d = data()
  user_db = d['players'].get(username)
  if not user_db:
    flask.abort(404)
  match_dbs = [m for m in d['matches'] if user_db.key in (m.player1_key, m.player2_key)]
  days_seen = (min(today(), FREEZE_DATE) - user_db.seen).days if user_db.seen else 0
  return flask.render_template(
    'player.html',
    title=user_db.name,
    html_class='player-view',
    user_db=user_db,
    match_dbs=match_dbs,
    days_seen=days_seen,
  )


@app.route('/<username1>/<username2>/')
def h2h(username1, username2):
  d = data()
  player1_db = d['players'].get(username1)
  player2_db = d['players'].get(username2)
  if not player1_db or not player2_db or not player1_db.elo or not player2_db.elo:
    flask.abort(404)
  keys = {player1_db.key, player2_db.key}
  match_dbs = [m for m in d['matches'] if {m.player1_key, m.player2_key} == keys]

  player1_wins = 0
  player2_wins = 0
  for match_db in match_dbs:
    if match_db.player1_key == player1_db.key:
      player1_wins += match_db.player1_sets
      player2_wins += match_db.player2_sets
    else:
      player1_wins += match_db.player2_sets
      player2_wins += match_db.player1_sets

  player2_probability = util.elo_probability(player1_db.elo, player2_db.elo) * 100
  player1_elo_wins, _ = util.elo_diff(player1_db.elo, player2_db.elo, 1)
  _, player2_elo_wins = util.elo_diff(player1_db.elo, player2_db.elo, 0)

  return flask.render_template(
    'h2h.html',
    title='%s vs %s' % (player1_db.nickname, player2_db.nickname),
    html_class='h2h',
    player1_db=player1_db,
    player2_db=player2_db,
    never_met=(player1_wins + player2_wins == 0),
    match_dbs=match_dbs,
    player1_wins=player1_wins,
    player2_wins=player2_wins,
    player2_probability=player2_probability,
    player1_probability=(100 - player2_probability),
    player1_elo_wins=player1_elo_wins,
    player2_elo_wins=player2_elo_wins,
    elo_diff=player2_db.elo - player1_db.elo,
  )


@app.errorhandler(404)
def not_found(error):
  return flask.render_template('error.html', title=u'Δεν βρέθηκε', html_class='error', new_page_url=None), 404


###############################################################################
# Path dispatch
###############################################################################
class PathDispatch(object):
  """Send /old/... to the old site, everything else to the live app."""

  def __init__(self, live_app):
    self.live_app = live_app

  def __call__(self, environ, start_response):
    path = environ.get('PATH_INFO', '')
    if path == PREFIX:
      start_response('301 Moved Permanently', [('Location', PREFIX + '/')])
      return [b'']
    if path.startswith(PREFIX + '/'):
      if environ.get('HTTP_HX_REQUEST'):
        # htmx on the live site would swap only the <body> in and keep the new
        # styles, so ask it for a full page load instead.
        url = PREFIX + quote(path[len(PREFIX) :].encode('latin-1'))
        if environ.get('QUERY_STRING'):
          url += '?' + environ['QUERY_STRING']
        start_response('204 No Content', [('HX-Redirect', url), ('Vary', 'HX-Request')])
        return [b'']
      environ['SCRIPT_NAME'] = environ.get('SCRIPT_NAME', '') + PREFIX
      environ['PATH_INFO'] = path[len(PREFIX):]
      return app.wsgi_app(environ, start_response)
    return self.live_app(environ, start_response)
