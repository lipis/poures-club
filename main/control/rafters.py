"""/3/, the marathons of one member and every run of theirs (rafters.py). A hidden
page: only the list in the admin and their own profile (own_pages.py) lead to it.
Only the two of them get in, for anybody else it isn't there."""

import json

import flask
import flask_wtf

import garmin_club
import i18n
import model
import my_runs
import rafters
import road
import slam_store

from i18n import gettext as _

from main import app
from .history import viewer
from .my_runs import lap_tips
from .my_runs import seconds_ahead
from .road import hidden

MOST_BYTES = 8 * 1024 * 1024  # of the file
FILE = 'rafters'  # the model.RunLog with all of it
# Goes up with every change to what rafters.clean() makes of a file. The page then
# waits for the file again, with the form there to add it.
EDITION = 1


class RaftersForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def rider_or_404():
  rider_db = model.User.get_by('username', rafters.RIDER)
  if not rider_db or not rider_db.active or not rafters.can_see(viewer()):
    flask.abort(404)
  return rider_db


def saved():
  """What rafters.clean() found in the file, or None."""
  file_db = model.RunLog.get_by_id(FILE)
  return file_db.data if file_db and file_db.data['edition'] == EDITION else None


def run_tip(run):
  """What a run of the timeline says when it is picked: its day, how far, its time,
  its pace and its name, or what they said about it."""
  return '|'.join(
    [
      i18n.format_date(my_runs.day_of(run)),
      '%s %s' % (i18n.format_number(run['m'] / 1000, 1), _('χλμ.')),
      garmin_club.format_time(run['s']),
      garmin_club.format_pace(my_runs.pace(run)),
      run['name'] or run['said'],
    ]
  )


def page_data(data):
  runs, others = data['runs'], data['others']
  lanes = rafters.lanes(runs)
  last = lanes[-1]['run']
  day = my_runs.day_of(last)
  goal = my_runs.against(last, data['goal']) if last['s'] < data['goal'] else None
  duel = rafters.duel(runs)
  after = rafters.since(runs, day)
  return {
    'words': data['words'][i18n.get_lang()],
    'until': my_runs.date.fromisoformat(data['until']),
    'limit': data['goal'],
    'lanes': lanes,
    'last': last,
    'days': max(0, (slam_store.today() - day).days),
    'goal': goal,
    'turn': rafters.turn(goal) if goal else None,
    'goal_tips': lap_tips(goal['points'], seconds_ahead) if goal else [],
    'timeline': rafters.timeline(runs),
    'first': my_runs.day_of(runs[0]),
    'runs': len(runs),
    'km': road.km(runs),
    'hours': road.hours(runs),
    'burned': sum(run['kcal'] for run in runs),
    'duel': duel,
    'score': rafters.score(duel),
    'after': {
      'runs': len(after),
      'km': road.km(after),
      'longest': max((run['m'] for run in after), default=0) / 1000,
      'sports': rafters.sports(rafters.since(others, day)),
    },
    'sports': rafters.sports(others),
  }


@app.route('/3/')
def rafters_page():
  rider_db = rider_or_404()
  data = saved()
  may_add = rafters.can_add(viewer())
  if not data and not may_add:
    flask.abort(404)
  return hidden(
    flask.render_template(
      'rafters.html',
      html_class='rafters-page',
      title='3',
      rider=rider_db,
      form=RaftersForm() if may_add else None,
      log=my_runs,
      garmin=garmin_club,
      run_tip=run_tip,
      page=page_data(data) if data else None,
    )
  )


@app.route('/3/', methods=['POST'])
def rafters_save():
  rider_or_404()
  if not rafters.can_add(viewer()):
    flask.abort(404)
  if not RaftersForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('rafters')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  try:
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    data = rafters.clean(json.loads(raw))
  except ValueError:
    flask.flash('This is not a file of runs with a marathon.', category='danger')
  else:
    model.RunLog(id=FILE, data=data | {'edition': EDITION}).put()
    flask.flash('%d runs are in.' % len(data['runs']), category='success')
  return flask.redirect(flask.url_for('rafters_page'))
