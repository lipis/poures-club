# coding: utf-8

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import config
import model
import util

from main import app


###############################################################################
# Admin List
###############################################################################
@app.route('/admin/court/')
@auth.admin_required
def admin_court_list():
  court_dbs, court_cursor = model.Court.get_dbs(
    order=util.param('order') or '-modified',
  )
  return flask.render_template(
    'court/admin_court_list.html',
    html_class='admin-court-list',
    title='Court List',
    court_dbs=court_dbs,
    next_url=util.generate_next_url(court_cursor),
    api_url=flask.url_for('api.admin.court.list'),
  )


###############################################################################
# Admin Update
###############################################################################

class CourtUpdateAdminForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.Court.name._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  address = wtforms.StringField(
    model.Court.address._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  booking_url = wtforms.StringField(
    model.Court.booking_url._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  phone = wtforms.StringField(
    model.Court.phone._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  google_maps_link = wtforms.StringField(
    model.Court.google_maps_link._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  clay = wtforms.IntegerField(
    model.Court.clay._verbose_name,
    [wtforms.validators.Optional()],
  )
  grass = wtforms.IntegerField(
    model.Court.grass._verbose_name,
    [wtforms.validators.Optional()],
  )
  hard = wtforms.IntegerField(
    model.Court.hard._verbose_name,
    [wtforms.validators.Optional()],
  )
  fee = wtforms.RadioField(
    model.Court.fee._verbose_name,
    choices=[('', u'Δεν ξέρω'), ('free', u'Δωρεάν'), ('paid', u'Επί πληρωμή')],
    default='',
  )
  comments = wtforms.TextAreaField(
    model.Court.comments._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/admin/court/create/', methods=['GET', 'POST'])
@app.route('/admin/court/<int:court_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def admin_court_update(court_id=0):
  if court_id:
    court_db = model.Court.get_by_id(court_id)
  else:
    court_db = model.Court()

  if not court_db:
    flask.abort(404)

  form = CourtUpdateAdminForm(obj=court_db)

  if form.validate_on_submit():
    form.populate_obj(court_db)
    court_db.put()
    return flask.redirect(flask.url_for('admin_court_list', order='-modified'))

  return flask.render_template(
    'court/admin_court_update.html',
    title='%s' % court_db.name if court_id else 'New Court',
    html_class='admin-court-update',
    form=form,
    court_db=court_db,
    back_url_for='admin_court_list',
    api_url=flask.url_for('api.admin.court', court_key=court_db.key.urlsafe().decode() if court_db.key else ''),
  )


###############################################################################
# Admin Delete
###############################################################################
@app.route('/admin/court/<int:court_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_court_delete(court_id):
  court_db = model.Court.get_by_id(court_id)
  court_db.key.delete()
  flask.flash('Court deleted.', category='success')
  return flask.redirect(flask.url_for('admin_court_list'))
