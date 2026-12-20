"""The Race to the Poures Finals: /race/ for this year and /race/<year>/
for any year with matches. The points are in slam_race.py; slam_store.py
reads the matches and the Slams for it.

The header links here whenever no Slam is on (bit/header.html). Once the
Finals of a year are set up, its page links to them and draws the one line
they have (the top 4 or the top 8)."""

import flask

import auth
import config
from i18n import gettext as _
import slam_race
import slam_store

from main import app


@app.route('/race/')
@app.route('/race/<int(min=2000, max=2100):year>/')
def race(year=None):
  today = slam_store.today()
  years = slam_store.race_years(today)
  year = today.year if year is None else year
  if year not in years:
    flask.abort(404)

  table = slam_store.race(year)
  people = slam_store.people([entry['player'].id() for entry in table])
  # The places are for whoever can still play the Finals: this year (and
  # while last year's Finals can still be set up), a player who left the
  # ranking keeps the row and not the place. A year that is over is history
  # and stays as it was.
  live = year in (today.year, slam_race.season(today))
  out = (
    [entry['player'] for entry in table if not slam_store.can_play(people[entry['player'].id()])]
    if live
    else []
  )
  finals_db = slam_store.finals(year)
  # One line once the Finals have their size; both until then.
  places = (finals_db.places,) if finals_db and finals_db.places else slam_race.PLACES
  rows = slam_race.number(table, out, places)

  me_db = auth.current_user_db() if auth.is_logged_in() else None
  me_key = me_db.key if me_db and me_db.key else None
  first, last = slam_race.window(year)
  phase = slam_race.phase(year, today)
  slam_rows = []
  for day, slam_db, places in slam_store.race_results():
    if day and first <= day <= last:
      order = sorted(places.items(), key=lambda item: -slam_race.BONUS[item[1]])
      slam_rows.append(
        dict(
          slam_db=slam_db,
          day=day,
          places=[(people.get(key.id()), place, slam_race.BONUS[place]) for key, place in order],
        )
      )
  leader = next((entry for entry in rows if entry['place']), None)
  leader_db = people.get(leader['player'].id()) if leader else None
  brand = config.CONFIG_DB.brand_name
  if leader_db:
    description = _(
      'Το Race {year} του {brand}: ο δρόμος για τα Poures Finals. Πρώτος {name} με {points} πόντους.',
      year=year,
      brand=brand,
      name=leader_db.nickname or leader_db.name,
      points=leader['points'],
    )
  else:
    description = _(
      'Το Race {year} του {brand}: ο δρόμος για τα Poures Finals.', year=year, brand=brand
    )
  return flask.render_template(
    'slam/race.html',
    html_class='race-page',
    title='Race %d' % year,
    description=description,
    year=year,
    years=years,
    this_year=today.year,
    phase=phase,
    days_left=slam_race.days_left(year, today),
    rows=rows,
    people=people,
    top=rows[0]['points'] if rows else 0,
    mine=next((entry for entry in rows if entry['player'] == me_key), None),
    can_play=slam_store.can_play(me_db),
    totals=dict(
      players=len(rows),
      matches=sum(entry['matches'] for entry in rows) // 2,
      sets=sum(entry['sets'] for entry in rows),
    ),
    slam_rows=slam_rows,
    bonus=slam_race.BONUS,
    places=places,
    finals_db=finals_db,
    # For whoever runs the Slams: the Finals of this Race are theirs to set up.
    finals_setup=bool(
      not finals_db and slam_race.season(today) == year and slam_store.can_manage(me_db)
    ),
    finals_sizes=slam_race.PLACES,
    set_value=config.CONFIG_DB.k / 2.0,
  )
