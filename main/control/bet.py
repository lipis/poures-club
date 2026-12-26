"""/the-bet/, two members and a dinner (bet.py). A hidden page: only the list in the
admin and their own profiles (own_pages.py) lead to it. Everybody with the address
may look."""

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
from .og import brand
from .og import face
from .og import png
from .road import hidden

PICTURE = 1  # goes up when the picture of the page changes


def players_and_standing():
  """The two of them and bet.standing()."""
  player_dbs = [model.User.get_by('username', side.username) for side in bet.SIDES]
  if not all(player_db and player_db.active for player_db in player_dbs):
    flask.abort(404)
  first_db, second_db = player_dbs
  match_dbs = importlib.import_module('control.h2h').h2h_record(first_db, second_db)[0]
  rows = [
    (match_db.date, match_db.player1_sets or 0, match_db.player2_sets or 0)
    if match_db.player1_key == first_db.key
    else (match_db.date, match_db.player2_sets or 0, match_db.player1_sets or 0)
    for match_db in reversed(match_dbs)
  ]
  return player_dbs, bet.standing(rows, [side.goal for side in bet.SIDES])


def is_christmas():
  today = slam_store.today()
  return today.month == 12 or (today.month, today.day) <= seasons.CHRISTMAS_ENDS


@app.route('/the-bet/')
def bet_page():
  player_dbs, now = players_and_standing()
  score = '%s %d-%d %s' % (player_dbs[0].nickname, *now['sets'], player_dbs[1].nickname)
  versions = [avatars.version(player_db) for player_db in player_dbs]
  return hidden(
    flask.render_template(
      'bet.html',
      html_class='bet-page',
      title='The Bet',
      share_title='The Bet: %s' % score,
      description=_('Ένα στοίχημα, δύο παίχτες και ένα δείπνο με σούσι.'),
      og_image=flask.url_for('og_bet', v='%d-%d-%d-%d-%d' % (*now['sets'], *versions, PICTURE)),
      og_image_alt=score,
      bet=bet,
      players=player_dbs,
      now=now,
      christmas=is_christmas(),
    )
  )


@app.route('/og/the-bet.png')
def og_bet():
  player_dbs, now = players_and_standing()
  photos = avatars.many(player_dbs)
  response = png(
    og_image.bet_card(
      [
        {
          'name': player_db.nickname,
          'photo': face(photos, player_db),
          'sets': now['sets'][n],
          'goal': bet.SIDES[n].goal,
          'pieces': now['pieces'][n],
        }
        for n, player_db in enumerate(player_dbs)
      ],
      brand=brand(),
    ),
    3600,
  )
  response.headers['X-Robots-Tag'] = 'noindex'
  return response
