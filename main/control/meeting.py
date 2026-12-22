"""The meetings of a club (meetings.py), kept on the club's own page for its
members only: adding one, changing it and deleting it. The Agents keep them
first."""

from datetime import datetime

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import clubs
from i18n import gettext as _
import meetings
import model
import util

from main import app


class MeetingForm(flask_wtf.FlaskForm):
  starts_at = wtforms.DateTimeLocalField(
    'Πότε',
    [wtforms.validators.DataRequired()],
    format='%Y-%m-%dT%H:%M',
  )
  topic = wtforms.StringField(
    'Θέμα',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=80)],
    filters=[util.strip_filter],
  )
  link = wtforms.StringField(
    'Meet link',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=200)],
    filters=[meetings.clean_link],
  )
  shaman = wtforms.SelectField('Shaman', [wtforms.validators.Optional()], choices=[])

  def validate_starts_at(self, field):
    now = datetime.utcnow()
    starts_at = meetings.to_utc(field.data)
    if starts_at.year < 2002 or starts_at > now + meetings.AHEAD:
      raise wtforms.validators.ValidationError(_('Διάλεξε μια μέρα πιο κοντά στο σήμερα.'))

  def validate_link(self, field):
    if not meetings.is_link(field.data):
      raise wtforms.validators.ValidationError(
        _('Βάλε το link της κλήσης, π.χ. meet.google.com/abc-defg-hij.')
      )


class MeetingTapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of a button: delete, or the shaman's seat."""


def club_page(club):
  return flask.url_for('club_%s' % club) + '#meetings'


def rows(meeting_dbs, user_db, now):
  """Meetings as the page shows them: Athens time, the link of the call when
  it is one to press, the shaman, and what this member may do: change them,
  take the empty shaman's seat, leave their own."""
  shaman_keys = list({db.shaman_key for db in meeting_dbs if db.shaman_key})
  shamans = dict(zip(shaman_keys, ndb.get_multi(shaman_keys)))
  return [
    {
      'db': meeting_db,
      'local': meetings.to_local(meeting_db.starts_at),
      'link': meeting_db.link if meetings.is_link(meeting_db.link) else '',
      'shaman': shamans.get(meeting_db.shaman_key),
      'can_change': meetings.can_change(user_db, meeting_db),
      'can_take': meetings.can_take(user_db, meeting_db, now),
      'can_leave': meetings.can_leave(user_db, meeting_db, now),
    }
    for meeting_db in meeting_dbs
  ]


def for_page(club, user_db):
  """What the club's page shows of its meetings to this member: None when
  they are not theirs to see, else the coming ones and the last few."""
  if not meetings.can_see(user_db, club):
    return None
  now = datetime.utcnow()
  coming, older = meetings.split(meetings.of(club), now)
  return {
    'coming': rows(coming, user_db, now),
    'older': rows(older[: meetings.OLDER], user_db, now),
    'more': max(len(older) - meetings.OLDER, 0),
    'tap': MeetingTapForm(),
  }


def member_or_403(club):
  if club not in meetings.CLUBS:
    flask.abort(404)
  user_db = auth.current_user_db()
  if not meetings.can_see(user_db, club):
    flask.abort(403)
  return user_db


def get_meeting(club, meeting_id):
  meeting_db = model.Meeting.get_by_id(meeting_id)
  if not meeting_db or meeting_db.club != club:
    flask.abort(404)
  return meeting_db


def meeting_page(club, user_db, meeting_db=None):
  form = MeetingForm()
  member_dbs = meetings.members(club)
  # Whoever is the shaman stays on the list even after leaving the club.
  shaman_db = meeting_db.shaman_key.get() if meeting_db and meeting_db.shaman_key else None
  if shaman_db and shaman_db.key not in [db.key for db in member_dbs]:
    member_dbs.append(shaman_db)
  form.shaman.choices = [('', _('Κανείς ακόμα'))] + [
    (str(db.key.id()), db.nickname or db.name) for db in member_dbs
  ]
  if flask.request.method == 'GET':
    if meeting_db:
      form.starts_at.data = meetings.to_local(meeting_db.starts_at).replace(tzinfo=None)
      form.topic.data = meeting_db.topic
      form.link.data = meeting_db.link
      form.shaman.data = str(meeting_db.shaman_key.id()) if meeting_db.shaman_key else ''
    else:
      form.starts_at.data = meetings.suggested_start(datetime.utcnow())
      form.link.data = meetings.last_link(meetings.of(club))
  if form.validate_on_submit():
    new = meeting_db is None
    meeting_db = meeting_db or model.Meeting(club=club, user_key=user_db.key)
    meeting_db.starts_at = meetings.to_utc(form.starts_at.data)
    meeting_db.topic = form.topic.data or ''
    meeting_db.link = form.link.data or ''
    meeting_db.shaman_key = ndb.Key(model.User, int(form.shaman.data)) if form.shaman.data else None
    meeting_db.put()
    flask.flash(_('Η συνάντηση μπήκε.') if new else _('Η συνάντηση άλλαξε.'), category='success')
    return flask.redirect(club_page(club))
  return flask.render_template(
    'club_meeting.html',
    html_class='clubs-page',
    title=_('Αλλαγές στη συνάντηση') if meeting_db else _('Νέα συνάντηση'),
    form=form,
    delete_form=MeetingTapForm() if meeting_db else None,
    club=club,
    club_name=dict((key, name) for key, _icon, name in clubs.CLUBS)[club],
    second_name=clubs.SECOND_NAMES.get(club),
    meeting_db=meeting_db,
    back=club_page(club),
  )


@app.route('/clubs/<club>/meetings/new/', methods=['GET', 'POST'])
@auth.login_required
def meeting_new(club):
  return meeting_page(club, member_or_403(club))


@app.route('/clubs/<club>/meetings/<int:meeting_id>/', methods=['GET', 'POST'])
@auth.login_required
def meeting_edit(club, meeting_id):
  user_db = member_or_403(club)
  meeting_db = get_meeting(club, meeting_id)
  if not meetings.can_change(user_db, meeting_db):
    flask.abort(403)
  return meeting_page(club, user_db, meeting_db)


@app.route('/clubs/<club>/meetings/<int:meeting_id>/shaman/', methods=['POST'])
@auth.login_required
def meeting_shaman(club, meeting_id):
  """One tap on the shaman's seat of a coming meeting: a member takes it
  while it is empty, or leaves the one they sit in."""
  user_db = member_or_403(club)
  meeting_db = get_meeting(club, meeting_id)
  now = datetime.utcnow()
  if MeetingTapForm().validate_on_submit():
    if flask.request.form.get('take'):
      if meetings.can_take(user_db, meeting_db, now):
        meeting_db.shaman_key = user_db.key
        meeting_db.put()
        flask.flash(_('Είσαι ο shaman της συνάντησης.'), category='success')
      elif meeting_db.shaman_key != user_db.key:
        flask.flash(_('Η θέση του shaman δεν είναι πια ελεύθερη.'), category='warning')
    elif meetings.can_leave(user_db, meeting_db, now):
      meeting_db.shaman_key = None
      meeting_db.put()
      flask.flash(_('Άφησες τη θέση του shaman.'), category='success')
  return flask.redirect(club_page(club))


@app.route('/clubs/<club>/meetings/<int:meeting_id>/delete/', methods=['POST'])
@auth.login_required
def meeting_delete(club, meeting_id):
  user_db = member_or_403(club)
  meeting_db = get_meeting(club, meeting_id)
  if not meetings.can_change(user_db, meeting_db):
    flask.abort(403)
  if MeetingTapForm().validate_on_submit():
    meeting_db.key.delete()
    flask.flash(_('Η συνάντηση σβήστηκε.'), category='success')
  return flask.redirect(club_page(club))
