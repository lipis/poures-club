"""The page of a part of the club that is only beginning (annex.py): a door, with a plate for the
name that somebody has to find.

/annex/ is for whoever is in it, and for everybody else there is no such page. Whoever has to
name it does so on the page of their training (bit/annex_find.html), and the one who gave it to
them answers here. Both pages ask every few seconds whether anything has changed
(site/annex.ts), as the two of them may well be sitting next to each other.

What a phone says of it never has the name, nor what it is about: others may be looking."""

from datetime import datetime

import flask
from google.appengine.ext import deferred

import annex
import annex_guests
import branch_talk
import branches
import club_notify
import i18n
import push
import training

from i18n import gettext as _

from main import app
from . import page_files
from .history import viewer
from .road import hidden
from .team import tapped_or_400

MOST_BYTES = 1024 * 1024


@page_files.takes(
  annex.FILE,
  may_add=branches.listens,
  most=MOST_BYTES,
  wrong='This is not the file of the door.',
)
def put_annex(data):
  annex.put(data)
  return 'The door is there.'


###############################################################################
# Who gets in
###############################################################################
def in_or_404(gives=False):
  """gives: only the one who gives it out."""
  me = viewer()
  if not annex.is_in(me) or (gives and not branches.listens(me)):
    flask.abort(404)
  return me


@app.template_global('annex_way')
def way():
  """The address of the door for the menu of an account, '' for whoever isn't in. What they were
  given by a slip isn't there either."""
  me = viewer()
  if not annex.is_in(me):
    is_guest = annex_guests.has_heard(annex_guests.guest_of(me), datetime.utcnow())
    return flask.url_for('annex_guest') if is_guest else ''
  theirs = [one for one in annex.ROLES if one.has(me)]
  if any(training.is_news(one, me, datetime.utcnow()) for one in theirs):
    return ''
  return flask.url_for('annex')


@app.template_global('annex_door')
def door():
  return annex.door()


###############################################################################
# The page
###############################################################################
@app.route('/annex/', endpoint='annex')
def annex_page():
  me = in_or_404()
  return hidden(
    flask.render_template(
      'annex.html',
      html_class='annex-page',
      title='Η πόρτα',
      quiet=True,
      door=annex.door(),
      file=annex.saved(),
      gives=branches.listens(me),
      giver=branches.listener(),
      roles=annex.ROLES,
      longest_why=annex.LONGEST_WHY,
      words=annex_guests.words(),
    )
  )


@app.route('/annex/now/')
def annex_now():
  """Another line once anything has changed."""
  in_or_404()
  return hidden(flask.Response(annex.door().mark, mimetype='text/plain'))


def back():
  return flask.redirect(flask.url_for('annex'))


def to_find():
  key = annex.KEY
  return flask.redirect(flask.url_for('branch_training', key=key, _anchor='step-name'))


def finder_or_404():
  me = in_or_404()
  if not annex.ROLES[0].has(me):
    flask.abort(404)
  tapped_or_400()
  return me


@app.route('/annex/name/', methods=['POST'])
def annex_propose():
  me, now = finder_or_404(), datetime.utcnow()
  try:
    name = flask.request.form.get('name', '')
    after = annex.change(annex.propose, name, me.key.id(), now, annex.saved())
  except annex.Wrong as wrong:
    flask.flash(_(str(wrong)), category='warning')
    return to_find()
  if after:
    deferred.defer(proposed, after['waits']['at'], _countdown=branch_talk.SLIP)
  return to_find()


@app.route('/annex/name/back/', methods=['POST'])
def annex_withdraw():
  finder_or_404()
  annex.change(annex.withdraw)
  return to_find()


@app.route('/annex/name/<any(yes, no, undo):said>/', methods=['POST'])
def annex_answer(said):
  in_or_404(gives=True)
  tapped_or_400()
  form, now = flask.request.form, datetime.utcnow()
  if said == 'undo':
    if not annex.door().signed:
      annex.change(annex.take_back)
    return back()
  at = form.get('at', '')
  if said == 'yes':
    after = annex.change(annex.say_yes, at, now)
  else:
    after = annex.change(annex.say_no, at, now, form.get('why', '').strip())
  if after:
    deferred.defer(answered, now.isoformat(), _countdown=branch_talk.SLIP)
  return back()


###############################################################################
# On their phones
###############################################################################
def proposed(at):
  """A name waits for an answer. Not once it has one, or they took it back."""
  club_notify.ensure_config()
  door, giver_db = annex.door(), branches.listener()
  if not giver_db or not door.waits or door.waits['at'] != at:
    return
  with push.in_lang(giver_db):
    title = branch_talk.title_of(door.chief, annex.KEY)
    text, url = i18n.gettext('Κάτι περιμένει το OK σου.'), flask.url_for('annex')
  push.send(giver_db, title, text, url, tag='annex', by=door.chief.key)


def answered(at):
  """What they said to it, unless that was taken back or whoever found it went on already."""
  club_notify.ensure_config()
  door, data = annex.door(), annex.kept()
  if not door.chief or door.signed:
    return
  if data['yes'] == at:
    title, text = 'OK!', 'Μένει μόνο η υπογραφή σου.'
  elif data['no'] and data['no'][0]['said'] == at and not door.waits:
    title, text = 'Όχι αυτό.', 'Πάμε γι’ άλλο.'
  else:
    return
  with push.in_lang(door.chief):
    title, text = i18n.gettext(title), i18n.gettext(text)
    url = flask.url_for('branch_training', key=annex.KEY)
  giver_db = branches.listener()
  push.send(door.chief, title, text, url, tag='annex', by=giver_db and giver_db.key)
