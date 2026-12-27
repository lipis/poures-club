"""/the-bet/, two members and a dinner, and /bets/, all the bets (bet.py). Hidden pages: only the list in the
admin, their own profiles (own_pages.py) and, for one day, the homepage lead to it. Everybody with the address may look."""

import importlib

import flask

import avatars
import bet
import model
import og_image
import seasons
import slam_store

from i18n import gettext as _

from main import app
from .history import viewer
from .og import brand
from .og import face
from .og import png
from .road import hidden

PICTURE = 5  # goes up when the picture of the page changes


app.jinja_env.globals['bet_flags'] = bet.FLAGS


def players_and_standing(sides=None):
  """The two of them and bet.standing(), or (None, None) without one of them."""
  sides = sides or bet.SIDES
  player_dbs = [model.User.get_by('username', side.username) for side in sides]
  if not all(player_db and player_db.active for player_db in player_dbs):
    return None, None
  first_db, second_db = player_dbs
  match_dbs = importlib.import_module('control.h2h').h2h_record(first_db, second_db)[0]
  rows = [
    (match_db.date, match_db.player1_sets or 0, match_db.player2_sets or 0)
    if match_db.player1_key == first_db.key
    else (match_db.date, match_db.player2_sets or 0, match_db.player1_sets or 0)
    for match_db in reversed(match_dbs)
  ]
  return player_dbs, bet.standing(rows, [side.goal for side in sides])


def score_text(player_dbs, now):
  return '%s %d-%d %s' % (player_dbs[0].nickname, *now['sets'], player_dbs[1].nickname)


def picture_url(player_dbs, now):
  versions = [avatars.version(player_db) for player_db in player_dbs]
  return flask.url_for('og_bet', v='%d-%d-%d-%d-%d' % (*now['sets'], *versions, PICTURE))


def on_homepage():
  """What is on top of the homepage on bet.HOMEPAGE_DAY, for visitors and for the
  members who play tennis (Lipis, 2026-12-27), or None."""
  user_db = viewer()
  if slam_store.today() != bet.HOMEPAGE_DAY:
    return None
  if user_db and not (user_db.active and user_db.tennis_first):
    return None
  player_dbs, now = players_and_standing()
  if not player_dbs:
    return None
  return {
    'players': player_dbs,
    'now': now,
    'sides': bet.SIDES,
    'christmas': is_christmas(),
  }


app.jinja_env.globals['bet_on_homepage'] = on_homepage


def is_christmas():
  today = slam_store.today()
  return today.month == 12 or (today.month, today.day) <= seasons.CHRISTMAS_ENDS


@app.route('/the-bet/')
def bet_page():
  player_dbs, now = players_and_standing()
  if not player_dbs:
    flask.abort(404)
  score = score_text(player_dbs, now)
  return hidden(
    flask.render_template(
      'bet.html',
      html_class='bet-page',
      title='The Bet',
      share_title='The Bet: %s' % score,
      description=_('Ένα στοίχημα, δύο παίχτες και ένα δείπνο με σούσι.'),
      og_image=picture_url(player_dbs, now),
      og_image_alt=score,
      bet=bet,
      players=player_dbs,
      now=now,
      christmas=is_christmas(),
    )
  )


@app.route('/bets/')
def bets_page():
  """Every bet: who against whom, and the year that it ended."""
  rows = [(one, *players_and_standing(one.sides)) for one in bet.BETS]
  rows = [row for row in rows if row[1]]
  if not rows:
    flask.abort(404)
  return hidden(
    flask.render_template(
      'bets.html',
      html_class='bet-page',
      title='The Bets',
      description=_('Τα στοιχήματα των Πουρέδων.'),
      og_image=picture_url(*players_and_standing()),
      rows=rows,
    )
  )


@app.route('/og/the-bet.png')
def og_bet():
  player_dbs, now = players_and_standing()
  if not player_dbs:
    flask.abort(404)
  photos = avatars.many(player_dbs)
  response = png(
    og_image.bet_card(
      [
        {
          'name': player_db.nickname,
          'photo': face(photos, player_db),
          'sets': now['sets'][n],
          'left': now['left'][n],
          'pieces': now['pieces'][n],
          'spot': now['spots'][n],
          'flag': bet.FLAGS[bet.SIDES[n].legend],
        }
        for n, player_db in enumerate(player_dbs)
      ],
      brand=brand(),
    ),
    3600,
  )
  response.headers['X-Robots-Tag'] = 'noindex'
  return response
