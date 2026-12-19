# coding: utf-8
"""All-time records: /records/ (records.py does the counting)."""

from datetime import date

import flask

import config
import i18n
import match_cache
import model
import records as club_records

from main import app


def removed_players(player_dbs):
  """Everyone with matches who isn't on the ranking any more."""
  player_keys = {p.key for p in player_dbs}
  return frozenset(k for row in match_cache.rows() for k in row[1:3] if k not in player_keys)


def all_records(today, active_days, exclude=None):
  return club_records.records(match_cache.rows(), today, active_days, exclude=exclude)


@app.route('/records/')
def records():
  today = date.today()
  active_days = config.CONFIG_DB.days
  player_dbs = model.User.query(model.User.permissions == 'player').fetch()
  exclude = removed_players(player_dbs)
  story = match_cache.cached(
    'records', lambda: all_records(today, active_days, exclude), extra=(today, active_days, exclude))

  # Match ids for the records that point at one match (rows and matches()
  # are in the same order).
  match_dbs = match_cache.matches()
  match_ids = {}
  for _, group in story['groups']:
    for record in group:
      for entry in record['top']:
        if 'match' in entry and entry['match'] < len(match_dbs):
          match_ids[entry['match']] = match_dbs[entry['match']].key.id()

  return flask.render_template(
    'records.html',
    html_class='records-page',
    title=u'Ρεκόρ όλων των εποχών',
    description=i18n.gettext(u'Όλα τα ρεκόρ του {brand}: No. 1, σερί, εκπλήξεις, κόντρες και οι πιο γεμάτες μέρες, με βάθρο για το καθένα.', brand=config.CONFIG_DB.brand_name),
    story=story,
    players={p.key: p for p in player_dbs},
    match_ids=match_ids,
    years=sorted({row[0].year for row in match_cache.rows()}),
    min_matches=club_records.MIN_MATCHES,
    min_rivalry=club_records.MIN_RIVALRY,
    today=today,
  )
