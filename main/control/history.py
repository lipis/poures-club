# coding: utf-8

from datetime import date

import flask

import achievements
import config
import i18n
import history as club_history
import match_cache
import model

from main import app


# Poures is much older than the tennis ranking: a group of friends from
# Thessaloniki who have played together since 2001.
FOUNDED = 2001

# The founding members: (name, username of their player page or None).
FOUNDERS = []

# Every Poures club: (icon, name, detail, anchor). Names and details are
# Greek source text with English in i18n.EN. Clubs without an anchor have no
# story on the page yet, so they are shown faded.
CLUBS = [
  (u'🎾', u'Τένις', u'Από το 2021, με βαθμολογία Elo', u'#tennis'),
  (u'🎮', u'Warcraft III', u'', None),
  (u'🏐', u'Beach volley', u'', None),
  (u'🏀', u'3 on 3', u'', None),
  (u'♠️', u'Πόκερ', u'Ευρωπαϊκά τουρνουά και home games', None),
  (u'🏃', u'Μαραθώνιος', u'', None),
  (u'🚴', u'Ποδήλατο', u'', None),
  (u'🥔', u'Τα πάντα', u'Ό,τι παίζεται, από το 2001', None),
]


def club_story(today, active_days):
  """The club story and days at No. 1 (most first), from every match."""
  rows = match_cache.rows()
  story = club_history.history(rows, today, active_days)
  _, day_totals, day_start = achievements.player_stats(rows)
  no1_days = achievements.days_at_no1(day_totals, day_start, today, active_days)
  return story, sorted(no1_days.items(), key=lambda item: -item[1])


@app.route('/history/')
def history():
  today = date.today()
  active_days = config.CONFIG_DB.days
  story, no1_days = match_cache.cached(
    'history', lambda: club_story(today, active_days), extra=(today, active_days))

  player_dbs = model.User.query(model.User.permissions == 'player').fetch()
  players = {p.key: p for p in player_dbs}
  # The ranking went live when the first players signed up.
  launched = min([p.created for p in player_dbs], default=None)

  return flask.render_template(
    'history.html',
    html_class='history-page',
    title=u'Ιστορία',
    description=i18n.gettext(u'Η ιστορία του {brand}: οι Πουρέδες από το 2001, οι κλαμπ τους και τα χρόνια του τένις με ρεκόρ και No. 1.', brand=config.CONFIG_DB.brand_name),
    story=story,
    players=players,
    launched=launched.date() if launched else None,
    founded=FOUNDED,
    founders=FOUNDERS,
    clubs=CLUBS,
    players_by_username={p.username: p for p in player_dbs},
    no1_days=no1_days,
    today=today,
  )
