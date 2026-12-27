"""The meetings of a club (meetings.py), kept on the club's own page for its
members only: asking for the next one, changing it, the shaman's seat and what
it takes, "I'm in", and calling it off. The Agents keep them first."""

from datetime import datetime

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import clubs
import i18n
from i18n import gettext as _
import meetings
import model
import push
import util

from main import app


TOPIC = 80  # letters


class MeetingForm(flask_wtf.FlaskForm):
  """Nothing is a must: asking with an empty form is a ping."""

  topic = wtforms.StringField(
    'Θέμα',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=TOPIC)],
    filters=[util.strip_filter],
  )
  link = wtforms.StringField(
    'Meet link',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=200)],
    filters=[meetings.clean_link],
  )
  shaman = wtforms.SelectField('Shaman', [wtforms.validators.Optional()], choices=[])

  def validate_link(self, field):
    if not meetings.is_link(field.data):
      raise wtforms.validators.ValidationError(
        _('Βάλε το link της κλήσης, π.χ. meet.google.com/abc-defg-hij.')
      )


class MeetingTapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of a button: the ping, the shaman's seat, "I'm
  in", calling it off."""


def club_page(club):
  return flask.url_for('club_%s' % club) + '#meetings'


def rows(meeting_dbs, user_db, now):
  """Meetings as the page shows them to this member."""
  keys = {db.shaman_key for db in meeting_dbs if db.shaman_key}
  keys.update(key for db in meeting_dbs for key in db.going_keys)
  keys = list(keys)
  user_dbs = dict(zip(keys, ndb.get_multi(keys)))
  return [row(meeting_db, user_dbs, user_db, now) for meeting_db in meeting_dbs]


def row(meeting_db, user_dbs, user_db, now):
  """One of them: Athens time, the link of the call when it is one to press and
  theirs to have, the shaman, who is in, and what this member may do: change
  it, take the shaman's seat, say "I'm in"."""
  # The link of the call is for the club's members alone, admins included.
  member = meetings.is_member(user_db, meeting_db.club)
  shaman_db = user_dbs.get(meetings.in_seat(meeting_db, now))
  waits = bool(shaman_db and meeting_db.named_by)
  return {
    'db': meeting_db,
    'day': meetings.day_of(meeting_db.starts_at),
    'local': meetings.to_local(meeting_db.starts_at),
    'link': meeting_db.link if member and meetings.is_link(meeting_db.link) else '',
    'shaman': shaman_db,
    'waits': waits,
    'news': news(meeting_db, shaman_db, now)
    if waits and meeting_db.named_by == user_db.key
    else None,
    'going': [user_dbs[key] for key in meeting_db.going_keys if user_dbs.get(key)],
    'is_in': user_db.key in meeting_db.going_keys,
    'can_change': meetings.can_change(user_db, meeting_db, now),
    'can_take': meetings.can_take(user_db, meeting_db, now),
    'can_answer': meetings.can_answer(user_db, meeting_db, now),
  }


def news(meeting_db, shaman_db, now):
  """For whoever nominated the shaman, until they answer: when they hear of it, if
  they haven't yet, and whether it rings on any phone of theirs."""
  heard_at = meetings.heard_at(meeting_db)
  return {
    'leaves': meetings.to_local(heard_at) if now < heard_at else None,
    'deaf': not push.has_devices(shaman_db),
  }


def brief(meeting_db, user_db, now):
  """What the shaman of the coming meeting has to do, for whoever that is or is
  nominated for it, and for nobody else."""
  if not meetings.can_pass(user_db, meeting_db, now):
    return None
  member_dbs = meetings.members(meeting_db.club)
  said_no = [db.nickname or db.name for db in member_dbs if db.key in meeting_db.passed_keys]
  return {
    'by': meetings.nominator(meeting_db) if meeting_db.named_by else None,
    'others': meetings.others(meeting_db, member_dbs),
    'passed': ', '.join(said_no),
    'topic_max': TOPIC,
  }


def slot_words(club):
  """When the club meets and for how long at least its shaman speaks, for a
  sentence about it."""
  weekday, at = meetings.SLOTS[club]
  return {
    'weekday': i18n.WEEKDAYS[i18n.get_lang()][weekday],
    'time': at.strftime('%H:%M'),
    'minutes': meetings.TALK,
  }


def for_page(club, user_db):
  """What the club's page shows of its meetings to this member: None when
  they are not theirs to see, else the next slot, its meeting when it is on,
  and the last few that are over."""
  if not meetings.can_see(user_db, club):
    return None
  now = datetime.utcnow()
  start, meeting_db = meetings.next_up(club, now)
  older = meetings.older(meetings.of(club), now)
  return {
    'start': meetings.to_local(start),
    'row': rows([meeting_db], user_db, now)[0] if meeting_db else None,
    'brief': brief(meeting_db, user_db, now) if meeting_db else None,
    'can_ask': meetings.is_member(user_db, club),
    'older': rows(older[: meetings.OLDER], user_db, now),
    'tap': MeetingTapForm(),
  }


def header_meeting():
  """For the header: the coming meeting of the Agents, for the club's members
  while it is on, else None: when it is (Athens time), whether this member
  said "I'm in", and who nominates them for shaman, until they say yes or no.
  Never breaks a page."""
  try:
    user_db = auth.current_user_db() if auth.is_logged_in() else None
    if not meetings.is_member(user_db, clubs.AGENTS):
      return None
    meeting_db = meetings.next_up(clubs.AGENTS, datetime.utcnow())[1]
    if not meeting_db:
      return None
    asked = meeting_db.named_by and meeting_db.shaman_key == user_db.key
    return {
      'at': meetings.to_local(meeting_db.starts_at),
      'is_in': user_db.key in meeting_db.going_keys,
      'by': meetings.nominator(meeting_db) if asked else None,
    }
  except Exception:
    app.logger.exception('meeting.header failed')
    return None


app.jinja_env.globals['header_meeting'] = header_meeting


def member_or_403(club):
  if club not in meetings.CLUBS:
    flask.abort(404)
  user_db = auth.current_user_db()
  if not meetings.can_see(user_db, club):
    flask.abort(403)
  return user_db


def get_meeting(club, day):
  meeting_db = meetings.get(club, day)
  if not meeting_db:
    flask.abort(404)
  return meeting_db


def flash_done(said, meeting_db, now):
  """Says what they did. If that nominated somebody for shaman, it says when they
  hear of it too, and sees to it that they do."""
  if meeting_db.named_by and meeting_db.named_at == now:
    push.queue_shaman_named(meeting_db)
    user_db = meeting_db.shaman_key.get()
    heard_at = meetings.to_local(meetings.heard_at(meeting_db))
    said += ' ' + _(
      'Προτείνεις: {name}. Το μαθαίνει στις {time}.',
      name=user_db.nickname or user_db.name,
      time=heard_at.strftime('%H:%M'),
    )
  flask.flash(said, category='success')


def id_text(key):
  """Somebody in the form's list, '' for nobody."""
  return str(key.id()) if key else ''


def meeting_page(club, user_db, meeting_db=None):
  """The form of a meeting: asking for the next one with something concrete
  (no meeting yet), or changing the one that is there."""
  now = datetime.utcnow()
  form = MeetingForm()
  # An admin from outside the club changes a meeting without ever seeing
  # the link of its call, which stays as it is.
  with_link = meetings.is_member(user_db, club)
  shaman_key = meeting_db.shaman_key if meeting_db else None
  # Who was in the seat when the form opened: one that was open for a while says
  # nothing about a shaman it didn't touch.
  shaman_was = flask.request.form.get('shaman_was', id_text(shaman_key))
  picked = flask.request.form.get('shaman', shaman_was)
  if meeting_db and not meetings.can_name(user_db, meeting_db, now):
    del form.shaman
  else:
    member_dbs = meetings.members(club)
    # Whoever is the shaman stays on the list even after leaving the club.
    shaman_db = shaman_key.get() if shaman_key else None
    if shaman_db and shaman_db.key not in [db.key for db in member_dbs]:
      member_dbs.append(shaman_db)
    form.shaman.choices = [('', _('Κανείς ακόμα'))] + [
      (id_text(db.key), db.nickname or db.name) for db in member_dbs
    ]
  if flask.request.method == 'GET':
    if meeting_db:
      form.topic.data = meeting_db.topic
      form.link.data = meeting_db.link if with_link else ''
      if form.shaman:
        form.shaman.data = shaman_was
    else:
      form.link.data = meetings.last_link(meetings.of(club))
  if form.validate_on_submit():
    names = bool(form.shaman) and picked != shaman_was
    shaman_key = ndb.Key(model.User, int(picked)) if form.shaman and picked else None
    if meeting_db:
      values = {'topic': form.topic.data or ''}
      if with_link:
        values['link'] = form.link.data or ''
      meeting_db = meetings.change(meeting_db, user_db, now, values, names, shaman_key)
      if not meeting_db:
        flask.abort(404)  # called off in the meantime
      flash_done(_('Το Meeting άλλαξε.'), meeting_db, now)
      if picked not in (shaman_was, id_text(meeting_db.shaman_key)):  # somebody said yes meanwhile
        flask.flash(_('Η θέση του shaman δεν είναι πια ελεύθερη.'), category='warning')
    else:
      meeting_db, new = meetings.ask(
        club, user_db, now, topic=form.topic.data, link=form.link.data, shaman_key=shaman_key
      )
      if new:
        push.queue_meeting_asked(meeting_db)
        flash_done(_('Το Meeting είναι on.'), meeting_db, now)
      else:
        flask.flash(_('Κάποιος πρόλαβε: το Meeting είναι ήδη on.'), category='warning')
    return flask.redirect(club_page(club))
  start = meeting_db.starts_at if meeting_db else meetings.next_up(club, now)[0]
  return flask.render_template(
    'club_meeting.html',
    html_class='clubs-page',
    title=_('Αλλαγές στο Meeting') if meeting_db else _('Ζήτα Meeting'),
    form=form,
    tap=MeetingTapForm(),
    with_link=with_link,
    shaman_was=shaman_was,
    minutes=meetings.TALK,
    club=club,
    club_name=dict((key, name) for key, _icon, name in clubs.CLUBS)[club],
    second_name=clubs.SECOND_NAMES.get(club),
    meeting_db=meeting_db,
    day=meetings.day_of(start),
    local=meetings.to_local(start),
    can_call_off=bool(meeting_db) and meetings.can_call_off(user_db, meeting_db, now),
    back=club_page(club),
  )


@app.route('/clubs/<club>/meetings/ask/', methods=['GET', 'POST'])
@auth.login_required
def meeting_ask(club):
  """A member asks for the next meeting. A POST with nothing in it is the
  ping of the club's page; the form makes it concrete."""
  user_db = member_or_403(club)
  if not meetings.is_member(user_db, club):
    flask.abort(403)
  if flask.request.method == 'GET' and meetings.next_up(club, datetime.utcnow())[1]:
    return flask.redirect(club_page(club))
  return meeting_page(club, user_db)


@app.route('/clubs/<club>/meetings/<day>/', methods=['GET', 'POST'])
@auth.login_required
def meeting_edit(club, day):
  user_db = member_or_403(club)
  meeting_db = get_meeting(club, day)
  if not meetings.can_change(user_db, meeting_db, datetime.utcnow()):
    flask.abort(403)
  return meeting_page(club, user_db, meeting_db)


@app.route('/clubs/<club>/meetings/<day>/shaman/', methods=['POST'])
@auth.login_required
def meeting_shaman(club, day):
  """The shaman's seat of the coming meeting, everything with one tap. A member
  takes it (take), or says yes when they are nominated, and with the same button
  its shaman changes the topic. Whoever is in it passes it on (to), or leaves it to
  whoever wants it."""
  user_db = member_or_403(club)
  meeting_db = get_meeting(club, day)
  now = datetime.utcnow()
  if MeetingTapForm().validate_on_submit():
    if flask.request.form.get('take'):
      take_seat(meeting_db, user_db, now)
    else:
      pass_seat(meeting_db, user_db, now)
  return flask.redirect(club_page(club))


def take_seat(meeting_db, user_db, now):
  topic = flask.request.form.get('topic')
  if topic is not None:
    # One they didn't touch says nothing: the page may have been open for a while.
    untouched = topic == flask.request.form.get('topic_was')
    topic = None if untouched else topic.strip()[:TOPIC]
  was_theirs, old_topic = meetings.is_shaman(user_db, meeting_db), meeting_db.topic
  meeting_db = meetings.take(meeting_db, user_db, now, topic)
  if not meeting_db:
    flask.flash(_('Η θέση του shaman δεν είναι πια ελεύθερη.'), category='warning')
  elif not was_theirs:
    flask.flash(_('Είσαι ο shaman του Meeting.'), category='success')
  elif meeting_db.topic != old_topic:
    flask.flash(_('Το θέμα άλλαξε.'), category='success')


def pass_seat(meeting_db, user_db, now):
  to_db = None
  if user_id := flask.request.form.get('to', 0, type=int):
    to_db = model.User.get_by_id(user_id)
    if not meetings.is_member(to_db, meeting_db.club) or to_db.key == user_db.key:
      flask.abort(400)
  meeting_db = meetings.pass_on(meeting_db, user_db, to_db, now)
  if meeting_db:
    flash_done(_('Άφησες τη θέση του shaman.'), meeting_db, now)


@app.route('/clubs/<club>/meetings/<day>/going/', methods=['POST'])
@auth.login_required
def meeting_going(club, day):
  """One tap on "I'm in" of the coming meeting, and one to take it back."""
  user_db = member_or_403(club)
  meeting_db = get_meeting(club, day)
  if MeetingTapForm().validate_on_submit() and meetings.can_answer(
    user_db, meeting_db, datetime.utcnow()
  ):
    meetings.answer(meeting_db, user_db, bool(flask.request.form.get('going')))
  return flask.redirect(club_page(club))


@app.route('/clubs/<club>/meetings/<day>/delete/', methods=['POST'])
@auth.login_required
def meeting_delete(club, day):
  """Calling the coming meeting off: the slot is free again, for anyone to
  ask for."""
  user_db = member_or_403(club)
  meeting_db = get_meeting(club, day)
  if not meetings.can_call_off(user_db, meeting_db, datetime.utcnow()):
    flask.abort(403)
  if MeetingTapForm().validate_on_submit():
    meeting_db.key.delete()
    flask.flash(_('Το Meeting ματαιώθηκε.'), category='success')
  return flask.redirect(club_page(club))
