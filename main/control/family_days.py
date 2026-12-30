"""The big days of a family (family_years.py), which only its keeper writes: /family/days/. The
button for one is under the photos, and on every photo too, so that nobody has to remember the
date. They show among the years, on the page of the family (macro/family_days.html)."""

from datetime import date

import flask
import flask_wtf
import wtforms

import family_years
from i18n import gettext as _
import model
import slam_store
import util

from main import app
from .family import at_home
from .family import back
from .family import begin
from .family import FIRST_YEAR
from .family import keeper_only
from .family import private
from .family import TapForm


class DayForm(flask_wtf.FlaskForm):
  text = wtforms.StringField(
    'Τι έγινε;',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=80)],
    filters=[lambda text: ' '.join((text or '').split())],
    description='Το emoji που βάζεις μπροστά γίνεται αυτοκόλλητο.',
  )
  day = wtforms.DateField(
    'Πότε;',
    [wtforms.validators.DataRequired()],
    description='Οι φωτογραφίες εκείνης της μέρας πάνε εκεί μόνες τους.',
  )
  whose = wtforms.SelectField('Ποιανού μέρα είναι;', [wtforms.validators.DataRequired()])

  def validate_day(self, field):
    if field.data and not date(FIRST_YEAR, 1, 1) <= field.data <= slam_store.today():
      raise wtforms.validators.ValidationError('Αυτή η ημερομηνία δεν γίνεται.')


def day_of(day_id, home):
  day_db = model.FamilyDay.get_by_id(day_id)
  return day_db if day_db and day_db.home == home else flask.abort(404)


def there(day_db):
  """The page of the family, where that day is in it."""
  return flask.redirect(flask.url_for('family') + '#day-%d' % day_db.key.id())


@app.route('/family/days/', methods=['GET', 'POST'])
@app.route('/family/days/<int:day_id>/', methods=['GET', 'POST'])
@keeper_only
def family_day(day_id=None):
  """A new one, on the day of a photo if they come from there (?on=2019-05-10), or one that is
  there already."""
  people, me = at_home()
  if day_id:
    day_db = day_of(day_id, me.home)
  else:
    day_db = model.FamilyDay(home=me.home, day=asked_day(), whose=str(me.id))
  form = DayForm(obj=day_db)
  form.whose.choices = [
    *((str(one.id), one.nickname) for one in people),
    (family_years.EVERYBODY, _('Όλων μας')),
  ]
  if form.validate_on_submit():
    form.populate_obj(day_db)
    begin()
    day_db.put()
    return there(day_db)
  return private(
    'family_day.html',
    title='Μια μεγάλη μέρα',
    form=form,
    day_db=day_db if day_id else None,
  )


def asked_day():
  try:
    return date.fromisoformat(flask.request.args.get('on', ''))
  except ValueError:
    return None


@app.route('/family/days/<int:day_id>/delete/', methods=['POST'])
@keeper_only
def family_day_delete(day_id):
  """One tap brings it back, until another one is taken out. Its photos stay where they are."""
  _people, me = at_home()
  day_db = day_of(day_id, me.home)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  for other_db in model.FamilyDay.of(me.home):
    if other_db.gone and other_db.key != day_db.key:
      other_db.key.delete()
  day_db.gone = True
  day_db.put()
  util.flash_undo(
    _('Σβήστηκε: {name}.', name=day_db.text),
    _('Αναίρεση'),
    flask.url_for('family_day_undo', day_id=day_id),
  )
  return back()


@app.route('/family/days/<int:day_id>/undo/', methods=['POST'])
@keeper_only
def family_day_undo(day_id):
  _people, me = at_home()
  day_db = day_of(day_id, me.home)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  day_db.gone = False
  day_db.put()
  return there(day_db)
