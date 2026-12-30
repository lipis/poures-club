"""The pages of whoever is asked in (annex_guests.py).

/annex/guest/ is for the guest: an invitation, then whatever comes next, one thing at a time.
/annex/demo/ is the same page for whoever is in on it, and nobody hears of what they do there.
/annex/guests/ is where they ask somebody, and read what was answered."""

from datetime import datetime
from datetime import timedelta

import flask
from google.appengine.ext import deferred

import annex
import annex_guests
import branch_talk
import branches
import club_notify
import i18n
import model
import push

from main import app
from .annex import in_or_404
from .history import viewer
from .road import hidden
from .team import tapped_or_400

FELT = timedelta(seconds=5)  # a push that comes a little early is still in time


def words_or_404():
  return annex_guests.words() or flask.abort(404)


###############################################################################
# The guest
###############################################################################
def page_of(guest, words, demo):
  now, questions = datetime.utcnow(), words['questions']
  stage = annex_guests.stage(guest, now, len(questions))
  at = len(guest['answers'])
  return hidden(
    flask.render_template(
      'annex_guest.html',
      html_class='annex-page',
      title='Η πόρτα',
      quiet=True,
      demo=demo,
      door=annex.door(),
      file=annex.saved(),
      guest=guest,
      words=words,
      stage=stage,
      question=questions[at] if stage == 'ask' else None,
      host=model.User.get_by_id(guest['by']) if guest['by'] else viewer(),
      longest=annex_guests.LONGEST,
    )
  )


def guest_or_404():
  """(who, what is kept of them, the words), once they have heard of it."""
  me, now = viewer(), datetime.utcnow()
  guest = annex_guests.guest_of(me)
  if not annex_guests.has_heard(guest, now):
    flask.abort(404)
  return me, annex_guests.seen_by_guest(guest, now), words_or_404()


@app.route('/annex/guest/')
def annex_guest():
  _me, guest, words = guest_or_404()
  return page_of(guest, words, demo=False)


@app.route(
  '/annex/guest/<any(yes, no, clear, shut, answer, back, send, redo):what>/', methods=['POST']
)
def annex_guest_tap(what):
  me, _guest, words = guest_or_404()
  tapped_or_400()
  text, now = flask.request.form.get('text', ''), datetime.utcnow()
  how, most = annex_guests.tapped, len(words['questions'])
  after = annex_guests.change(annex_guests.GUESTS, me.key.id(), how, what, text, now, most)
  if after and what == 'send':
    deferred.defer(sent, me.key.id(), after['sent'], _countdown=branch_talk.SLIP)
  return flask.redirect(flask.url_for('annex_guest'))


###############################################################################
# The demo
###############################################################################
@app.route('/annex/demo/')
def annex_demo():
  me = in_or_404()
  guest = annex_guests.guest_of(me, annex_guests.DEMO) or annex_guests.EMPTY
  return page_of(guest, words_or_404(), demo=True)


def next_in_demo(guest, what, text, now, questions):
  guest = guest or annex_guests.EMPTY
  if what == 'again':
    return {}
  if what == 'morning':
    # As if all of it was yesterday, and they have just won the game again.
    ago = {name: guest[name] and (now - timedelta(days=1)).isoformat() for name in ('shut', 'done')}
    return guest | ago | {'clear': now.isoformat()}
  if what in ('let', 'out'):
    after = annex_guests.judged(guest, what, now)
    return after and after | {'answers': after['answers'][:1]}
  return annex_guests.tapped(guest, what, text, now, questions)


@app.route('/annex/demo/<what>/', methods=['POST'])
def annex_demo_tap(what):
  me, words = in_or_404(), words_or_404()
  tapped_or_400()
  text, now = flask.request.form.get('text', ''), datetime.utcnow()
  most = len(words['questions'])
  annex_guests.change(annex_guests.DEMO, me.key.id(), next_in_demo, what, text, now, most)
  return flask.redirect(flask.url_for('annex_demo'))


###############################################################################
# Whoever asks them
###############################################################################
def is_open():
  """Nobody is asked into something without a name."""
  door = annex.door()
  return bool(door.name and door.signed)


@app.route('/annex/guests/', endpoint='annex_guests')
def annex_guests_page():
  me, words, now = in_or_404(), words_or_404(), datetime.utcnow()
  kept, most = annex_guests.kept(), len(words['questions'])
  user_dbs = {db.key.id(): db for db in model.User.members()}
  guests = [
    (user_dbs[user_id], guest, annex_guests.stage(guest, now, most))
    for user_id, guest in sorted(kept.items(), key=lambda one: one[1]['at'], reverse=True)
    if user_id in user_dbs
  ]
  busy = {db.key.id() for db, _guest, stage in guests if stage not in ('no', 'out')}
  free = [db for db in user_dbs.values() if annex_guests.may_be_asked(db)]
  return hidden(
    flask.render_template(
      'annex_guests.html',
      html_class='annex-page',
      title='Η πόρτα',
      quiet=True,
      words=words,
      guests=guests,
      free=sorted(
        (db for db in free if db.key.id() not in busy),
        key=lambda db: branch_talk.name_of(db).lower(),
      ),
      is_open=is_open(),
      gives=branches.listens(me),
      runs=annex.ROLES[0].has(me),
      can_undo=lambda guest: bool(annex_guests.judged(guest, 'undo', now)),
    )
  )


@app.route('/annex/guests/<int:user_id>/<any(ask, unask, let, out, undo):what>/', methods=['POST'])
def annex_judge(user_id, what):
  me, now = in_or_404(), datetime.utcnow()
  words_or_404()
  tapped_or_400()
  gives = branches.listens(me)
  if (what == 'out' and not gives) or (
    what in ('let', 'undo') and not gives and not annex.ROLES[0].has(me)
  ):
    flask.abort(404)
  if not is_open():
    flask.abort(400)
  log = annex_guests.GUESTS
  if what == 'ask':
    user_db = model.User.get_by_id(user_id)
    if not user_db or not annex_guests.may_be_asked(user_db):
      flask.abort(404)
    after = annex_guests.change(log, user_id, annex_guests.asked, me.key.id(), now)
  elif what == 'unask':
    after = annex_guests.change(log, user_id, annex_guests.unasked)
  else:
    after = annex_guests.change(log, user_id, annex_guests.judged, what, now)
  if after and what in ('ask', 'let', 'out'):
    wait = (annex_guests.QUIET + FELT).total_seconds()
    deferred.defer(told, user_id, now.isoformat(), _countdown=wait)
  return flask.redirect(flask.url_for('annex_guests'))


###############################################################################
# On their phones
###############################################################################
def told(user_id, at):
  """That they are asked, or that there is an answer. It says neither what nor where."""
  club_notify.ensure_config()
  user_db, words = model.User.get_by_id(user_id), annex_guests.words()
  guest = annex_guests.guest_of(user_db)
  if not guest or not words or at not in (guest['at'], guest['let'], guest['out']):
    return
  if at == guest['at'] and (guest['yes'] or guest['no']):
    return
  text = words['push_text'] if at == guest['at'] else words['let_push']
  with push.in_lang(user_db):
    push.send(user_db, words['push_title'], text, flask.url_for('annex_guest'), tag='annex')


def sent(user_id, at):
  """Somebody waits for an answer: to whoever can give it."""
  club_notify.ensure_config()
  guest = annex_guests.guest_of(model.User.get_by_id(user_id))
  if not guest or guest['sent'] != at or guest['let'] or guest['out']:
    return
  for host_db in filter(None, (branches.listener(), annex.chief())):
    with push.in_lang(host_db):
      title = i18n.gettext('Κάτι περιμένει το OK σου.')
      push.send(host_db, title, '', flask.url_for('annex_guests'), tag='annex')
