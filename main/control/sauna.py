"""The sauna of the Academy (sauna.py), all of it on one page: when it is hot and who is in, its
members, and for whoever runs it the way to light it and to pick them.

Whoever has no place in it finds a door at the same address, signed in or not, so that whoever
gets the link in a notification comes back to it after the sign-in. Nothing else answers them."""

from datetime import datetime

import flask
from google.appengine.ext import ndb

import academy
import academy_store
import model
import sauna
import slam_store

from i18n import gettext as _

from main import app
from .academy import branch_or_404
from .academy import may_or_404
from .history import viewer
from .og import scene
from .og import scene_url
from .outings import APART
from .outings import TIME
from .team import TeamTapForm
from .team import tapped_or_400

TITLE = 'Η σάουνα'
LINE = 'Μόνο για τα ξεχωριστά μέλη της Ακαδημίας.'
RULES = [
  'Πετσέτα κάτω από τον καθένα. Πάντα.',
  'Νερό πριν, νερό μετά. Οι μπίρες περιμένουν έξω.',
  'Ζαλίζεσαι; Βγαίνεις. Κανείς δεν μετράει λεπτά.',
  'Νερό στις πέτρες ρίχνει ένας, αφού ρωτήσει τους άλλους.',
  'Ό,τι λέγεται μέσα, εξατμίζεται μέσα.',
]


@app.template_global('enters_sauna')
def enters_sauna():
  return bool(academy_store.branch() and sauna.enters(viewer()))


def shown(room_db, me, now):
  """The next one for macro/sauna.html, None when there is none. That it's off is for whoever is
  in, and for whoever runs it, who can light it again."""
  is_in = me.key in room_db.who_keys
  if not sauna.is_coming(room_db, now):
    return None
  if room_db.off and not is_in and not academy.runs_garmin(me):
    return None
  who = sauna.those_in(room_db)
  return {
    'when': APART.sub('\N{NO-BREAK SPACE}', sauna.when_text(room_db, now)),
    'line': room_db.line,
    'who': who,
    'free': max(0, room_db.seats - len(room_db.who_keys)),
    'is_in': is_in,
    'is_on': sauna.is_on(room_db, now),
    'is_off': room_db.off,
    'can_undo': room_db.off and room_db.starts_at > now,
  }


def desk_of(room_db, now):
  """What the form starts with, None while it is hot."""
  if sauna.is_on(room_db, now):
    return None
  is_coming = sauna.is_coming(room_db, now) and not room_db.off
  at, seats = (room_db.starts_at, room_db.seats) if is_coming else sauna.suggested(room_db, now)
  return {
    'is_coming': is_coming,
    'at': slam_store.to_local(at).strftime(TIME),
    'seats': seats,
    'line': room_db.line if is_coming else '',
    'fewest': sauna.FEWEST,
    'most': sauna.MOST,
    'longest': sauna.LINE,
  }


@app.route('/academy/sauna/')
def academy_sauna():
  branch_or_404()
  me, now = viewer(), datetime.utcnow()
  values = {}
  if enters_sauna():
    room_db, runs = sauna.room(), academy.runs_garmin(me)
    values = {
      'heat': shown(room_db, me, now),
      'members': sauna.members(),
      'is_member': sauna.is_member(me),
      'rules': RULES,
      'runs': runs,
      'desk': desk_of(room_db, now) if runs else None,
      'candidates': sauna.candidates() if runs else [],
    }
  return flask.render_template(
    'academy/sauna.html',
    html_class='academy-page',
    title=TITLE,
    description=_(LINE),
    og_image=scene_url('og_sauna'),
    me=me,
    is_inside=bool(values),
    tap=TeamTapForm(),
    **values,
  )


@app.route('/og/academy/sauna.jpg')
def og_sauna():
  branch_or_404()
  return scene('sauna', TITLE, 'Poures Academy', LINE)


def back(anchor=None):
  return flask.redirect(flask.url_for('academy_sauna', _anchor=anchor))


###############################################################################
# For its members
###############################################################################
@app.route('/academy/sauna/in/', methods=['POST'])
def sauna_answer():
  me = may_or_404(sauna.enters)
  tapped_or_400()
  if not sauna.answer(me, bool(flask.request.form.get('going')), datetime.utcnow()):
    flask.flash(_('Μόλις γέμισε. Την άλλη φορά.'), category='warning')
  return back()


@app.route('/academy/sauna/leave/', methods=['POST'])
def sauna_leave():
  me = may_or_404(sauna.is_member)
  tapped_or_400()
  sauna.let_go(me.key)
  return flask.redirect(flask.url_for('academy_home'))


###############################################################################
# For whoever runs it
###############################################################################
def typed():
  """(at in UTC or None, how many or None, the line) of the form."""
  said = flask.request.form
  try:
    at = slam_store.to_utc(datetime.strptime(said.get('at', ''), TIME))
  except ValueError, OverflowError:
    at = None
  return at, said.get('seats', type=int), said.get('line')


@app.route('/academy/sauna/light/', methods=['POST'])
def sauna_light():
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  if sauna.light(me, *typed(), datetime.utcnow()):
    flask.flash(_('Έγινε. Σε δέκα λεπτά το μαθαίνουν.'), category='success')
  else:
    flask.flash(_('Θέλει μια ώρα που δεν έχει περάσει.'), category='warning')
  return back()


@app.route('/academy/sauna/<any(off, on):do>/', methods=['POST'])
def sauna_off(do):
  """off, or on: the Undo of it."""
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  sauna.call_off(me, datetime.utcnow(), off=do == 'off')
  return back()


@app.route('/academy/sauna/members/', methods=['POST'])
def sauna_pick():
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  user_id = flask.request.form.get('user_id', type=int)
  found = next((db for db in sauna.candidates() if db.key.id() == user_id), None)
  if found:
    sauna.pick(found, me)
  return back('members')


@app.route('/academy/sauna/members/<int:user_id>/out/', methods=['POST'])
def sauna_let_go(user_id):
  may_or_404(academy.runs_garmin)
  tapped_or_400()
  sauna.let_go(ndb.Key(model.User, user_id))
  return back('members')
