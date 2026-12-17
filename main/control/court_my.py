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
    description=i18n.gettext(u'Τα γήπεδα όπου παίζει το {brand}: οδηγίες, τηλέφωνα και επιφάνειες.', brand=config.CONFIG_DB.brand_name),
    html_class='court',
    court_dbs=court_dbs,
  )


def url_filter(value):
  value = (value or '').strip()
  if value and '://' not in value:
    value = 'https://' + value
  return value


def location_filter(value):
  # The form is filled from the court, whose location is a GeoPt.
  if value and hasattr(value, 'lat'):
    return '%s, %s' % (value.lat, value.lon)
  return value.strip() if value else ''


class CourtUpdateForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.Court.name._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  address = wtforms.StringField(
    model.Court.address._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    description=u'Οδός και περιοχή, π.χ. Κωνσταντινουπόλεως 12, Πυλαία.',
    filters=[util.strip_filter],
  )
  phone = wtforms.StringField(
    model.Court.phone._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )
  booking_url = wtforms.StringField(
    model.Court.booking_url._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    description=u'Η σελίδα ή η εφαρμογή όπου κλείνεις γήπεδο, αν υπάρχει.',
    filters=[url_filter],
  )
  google_maps_link = wtforms.StringField(
    model.Court.google_maps_link._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=500)],
    description=u'Άνοιξε το γήπεδο στο Google Maps, πάτα Κοινοποίηση και επικόλλησε εδώ τον σύνδεσμο.',
    filters=[util.strip_filter],
  )
  location = wtforms.StringField(
    model.Court.location._verbose_name,
    [wtforms.validators.Optional()],
    description=u'Πλάτος, μήκος, π.χ. 40.5872, 22.9881. Στο Google Maps, πάτα παρατεταμένα πάνω στο γήπεδο και αντέγραψε τους αριθμούς. Χρειάζονται για ακριβείς οδηγίες και για την απόσταση.',
    filters=[location_filter],
  )
  clay = wtforms.IntegerField(
    model.Court.clay._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.NumberRange(min=0, max=99)],
  )
  hard = wtforms.IntegerField(
    model.Court.hard._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.NumberRange(min=0, max=99)],
  )
  grass = wtforms.IntegerField(
    model.Court.grass._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.NumberRange(min=0, max=99)],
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
  if flask.request.method == 'GET' and court_db.location:
    form.location.data = '%s, %s' % (court_db.location.lat, court_db.location.lon)

  if form.validate_on_submit():
    location = model.court.parse_location(form.location.data)
    if form.location.data and not location:
      form.location.errors.append(i18n.gettext(u'Γράψε πλάτος και μήκος, π.χ. 40.5872, 22.9881'))
    else:
      del form.location
      form.populate_obj(court_db)
      for surface in model.court.SURFACES:
        setattr(court_db, surface, getattr(court_db, surface) or 0)
      # Empty: taken from the Google Maps link again, if it has coordinates.
      court_db.location = location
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
