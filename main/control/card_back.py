"""The back of a member's deck of cards (card_backs.py), as a picture that browsers keep
until something on it changes. It shows only when they play: Gus Hansen holds two of
their cards face down (macro/gus_table.html). The felt of their poker place
(macro/poker_house.html) has its two colours.

Their own page is public and has all that is on it. Nothing that isn't may get in here."""

import zlib

import flask

import achievements
import card_backs
import clubs
import match_cache
import model
import slam_store

from main import app
from .slam import slam_titles

METALS = list(card_backs.METALS)  # first, second and third


def _colours():
  """Everybody's two colours. Whoever comes from outside (teams.py) has no deck."""
  keys = model.User.query().order(model.User.created).fetch(keys_only=True)
  outsiders = set(model.User.query(model.User.outsider == True).fetch(keys_only=True))
  return card_backs.colours([key.id() for key in keys if key not in outsiders])


def _year_ends():
  """{year: [players, by the Elo they ended it with]} for the years that are over."""
  this_year = slam_store.today().year

  def work_out():
    _stats, totals, start = achievements.player_stats(match_cache.rows())
    return achievements.year_end_ranks(totals, start, this_year)

  return match_cache.cached('year_ends', work_out, extra=this_year)


def _stars(user_db):
  """For the Slams they won, and the years they ended first, second or third."""
  stars = [METALS[0] for _slam_db in slam_titles(user_db)]
  for players in _year_ends().values():
    if user_db.key in players[: len(METALS)]:
      stars.append(METALS[players.index(user_db.key)])
  return sorted(stars, key=METALS.index)


def _back(user_db):
  user_id, race = user_db.key.id(), user_db.wc3_race
  return card_backs.Back(
    name=card_backs.spelled(user_db.username),
    colours=_colours()[user_id],
    cut=card_backs.pattern(user_id),
    signs=card_backs.signs(user_db.public_club_keys, race and race[0]),
    stars=_stars(user_db),
    pearls=len(match_cache.player_matches(user_db.key)) // card_backs.PEARL,
    crown=bool(clubs.in_public(user_db.open_clubs)),
    potato=user_db.founder,
  )


def _address(user_db, svg):
  version = '%x' % zlib.crc32(svg.encode('utf-8'))
  return flask.url_for('card_back_picture', username=user_db.username, v=version)


def card_back_css(user_db):
  """The back of their cards as a CSS background: its colour until the picture is here."""
  back = _back(user_db)
  ground = card_backs.GROUNDS[back.colours[0]][0]
  address = _address(user_db, card_backs.draw(back))
  return 'url(%s) center / cover border-box %s' % (address, ground)


def felt_css(user_db):
  """The two colours for the felt of their place: the cloth and the line around it. A page
  with many of them looks the colours up once."""
  if 'deck_colours' not in flask.g:
    flask.g.deck_colours = _colours()
  ground, second = flask.g.deck_colours[user_db.key.id()]
  return '--felt: %s; --line: %s' % (card_backs.GROUNDS[ground][0], card_backs.SECONDS[second])


app.jinja_env.globals.update(card_back_css=card_back_css, felt_css=felt_css)


@app.route('/deck/<username>.svg')
def card_back_picture(username):
  user_db = model.User.get_by('username', username)
  if not user_db or user_db.outsider:
    flask.abort(404)
  svg = card_backs.draw(_back(user_db))
  response = flask.make_response(svg)
  response.headers['Content-Type'] = 'image/svg+xml'
  # The address changes together with the drawing, so what is at it can stay for good.
  response.headers['Cache-Control'] = (
    'public, max-age=31536000, immutable'
    if flask.request.full_path == _address(user_db, svg)
    else 'public, max-age=300'
  )
  return response
