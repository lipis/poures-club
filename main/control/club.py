"""Club owners run their club's members (Lipis, 2026-12-19: "Title + runs
members"): open the door to whoever is at it (invites.py), add or remove members.
Tennis is the ranking, so whoever runs it puts members on it (which lifts Prospect)
or takes them off. Matches and Elo stay with the admin. Nobody is added to a club
that is by invitation only: whoever runs it calls them, like its other members, and
has the last word. And nobody adds themselves where there is a captain to ask.

The captain can also hand the club over to another of its members (Lipis,
2026-12-22), who gets a notification, and send a message to everybody in it.
Founders do all of this too, in every club (Lipis, 2026-12-25; clubs.runs)."""

from datetime import datetime

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import club_notify
import captains
import clubs
import config
import i18n
import invites
import model
import push
import task
import util

from main import app
from .club_home import page_of


class ClubMemberForm(flask_wtf.FlaskForm):
  user_id = wtforms.IntegerField()
  action = wtforms.StringField()


class ClubMessageForm(flask_wtf.FlaskForm):
  message = wtforms.TextAreaField(
    'Το μήνυμά σου',
    [
      wtforms.validators.DataRequired('Γράψε το πρώτα.'),
      wtforms.validators.Length(max=300, message='Μέχρι 300 γράμματα.'),
    ],
    filters=[util.strip_filter],
  )


ACTIONS = ('add', 'remove', 'captain')


def can_manage(user_db, key):
  return bool(user_db) and bool(user_db.admin or clubs.runs(user_db, key))


def club_for(key):
  for club in clubs.CLUBS:
    if club[0] == key:
      return club
  return None


def say_in(keys):
  """To whoever just got into these clubs."""
  for key in keys:
    name = invites.club_name(key)
    flask.flash(i18n.gettext('Είσαι μέσα στο club {club}.', club=name), category='success')


def apply_action(member_db, key, action):
  """Change one member; returns True when the ranking needs a recount.
  Tennis is the ranking: adding to Tennis puts them on it, removing takes
  them off (their matches and Elo stay)."""
  tennis = key == clubs.TENNIS
  if action == 'add' and key not in member_db.club_tags_keys():
    member_db.put_in(key)
    return tennis
  elif action == 'remove' and key not in (member_db.owns or []):
    # Owners always stay in the club they own.
    if tennis:
      if member_db.is_player:
        member_db.take_off_ranking()
        return True
      return False
    member_db.clubs = clubs.clean([c for c in member_db.clubs if c != key], owns=member_db.owns)
  return False


def hand_over(key, from_key, to_key):
  """Make to_key the captain in place of from_key (None: nobody was). Returns
  (from_db, to_db), or None when it can't be done any more: the club changed
  hands in the meantime, or the new captain isn't an active member of it."""

  def txn():
    to_db = to_key.get()
    from_db = from_key.get() if from_key else None
    if not to_db or not to_db.active or key not in to_db.club_tags_keys():
      return None
    if from_key and (from_key == to_key or not from_db or key not in from_db.owns):
      return None
    to_db.owns = clubs.clean(list(to_db.owns) + [key])
    to_db.clubs = clubs.clean(to_db.clubs, owns=to_db.owns)
    if from_db:
      # The last captain stays in the club as a member.
      from_db.clubs = from_db.club_tags_keys()
      from_db.owns = [k for k in from_db.owns if k != key]
    ndb.put_multi([db for db in (from_db, to_db) if db])
    return from_db, to_db

  return ndb.transaction(txn, xg=True)


def captain_of(key):
  return clubs.owners(model.User.query(model.User.owns == key)).get(key)


def as_founder(key):
  """Whether the reader runs this club only because they are a founder: a dict
  with its captain (None: there isn't one), else None. macro/founder_note.html
  says so wherever they are about to do something."""
  me = auth.current_user_db() if auth.is_logged_in() else None
  if not me or not me.founder or not clubs.runs(me, key) or key in me.owns:
    return None
  return {'captain': captain_of(key)}


app.jinja_env.globals['as_founder'] = as_founder


def hand_over_page(me, club, to_key):
  """The tap of whoever runs the club on "Make captain", after the confirm."""
  key, _icon, name = club
  # A captain gives away their own; founders and admins move it from whoever has it.
  from_db = me if key in me.owns else captain_of(key)
  done = hand_over(key, from_db.key if from_db else None, to_key)
  if not done:
    flask.flash(i18n.gettext('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
    return flask.redirect(flask.url_for('club_manage', key=key))
  to_db = done[1]
  if to_db.key != me.key:
    club_notify.queue_new_captain(to_db, key, me)
  flask.flash(
    i18n.gettext(
      '{New} στο club {club}: {name}.',
      club=i18n.gettext(name),
      name=to_db.nickname or to_db.name,
      **captains.words(key),
    ),
    category='success',
  )
  # Whoever gave it away may have no business on the manage page any more.
  me = me.key.get()
  return flask.redirect(
    flask.url_for('club_manage', key=key) if can_manage(me, key) else flask.url_for('clubs')
  )


def send_to_club(me, key, text, to_dbs):
  """The captain's message to the phones of these members. It is sent right
  here and saved nowhere. Returns True when it got to somebody."""
  heard, missed = push.send_all(
    to_dbs, lambda: (push.club_signature(key, me), text, flask.url_for(page_of(key)))
  )
  if missed:
    flask.flash(
      i18n.gettext('Δεν έφτασε σε: {names}.', names=util.names_of(missed)), category='danger'
    )
  if heard:
    sent = i18n.plural(len(heard), 'Στάλθηκε σε 1 μέλος.', 'Στάλθηκε σε {n} μέλη.')
    flask.flash(sent.format(n=len(heard)), category='success')
  return bool(heard)


@app.route('/club/<key>/')
def club_manage_old(key):
  """Where the manage page lived before the clubs moved to /clubs/."""
  return flask.redirect(flask.url_for('club_manage', key=key), 301)


@app.route('/clubs/<key>/manage/', methods=['GET', 'POST'])
@auth.login_required
def club_manage(key):
  club = club_for(key)
  if not club:
    flask.abort(404)
  from .invite import door  # it imports this module

  me, now = auth.current_user_db(), datetime.utcnow()
  if not can_manage(me, key):
    flask.abort(403)

  form = ClubMemberForm()
  sending = form.action.data == 'send'
  if not sending and form.validate_on_submit():
    member_db = model.User.get_by_id(form.user_id.data or 0)
    if not member_db or member_db.outsider or form.action.data not in ACTIONS:
      flask.abort(400)
    adds = form.action.data == 'add'
    alone = member_db.key == me.key and not invites.opens(me, key)
    if adds and (key in clubs.BY_INVITATION or alone):
      flask.abort(400)
    if form.action.data == 'captain':
      return hand_over_page(me, club, member_db.key)
    was_in = key in member_db.club_tags_keys()
    # From a page that was open since before they knocked: it is the yes they wait for.
    if not adds or not invites.decide(key, me, member_db.key.id(), True, now):
      recount = apply_action(member_db, key, form.action.data)
      member_db.put()
      if adds:
        invites.forget([member_db.key.id()], [key])
      if recount:
        task.task_calculate_rank()
    if was_in and key not in member_db.club_tags_keys():
      flask.session['club-undo'] = [key, member_db.key.id()]
      name = member_db.nickname or member_db.name
      util.flash_undo(
        i18n.gettext('{name}: εκτός βαθμολογίας.', name=name)
        if key == clubs.TENNIS
        else i18n.gettext('{name}: εκτός club.', name=name),
        i18n.gettext('Αναίρεση'),
        flask.url_for('club_member_back', key=key, user_id=member_db.key.id()),
      )
      # No #m...: the page stays at the top, where the Undo is.
      return flask.redirect(flask.url_for('club_manage', key=key))
    return flask.redirect(flask.url_for('club_manage', key=key) + '#m%d' % member_db.key.id())

  tennis = key == clubs.TENNIS
  # The captain first, then founders, Prospects last; Tennis goes by the ranking.
  member_dbs = clubs.member_order(
    model.User.members(),
    key,
    rank=(lambda db: (not db.is_player, db.rank or config.MAX_PLAYERS)) if tennis else None,
  )
  inside = [db for db in member_dbs if key in db.club_tags_keys()]
  at_door = [] if key in clubs.BY_INVITATION else door(key, me, now)
  known = {db.key for db in inside} | {row['user'].key for row in at_door}
  if not invites.opens(me, key):
    known.add(me.key)  # they knock like everybody else
  outside = [db for db in member_dbs if db.key not in known]
  owner_db = clubs.owners([db for db in member_dbs if db.owns]).get(key)

  message_form = ClubMessageForm()
  on = push.on_keys()
  others = [db for db in inside if db.key != me.key]
  hear = [db for db in others if db.key in on]
  if sending and message_form.validate_on_submit():
    if send_to_club(me, key, message_form.message.data, hear):
      return flask.redirect(flask.url_for('club_manage', key=key))
    on = push.on_keys()  # a device that is gone was just deleted
    hear = [db for db in others if db.key in on]
  off = [db for db in others if db.key not in on]

  return flask.render_template(
    'club_manage.html',
    html_class='club-manage',
    title=i18n.gettext('Διαχείριση: {club}', club=i18n.gettext(club[2])),
    club=club,
    tennis=tennis,
    invites_only=key in clubs.BY_INVITATION,
    door=at_door,
    form=form,
    owner_db=owner_db,
    me=me,
    message_form=message_form,
    signature=push.club_signature(key, me),
    hear=hear,
    off_names=util.names_of(off),
    heirs=[db for db in inside if not owner_db or db.key != owner_db.key],
    mine=bool(owner_db) and owner_db.key == me.key,
    members=inside,
    outside=outside,
  )


@app.route('/clubs/<key>/manage/<int:user_id>/back/', methods=['POST'])
@auth.login_required
def club_member_back(key, user_id):
  """The Undo of taking a member out: back in, as they were (a Prospect stays
  one). For whoever runs the club, like the rest of the page."""
  if not club_for(key):
    flask.abort(404)
  if not can_manage(auth.current_user_db(), key):
    flask.abort(403)
  undoes = flask.session.pop('club-undo', None) == [key, user_id]
  if key in clubs.BY_INVITATION and not undoes:
    flask.abort(404)  # no other way in without an invitation
  member_db = model.User.get_by_id(user_id)
  if not member_db or member_db.outsider or not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  if key not in member_db.club_tags_keys():
    member_db.clubs = clubs.clean(list(member_db.clubs) + [key], owns=member_db.owns)
    member_db.put()
    invites.forget([user_id], [key])
    if key == clubs.TENNIS:
      task.task_calculate_rank()
  return flask.redirect(flask.url_for('club_manage', key=key) + '#m%d' % user_id)
