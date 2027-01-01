"""The page of a mountain of Snow (mountains.py): an overview, the weather of the week, its map in
3D, what a day costs and where to sleep.

Everybody sees it. Whoever runs Snow has a form for what changes: whether it is open today, a line,
the prices, what there is and the places to sleep. Nobody books or pays anything here: a place has
its own page and its phone."""

from datetime import datetime

import flask
import flask_wtf
import wtforms

import auth
import clubs
import i18n
import model
import mountain_weather
import mountains
import slam_store
import util

from i18n import gettext as _

from main import app
from .club import can_manage
from .history import viewer
from .og import scene
from .og import scene_url


def weekday_name(day, short=False):
  name = (i18n.WEEKDAYS_SHORT if short else i18n.WEEKDAYS)[i18n.get_lang()][day.weekday()]
  return name.capitalize()


app.jinja_env.filters['weekday_name'] = i18n.as_filter(weekday_name)


def mountain_or_404(key):
  return mountains.MOUNTAINS.get(key) or flask.abort(404)


@app.template_global()
def our_mountains():
  """For the page of Snow and for the room of whoever runs it (club_manage.html)."""
  return mountains.MOUNTAINS.values()


def now_on(one):
  return mountains.now(one, model.Mountain.get_by_id(one.key), slam_store.today())


@app.route('/clubs/snow/mountains/<key>/')
def mountain(key):
  one = mountain_or_404(key)
  now = now_on(one)
  weather = mountain_weather.known(one, datetime.utcnow(), slam_store.today())
  return flask.render_template(
    'mountain.html',
    html_class='clubs-page',
    title=one.name,
    share_title=i18n.gettext('{name}: πίστες, καιρός και διαμονή', name=one.name),
    description=_(
      'Χάρτης 3D με όλες τις πίστες, ο καιρός της εβδομάδας, τιμές και πού να μείνεις.'
    ),
    og_image=scene_url('og_mountain', key=key),
    mountain=one,
    now=now,
    said_at=slam_store.to_local(now.said_at),
    links=[
      (link.icon, link.name, link.url if i18n.get_lang() == i18n.DEFAULT else link.abroad)
      for link in one.links
    ],
    colours=mountains.COLOURS,
    states=mountains.STATES,
    weather=weather,
    asks=mountain_weather.asks_again(weather),
    runs_it=can_manage(viewer(), clubs.SNOW),
  )


@app.route('/og/mountain/<key>.jpg')
def og_mountain(key):
  """The same drawing for every mountain. Of its two sentences only the first one fits."""
  one = mountain_or_404(key)
  return scene('mountain', one.name, one.place, one.line, short=True)


@app.route('/clubs/snow/mountains/<key>/weather/')
def mountain_weather_now(key):
  """Only the weather, for a page that had an old one (site/mountain.ts)."""
  one = mountain_or_404(key)
  weather = mountain_weather.fresh(one, datetime.utcnow(), slam_store.today())
  return flask.render_template('bit/mountain_weather.html', mountain=one, weather=weather)


###############################################################################
# What whoever runs Snow says of it
###############################################################################
class MountainForm(flask_wtf.FlaskForm):
  """An empty field means what we have in the code."""

  state = wtforms.SelectField('Σήμερα', [wtforms.validators.Optional()], choices=[])
  line = wtforms.StringField(
    'Μια κουβέντα για σήμερα',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=mountains.LINE)],
    filters=[util.strip_filter],
    description='Φεύγει μόνη της τα μεσάνυχτα.',
  )
  # All the euros of mountains.prices_of(), one after the other.
  prices = wtforms.FieldList(
    wtforms.IntegerField(
      validators=[
        wtforms.validators.Optional(),
        wtforms.validators.NumberRange(min=1, max=mountains.DEAREST),
      ]
    )
  )
  things = wtforms.TextAreaField(
    'Τι έχει εκεί',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=mountains.LIST)],
    filters=[util.strip_filter],
    description='Ένα σε κάθε γραμμή: όνομα | μια κουβέντα',
  )
  stays = wtforms.TextAreaField(
    'Πού να μείνεις',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=mountains.LIST)],
    filters=[util.strip_filter],
    description='Ένα σε κάθε γραμμή: όνομα | τηλέφωνο | link | ευρώ τη βραδιά',
  )

  def __init__(self, mountain, now):
    euros = [cost for both in now.prices.values() for cost in both]
    super().__init__(
      data={
        'state': now.state,
        'line': now.line,
        'prices': euros,
        'things': mountains.things_text(now.things),
        'stays': mountains.stays_text(now.stays),
      }
    )
    self.mountain = mountain
    self.state.choices = [(key, _(name)) for key, name in mountains.STATES.items()]
    while len(self.prices) < len(euros):
      self.prices.append_entry()

  def reads(self, field, row_of):
    try:
      return mountains.rows_of(field.data, row_of)
    except ValueError as error:
      raise wtforms.ValidationError(
        _('Αυτή η γραμμή δεν βγάζει νόημα: {line}', line=error)
      ) from None

  def validate_things(self, field):
    self.reads(field, lambda line: mountains.thing_of(line, self.mountain))

  def validate_stays(self, field):
    self.reads(field, mountains.stay_of)

  def save(self):
    """What is as in the code isn't theirs: it changes when the code does."""
    one, typed = self.mountain, iter(self.prices.data)
    ours = mountains.prices_of(one)
    prices = {name: [next(typed) or cost for cost in both] for name, both in ours.items()}
    things, stays = (
      '\n'.join((field.data or '').splitlines()) for field in (self.things, self.stays)
    )
    said_db = model.Mountain.get_by_id(one.key) or model.Mountain(id=one.key)
    said_db.populate(
      state=self.state.data or '',
      line=self.line.data or '',
      said_on=slam_store.today(),
      prices={name: both for name, both in prices.items() if both != ours[name]},
      things='' if things == mountains.things_text(one.things) else things,
      stays='' if stays == mountains.stays_text(one.stays) else stays,
    )
    said_db.put()


@app.route('/clubs/snow/mountains/<key>/edit/', methods=['GET', 'POST'])
@auth.login_required
def mountain_edit(key):
  one = mountain_or_404(key)
  if not can_manage(viewer(), clubs.SNOW):
    flask.abort(403)
  now = now_on(one)
  form = MountainForm(one, now)
  if form.validate_on_submit():
    form.save()
    return flask.redirect(flask.url_for('mountain', key=key))
  if form.errors:
    flask.flash(_('Δεν αποθηκεύτηκε. Δες τι είναι κόκκινο.'), category='danger')
  return flask.render_template(
    'mountain_edit.html',
    html_class='clubs-page',
    title=one.name,
    mountain=one,
    now=now,
    form=form,
    limits={'line': mountains.LINE, 'list': mountains.LIST, 'euros': mountains.DEAREST},
  )
