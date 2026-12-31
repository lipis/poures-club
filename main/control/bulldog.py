"""The page of the Bulldogs (bulldogs.py). For its members and the admins it is what's on at the
pub, with one tap for everything. The rest of us find the front of a pub with its lights on, and
nothing about when somebody is in there, who, or where it is.

Whoever runs the club types in its room which pub it is (bulldogs_pub), and on the poster of
our own drink what that is called and what's in it (bulldogs_drink).

The demo is the same page with made-up regulars, for whoever runs the club and the admins
(bulldog_demo.py). Its addresses have a /demo/ in them and everything else is the same: a page
asks its Room for whatever is not."""

from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
import functools
import re

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import bulldogs
import bulldogs_notify
import clubs
import config
import i18n
from i18n import gettext as _
import model
import util

from main import app
from .history import viewer
from .summit import can_read

LONGEST = 120  # letters, for the name and the street of the pub
OLDEST = date(2002, 1, 1)
SHOWN = 12  # beer mats, before the button for the rest
FACES = 5  # on a beer mat

# When one can start: every half hour from the late morning.
HOURS = [time(n // 2, n % 2 * 30) for n in range(22, 48)]

# Where somebody stands in the drawing of the pub, (x, y, width) in its 720 x 480: the door is
# for whoever runs the club, then the ground floor from the middle, then upstairs.
DOOR = (331, 302, 38)
WINDOWS = (
  (178, 326, 46),
  (420, 326, 46),
  (125, 326, 46),
  (480, 326, 46),
  (231, 326, 46),
  (72, 326, 46),
  (272, 126, 56),
  (100, 126, 56),
  (444, 126, 56),
)


class Room:
  """Who is looking, the regulars and the book of their evenings."""

  demo = False

  def __init__(self):
    self.now = datetime.utcnow()
    self.me = viewer()
    self.book = bulldogs.Book()

  @functools.cached_property
  def hush(self):
    """Whether they are one of those that don't hear of the summits."""
    return not can_read(self.me)

  @functools.cached_property
  def members(self):
    return bulldogs.members()

  @functools.cached_property
  def evenings(self):
    return bulldogs.everything(self.book)

  @functools.cached_property
  def pub(self):
    return bulldogs.pub()

  @functools.cached_property
  def drink(self):
    return bulldogs.drink(self.members)

  @functools.cached_property
  def standings(self):
    """How far each of us has come. The god is whoever has their name in our drink."""
    older_dbs = bulldogs.older(self.evenings, self.now)
    return bulldogs.standings(self.members, older_dbs, self.drink.of if self.drink else None)

  def people(self):
    """{key: whoever was ever at one}, also those that have left the club since."""
    people = {user_db.key: user_db for user_db in self.members}
    keys = {key for db in self.evenings for key in (*db.going_keys, db.user_key)}
    missing = [key for key in keys if key and key not in people]
    people.update((db.key, db) for db in ndb.get_multi(missing) if db)
    return people

  def url(self, endpoint, **values):
    return flask.url_for(endpoint, **values)

  @property
  def home(self):
    return flask.url_for('club_bulldogs')

  def tell(self, news, *args):
    news(*args)


def room_for(demo):
  """The room of whoever is looking, for a page that is only for whoever is in."""
  if demo:
    from .bulldog_demo import Rehearsal  # it imports this module

    return Rehearsal()
  room = Room()
  if not bulldogs.can_see(room.me):
    flask.abort(403)
  return room


def day_or_404(text):
  try:
    return datetime.strptime(text, '%Y-%m-%d').date()
  except ValueError:
    flask.abort(404)


###############################################################################
# What the page shows
###############################################################################
def row(evening_db, room, people):
  """An evening, as the page shows it to this member."""
  day, me, now = bulldogs.day_of(evening_db), room.me, room.now
  mat, title = bulldogs.label(evening_db, room.members, now, room.hush)
  return {
    'day': day,
    'when': bulldogs.when_text(evening_db, now),
    'at': bulldogs.to_local(evening_db.starts_at),
    'coming': bulldogs.is_coming(evening_db, now),
    'by': people.get(evening_db.user_key),
    'mat': mat,
    'title': title,
    'note': bulldogs.said(evening_db, room.hush)[2],
    'going': [people[key] for key in evening_db.going_keys if key in people],
    # Whoever graduated there.
    'locals': [one.user for one in room.standings if one.since == day],
    'is_in': me.key in evening_db.going_keys,
    # The others don't know yet: a tap more and it never happened.
    'fresh': evening_db.user_key == me.key and now < evening_db.created + bulldogs.QUIET,
    'can_answer': bulldogs.can_answer(me, evening_db, now),
    'can_change': bulldogs.can_change(me, evening_db, now)
    or bulldogs.can_write(me, evening_db, now),
  }


def week(room, by_day):
  """The days that are one tap away, each with its glass: as full as the club will be there."""
  first, cells = bulldogs.tonight(room.now), []
  for n in range(bulldogs.WEEK):
    day = first + timedelta(days=n)
    one = by_day.get(day)
    count = len(one['going']) if one else 0
    cells.append(
      {
        'day': day,
        'when': bulldogs.day_text(day, room.now),
        'short': bulldogs.short_day(day),
        'count': count,
        'level': round(max(0.25, min(1, count / max(1, len(room.members)))), 2) if count else 0,
        'is_in': bool(one) and one['is_in'],
        'birthday': util.names_of(bulldogs.birthdays_on(day, room.members)),
        'dog': util.names_of(bulldogs.dog_birthdays_on(day, room.members)),
      }
    )
  return cells


def in_windows(one, owner_db):
  """[(somebody who is in, their place in the drawing)], and how many more are in there."""
  going = one['going'] if one else []
  boss = [db for db in going if owner_db and db.key == owner_db.key]
  rest = [db for db in going if db not in boss]
  seen = [(db, DOOR) for db in boss] + list(zip(rest, WINDOWS))
  return seen, max(0, len(rest) - len(WINDOWS))


@app.route('/clubs/bulldogs/')
def club_bulldogs():
  room = Room()
  if bulldogs.can_see(room.me):
    return page(room)
  return flask.render_template(
    'club_bulldogs.html', room=room, inside=False, shelf=shelf_of(room), **about(room)
  )


def owner_of(room):
  return next((db for db in room.members if bulldogs.CLUB in db.open_clubs), None)


def shelf_of(room):
  older_dbs = bulldogs.older(room.evenings, room.now) if bulldogs.can_see(room.me) else []
  return bulldogs.shelf(room.members, older_dbs)


def about(room):
  """What the page has for everybody, and what a chat says about it."""
  return {
    'html_class': 'clubs-page',
    'title': 'Bulldogs',
    'share_title': _('Bulldogs: οι θαμώνες των Πουρέδων | {brand}', brand=config.BRAND_NAME),
    'description': _('Ένα μαγαζί μάς ξέρει όλους με το μικρό μας. Ποιο είναι, το λέμε μόνο μέσα.'),
    'og_image': flask.url_for('og_bulldogs'),
    'og_image_alt': _('Μια παμπ τη νύχτα με αναμμένα φώτα, και ένα μπουλντόγκ στην πόρτα.'),
    'owner': owner_of(room),
  }


def page(room):
  """For whoever is in."""
  now, people = room.now, room.people()
  coming = [row(db, room, people) for db in bulldogs.coming(room.evenings, now)]
  older = [row(db, room, people) for db in bulldogs.older(room.evenings, now)]
  first = bulldogs.tonight(now)
  owner_db = owner_of(room)
  seen, more = in_windows(coming[0] if coming else None, owner_db)
  return flask.render_template(
    'club_bulldogs.html',
    room=room,
    inside=True,
    is_member=bulldogs.is_member(room.me),
    runs=bulldogs.runs(room.me),
    tap=flask_wtf.FlaskForm(),
    tonight=first,
    next=coming[0] if coming else None,
    plans=coming[1:],
    seen=seen,
    more=more,
    waits=bool(coming and room.drink and room.drink.of in coming[0]['going']),
    week=week(room, {one['day']: one for one in coming}),
    shelf=shelf_of(room),
    takes=bulldogs.LEVELS,
    standings=room.standings,
    mine=next((one for one in room.standings if one.user.key == room.me.key), None),
    older=older,
    shown=SHOWN,
    most_faces=FACES,
    **about(room),
  )


def next_line():
  """(why, when) of the next one, for the homepage of a member (club_home.py)."""
  room = Room()
  evening_db = bulldogs.next_up(room.now)
  if not evening_db:
    return _('Τίποτα για απόψε ακόμα'), ''
  when = bulldogs.when_text(evening_db, room.now)
  hour = bulldogs.to_local(evening_db.starts_at).strftime('%H:%M')
  return bulldogs.reason(evening_db, room.members, room.now, room.hush), '%s, %s' % (when, hour)


###############################################################################
# In, out and off
###############################################################################
def tapped_or_400():
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)


def twice(rule, **options):
  """The address of a page and the one that it has in the demo."""

  def decorate(f):
    app.route('/clubs/bulldogs' + rule, defaults={'demo': False}, **options)(f)
    return app.route('/clubs/bulldogs/demo' + rule, defaults={'demo': True}, **options)(f)

  return decorate


@twice('/evenings/<day>/in/', methods=['POST'])
@auth.login_required
def bulldogs_in(day, demo):
  """One tap on a day: in, or out again. The first one calls the evening."""
  room, day = room_for(demo), day_or_404(day)
  tapped_or_400()
  if not bulldogs.is_member(room.me):
    flask.abort(403)
  if not flask.request.form.get('going'):
    bulldogs.leave(room.book, day, room.me, room.now)
    return flask.redirect(room.home)
  first = bulldogs.tonight(room.now)
  if not bulldogs.get(room.book, day) and not 0 <= (day - first).days < bulldogs.WEEK:
    return flask.redirect(room.home)  # from a page that was open for days
  start = bulldogs.start_of(day, bulldogs.usual(room.evenings, day), room.now)
  evening_db, called = bulldogs.come(room.book, day, room.me, start, room.now)
  if called:
    room.tell(bulldogs_notify.called, evening_db)
  return flask.redirect(room.home)


@twice('/evenings/<day>/off/', methods=['POST'])
@auth.login_required
def bulldogs_off(day, demo):
  """Called off. Whoever did it can take that back."""
  room, day = room_for(demo), day_or_404(day)
  tapped_or_400()
  evening_db = bulldogs.get(room.book, day)
  if not evening_db:
    return flask.redirect(room.home)
  if not bulldogs.can_fix(room.me, evening_db):
    flask.abort(403)
  bulldogs.call_off(room.book, day, room.me, room.now)
  util.flash_undo(
    _('Ακυρώθηκε: {date}.', date=i18n.format_date(day, 'weekday')),
    _('Αναίρεση'),
    room.url('bulldogs_back', day=day.isoformat()),
  )
  if bulldogs.is_coming(evening_db, room.now):
    room.tell(bulldogs_notify.off, evening_db, room.me)
  return flask.redirect(room.home)


@twice('/evenings/<day>/back/', methods=['POST'])
@auth.login_required
def bulldogs_back(day, demo):
  room, day = room_for(demo), day_or_404(day)
  tapped_or_400()
  evening_db, heard = bulldogs.back_on(room.book, day, room.me, room.now)
  if not evening_db:
    flask.flash(_('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
  elif heard and bulldogs.is_coming(evening_db, room.now):
    room.tell(bulldogs_notify.back_on, evening_db, room.me)
  return flask.redirect(room.home)


###############################################################################
# The form
###############################################################################
class EveningForm(flask_wtf.FlaskForm):
  """Everything in it has an answer already."""

  day = wtforms.DateField('Ποια μέρα;', [wtforms.validators.DataRequired('Ποια μέρα;')])
  at = wtforms.SelectField('Τι ώρα;', [wtforms.validators.InputRequired()])
  what = wtforms.RadioField('Τι είναι;')
  why = wtforms.StringField(
    'Γιατί;',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=bulldogs.WHY)],
    filters=[util.strip_filter],
  )
  there = wtforms.SelectMultipleField(
    'Ποιοι ήταν;',
    [wtforms.validators.InputRequired('Κάποιος θα ήταν.')],
    validate_choice=False,  # whoever has left the site since is dropped (who_was_there)
  )
  note = wtforms.StringField(
    'Τι έμεινε από εκείνο το βράδυ;',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=bulldogs.NOTE)],
    filters=[util.strip_filter],
  )
  between = (OLDEST, OLDEST)  # the first and the last day that it takes

  def validate_day(self, field):
    if field.data and not self.between[0] <= field.data <= self.between[1]:
      raise wtforms.validators.ValidationError(_('Διάλεξε άλλη μέρα.'))


def open_form(room, day, evening_db=None):
  """The form as it opens, and what every answer is by then: {name: answer}. That goes along
  with it, so whatever they don't touch changes nothing, however long it was open."""
  form = EveningForm()
  if evening_db:
    at = bulldogs.to_local(evening_db.starts_at).time()
    what = bulldogs.kind_of(evening_db, room.members, room.hush)
    why, note = bulldogs.said(evening_db, room.hush)[1:]
    going = evening_db.going_keys
  else:
    at, what, why, note = bulldogs.usual(room.evenings, day), bulldogs.BEERS, '', ''
    going = [room.me.key]
  was = {'at': hour_text(at), 'what': what, 'why': why, 'note': note}
  was['there'] = [str(key.id()) for key in going]
  form.at.choices = [(hour_text(one), hour_text(one)) for one in sorted({*HOURS, at})]
  form.what.choices = [
    (key, _(name)) for key, name in bulldogs.WHAT if key != bulldogs.SUMMIT or not room.hush
  ]
  if flask.request.method == 'GET':
    form.day.data = day
    for name, answer in was.items():
      form[name].data = answer
  return form, was


def hour_text(at):
  return at.strftime('%H:%M')


def hour_of(form):
  return datetime.strptime(form.at.data, '%H:%M').time()


def answers(form, day):
  """What they changed, as the evening keeps it."""
  posted, values = flask.request.form, {}
  for name in ('at', 'what', 'why', 'note'):
    if name in form and (form[name].data or '') != posted.get(name + '_was', ''):
      values[name] = form[name].data or ''
  if values.pop('at', None):
    values['starts_at'] = bulldogs.to_utc(datetime.combine(day, hour_of(form)))
  return values


def who_was_there(form, room):
  """(the keys that they ticked, the keys that they unticked)."""
  if 'there' not in form:
    return (), ()
  by_id = {str(key.id()): key for key in room.people()}
  ticked, was = form.there.data, flask.request.form.getlist('there_was')
  came = [by_id[one] for one in ticked if one in by_id and one not in was]
  return came, [by_id[one] for one in was if one in by_id and one not in ticked]


@twice('/evenings/new/', methods=['GET', 'POST'])
@auth.login_required
def bulldogs_new(demo):
  """One for a day that isn't a tap away, or an old one that nobody wrote down (?old=1)."""
  room = room_for(demo)
  if not bulldogs.is_member(room.me):
    flask.abort(403)
  first, old = bulldogs.tonight(room.now), bool(flask.request.values.get('old'))
  day = first + timedelta(days=-1 if old else bulldogs.WEEK)
  form, was = open_form(room, day)
  form.between = (OLDEST, day) if old else (first, first + timedelta(days=bulldogs.AHEAD))
  if not old:
    del form.there, form.note
  if not form.validate_on_submit():
    return form_page(room, form, was, old=old)
  day = form.day.data
  values, start = answers(form, day), bulldogs.start_of(day, hour_of(form), room.now)
  what, why, note = (values.get(name, '') for name in ('what', 'why', 'note'))
  evening_db, called = bulldogs.come(room.book, day, room.me, start, room.now, what, why)
  if not called:
    flask.flash(_('Εκείνη τη μέρα έχουμε ήδη μάζωξη.'), category='warning')
  elif old:
    bulldogs.change(room.book, day, {'note': note}, *who_was_there(form, room))
  else:
    room.tell(bulldogs_notify.called, evening_db)
  return flask.redirect(room.home)


@twice('/evenings/<day>/', methods=['GET', 'POST'])
@auth.login_required
def bulldogs_evening(day, demo):
  """What it is, why and when. Once it has started, who is there and what is left of it."""
  room, day = room_for(demo), day_or_404(day)
  evening_db = bulldogs.get(room.book, day)
  if not evening_db:
    flask.abort(404)
  may = {
    'day': False,
    'there': bulldogs.can_tick(room.me, evening_db, room.now),
    'note': bulldogs.can_write(room.me, evening_db, room.now),
    **dict.fromkeys(('at', 'what', 'why'), bulldogs.can_change(room.me, evening_db, room.now)),
  }
  if not any(may.values()):
    flask.abort(403)
  form, was = open_form(room, day, evening_db)
  for name in (name for name, can in may.items() if not can):
    del form[name]
  if not form.validate_on_submit():
    return form_page(room, form, was, evening_db)
  evening_db, started_at = bulldogs.change(
    room.book, day, answers(form, day), *who_was_there(form, room)
  )
  if not evening_db:
    flask.abort(404)  # called off in the meantime
  if evening_db.starts_at != started_at and bulldogs.is_coming(evening_db, room.now):
    room.tell(bulldogs_notify.moved, evening_db, room.me)
  return flask.redirect(room.home)


def faces_of(room, evening_db):
  """Everybody of the club, and whoever was there and has left it since."""
  user_dbs, people = clubs.member_order(room.members, bulldogs.CLUB), room.people()
  gone = [people[key] for key in (evening_db.going_keys if evening_db else ()) if key in people]
  return list({db.key: db for db in (*user_dbs, *gone)}.values())


def form_page(room, form, was, evening_db=None, old=False):
  one = row(evening_db, room, room.people()) if evening_db else None
  if one:
    title = i18n.format_date(one['day'], 'weekday')
  else:
    title = _('Μια παλιά') if old else _('Άλλη μέρα')
  return flask.render_template(
    'bulldogs_evening.html',
    html_class='clubs-page',
    title=title,
    room=room,
    form=form,
    was=was,
    one=one,
    old=old,
    faces=faces_of(room, evening_db) if 'there' in form else [],
    tap=flask_wtf.FlaskForm(),
    can_call_off=bool(evening_db) and bulldogs.can_fix(room.me, evening_db),
  )


###############################################################################
# Which pub it is, and what our drink there is
###############################################################################
class PubForm(flask_wtf.FlaskForm):
  """Its name, a comma and its street, as they would type it on a map."""

  pub = wtforms.StringField(
    validators=[
      wtforms.validators.Optional(),
      wtforms.validators.Length(max=LONGEST, message='Μέχρι 120 γράμματα.'),
      wtforms.validators.Regexp(
        re.compile(r'(?!.*(://|www\.))', re.I),
        message='Όχι link. Το όνομα και η διεύθυνση φτάνουν.',
      ),
    ],
    filters=[util.strip_filter],
  )


@app.route('/clubs/bulldogs/pub/', methods=['POST'])
@auth.login_required
def bulldogs_pub():
  """From the box in the club's room (club_manage.html)."""
  if not bulldogs.runs(viewer()):
    flask.abort(403)
  form = PubForm()
  if form.validate_on_submit():
    config_db = model.Config.get_master_db()
    config_db.bulldogs_pub = form.pub.data or ''
    config_db.put()
    flask.flash(_('Αποθηκεύτηκε.'), category='success')
  else:
    error = next(iter(form.errors.values()), [_('Δεν έγινε. Δοκίμασε ξανά.')])[0]
    flask.flash(_(str(error)), category='danger')
  return flask.redirect(flask.url_for('club_manage', key=bulldogs.CLUB) + '#pub')


class DrinkForm(flask_wtf.FlaskForm):
  """What it's called, and what's in it for whenever we know."""

  drink = wtforms.StringField(
    validators=[wtforms.validators.Optional(), wtforms.validators.Length(max=bulldogs.DRINK)],
    filters=[util.strip_filter],
  )
  recipe = wtforms.StringField(
    validators=[wtforms.validators.Optional(), wtforms.validators.Length(max=bulldogs.RECIPE)],
    filters=[util.strip_filter, lambda text: (text or '').replace('\r\n', '\n')],
  )


@app.route('/clubs/bulldogs/drink/', methods=['POST'])
@auth.login_required
def bulldogs_drink():
  """From its poster on the page (club_bulldogs.html)."""
  if not bulldogs.runs(viewer()):
    flask.abort(403)
  form = DrinkForm()
  if form.validate_on_submit():
    config_db = model.Config.get_master_db()
    config_db.bulldogs_drink = form.drink.data or ''
    config_db.bulldogs_recipe = form.recipe.data or ''
    config_db.put()
  else:
    flask.flash(_('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(flask.url_for('club_bulldogs'))


@app.template_global()
def bulldogs_typed():
  """What is typed in the box that it is typed in. None for whoever has no such box: a founder
  who isn't in the club opens its room too."""
  return model.Config.get_master_db().bulldogs_pub if bulldogs.runs(viewer()) else None
