"""Club owners run their club's members (Lipis, 2026-12-19: "Title + runs
members"): open the door to whoever is at it (invites.py), add or remove members.
Tennis is the ranking, so whoever runs it puts members on it or takes them off.
Matches and Elo stay with the admin. Nobody is added to a club that is by invitation
only: whoever runs it calls them, like its other members, and has the last word. And
nobody adds themselves where there is a captain to do it.

The captain can also hand the club over to another of its members (Lipis,
2026-12-22), and send a message to everybody in it. The new captain hears of it ten
minutes later, like whoever gets anything else that they run (branch_talk.py), and until
then whoever gave it away takes it back with one tap (Lipis, 2026-12-30). What a captain
can do opens for them at the end of their training (training.py).
Founders do all of this too, in every club (Lipis, 2026-12-25; clubs.runs)."""

import collections
from datetime import datetime

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import branch_talk
import branches
import captains
import club_notify
import clubs
import config
import i18n
import invites
import model
import push
import task
import training
import util

from main import app
from .club_home import page_of
from .club_home import url_of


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

HANDED = 'clubs-handed'  # in the session, by club: [who gave it away, who had it, who has it, when]

# A club that somebody gave away: the keys of whoever had it, None for nobody, and of whoever
# has it now, who hears of it at `heard`. open: whether it can still be taken back.
Handed = collections.namedtuple('Handed', 'had has heard open')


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
  elif action == 'remove' and key not in member_db.open_clubs:
    # Whoever runs a club always stays in it. If they were only asked to, that goes with it.
    branches.BRANCHES[key].put(member_db, False)
    if tennis:
      if member_db.is_player:
        member_db.take_off_ranking()
        return True
      return False
    member_db.clubs = clubs.clean([c for c in member_db.clubs if c != key], owns=member_db.owns)
  return False


def hand_over(key, from_key, to_key, back=False):
  """Make to_key the captain in place of from_key, who stays in the club. Either of them may be
  None, for nobody. back: it was theirs, so they have nothing to learn. Returns whether it was
  done: not once the club has changed hands in the meantime, nor to somebody who isn't an active
  member of it."""
  club = branches.BRANCHES[key]

  def txn():
    from_db, to_db = (one and one.get() for one in (from_key, to_key))
    if from_key == to_key or (from_key and not (from_db and club.has(from_db))):
      return False
    if to_key and not (to_db and club.may_have(to_db)):
      return False
    for user_db in filter(None, (from_db, to_db)):
      club.put(user_db, user_db is to_db)
      if user_db is to_db and not back:
        training.give(user_db, key, datetime.utcnow())
      user_db.put()
    return True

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


def hand_over_page(me, key, to_key):
  """The tap of whoever runs the club on "Make captain", after the confirm."""
  # A captain gives away their own; founders and admins move it from whoever has it, also from
  # somebody who hasn't signed for it yet.
  from_db = me if key in me.owns else branches.BRANCHES[key].holder()
  from_key = from_db.key if from_db else None
  if hand_over(key, from_key, to_key):
    branch_talk.queue_given(branches.BRANCHES[key], to_key.get(), me)
    ids = [one.id() if one else None for one in (me.key, from_key, to_key)]
    last = [*ids, datetime.utcnow().isoformat()]
    flask.session[HANDED] = {**flask.session.get(HANDED, {}), key: last}
  else:
    flask.flash(i18n.gettext('Δεν έγινε. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(room_of(me.key, key))


def room_of(me_key, key):
  """The room of a club, or the page of them all: whoever gave it away may have no business in
  there any more."""
  runs = can_manage(me_key.get(), key)
  return flask.url_for('club_manage', key=key) if runs else flask.url_for('clubs')


def handed_over(me, key):
  """What they did when they gave this club away, None when it wasn't them."""
  by_id, had_id, has_id, at = flask.session.get(HANDED, {}).get(key) or (None,) * 4
  if by_id != me.key.id():
    return None
  had, has = (ndb.Key(model.User, one) if one else None for one in (had_id, has_id))
  heard = datetime.fromisoformat(at) + branch_talk.QUIET
  return Handed(had, has, heard, datetime.utcnow() < heard)


def say_handed(me, keys=clubs.KEYS):
  """On top of the page, for whoever gave one of these clubs away and can still take it back:
  who has it now, when they hear of it and the Undo."""
  for key in keys:
    handed = handed_over(me, key)
    to_db = handed.has.get() if handed and handed.open else None
    if not to_db or not branches.BRANCHES[key].has(to_db):
      continue  # or somebody else has moved it since
    text = i18n.gettext(
      '{New} στο club {club}: {name}.',
      club=invites.club_name(key),
      name=to_db.nickname or to_db.name,
      **captains.words(key),
    )
    if to_db.key != me.key:
      text += ' ' + club_notify.hears(to_db, handed.heard)
    util.flash_undo(text, i18n.gettext('Αναίρεση'), flask.url_for('club_captain_back', key=key))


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
    if (handed := handed_over(me, key)) and handed.open:
      return flask.redirect(flask.url_for('clubs'))  # where they can take it back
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
      return hand_over_page(me, key, member_db.key)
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
  # The captain first, then founders, then the rest; Tennis goes by the ranking.
  member_dbs = clubs.member_order(
    model.User.members(),
    key,
    rank=(lambda db: (not db.is_player, db.rank or config.MAX_PLAYERS)) if tennis else None,
  )
  inside = [db for db in member_dbs if key in db.club_tags_keys()]
  at_door = [] if key in clubs.BY_INVITATION else door(key, me, now)
  known = {db.key for db in inside} | {row['user'].key for row in at_door}
  if not invites.opens(me, key):
    known.add(me.key)  # it is up to the captain, like for everybody else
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
  say_handed(me, [key])

  return flask.render_template(
    'club_manage.html',
    html_class='club-manage',
    title=i18n.gettext('Διαχείριση: {club}', club=i18n.gettext(club[2])),
    club=club,
    club_url=url_of(key),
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
  """The Undo of taking a member out: back in, as they were. For whoever runs the
  club, like the rest of the page."""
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


@app.route('/clubs/<key>/manage/captain/back/', methods=['POST'])
@auth.login_required
def club_captain_back(key):
  """The Undo of giving a club away, for whoever did: it is with whoever had it again, and
  nobody hears a thing. Once the new captain has heard of it, it is theirs to give."""
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  me = auth.current_user_db()
  if handed := handed_over(me, key):  # not after a second tap
    given = flask.session[HANDED]
    flask.session[HANDED] = {one: given[one] for one in given if one != key}
    if not handed.open or not hand_over(key, handed.has, handed.had, back=True):
      text = i18n.gettext(
        'Δεν παίρνεται πια πίσω: το γυρίζουν μόνο {new}, οι ιδρυτές ή ο admin.',
        **captains.words(key),
      )
      flask.flash(text, category='danger')
  return flask.redirect(room_of(me.key, key))
