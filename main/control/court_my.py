# coding: utf-8

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import i18n
import config
import model
import util

from main import app


@app.route('/courts/')
def courts():
  court_dbs, court_cursor = model.Court.get_dbs(limit=-1)
  return flask.render_template(
    'courts.html',
    title=u'Γήπεδα',
    description=u'Τα γήπεδα όπου παίζει το %s.' % config.CONFIG_DB.brand_name,
    html_class='court',
    court_dbs=court_dbs,
  )


class CourtUpdateForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.Court.name._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  phone = wtforms.StringField(
    model.Court.phone._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  google_maps_link = wtforms.StringField(
    model.Court.google_maps_link._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=500)],
    description='Open Google Maps, copy the sharable link of the court and paste it here.',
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
  comments = wtforms.TextAreaField(
    model.Court.comments._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/courts/add/', methods=['GET', 'POST'])
@app.route('/courts/<int:court_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def court_update(court_id=0):
  if court_id:
    court_db = model.Court.get_by_id(court_id)
  else:
    court_db = model.Court()

  if not court_db:
    flask.abort(404)

  form = CourtUpdateForm(obj=court_db)

  if form.validate_on_submit():
    form.populate_obj(court_db)
    court_db.put()
    return flask.redirect(flask.url_for('courts'))

  return flask.render_template(
    'court/court_update.html',
    title='%s' % court_db.name if court_id else u'Νέο γήπεδο',
    html_class='court-update',
    form=form,
    court_db=court_db,
  )


###############################################################################
# Admin Delete
###############################################################################
@app.route('/court/<int:court_id>/delete/', methods=['POST'])
@auth.admin_required
def court_delete(court_id):
  court_db = model.Court.get_by_id(court_id)
  court_db.key.delete()
  flask.flash(i18n.gettext(u'Γήπεδο διαγράφτηκε.'), category='success')
  return flask.redirect(flask.url_for('courts'))
