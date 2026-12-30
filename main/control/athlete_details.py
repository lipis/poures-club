"""The everyday details of whoever runs or rides, for whoever has them in the Academy (academy.py)
to fill in and to put right (Lipis, 2026-12-30: "birthdays and such").

1. The username, with the address of their page, the name, the birthday, the phone and the Garmin.
   Never how somebody signs in, their photo, their clubs or their ratings. Their own profile stays
   as it is, and it changes all of these too.
2. Nobody sees the year of a birthday (birthdays.py), and that goes for whoever is here as well:
   the page says that there is one, and it stays. Where there is none, they type it.
3. The one it is about hears what changed, with the way to put it right, after the ten minutes
   that all such news wait (invites.QUIET). What is as it was by then is no news.
4. What they don't know they ask on WhatsApp, with the message written."""

from datetime import date

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb
import wtforms

import academy
import academy_store
import club_notify
import garmin_club
import i18n
import invites
import model
import push
import util
import watches

from i18n import gettext as _

from main import app
from .academy import may_or_404
from .academy import name_of
from .academy import upper_first
from .academy import whatsapp
from .history import viewer
from .profile import check_garmin

NAMES = {
  'nickname': 'Username',
  'name': 'Όνομα',
  'birthday': 'Γενέθλια',
  'phone': 'Κινητό',
  'garmin': 'Garmin',
}
# What an athlete should have, with the icon that says it is missing.
NEEDS = {'birthday': 'cake2', 'phone': 'phone', 'garmin': 'smartwatch'}


class DetailsForm(flask_wtf.FlaskForm):
  whose = None  # the key of whoever it is about

  nickname = wtforms.StringField(
    'Username', [wtforms.validators.DataRequired()], filters=[util.strip_filter]
  )
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
  )
  day = wtforms.IntegerField(validators=[wtforms.validators.Optional()])
  month = wtforms.IntegerField(validators=[wtforms.validators.Optional()])
  year = wtforms.StringField(filters=[util.strip_filter])
  phone = wtforms.StringField(
    'Κινητό (WhatsApp)',
    [
      wtforms.validators.Optional(),
      util.phone_validator('Δεν μοιάζει με κινητό. Παράδειγμα: 69xxxxxxxx ή +44…'),
    ],
    filters=[util.phone_filter],
  )
  garmin = wtforms.StringField(
    model.User.garmin._verbose_name,
    [wtforms.validators.Optional()],
    filters=[garmin_club.id_filter],
  )

  def validate_nickname(self, field):
    problem = model.User.name_problem(field.data, self.whose)
    if problem:
      raise wtforms.ValidationError(problem)


###############################################################################
# Who may, and whose
###############################################################################
def may_edit(me, user_db):
  """Whether me fills in the details of user_db: never their own, as they have a profile."""
  return bool(
    academy.runs_garmin(me)
    and user_db
    and user_db.active
    and user_db.key != me.key
    and set(academy.CLUBS) & set(user_db.club_tags_keys())
    and academy_store.branch()
  )


@app.template_global('edits_athlete')
def edits_athlete(user_db):
  """For the pencil on the page of a member. The admins have one of their own there."""
  me = viewer()
  return bool(me and not me.admin and may_edit(me, user_db))


def missing(user_db):
  """What they don't have of what an athlete needs, as keys of NEEDS."""
  has = {
    'birthday': user_db.birthday,
    'phone': user_db.whatsapp_url(),
    # Whoever brings a file has no use for one.
    'garmin': user_db.garmin or user_db.watch != watches.GARMIN,
  }
  return [key for key in NEEDS if not has[key]]


def gaps(me, member_dbs):
  """[(who, the icons of what is missing, the same in words)] for the bench."""
  rows = [(db, missing(db)) for db in member_dbs if db.key != me.key]
  return [(db, [NEEDS[key] for key in what], in_words(what)) for db, what in rows if what]


def ask(me, user_db, what):
  """The way to ask for what is missing."""
  link = util.site_root() + flask.url_for('profile')
  return whatsapp(
    me,
    user_db,
    _('Γεια! Φτιάχνω το προφίλ σου στους Πουρέδες και μου λείπουν: {what}.', what=in_words(what)),
    _('Μου τα στέλνεις; Ή τα βάζεις εσύ εδώ: {link}', link=link),
    'Poures Academy',
  )


def in_words(what):
  """'birthday, phone': for the middle of a sentence."""
  names = [_(NAMES[key]) for key in what]
  return ', '.join(name if name == NAMES['garmin'] else name.lower() for name in names)


###############################################################################
# The page
###############################################################################
def birthday_of(form, user_db):
  """(their birthday, what is wrong with it). With nothing picked it stays as it is."""
  day, month, year = form.day.data, form.month.data, form.year.data
  if not (day or month or year):
    return user_db.birthday, None
  if user_db.birthday:
    year = user_db.birthday.year
  elif day and month and not year:
    return None, _('Χρειάζεται και η χρονιά. Δεν θα τη βλέπει κανείς.')
  try:
    birthday = date(int(year), month, day)
  except TypeError, ValueError:
    birthday = None
  if not birthday or not util.is_valid_birthday(birthday):
    return None, _('Έλεγξε την ημερομηνία.')
  return birthday, None


@ndb.transactional()
def save(user_key, values):
  """(the member, {what is different: how it was})."""
  user_db = user_key.get(use_cache=False)
  was = {name: getattr(user_db, name) for name in values if getattr(user_db, name) != values[name]}
  if was:
    user_db.populate(**values)
    user_db.rename(values['nickname'])
    user_db.put()
  return user_db, was


def back():
  """The page that they came from."""
  url = util.param('next') or ''
  here = url.startswith('/') and not url.startswith(('//', '/\\'))
  return url if here else flask.url_for('academy_bench')


@app.route('/academy/bench/<username>/details/', methods=['GET', 'POST'])
def athlete_edit(username):
  me = may_or_404(academy.runs_garmin)
  user_db = model.User.get_by('username', username)
  if user_db and user_db.key == me.key:
    return flask.redirect(flask.url_for('profile'))
  if not may_edit(me, user_db):
    flask.abort(404)
  born = user_db.birthday
  form = DetailsForm(obj=user_db, day=born and born.day, month=born and born.month)
  form.whose = user_db.key
  if user_db.watch != watches.GARMIN:
    del form.garmin
  if form.validate_on_submit():
    birthday, wrong = birthday_of(form, user_db)
    if wrong:
      form.day.errors = [wrong]
    if form.garmin and (wrong := check_garmin(form.garmin.data, user_db)):
      form.garmin.errors = [wrong]
    if not form.errors:
      values = {field.name: field.data for field in form if field.name in NAMES}
      user_db, was = save(user_db.key, {**values, 'birthday': birthday})
      if was:
        queue_tell(user_db, me, was)
        push.queue_garmin(user_db, was.get('garmin', user_db.garmin))
      flask.flash(_('Αποθηκεύτηκε.'), category='success')
      # A page of theirs is under their new username by now.
      here = [user_db.username if part == username else part for part in back().split('/')]
      return flask.redirect('/'.join(here))
  what = missing(user_db)
  return flask.render_template(
    'academy/details.html',
    html_class='academy-page',
    title=name_of(user_db),
    member=user_db,
    form=form,
    back=back(),
    months=i18n.MONTHS[i18n.get_lang()],
    has_year=bool(born),
    ask=ask(me, user_db, what) if what else '',
  )


###############################################################################
# What the one it is about hears
###############################################################################
def queue_tell(user_db, by_db, was):
  """was: as in save(). A second change waits together with the first one, for one piece of news."""
  tag, seconds = news_tag(user_db.key), int(invites.QUIET.total_seconds())
  was = {**was, **(memcache.get(tag) or {})}
  memcache.set(tag, was, time=seconds)
  deferred.defer(tell, user_db.key, by_db.key, was, _countdown=seconds)


def tell(user_key, by_key, was):
  club_notify.ensure_config()
  tag = news_tag(user_key)
  if memcache.get(tag) not in (None, was):
    return  # more has changed since, and it says all of it
  user_db, by_db = ndb.get_multi([user_key, by_key])
  what = [name for name in NAMES if name in was and getattr(user_db, name, None) != was[name]]
  if not user_db or not by_db or not what:
    return
  with push.in_lang(user_db):
    title = _('{name} έφτιαξε το προφίλ σου', name=name_of(by_db))
    changed = upper_first(in_words(what))
    body = _('{what}. Αν κάτι δεν είναι σωστό, το αλλάζεις εσύ.', what=changed)
    url = flask.url_for('profile')
  push.send(user_db, title, body, url, tag=tag, by=by_key)


def news_tag(user_key):
  return 'details-%s' % user_key.id()
