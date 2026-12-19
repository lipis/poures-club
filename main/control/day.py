# coding: utf-8

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import config
import model
import task
import util

from main import app


###############################################################################
# Admin List
###############################################################################
@app.route('/admin/day/')
@auth.admin_required
def admin_day_list():
  day_dbs, day_cursor = model.Day.get_dbs()
  # Players and matches of the days on this page, in one query.
  day_matches = {}
  if day_dbs:
    dates = [day_db.date for day_db in day_dbs]
    match_dbs = model.Match.query(model.Match.date >= min(dates), model.Match.date <= max(dates)).fetch()
    for match_db in match_dbs:
      day_matches.setdefault(match_db.date, []).append(match_db)
  return flask.render_template(
    'day/admin_day_list.html',
    html_class='admin-day-list',
    title='Days',
    day_dbs=day_dbs,
    day_matches=day_matches,
    day_players=dict(
      (day, len(set(k for m in matches for k in (m.player1_key, m.player2_key))))
      for day, matches in day_matches.items()
    ),
    next_url=util.generate_next_url(day_cursor),
    api_url=flask.url_for('api.admin.day.list'),
  )


###############################################################################
# Admin Update
###############################################################################

class DayUpdateAdminForm(flask_wtf.FlaskForm):
  date = wtforms.DateField(
    model.Day.date._verbose_name,
    [wtforms.validators.DataRequired()],
  )
  notes = wtforms.TextAreaField(
    model.Day.notes._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/admin/day/create/', methods=['GET', 'POST'])
@app.route('/admin/day/<int:day_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def admin_day_update(day_id=0):
  if day_id:
    day_db = model.Day.get_by_id(day_id)
  else:
    day_db = model.Day()

  if not day_db:
    flask.abort(404)

  form = DayUpdateAdminForm(obj=day_db)

  if form.validate_on_submit():
    form.populate_obj(day_db)
    day_db.put()
    return flask.redirect(flask.url_for('admin_day_list', order='-modified'))

  return flask.render_template(
    'day/admin_day_update.html',
    title=day_db.date.strftime('%-d %b %Y') if day_id else 'New day',
    html_class='admin-day-update',
    form=form,
    day_db=day_db,
    back_url_for='admin_day_list',
    api_url=flask.url_for('api.admin.day', day_key=day_db.key.urlsafe().decode() if day_db.key else ''),
  )


###############################################################################
# Admin Delete
###############################################################################
@app.route('/admin/day/<int:day_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_day_delete(day_id):
  day_db = model.Day.get_by_id(day_id)
  if not day_db:
    flask.abort(404)
  day_db.key.delete()
  # Days are rebuilt from the matches, so recalculate from this date on.
  task.task_calculate_day(day_db.date)
  flask.flash('Day deleted.', category='success')
  return flask.redirect(flask.url_for('admin_day_list'))
