"""The control room of who runs what (branches.py), and in macro/branch.html the way into each
room and the taps of the card in there.

/admin/branches/ has every branch with whoever runs it and their contract, as one tree
(branch_tree.py). It is the same for all the admins, but what the others said to the one who
listens is between them. /admin/branches/<key>/ has the contract of one, blank while the job is
free, how far they are with its training and the faces to give it to. One tap gives it, with the
link of the contract ready to send (control/hiring.py), and the Undo on top of the page puts
everybody back exactly as they were. A branch that isn't for the eyes of an admin
(Branch.shows_to) is on neither."""

import collections

import flask
import wtforms

import academy
import auth
import branch_talk
import branch_tree
import branches
import hiring
import i18n
import model
import push
import slam_store
import training
import util

from i18n import gettext as _

from main import app
from .hiring import letter_of
from .history import viewer
from .team import TeamTapForm
from .team import tapped_or_400

UNDO = 'branch-undo'  # in the session: [the branch, whoever changed with what they had]

app.jinja_env.filters['local_day'] = slam_store.local_date
app.jinja_env.globals['about_step'] = branch_talk.about

# What the card needs. mine: whether it is theirs, or they are only an admin or a founder.
# seen: how far they are with its training, the contract at the end of it too, None for whoever
# has none. listener: whom they can talk to, or None. notes: what they have said. longest: how
# much of it fits.
Card = collections.namedtuple('Card', 'branch mine seen listener notes longest')

# The door on the page of a branch. locked: for whoever has it, until its training is over.
Door = collections.namedtuple('Door', 'url locked')

# A branch in the control room, with whoever has it. seen: how far they are with its training.
# opened: whether they have seen their contract. paper: how that is by now (hiring.Paper). alone:
# whether no other admin sees it.
Row = collections.namedtuple('Row', 'branch holder seen opened paper alone', defaults=(False,))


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
    training.progress(branch, me) if mine else None,
    listener_db,
    branch_talk.last_of(key, me) if listener_db else [],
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
    note_db = branch_talk.say(key, me, form.text.data)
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
  """The closed accounts too (hiring.hand_to)."""
  return model.User.query().fetch()


def row_of(branch, user_dbs, phones=None):
  holder_dbs = by_name(branch.holders(user_dbs))
  end = hiring.paper(branch, holder_dbs, branches.listener())
  if not holder_dbs:
    return Row(branch, None, None, False, end)
  seen = training.progress(branch, holder_dbs[0], phones)
  opened = bool(training.told(holder_dbs[0], branch).get('opened'))
  return Row(branch, holder_dbs[0], seen, opened, end)


def by_name(user_dbs):
  """New users after the rest: they are in no club yet."""
  return sorted(user_dbs, key=lambda db: (db.in_lobby, branch_talk.name_of(db).lower()))


@app.route('/admin/branches/')
@auth.admin_required
def admin_branches():
  me, user_dbs, phones = auth.current_user_db(), everybody(), push.on_keys()
  others = [db for db in user_dbs if db.active and db.admin and db.key != me.key]
  rows = [
    row_of(one, user_dbs, phones)._replace(alone=others and not any(map(one.shows_to, others)))
    for one in branches.BRANCHES.values()
    if one.shows_to(me)
  ]
  return flask.render_template(
    'admin/admin_branches.html',
    html_class='admin-branches',
    title='Departments',
    back_url_for='admin',
    tree=branch_tree.grow(rows, by_name(user_dbs)),
    notes=branch_talk.everything() if branches.listens(me) else None,
    free=[row.branch for row in rows if not row.holder and hiring.can_open(row.branch)],
    looks_for=hiring.looks_for(),
    longest=branch_talk.LONGEST,
  )


@app.route('/admin/branches/<key>/', methods=['GET', 'POST'])
@auth.admin_required
def admin_branch(key):
  """One of them: its contract, whose it is and whose it could be."""
  me, branch, user_dbs = auth.current_user_db(), shown_or_404(key), everybody()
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
  told = training.told(row.holder, branch) if row.holder else {}
  hears = row.holder and row.holder.key != me.key and not branches.listens(row.holder)
  sends = hears and not branch.fixed and not row.seen.over
  for_club = hiring.for_the_club(me)
  return flask.render_template(
    'admin/admin_branch.html',
    html_class='admin-branches',
    title=in_english(branch.title if branch.top else branch.name),
    back_url_for='admin_branches',
    row=row,
    holders=by_name(branch.holders(user_dbs)),
    letter=letter_of(branch, row.holder) if sends else None,
    signs=branch.has(me) and not training.signed_on(branch, me),
    signs_for_club=branch in for_club,
    rest=[one for one in for_club if one is not branch],
    wants=told.get('wants') if branches.listens(me) else '',
    heirs=[db for db in heirs if db is not row.holder],
    asked=who_asked(branch, heirs) if branches.listens(me) and not row.holder else [],
    detail=branch.detail_of(user_dbs),
    longest=academy.LONGEST,
    steps=(row.seen or training.progress(branch)).rows,
    url=branch.url(),
  )


@app.route('/admin/branches/<key>/sign/', methods=['POST'])
@auth.admin_required
def admin_branch_sign(key):
  """An admin signs for the club what the CEO has (hiring.py). A second tap does nothing."""
  branch, me = shown_or_404(key), auth.current_user_db()
  tapped_or_400()
  if branch in hiring.for_the_club(me):
    hiring.sign_for_club(branch, me, slam_store.today())
  return flask.redirect(flask.url_for('admin_branch', key=key))


def who_asked(branch, heirs):
  """Whoever wants it and may have it, with what they said. Only for the one they said it to."""
  return [(db, text) for db, text in hiring.who_want(branch) if db in heirs]


def hand_to(branch, to_db, detail, user_dbs):
  """Gives it, or with None takes it back."""
  here = flask.redirect(flask.url_for('admin_branch', key=branch.key))
  if to_db and branch.detail and not (detail.strip() or branch.detail_of(user_dbs)):
    flask.flash('%s first, please.' % branch.detail, category='danger')
    return here
  was_db = branch.holder(user_dbs)
  had = hiring.hand_to(branch, to_db, user_dbs, detail)
  if not had:
    return here  # a second tap
  if to_db and to_db is not was_db:
    branch_talk.queue_given(branch, to_db, auth.current_user_db())
  flask.session[UNDO] = [branch.key, list(map(list, had.items()))]
  if to_db is was_db:
    text = 'Saved.'
  elif to_db:
    text = 'the contract of %s is ready.' % branch_talk.name_of(to_db)
  else:
    text = branch.nobody
  text = '%s: %s' % (in_english(branch.name), text)
  util.flash_undo(text, 'Undo', flask.url_for('admin_branch_undo', key=branch.key))
  return here


@app.route('/admin/branches/<key>/undo/', methods=['POST'])
@auth.admin_required
def admin_branch_undo(key):
  """Everybody as they were. Whoever got it by a slip never hears of it."""
  branch = shown_or_404(key)
  tapped_or_400()
  undone, before = flask.session.pop(UNDO, None) or (None, None)
  if undone == key:
    hiring.save(dict(before))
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
