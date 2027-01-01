"""The last-minute ones of the Bulldogs, by invitation (meetups.py), on the page of the club
(bulldog.py). For whoever isn't in one it isn't there: its addresses say "not found"."""

from datetime import date
from datetime import datetime
from datetime import timedelta

import flask
import flask_wtf
import wtforms

import auth
import bulldogs
import bulldogs_notify
import clubs
from i18n import gettext as _
import meetups
import util

from .bulldog import HOURS
from .bulldog import hour_text
from .bulldog import tapped_or_400
from .bulldog import twice
from .bulldog_packs import members_room

NOW = 'now'


def meetup_rows(room):
  if not bulldogs.is_member(room.me):
    return []
  people = {user_db.key: user_db for user_db in room.members}
  return [
    meetup_row(db, room, people)
    for db in meetups.mine(room.book.meetups(room.now), room.me, room.now)
  ]


def meetup_row(meetup_db, room, people):
  me, day = room.me.key, meetups.day_of(meetup_db)
  return {
    'id': meetup_db.key.id(),
    'when': when_text(meetup_db, room.now),
    'at': hour_text(bulldogs.to_local(meetup_db.starts_at)),
    'away': (day - bulldogs.tonight(room.now)).days,
    'why': meetup_db.why,
    'by': people.get(meetup_db.user_key),
    'is_mine': me == meetup_db.user_key,
    'here': [people[key] for key in meetup_db.here_keys if key in people],
    'others': [
      people[key]
      for key in (meetup_db.user_key, *meetup_db.invited_keys)
      if key in people and key not in meetup_db.here_keys
    ],
    'is_here': me in meetup_db.here_keys,
    'can_check_in': meetups.can_check_in(room.me, meetup_db, room.now),
    'opens': hour_text(bulldogs.to_local(meetup_db.starts_at - meetups.EARLY)),
    # The others don't know yet: call it off and it never happened.
    'fresh': me == meetup_db.user_key and room.now < meetup_db.created + bulldogs.QUIET,
  }


def when_text(meetup_db, now):
  if meetup_db.starts_at <= now:
    return _('Τώρα')
  return bulldogs.day_text(meetups.day_of(meetup_db), now)


def meetup_or_404(room, meetup_id):
  meetup_db = room.book.meetup(meetup_id)
  if not meetup_db or not meetups.is_in(room.me, meetup_db):
    flask.abort(404)
  return meetup_db


def back_to(room):
  return flask.redirect(room.home + '#meetups')


class MeetupForm(flask_wtf.FlaskForm):
  """Right now and today, unless they say something else. The only question is who."""

  who = wtforms.SelectMultipleField(
    'Ποιους καλείς;',
    [wtforms.validators.InputRequired('Διάλεξε έναν τουλάχιστον.')],
  )
  day = wtforms.DateField('Ποια μέρα;', [wtforms.validators.DataRequired('Ποια μέρα;')])
  at = wtforms.SelectField('Τι ώρα;', [wtforms.validators.InputRequired()])
  why = wtforms.StringField(
    'Γιατί;',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=bulldogs.WHY)],
    filters=[util.strip_filter],
  )
  between = (date.min, date.max)  # the first and the last day that it takes

  def validate_day(self, field):
    if field.data and not self.between[0] <= field.data <= self.between[1]:
      raise wtforms.validators.ValidationError(_('Διάλεξε άλλη μέρα.'))

  def validate_at(self, field):
    if field.data == NOW and self.day.data and self.day.data != self.between[0]:
      raise wtforms.validators.ValidationError(_('Το «τώρα» είναι μόνο για σήμερα.'))

  def start(self):
    """UTC, None for right now."""
    if self.at.data == NOW:
      return None
    at = datetime.strptime(self.at.data, '%H:%M').time()
    return bulldogs.to_utc(datetime.combine(self.day.data, at))


@twice('/meetups/new/', methods=['GET', 'POST'])
@auth.login_required
def bulldogs_meetup_new(demo):
  room = members_room(demo)
  first, form = bulldogs.tonight(room.now), MeetupForm()
  others = [db for db in clubs.member_order(room.members, bulldogs.CLUB) if db.key != room.me.key]
  by_id = {str(db.key.id()): db for db in others}
  form.between = (first, first + timedelta(days=bulldogs.WEEK - 1))
  form.who.choices = [(one, one) for one in by_id]
  form.at.choices = [(NOW, _('Τώρα')), *((hour_text(one), hour_text(one)) for one in HOURS)]
  if flask.request.method == 'GET':
    form.day.data = first
  if not form.validate_on_submit():
    return flask.render_template(
      'bulldogs_meetup.html',
      html_class='clubs-page',
      title=_('Κάλεσε κάποιους'),
      room=room,
      form=form,
      faces=others,
    )
  keys = [by_id[one].key for one in form.who.data]
  start, why = form.start(), form.why.data or ''
  meetup_db = meetups.invite(room.book, room.me, room.now, start, keys, why)
  room.tell(bulldogs_notify.invited, meetup_db)
  return back_to(room)


@twice('/meetups/<int:meetup_id>/here/', methods=['POST'])
@auth.login_required
def bulldogs_meetup_here(meetup_id, demo):
  """The check-in, or the tap that takes it back."""
  room = members_room(demo)
  tapped_or_400()
  meetup_or_404(room, meetup_id)
  here = bool(flask.request.form.get('here'))
  meetups.check_in(room.book, meetup_id, room.me, room.now, here)
  return back_to(room)


@twice('/meetups/<int:meetup_id>/off/', methods=['POST'])
@auth.login_required
def bulldogs_meetup_off(meetup_id, demo):
  room = members_room(demo)
  tapped_or_400()
  meetup_db = meetup_or_404(room, meetup_id)
  if meetups.call_off(room.book, meetup_id, room.me, room.now):
    util.flash_undo(
      _('Ακυρώθηκε: {date}.', date=when_text(meetup_db, room.now)),
      _('Αναίρεση'),
      room.url('bulldogs_meetup_back', meetup_id=meetup_id),
    )
    if room.now >= meetup_db.created + bulldogs.QUIET:
      room.tell(bulldogs_notify.meetup_off, meetup_db)
  return back_to(room)


@twice('/meetups/<int:meetup_id>/back/', methods=['POST'])
@auth.login_required
def bulldogs_meetup_back(meetup_id, demo):
  room = members_room(demo)
  tapped_or_400()
  meetup_db = meetup_or_404(room, meetup_id)
  if meetups.back_on(room.book, meetup_id, room.me, room.now):
    room.tell(bulldogs_notify.meetup_back, meetup_db)
  return back_to(room)
