"""All-time records: /records/ (records.py does the counting)."""

import flask

import config
import i18n
import match_cache
import model
import records as club_records
import slam_store

from main import app


def all_records(today, active_days):
  return club_records.records(match_cache.rows(), today, active_days)


def kept_records():
  """The same as of today, worked out once for as long as nobody plays."""
  today, active_days = slam_store.today(), config.ACTIVE_DAYS
  return match_cache.cached(
    'records', lambda: all_records(today, active_days), extra=(today, active_days)
  )


@app.route('/records/')
def records():
  today = slam_store.today()
  story = kept_records()

  # Match ids for the records that point at one match (rows and matches()
  # are in the same order).
  match_dbs = match_cache.matches()
  match_ids = {}
  for _, group in story['groups']:
    for record in group:
      for entry in record['top']:
        if 'match' in entry and entry['match'] < len(match_dbs):
          match_ids[entry['match']] = match_dbs[entry['match']].key.id()

  player_dbs = model.User.players()
  return flask.render_template(
    'records.html',
    html_class='records-page',
    title='Ρεκόρ όλων των εποχών',
    description=i18n.gettext(
      'Όλα τα ρεκόρ του {brand}: No. 1, σερί, εκπλήξεις, κόντρες και οι πιο γεμάτες μέρες, με βάθρο για το καθένα.',
      brand=config.BRAND_NAME,
    ),
    og_image=flask.url_for('og_records', v='faces-%s' % match_cache.generation()),
    og_image_alt=i18n.gettext(
      'Οι τρεις με τις περισσότερες μέρες στο No. 1 και οι αριθμοί του club.'
    ),
    story=story,
    players={p.key: p for p in player_dbs},
    match_ids=match_ids,
    years=sorted({row[0].year for row in match_cache.rows()}),
    min_matches=club_records.MIN_MATCHES,
    min_rivalry=club_records.MIN_RIVALRY,
    today=today,
  )
