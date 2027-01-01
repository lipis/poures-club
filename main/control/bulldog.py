"""The page of the Bulldogs (bulldogs.py). For its members and the admins it is what's on at the
pub and at the smaller door with the food, with one tap for everything. The rest of us find the
front of the two with their lights on, and nothing about when somebody is in there, who, or
where it is.

They stand in New York, next to each other, and the city has the season outside (seasons.py,
Lipis, 2026-12-31: "put them in New York", "depending on the season"). street.svg is there the
whole year, and over it goes the one of the season, with the lights of the holidays or not.

Whoever runs the club types in its room which pub it is (bulldogs_pub), on the poster of our own
drink what that is called and what's in it (bulldogs_drink), and on the menu what it says over
the small door and what they cook there (bulldogs_menu). A whole menu is a lot to type on a
phone, so that also comes in a file (put_doors). A poster hangs at the top, a picture that they
bring from their device (bulldogs_hang). Like the rest it isn't in the repository, and only whoever
may come in sees it.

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
import packs
import photo
import seasons
import slam_store
import util

from main import app
from . import page_files
from .history import viewer
from .summit import can_read

LONGEST = 120  # letters, for the name and the street of the pub
OLDEST = date(2002, 1, 1)
SHOWN = 12  # beer mats, before the button for the rest
FACES = 5  # on a beer mat
# What is on the blackboard next to the glasses. Nobody works there every day.
ON_BOARD = (bulldogs.FOOD, bulldogs.COFFEE, bulldogs.BRUNCH)
TALLEST = 4  # the slices of a burger there, the puffs over a cup and the eggs in a pan
SMALL_DOOR = 'Burgers'  # what it says over it, until somebody has typed its name

# When one can start: every half hour from the morning.
HOURS = [time(n // 2, n % 2 * 30) for n in range(18, 48)]

# Where somebody stands in the drawing of the street, (x, y, width) in its 800 x 600. At the pub
# the door is for whoever runs the club, then the ground floor from the middle, then upstairs.
DOOR = (239, 358, 38)
WINDOWS = (
  (104, 393, 48),
  (312, 393, 48),
  (52, 393, 48),
  (364, 393, 48),
  (156, 393, 48),
  (201, 206, 50),
  (333, 130, 50),
  (201, 130, 50),
  (333, 206, 50),
)
# And next door: at the window, at the door, and two on the roof next to the burger.
TABLES = (
  (520, 394, 48),
  (468, 394, 48),
  (572, 394, 48),
  (643, 398, 36),
  (455, 203, 42),
  (640, 203, 42),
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
  def packs(self):
    return packs.alive(self.book.packs())

  @functools.cached_property
  def pub(self):
    return bulldogs.pub()

  @functools.cached_property
  def drink(self):
    return bulldogs.drink(self.members)

  @functools.cached_property
  def menu(self):
    return bulldogs.menu()

  @functools.cached_property
  def poster(self):
    return bulldogs.poster()

  @functools.cached_property
  def older(self):
    return bulldogs.older(self.evenings, self.now)

  @functools.cached_property
  def elo(self):
    """{key: how regular they are} of whoever has ever come."""
    return packs.overall(self.older, self.members)

  @functools.cached_property
  def standings(self):
    """How far each of us has come. The god is whoever has their name in our drink."""
    return bulldogs.standings(self.members, self.older, self.drink.of if self.drink else None)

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


def page_or_404(text):
  """(day, door) of a page of the book."""
  try:
    return bulldogs.read_page(text)
  except ValueError:
    flask.abort(404)


###############################################################################
# What the page shows
###############################################################################
def row(evening_db, room, people):
  """An evening, or what there is next door, as the page shows it to this member."""
  day, me, now = bulldogs.day_of(evening_db), room.me, room.now
  mat, title = bulldogs.label(evening_db, room.members, now, room.hush)
  return {
    'page': evening_db.key.id(),
    'day': day,
    'door': bulldogs.door_of(evening_db),
    'when': bulldogs.when_text(evening_db, now),
    'at': bulldogs.to_local(evening_db.starts_at),
    'coming': bulldogs.is_coming(evening_db, now),
    'faded': bulldogs.faded(evening_db, room.evenings, now),
    'by': people.get(evening_db.user_key),
    'mat': mat,
    'title': title,
    'note': bulldogs.said(evening_db, room.hush)[2],
    'going': [people[key] for key in evening_db.going_keys if key in people],
    # Whoever graduated there. It takes beers, so never at a meal of the same day.
    'locals': [
      one.user for one in room.standings if one.since == day and bulldogs.is_beers(evening_db)
    ],
    'is_in': me.key in evening_db.going_keys,
    # The others don't know yet: a tap more and it never happened.
    'fresh': evening_db.user_key == me.key and now < evening_db.created + bulldogs.QUIET,
    'can_answer': bulldogs.can_answer(me, evening_db, now),
    'can_change': bulldogs.can_change(me, evening_db, now)
    or bulldogs.can_write(me, evening_db, now),
  }


def week(room, rows):
  """The days that are one tap away, each with its glass, and a picture for each of ON_BOARD.
  The glass is as full as the club will be there, and a picture has more on it with each one of
  them."""
  first, cells = bulldogs.tonight(room.now), []
  by_page = {one['page']: one for one in rows}

  def at_door(day, door):
    page = bulldogs.page_of(day, door)
    one = by_page.get(page)
    count = len(one['going']) if one else 0
    return {
      'page': page,
      'day': day,
      'count': count,
      'is_in': bool(one) and one['is_in'],
      'faded': one['faded'] if one else 0,
    }

  for n in range(bulldogs.WEEK):
    day = first + timedelta(days=n)
    pub = at_door(day, bulldogs.PUB)
    rest = {door: at_door(day, door) for door in ON_BOARD}
    share = pub['count'] / max(1, len(room.members))
    cells.append(
      {
        **pub,
        'when': bulldogs.day_text(day, room.now),
        'short': bulldogs.short_day(day),
        'level': round(max(0.25, min(1, share)), 2) if pub['count'] else 0,
        'birthday': util.names_of(bulldogs.birthdays_on(day, room.members)),
        'dog': util.names_of(bulldogs.dog_birthdays_on(day, room.members)),
        'doors': {door: {**one, 'tall': min(TALLEST, one['count'])} for door, one in rest.items()},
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


def at_tables(rest):
  """The same for everybody next door, each of them once."""
  going = list({db.key: db for one in rest for db in one['going']}.values())
  return list(zip(going, TABLES)), max(0, len(going) - len(TABLES))


@app.route('/clubs/bulldogs/')
def club_bulldogs():
  room = Room()
  if bulldogs.can_see(room.me):
    return page(room)
  return flask.render_template(
    'club_bulldogs.html',
    room=room,
    inside=False,
    small_door=bulldogs.on_two_lines(SMALL_DOOR),
    shelf=shelf_of(room),
    **about(room),
  )


def owner_of(room):
  return next((db for db in room.members if bulldogs.CLUB in db.open_clubs), None)


def shelf_of(room):
  older_dbs = room.older if bulldogs.can_see(room.me) else []
  return bulldogs.shelf(room.members, older_dbs)


def about(room):
  """What the page has for everybody, and what a chat says about it."""
  today = slam_store.today()
  return {
    'season': seasons.season(today),
    'holidays': seasons.christmas(today),
    'html_class': 'clubs-page',
    'title': 'Bulldogs',
    'share_title': _('Bulldogs: οι θαμώνες των Πουρέδων | {brand}', brand=config.BRAND_NAME),
    'description': _('Ένα μαγαζί μάς ξέρει όλους με το μικρό μας. Ποιο είναι, το λέμε μόνο μέσα.'),
    'og_image': flask.url_for('og_bulldogs'),
    'og_image_alt': _(
      'Μια παμπ τη νύχτα στη Νέα Υόρκη, δίπλα της ένα μαγαζί με ένα τεράστιο burger στη στέγη, '
      'και ένα μπουλντόγκ σε κάθε πόρτα.'
    ),
    'owner': owner_of(room),
  }


def page(room):
  """For whoever is in."""
  from .bulldog_meetups import meetup_rows  # they import this module
  from .bulldog_packs import pack_rows

  now, people = room.now, room.people()
  coming = [row(db, room, people) for db in bulldogs.coming(room.evenings, now)]
  older = [row(db, room, people) for db in room.older]
  # The next day with something on is the one at the top, with all that there is on it.
  day = coming[0]['day'] if coming else bulldogs.tonight(now)
  that_day = {one['door']: one for one in coming if one['day'] == day}
  beers = that_day.get(bulldogs.PUB)
  rest = [one for one in that_day.values() if one is not beers]
  # Without beers the one on top is what comes next, or else the last one that has started.
  ahead = [one for one in rest if not one['faded']]
  top = beers or next(iter(ahead or rest[-1:]), None)
  owner_db = owner_of(room)
  seen, more = in_windows(beers, owner_db)
  eating, more_eating = at_tables([one for one in rest if one['faded'] < 1])
  days = week(room, coming + older)
  return flask.render_template(
    'club_bulldogs.html',
    room=room,
    inside=True,
    is_member=bulldogs.is_member(room.me),
    runs=bulldogs.runs(room.me),
    tap=flask_wtf.FlaskForm(),
    doors=[
      (door, that_day.get(door) or {'page': bulldogs.page_of(day, door)}) for door in bulldogs.DOORS
    ],
    small_door=bulldogs.on_two_lines(
      room.menu.name if room.menu and room.menu.name else SMALL_DOOR
    ),
    beers=beers,
    top=top,
    rest=rest,
    plans=[one for one in coming if one['day'] != day],
    seen=seen,
    more=more,
    eating=eating,
    more_eating=more_eating,
    waits=bool(beers and room.drink and room.drink.of in beers['going']),
    week=days,
    packs=pack_rows(room, coming),
    meetups=meetup_rows(room),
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
def hour_at(room, day, door):
  """When it starts, when nobody says."""
  if door == bulldogs.PUB:
    return bulldogs.usual(room.evenings, day)
  return bulldogs.mealtime(room.evenings, day, door)


def tapped_or_400():
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)


def may_call(room, day, door):
  """A tap calls one within the week, or on a day that has something else on."""
  away = (day - bulldogs.tonight(room.now)).days
  return (
    0 <= away < bulldogs.WEEK
    or away > 0
    and any(bulldogs.get(room.book, day, other) for other in bulldogs.DOORS if other != door)
  )


def twice(rule, **options):
  """The address of a page and the one that it has in the demo."""

  def decorate(f):
    app.route('/clubs/bulldogs' + rule, defaults={'demo': False}, **options)(f)
    return app.route('/clubs/bulldogs/demo' + rule, defaults={'demo': True}, **options)(f)

  return decorate


@twice('/evenings/<day>/in/', methods=['POST'])
@auth.login_required
def bulldogs_in(day, demo):
  """One tap on a day: in, or out again. The first one calls it."""
  room, (day, door) = room_for(demo), page_or_404(day)
  tapped_or_400()
  if not bulldogs.is_member(room.me):
    flask.abort(403)
  if not flask.request.form.get('going'):
    bulldogs.leave(room.book, day, room.me, room.now, door)
    return flask.redirect(room.home)
  if not bulldogs.get(room.book, day, door) and not may_call(room, day, door):
    return flask.redirect(room.home)  # from a page that was open for days
  come_in(room, day, door)
  return flask.redirect(room.home)


def come_in(room, day, door=bulldogs.PUB):
  """In, without a question. On the day of a group of theirs (packs.py) the evening that they
  call has its hour and its name, but for a birthday, which is for all of us."""
  ours, why = [] if door else packs.of_day(room.packs, day, room.me), ''
  if ours:
    at = ours[0].at
    why = '' if bulldogs.birthdays_on(day, room.members) else ours[0].name
  else:
    at = hour_at(room, day, door)
  evening_db, called = bulldogs.come(
    room.book,
    day,
    room.me,
    bulldogs.start_of(day, at, room.now),
    room.now,
    why=why,
    door=door,
    packs=[db.key for db in ours],
  )
  if called:
    room.tell(bulldogs_notify.called, evening_db)


@twice('/evenings/<day>/off/', methods=['POST'])
@auth.login_required
def bulldogs_off(day, demo):
  """Called off. Whoever did it can take that back."""
  room, (day, door) = room_for(demo), page_or_404(day)
  tapped_or_400()
  evening_db = bulldogs.get(room.book, day, door)
  if not evening_db:
    return flask.redirect(room.home)
  if not bulldogs.can_fix(room.me, evening_db):
    flask.abort(403)
  bulldogs.call_off(room.book, day, room.me, room.now, door)
  util.flash_undo(
    _('Ακυρώθηκε: {date}.', date=i18n.format_date(day, 'weekday')),
    _('Αναίρεση'),
    room.url('bulldogs_back', day=evening_db.key.id()),
  )
  if bulldogs.is_coming(evening_db, room.now):
    room.tell(bulldogs_notify.off, evening_db, room.me)
  return flask.redirect(room.home)


@twice('/evenings/<day>/back/', methods=['POST'])
@auth.login_required
def bulldogs_back(day, demo):
  room, (day, door) = room_for(demo), page_or_404(day)
  tapped_or_400()
  evening_db, heard = bulldogs.back_on(room.book, day, room.me, room.now, door)
  if not evening_db:
    flask.flash(_('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
  elif heard and bulldogs.is_coming(evening_db, room.now):
    room.tell(bulldogs_notify.back_on, evening_db, room.me)
  return flask.redirect(room.home)


###############################################################################
# The form
###############################################################################
# What the form has next to the beers, and what it says when that day has one already.
NEXT_DOOR = (
  (bulldogs.FOOD, 'Φαγητό'),
  (bulldogs.COFFEE, 'Καφές'),
  (bulldogs.BRUNCH, 'Brunch'),
  (bulldogs.WORK, 'Workspace'),
)
TAKEN = {
  bulldogs.FOOD: 'Εκείνη τη μέρα έχουμε ήδη φαγητό.',
  bulldogs.COFFEE: 'Εκείνη τη μέρα έχουμε ήδη καφέ.',
  bulldogs.BRUNCH: 'Εκείνη τη μέρα έχουμε ήδη brunch.',
  bulldogs.WORK: 'Εκείνη τη μέρα έχουμε ήδη workspace.',
}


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
  if not evening_db:
    form.what.choices += [(door, _(name)) for door, name in NEXT_DOOR]
  elif not bulldogs.is_beers(evening_db):
    form.note.label.text = _('Τι έμεινε από εκείνο το τραπέζι;')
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
    hours = {door: hour_text(hour_at(room, day, door)) for door, _name in NEXT_DOOR}
    return form_page(room, form, was, old=old, hours=hours)
  day = form.day.data
  values, start = answers(form, day), bulldogs.start_of(day, hour_of(form), room.now)
  what, why, note = (values.get(name, '') for name in ('what', 'why', 'note'))
  door = what if what in bulldogs.DOORS else bulldogs.PUB
  ours = [] if door else [db.key for db in packs.of_day(room.packs, day, room.me)]
  evening_db, called = bulldogs.come(
    room.book, day, room.me, start, room.now, '' if door else what, why, door, ours
  )
  if not called and door:
    flask.flash(_(TAKEN[door]), category='warning')
  elif not called:
    flask.flash(_('Εκείνη τη μέρα έχουμε ήδη μάζωξη.'), category='warning')
  elif old:
    bulldogs.change(room.book, day, {'note': note}, *who_was_there(form, room), door)
  else:
    room.tell(bulldogs_notify.called, evening_db)
  return flask.redirect(room.home)


@twice('/evenings/<day>/', methods=['GET', 'POST'])
@auth.login_required
def bulldogs_evening(day, demo):
  """What it is, why and when. Once it has started, who is there and what is left of it."""
  room, (day, door) = room_for(demo), page_or_404(day)
  evening_db = bulldogs.get(room.book, day, door)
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
  may['what'] = may['what'] and not door  # its page says that
  form, was = open_form(room, day, evening_db)
  for name in (name for name, can in may.items() if not can):
    del form[name]
  if not form.validate_on_submit():
    return form_page(room, form, was, evening_db)
  evening_db, started_at = bulldogs.change(
    room.book, day, answers(form, day), *who_was_there(form, room), door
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


def form_page(room, form, was, evening_db=None, old=False, hours=()):
  """hours: {door: the hour for whoever picks it, until they have picked one}."""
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
    hours=hours,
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


class MenuForm(flask_wtf.FlaskForm):
  """What it says over the small door, and what they cook there (bulldogs.menu)."""

  name = wtforms.StringField(
    validators=[wtforms.validators.Optional(), wtforms.validators.Length(max=bulldogs.DOOR)],
    filters=[util.strip_filter],
  )
  dishes = wtforms.StringField(
    validators=[wtforms.validators.Optional(), wtforms.validators.Length(max=bulldogs.MENU)],
    filters=[util.strip_filter, lambda text: (text or '').replace('\r\n', '\n')],
  )


@app.route('/clubs/bulldogs/menu/', methods=['POST'])
@auth.login_required
def bulldogs_menu():
  """From the menu itself. What they have typed is what the place has today."""
  if not bulldogs.runs(viewer()):
    flask.abort(403)
  form = MenuForm()
  if form.validate_on_submit():
    config_db = model.Config.get_master_db()
    dishes = form.dishes.data or ''
    if dishes != config_db.bulldogs_menu:
      config_db.populate(bulldogs_menu=dishes, bulldogs_menu_day=slam_store.today())
    config_db.bulldogs_food = form.name.data or ''
    config_db.put()
  else:
    flask.flash(_('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(flask.url_for('club_bulldogs') + '#menu')


@app.route('/clubs/bulldogs/poster/', methods=['POST'])
@auth.login_required
def bulldogs_hang():
  """A picture from their device, in the place of the one before."""
  if not bulldogs.runs(viewer()):
    flask.abort(403)
  upload = flask.request.files.get('poster')
  try:
    if not flask_wtf.FlaskForm().validate_on_submit():
      raise photo.PhotoError('no form')
    bulldogs.hang(*photo.full_and_thumb(upload.read(photo.MAX_UPLOAD + 1) if upload else b''))
  except photo.PhotoError:
    flask.flash(_('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(flask.url_for('club_bulldogs'))


@app.route('/clubs/bulldogs/poster/down/', methods=['POST'])
@auth.login_required
def bulldogs_unhang():
  if not bulldogs.runs(viewer()):
    flask.abort(403)
  tapped_or_400()
  bulldogs.take_down()
  return flask.redirect(flask.url_for('club_bulldogs'))


@app.route('/clubs/bulldogs/poster/<version>-<any(full, small):size>.jpg')
def bulldogs_poster(version, size):
  """It has the door of the page. For the others there is nothing here."""
  data = bulldogs.poster_image(version, size) if bulldogs.can_see(viewer()) else None
  if not data:
    flask.abort(404)
  response = flask.Response(data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  # Every one has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@page_files.takes(bulldogs.CLUB, bulldogs.runs, 64 * 1024, 'This is not a file of the Bulldogs.')
def put_doors(file):
  """{'food', 'menu', 'day'}: what the menu says and when it was like that. 'pub' counts only for
  as long as nobody has typed one."""
  longest = {'food': bulldogs.DOOR, 'menu': bulldogs.MENU, 'pub': LONGEST}
  texts = {name: str(file.get(name) or '').strip() for name in longest}
  menu = bulldogs.menu(texts['food'], texts['menu'], date.fromisoformat(str(file.get('day'))))
  if not menu or not menu.groups or any(len(texts[name]) > longest[name] for name in longest):
    raise ValueError('Not a menu')
  config_db = model.Config.get_master_db()
  config_db.populate(
    bulldogs_food=menu.name,
    bulldogs_menu=menu.text,
    bulldogs_menu_day=menu.day,
    bulldogs_pub=config_db.bulldogs_pub or texts['pub'],
  )
  config_db.put()
  return 'The small door has its menu: %d dishes.' % sum(len(dishes) for _, dishes in menu.groups)


@app.template_global()
def bulldogs_typed():
  """What is typed in the box that it is typed in. None for whoever has no such box: a founder
  who isn't in the club opens its room too."""
  return model.Config.get_master_db().bulldogs_pub if bulldogs.runs(viewer()) else None
