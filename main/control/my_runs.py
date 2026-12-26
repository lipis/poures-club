"""/42195/, every run of one member (my_runs.py). Nothing links to it but their
own list of hidden pages in the admin, and nobody else gets in."""

import functools
import json

import flask
import flask_wtf

import auth
import garmin_club
import i18n
import model
import my_runs
import slam_store

from i18n import gettext as _

from main import app

MOST_BYTES = 8 * 1024 * 1024


class RunsForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def owner_only(f):
  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not my_runs.can_see(auth.current_user_db()):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


def saved():
  log_db = model.RunLog.get_by_id(auth.current_user_db().key.id())
  return log_db.data if log_db else None


def private(response):
  response = flask.make_response(response)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, no-cache'
  return response


def lap_tips(points, what):
  """What each lap says under the pointer: where it ended, what(point), and its
  pace and heart rate."""
  tips = []
  for point in points:
    lap = point['lap']
    km = '%s %s' % (i18n.format_number(point['km'], 1 if point['km'] % 1 else 0), _('χλμ.'))
    pace = garmin_club.format_pace(lap[1] / lap[0] * 1000)
    beat = ', %d %s' % (lap[3], _('σφυγμοί')) if lap[3] else ''
    tips.append('|'.join([km, what(point), pace + beat]))
  return tips


@app.route('/42195/')
@owner_only
def my_runs_page():
  data = saved()
  page = {}
  if data:
    runs, until = data['runs'], my_runs.date.fromisoformat(data['until'])
    marathon = lambda run: my_runs.marathons(run['m'])
    km = lambda run: run['m'] / 1000
    lines = my_runs.race_of_years(runs, until)
    three, long = my_runs.under_three(runs), my_runs.longest(runs)
    ahead = lambda point: '%s%d″' % ('−' if point['ahead'] < 0 else '+', round(abs(point['ahead'])))
    page = {
      'until': until,
      'first': my_runs.day_of(runs[0]),
      'last': my_runs.day_of(runs[-1]),
      'total': my_runs.total(runs, until),
      'three': three,
      'three_tips': lap_tips(three['points'], ahead) if three else [],
      'long': long,
      'long_tips': lap_tips(
        long['points'][1:], lambda point: my_runs.clock(long['run'], point['at'])
      )
      if long
      else [],
      'story': my_runs.story(runs),
      'years': my_runs.years(runs, until),
      'lines': lines,
      'labels': my_runs.end_labels(lines),
      'calendar': my_runs.calendar(runs, until),
      'paces': my_runs.paces(runs),
      'bests': my_runs.bests(runs),
      'wall': my_runs.wall(runs),
      'places': my_runs.places(runs),
      'today': my_runs.on_this_day(runs, slam_store.today()),
      'week': my_runs.best_days(runs, 7, km),
      'month': my_runs.best_days(runs, 30, km),
      'fortnight': my_runs.best_days(runs, 14, marathon),
      'streak': my_runs.streak(runs),
      'half_streak': my_runs.streak(runs, my_runs.HALF),
      'climbed': sum(run['up'] for run in runs),
      'steps': sum(run['steps'] for run in runs),
      'burned': sum(run['kcal'] for run in runs),
      'beats': sum(run['hr'] * run['s'] / 60 for run in runs),
    }
  return private(
    flask.render_template(
      'my_runs.html',
      html_class='my-runs-page',
      title='42.195',
      form=RunsForm(),
      log=my_runs,
      garmin=garmin_club,
      page=page,
    )
  )


@app.route('/42195/replay.json')
@owner_only
def my_runs_replay():
  data = saved()
  if not data:
    flask.abort(404)
  return private(flask.jsonify(my_runs.replay(data['runs'])))


@app.route('/42195/', methods=['POST'])
@owner_only
def my_runs_save():
  if not RunsForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('runs')
  try:
    raw = upload.read(MOST_BYTES + 1) if upload else b''
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    new = my_runs.clean(json.loads(raw))
  except ValueError:
    flask.flash('This is not a file of runs.', category='danger')
    return flask.redirect(flask.url_for('my_runs_page'))
  old = saved()
  data = my_runs.merge(old, new)
  model.RunLog(id=auth.current_user_db().key.id(), data=data).put()
  added = len(data['runs']) - len(old['runs'] if old else [])
  flask.flash('%d new runs, %d in all.' % (added, len(data['runs'])), category='success')
  return flask.redirect(flask.url_for('my_runs_page'))
