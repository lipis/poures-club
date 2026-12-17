# coding: utf-8

from datetime import date

import flask

import achievements
import config
import history as club_history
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
]


@app.route('/history/')
def history():
  match_dbs = model.Match.query().fetch()
  match_dbs.sort(key=lambda m: (m.date, m.created))
  rows = [
    (m.date, m.player1_key, m.player2_key, m.player1_sets or 0, m.player2_sets or 0,
     m.elo1 or 0, m.elo2 or 0, m.elo1_diff or 0, m.elo2_diff or 0)
    for m in match_dbs]
  today = date.today()
  story = club_history.history(rows, today, config.CONFIG_DB.days)

  player_dbs = model.User.query(model.User.permissions == 'player').fetch()
  players = {p.key: p for p in player_dbs}
  # The ranking went live when the first players signed up.
  launched = min([p.created for p in player_dbs], default=None)

  # Days at No. 1, most first.
  _, day_totals, day_start = achievements.player_stats(rows)
  no1_days = achievements.days_at_no1(day_totals, day_start, today, config.CONFIG_DB.days)
  no1_days = sorted(no1_days.items(), key=lambda item: -item[1])

  return flask.render_template(
    'history.html',
    html_class='history-page',
    title=u'Ιστορία',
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
