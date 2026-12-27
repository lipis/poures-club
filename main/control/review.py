"""Year in review: /2026/ and its share image (review.py does the counting)."""

import flask

import auth
import config
import i18n
import match_cache
import model
import my_year
import review
import slam_store

from main import app


def years_played():
  return match_cache.cached(
    'review:years', lambda: sorted({row[0].year for row in match_cache.rows()})
  )


def review_of(year):
  return match_cache.cached(
    'review:%d' % year, lambda: review.year_review(match_cache.rows(), year)
  )


def share_text(story, players):
  totals = story['totals']
  champion = players.get(story['awards']['champion']['player'])
  return i18n.gettext(
    'Το {year} στο {brand}: {matches} αγώνες, {sets} σετ, {players} παίχτες. Πρώτος στο Elo: {name}.',
    year=story['year'],
    brand=config.BRAND_NAME,
    matches=i18n.format_number(totals['matches']),
    sets=i18n.format_number(totals['sets']),
    players=totals['players'],
    name=champion.nickname if champion else '?',
  )


@app.route('/<int(min=2000, max=2100):year>/')
def year_review(year):
  story = review_of(year)
  if not story:
    flask.abort(404)
  player_dbs = model.User.players()
  players = {p.key: p for p in player_dbs}
  me = auth.current_user_key()
  mine = next((st for st in story['players'] if st['player'] == me), None)
  brand = config.BRAND_NAME
  today = slam_store.today()
  return flask.render_template(
    'review.html',
    html_class='year-review',
    title=i18n.gettext('Ανασκόπηση {year}', year=year),
    share_title=i18n.gettext('Ανασκόπηση {year}', year=year) + ' | ' + brand,
    description=share_text(story, players),
    og_image=flask.url_for('og_review', year=year, v='faces-%s' % match_cache.generation()),
    og_image_alt=i18n.gettext('Ανασκόπηση {year}', year=year),
    story=story,
    players=players,
    mine=mine,
    mine_open=bool(mine) and my_year.can_open(auth.current_user_db(), year, today),
    years=years_played(),
    current=year == today.year,
    month_now=today.month if year == today.year else 12,
  )
