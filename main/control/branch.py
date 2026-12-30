"""The control room of who runs what (branches.py), and in macro/branch.html the way into each
room and the taps of the card in there.

/admin/branches/ has every branch with whoever runs it, and for the one who listens what the
others said, which no other admin hears of. /admin/branches/<key>/ has the rules of one, how far
they are with its training and the faces to give it to. One tap gives it, and the Undo on top of
the page puts everybody back exactly as they were. A branch that isn't for the eyes of an admin (Branch.shows_to) is on
neither."""

import collections
import copy
from datetime import datetime

import flask
from google.appengine.ext import ndb
import wtforms

import academy
import auth
import branch_talk
import branches
import clubs
import i18n
import model
import push
import slam_store
import training
import util

from i18n import gettext as _

from main import app
from .history import viewer
from .team import TeamTapForm
from .team import tapped_or_400

UNDO = 'branch-undo'  # in the session: [the branch, whoever changed with what they had]

app.jinja_env.filters['local_day'] = slam_store.local_date
app.jinja_env.globals['about_step'] = branch_talk.about

# What the card needs. mine: whether it is theirs, or they are only an admin or a founder.
# seen: how far they are with its training, None once that is over. read, before: when they read
# these rules, and whether they had read the ones before them. listener: whom they can talk to, or
# None. notes: what they have said. longest: how much of it fits.
Card = collections.namedtuple('Card', 'branch mine seen read before listener notes longest')

# The door on the page of a branch. locked: for whoever has it, until its training is over.
Door = collections.namedtuple('Door', 'url locked')

# A branch in the control room, with whoever has it, how far they are with its training and when
# they read its rules.
Row = collections.namedtuple('Row', 'branch holder seen read')


class LineForm(TeamTapForm):
  """What somebody says, or the answer."""

  text = wtforms.TextAreaField(
    filters=[util.strip_filter],
    validators=[
      wtforms.validators.DataRequired(),
      wtforms.validators.Length(max=branch_talk.LONGEST),
    ],
  )


###############################################################################
# In the room of each branch
###############################################################################
@app.template_global('branch_card')
def card_of(key):
  """For whoever is looking, None when it has nothing for them."""
  branch, me = branches.BRANCHES[key], viewer()
  if not branch.is_run_by(me):
    return None
  mine = branch.has(me)
  listener_db = branches.listener() if mine and not branches.listens(me) else None
  return Card(
    branch,
    mine,
    training.progress(branch, me) if branch in training.todo(me) else None,
    branch.read_on(me),
    branch.read_before(me),
    listener_db,
    branch_talk.last_of(branch, me) if listener_db else [],
    branch_talk.LONGEST,
  )


@app.template_global('branch_door')
def door_of(key):
  """The door on the page of a branch, None for whoever doesn't have the key."""
  branch, me = branches.BRANCHES[key], viewer()
  if not branch.has_key(me) or not branch.url():
    return None
  if branch.is_locked(me):
    return Door(flask.url_for('branch_training', key=key), True)
  return Door(branch.url(), False)


def theirs_or_404(key):
  branch, me = branches.BRANCHES.get(key), auth.current_user_db()
  if not branch or not branch.has(me):
    flask.abort(404)
  return branch, me


def back_to(branch):
  return flask.redirect(util.get_next_url() or branch.url() or flask.url_for('welcome'))


@app.route('/branches/<key>/read/', methods=['POST'])
@auth.login_required
def branch_read(key):
  """They know the rules."""
  branch, me = theirs_or_404(key)
  tapped_or_400()
  branch.read(me, slam_store.today())
  me.put()
  return back_to(branch)


@app.route('/branches/<key>/say/', methods=['POST'])
@auth.login_required
def branch_say(key):
  """A word to the one who listens."""
  branch, me = theirs_or_404(key)
  tapped_or_400()
  form, listener_db = LineForm(), branches.listener()
  if not listener_db or listener_db.key == me.key:
    flask.abort(404)
  if form.validate():
    note_db = branch_talk.say(branch, me, form.text.data)
    undo = flask.url_for('branch_note_back', note_id=note_db.key.id(), next=util.param('next'))
    util.flash_undo(
      _('Έφυγε για: {name}.', name=branch_talk.name_of(listener_db)), _('Αναίρεση'), undo
    )
  return back_to(branch)


@app.route('/branches/notes/<int:note_id>/back/', methods=['POST'])
@auth.login_required
def branch_note_back(note_id):
  """The Undo of what somebody said, or of the answer to it."""
  tapped_or_400()
  if note_db := model.BranchNote.get_by_id(note_id):
    branch_talk.take_back(note_db, auth.current_user_db())
  return flask.redirect(util.get_next_url() or flask.url_for('welcome'))


###############################################################################
# In the admin
###############################################################################
@app.template_global('branches_of')
def shown_of(user_db):
  """The branches of a member, as many of them as the admin who is looking may see."""
  return branches.of(user_db, auth.current_user_db())


@app.template_global('branches_waiting')
def waiting():
  """How many wait for an answer of whoever is looking, None when it isn't them they talk to."""
  return branch_talk.waiting() if branches.listens(viewer()) else None


def shown_or_404(key):
  branch = branches.BRANCHES.get(key)
  if not branch or not branch.shows_to(auth.current_user_db()):
    flask.abort(404)
  return branch


@app.template_global()
def in_english(text):
  """As everything in the admin."""
  return i18n.EN.get(text, text)


def everybody():
  """The closed accounts too: one that opens again doesn't bring back what somebody else has
  by then."""
  return model.User.query().fetch()


def row_of(branch, user_dbs, phones=None):
  holder_db = branch.holder(user_dbs)
  if not holder_db:
    return Row(branch, None, None, None)
  has_it = training.takes(branch, holder_db)
  seen = training.progress(branch, holder_db, phones) if has_it else None
  return Row(branch, holder_db, seen, branch.read_on(holder_db))


def by_name(user_dbs):
  """New users after the rest: they are in no club yet."""
  return sorted(user_dbs, key=lambda db: (db.in_lobby, branch_talk.name_of(db).lower()))


@app.route('/admin/branches/')
@auth.admin_required
def admin_branches():
  me, user_dbs, phones = auth.current_user_db(), everybody(), push.on_keys()
  shown = [one for one in branches.BRANCHES.values() if one.shows_to(me)]
  rows = [row_of(one, user_dbs, phones) for one in shown]
  active = by_name(db for db in user_dbs if db.active and not db.outsider)
  return flask.render_template(
    'admin/admin_branches.html',
    html_class='admin-branches',
    title='Branches',
    back_url_for='admin',
    groups=[
      ('The clubs', [row for row in rows if row.branch.key in clubs.KEYS]),
      ('Everything else', [row for row in rows if row.branch.key not in clubs.KEYS]),
    ],
    admins=[db for db in active if db.admin],
    founders=[db for db in active if db.founder],
    notes=branch_talk.everything() if branches.listens(me) else None,
    longest=branch_talk.LONGEST,
  )


@app.route('/admin/branches/<key>/', methods=['GET', 'POST'])
@auth.admin_required
def admin_branch(key):
  """One of them: whose it is, whose it could be and its rules."""
  branch, user_dbs = shown_or_404(key), everybody()
  row = row_of(branch, user_dbs)
  heirs = by_name(branch.heirs(user_dbs))
  if flask.request.method == 'POST':
    if branch.fixed:
      flask.abort(404)
    tapped_or_400()
    to_id = flask.request.form.get('to', type=int)
    to_db = next((db for db in [*heirs, row.holder] if db and db.key.id() == to_id), None)
    if to_id and not to_db:
      flask.abort(400)
    return hand_to(branch, to_db, flask.request.form.get('detail', ''), user_dbs)
  return flask.render_template(
    'admin/admin_branch.html',
    html_class='admin-branches',
    title=in_english(branch.name),
    back_url_for='admin_branches',
    row=row,
    heirs=[db for db in heirs if db is not row.holder],
    detail=branch.detail_of(user_dbs),
    longest=academy.LONGEST,
    steps=row.seen or training.progress(branch),
    url=branch.url(),
  )


def hand_to(branch, to_db, detail, user_dbs):
  """Gives it, or with None takes it back."""
  here = flask.redirect(flask.url_for('admin_branch', key=branch.key))
  if to_db and branch.detail and not (detail.strip() or branch.detail_of(user_dbs)):
    flask.flash('%s first, please.' % branch.detail, category='danger')
    return here
  had = {db.key.id(): fields_of(branch, db) for db in user_dbs}
  was_db = branch.holder(user_dbs)
  branch.move(user_dbs, to_db, detail)
  changed = {db.key.id(): fields_of(branch, db) for db in user_dbs}
  changed = {user_id: fields for user_id, fields in changed.items() if fields != had[user_id]}
  if not changed:
    return here  # a second tap
  is_new = bool(to_db) and to_db is not was_db
  save(changed, (branch.key, to_db.key.id()) if is_new else None)
  branch.moved()
  if is_new:
    branch_talk.queue_given(branch, to_db, auth.current_user_db())
  flask.session[UNDO] = [branch.key, [[user_id, had[user_id]] for user_id in changed]]
  if to_db is was_db:
    text = 'Saved.'
  else:
    text = '%s has it now.' % branch_talk.name_of(to_db) if to_db else branch.nobody
  text = '%s: %s' % (in_english(branch.name), text)
  util.flash_undo(text, 'Undo', flask.url_for('admin_branch_undo', key=branch.key))
  return here


def fields_of(branch, user_db):
  """What says whether it is theirs, as it is now."""
  return {name: copy.copy(getattr(user_db, name)) for name in branch.fields}


@ndb.transactional(xg=True)
def save(changed, given=None):
  """{the id of a member: {field: value}}, over whatever else they have by now. given: the key
  of a branch and the id of whoever just got it, who has its training in front of them."""
  user_dbs = ndb.get_multi([ndb.Key(model.User, user_id) for user_id in changed])
  for user_db in filter(None, user_dbs):
    for name, value in changed[user_db.key.id()].items():
      setattr(user_db, name, value)
    if given and given[1] == user_db.key.id():
      training.give(user_db, given[0], datetime.utcnow())
  ndb.put_multi([db for db in user_dbs if db])


@app.route('/admin/branches/<key>/undo/', methods=['POST'])
@auth.admin_required
def admin_branch_undo(key):
  """Everybody as they were. Whoever got it by a slip never hears of it."""
  branch = shown_or_404(key)
  tapped_or_400()
  undone, before = flask.session.pop(UNDO, None) or (None, None)
  if undone == key:
    save(dict(before))
    branch.moved()
  return flask.redirect(flask.url_for('admin_branch', key=key))


@app.route('/admin/branches/notes/<int:note_id>/answer/', methods=['POST'])
@auth.admin_required
def branch_note_answer(note_id):
  """The line that goes back. Only for the one they talk to: for everybody else there is no
  such page."""
  if not branches.listens(auth.current_user_db()):
    flask.abort(404)
  tapped_or_400()
  note_db, form = model.BranchNote.get_by_id(note_id), LineForm()
  user_db = note_db.user_key.get() if note_db else None
  if not user_db:
    flask.abort(404)
  if form.validate():
    branch_talk.answer(note_db, form.text.data)
    util.flash_undo(
      'Your answer goes to %s.' % branch_talk.name_of(user_db),
      'Undo',
      flask.url_for('branch_note_back', note_id=note_id, next=flask.url_for('admin_branches')),
    )
  return flask.redirect(flask.url_for('admin_branches'))
