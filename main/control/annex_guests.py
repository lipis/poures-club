"""The pages of whoever is asked in (annex_guests.py).

/annex/guest/ is for the guest: an invitation, then whatever comes next, one thing at a time.
/annex/demo/ is the same page for whoever is in on it, and nobody hears of what they do there.
/annex/guests/ is where they ask somebody, read what was answered, and see the weeks."""

from datetime import date
from datetime import datetime
from datetime import timedelta

import collections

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
import slam_store

from main import app
from .annex import in_or_404
from .history import viewer
from .road import hidden
from .team import tapped_or_400

FELT = timedelta(seconds=5)  # a push that comes a little early is still in time


def words_or_404():
  return annex_guests.words() or flask.abort(404)


Week = collections.namedtuple('Week', 'key first last what user_db')


def weeks_of(guests, user_id, today, user_dbs=None):
  """The next ones, as a guest sees them, or with whose they are for whoever runs it."""
  weeks = annex_guests.taken(guests, today)
  found = []
  for first in annex_guests.mondays(today):
    key = first.isoformat()
    if user_dbs is None:
      what, user_db = annex_guests.offer(guests, user_id, key, today), None
    else:
      what, user_db = 'taken' if key in weeks else 'free', user_dbs.get(weeks.get(key))
    found.append(Week(key, first, first + timedelta(days=6), what, user_db))
  return found


@app.template_global('annex_marks')
def marks():
  """What whoever has a mark is called on the pages, for site/annex-mark.ts."""
  ids = annex_guests.marks(viewer(), slam_store.today())
  user_dbs = [model.User.get_by_id(user_id) for user_id in ids]
  return sorted({name for db in user_dbs if db for name in (db.nickname, db.name) if name})


app.jinja_env.globals['annex_words'] = annex_guests.words
app.jinja_env.filters['as_day'] = date.fromisoformat


###############################################################################
# The guest
###############################################################################
def page_of(guest, words, demo, weeks=()):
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
      weeks=weeks,
      today=slam_store.today(),
      has_paid=annex_guests.has_paid(guest, slam_store.today()),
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
  me, guest, words = guest_or_404()
  weeks = ()
  if guest['let']:
    weeks = weeks_of(annex_guests.kept(), me.key.id(), slam_store.today())
  return page_of(guest, words, demo=False, weeks=weeks)


@app.route('/annex/guest/week/<any(book, back):what>/', methods=['POST'])
def annex_week(what):
  me, guest, _words = guest_or_404()
  tapped_or_400()
  if not guest['let']:
    flask.abort(404)
  form, today, now = flask.request.form, slam_store.today(), datetime.utcnow()
  week, user_id = form.get('week', ''), me.key.id()
  if what == 'back':
    annex_guests.change(annex_guests.GUESTS, user_id, annex_guests.unbooked, week, today)
  elif annex_guests.book(user_id, week, form.get('why', ''), today, now):
    more = annex_guests.guest_of(me)['more']
    if more and more['at'] == now.isoformat():
      deferred.defer(wants_more, user_id, more['at'], _countdown=branch_talk.SLIP)
  return flask.redirect(flask.url_for('annex_guest', _anchor='weeks'))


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
def runs_or_404():
  """Whoever runs it, or gave it out."""
  me = in_or_404()
  words_or_404()
  tapped_or_400()
  if not branches.listens(me) and not annex.ROLES[0].has(me):
    flask.abort(404)


@app.route('/annex/files/')
def annex_files():
  """For whoever runs it, and the guests who are in."""
  me = viewer()
  guest, now = annex_guests.guest_of(me), datetime.utcnow()
  is_guest = annex_guests.has_heard(guest, now) and annex_guests.seen_by_guest(guest, now)['let']
  if not is_guest and not annex.is_in(me):
    flask.abort(404)
  return hidden(
    flask.render_template(
      'annex_files.html',
      html_class='annex-page',
      title='Η πόρτα',
      quiet=True,
      words=words_or_404(),
    )
  )


@app.template_global('annex_bottle')
def bottle():
  return annex_guests.is_bottle_open(annex_guests.kept())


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
      weeks=weeks_of(kept, None, slam_store.today(), user_dbs),
      is_first=not any(guest['until'] for guest in kept.values()),
      today=slam_store.today().isoformat(),
      day=lambda text: text and date.fromisoformat(text[:10]),
      lines=annex_guests.LINES,
      owes=annex_guests.owes,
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


@app.route(
  '/annex/guests/<int:user_id>/<any("more-yes", "more-no", fee, month, back, free):what>/',
  methods=['POST'],
)
def annex_keep(user_id, what):
  """One more week, and what they have paid."""
  runs_or_404()
  today, log = slam_store.today(), annex_guests.GUESTS
  if what in ('more-yes', 'more-no'):
    if annex_guests.change(log, user_id, annex_guests.more_said, what):
      deferred.defer(more_told, user_id, _countdown=branch_talk.SLIP)
  else:
    if what == 'free' and any(guest['until'] for guest in annex_guests.kept().values()):
      flask.abort(400)
    before = flask.request.form.get('until', '')
    annex_guests.change(log, user_id, annex_guests.paid, what, before, today)
  return flask.redirect(flask.url_for('annex_guests'))


@app.route('/annex/guest/bell/<any(come, talk, off):what>/', methods=['POST'])
def annex_bell(what):
  me, guest, _words = guest_or_404()
  tapped_or_400()
  if not guest['let']:
    flask.abort(404)
  today, now, how = slam_store.today(), datetime.utcnow(), annex_guests.rung
  if annex_guests.change(annex_guests.GUESTS, me.key.id(), how, what, today, now) and what != 'off':
    deferred.defer(rang, me.key.id(), now.isoformat())
  return flask.redirect(flask.url_for('annex_guest'))


@app.route('/annex/guest/bill/<any(yes, no):what>/', methods=['POST'])
def annex_bill_said(what):
  me, _guest, _words = guest_or_404()
  tapped_or_400()
  today, how = slam_store.today(), annex_guests.bill_said
  annex_guests.change(annex_guests.GUESTS, me.key.id(), how, what, today)
  return flask.redirect(flask.url_for('annex_guest'))


@app.route('/annex/guests/<int:user_id>/bell/', methods=['POST'])
def annex_bell_seen(user_id):
  """Any of them can go."""
  in_or_404()
  words_or_404()
  tapped_or_400()
  how = annex_guests.answered
  if annex_guests.change(annex_guests.GUESTS, user_id, how, datetime.utcnow()):
    deferred.defer(more_told, user_id, 'bell_push')
  return flask.redirect(flask.url_for('annex_guests'))


@app.route('/annex/guests/<int:user_id>/bill/<any(send, unbill, paid):what>/', methods=['POST'])
def annex_bill(user_id, what):
  runs_or_404()
  form, log = flask.request.form, annex_guests.GUESTS
  if what == 'send':
    who, now = form.get('who', -1, int), datetime.utcnow()
    if who not in range(len(annex_guests.words()['characters'])):
      flask.abort(400)
    how, total = annex_guests.billed, form.get('total', '')
    if annex_guests.change(log, user_id, how, who, form.to_dict(), total, now):
      wait = annex_guests.QUIET.total_seconds()
      deferred.defer(bill_told, user_id, now.isoformat(), _countdown=wait)
  else:
    annex_guests.change(log, user_id, annex_guests.bill_said, what, slam_store.today())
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
  tell_hosts('Κάτι περιμένει το OK σου.')


def tell_hosts(title):
  for host_db in filter(None, (branches.listener(), annex.chief())):
    with push.in_lang(host_db):
      push.send(host_db, i18n.gettext(title), '', flask.url_for('annex_guests'), tag='annex')


def wants_more(user_id, at):
  club_notify.ensure_config()
  guest = annex_guests.kept().get(user_id)
  if guest and guest['more'] and guest['more']['at'] == at:
    tell_hosts('Κάτι περιμένει το OK σου.')


def more_told(user_id, text='more_push'):
  """That there is an answer, not which."""
  club_notify.ensure_config()
  user_db, words = model.User.get_by_id(user_id), annex_guests.words()
  if words:
    with push.in_lang(user_db):
      url = flask.url_for('annex_guest')
      push.send(user_db, words['push_title'], words[text], url, tag='annex')


def rang(user_id, at):
  """At once, to all of them. It doesn't say who it is."""
  club_notify.ensure_config()
  guest, words = annex_guests.kept().get(user_id), annex_guests.words()
  if not guest or not words or not guest['call'] or guest['call']['at'] != at:
    return
  for host_db in filter(None, (branches.listener(), *(role.holder() for role in annex.ROLES))):
    with push.in_lang(host_db):
      url = flask.url_for('annex_guests')
      push.send(host_db, words['push_title'], '', url, tag='annex-bell', again=True)


def bill_told(user_id, at):
  club_notify.ensure_config()
  guest = annex_guests.kept().get(user_id)
  if guest and guest['bills'] and guest['bills'][-1]['at'] == at:
    more_told(user_id, 'bill_push')
