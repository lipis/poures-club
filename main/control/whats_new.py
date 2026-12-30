"""What's new: a page that walks the club through the latest features, and a
small link to it in the header that shows until the end of the year."""

from datetime import date

import flask

import auth
import bulldogs
import config
import i18n
import match_cache
import model
import poker_store
import slam_store

from main import app

# The header link to this page disappears after this day.
HEADER_UNTIL = date(2026, 12, 31)

# The Year in review page, linked from here once it exists.
REVIEW_YEAR = 2026


def show_whats_new(today=None):
  return (today or slam_store.today()) <= HEADER_UNTIL


app.jinja_env.globals['show_whats_new'] = show_whats_new


@app.route('/whats-new/')
def whats_new():
  match_dbs = match_cache.matches()[::-1]  # newest first
  latest_match = match_dbs[0] if match_dbs else None

  # A player to try the share cards and head-to-head with: yourself and your
  # last opponent when signed in, else the top two of the ranking.
  player_dbs = model.User.players()
  ranked = sorted([p for p in player_dbs if p.rank], key=lambda p: p.rank) or player_dbs
  me = auth.current_user_db() if auth.is_logged_in() else None
  me = me if me and me.key in {p.key for p in player_dbs} else None
  pair = None
  if me:
    mine = next((m for m in match_dbs if me.key in (m.player1_key, m.player2_key)), None)
    other = mine and (mine.player2_key if mine.player1_key == me.key else mine.player1_key)
    other = other and next((p for p in player_dbs if p.key == other), None)
    pair = (me, other) if other else None
  if not pair and len(ranked) >= 2:
    pair = (ranked[0], ranked[1])

  from . import summit

  return flask.render_template(
    'whats_new.html',
    html_class='whats-new',
    title='Τι νέο',
    description=i18n.gettext(
      'Τι καινούριο έχει το {brand}: Slam, φωτογραφίες, σελίδες αγώνων, κάρτες για share, head-to-head και άλλα.',
      brand=config.BRAND_NAME,
    ),
    latest_match=latest_match,
    summits_open=summit.can_read(auth.current_user_db() if auth.is_logged_in() else None),
    share_player=me or (ranked[0] if ranked else None),
    pair=pair,
    plays_poker=poker_store.is_member(auth.current_user_db()),
    has_poker=bool(poker_store.played()),
    is_regular=bulldogs.is_member(auth.current_user_db()),
    finals_db=slam_store.running_finals(),
    review_year=REVIEW_YEAR if 'year_review' in app.view_functions else None,
  )
